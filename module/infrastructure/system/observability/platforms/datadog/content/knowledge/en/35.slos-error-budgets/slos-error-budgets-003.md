# Metric-based SLO và tỷ lệ good events trên total events

Một service xử lý một triệu request không nên được đánh giá bằng cùng cách đếm như một service chỉ có mười request nếu câu hỏi là “bao nhiêu phần trăm request có kết quả tốt?”. Metric-based SLO giúp đặt mục tiêu dựa trên số event tốt trong tập event hợp lệ đã chọn.

Bài học thuộc chương **SLO và error budget**, tập trung cách định nghĩa good/total, xây query đếm trong Datadog và kiểm chứng ý nghĩa của tỷ lệ. Các metric, service, số liệu và target dưới đây là giả định cho lab. Bài viết không tự gửi telemetry, chạy query/API, tạo SLO hoặc thay đổi cấu hình tài khoản.

## 1. Metric-based SLO đo tỷ lệ event

Với metric-based SLO, SLI được tính bằng tổng số good events chia tổng số total events trong cửa sổ đánh giá. Đây là cách tính theo lượng event, có trọng số theo volume, khác cách tính phần trăm thời gian khỏe. Xem [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Ví dụ mục tiêu tự dựng:

```text
Trong 30 ngày gần nhất, ít nhất 99,9% request checkout hợp lệ
trong environment lab có kết quả tốt theo contract đã thống nhất.
```

Câu này có bốn thành phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Event | Một request, transaction hay một job là đơn vị nào? |
| Hợp lệ | Event nào thuộc scope của phép đo? |
| Good | Điều kiện nào làm một event đạt yêu cầu? |
| Target/window | Tỷ lệ yêu cầu và khoảng thời gian tính là gì? |

SLI là kết quả đo được; SLO là mục tiêu đặt lên kết quả đó trong một khoảng thời gian. Một SLO không tự là SLA với khách hàng và không tự tạo điều kiện hợp đồng; ở đây chỉ thiết kế mục tiêu vận hành cho lab.

Một event tốt có thể là request trả kết quả đúng, tác vụ hoàn thành hoặc request hoàn thành đủ nhanh. Không chọn chỉ số chỉ vì đã có sẵn chart; bắt đầu từ trải nghiệm hoặc kết quả cần bảo vệ.

## 2. Định nghĩa tập event hợp lệ trước

Total events không nhất thiết là mọi dòng log, mọi span hoặc mọi lần một hàm được gọi. Nó là tập event thuộc mục tiêu đã được xác định.

Một contract lab có thể ghi:

```text
Đơn vị: một lần xử lý request checkout tại ranh giới service đã chọn.
Scope: service checkout, environment lab, route nghiệp vụ được chỉ định.
Nguồn: một điểm phát metric có khả năng ghi nhận kết quả request.
Không thuộc scope: health check và traffic bài thử ngoài mục tiêu, theo quy ước lab.
Retry: ghi rõ đếm từng attempt hay một transaction sau các retry.
Timeout/cancel: ghi rõ thuộc bad, ngoài scope hợp lệ hay cần phân loại khác.
```

Những dòng trên là lựa chọn của ví dụ, không phải quy tắc mặc định cho mọi hệ thống. Với một mục tiêu về giao dịch người dùng, đếm retry như các request độc lập có thể khác đáng kể với đếm một giao dịch cuối cùng.

Chọn ranh giới đo lường cũng quan trọng. Client, load balancer và ứng dụng có thể quan sát các tập request khác nhau. Nếu request thất bại trước khi tới ứng dụng, một counter chỉ phát khi handler hoàn tất sẽ không nhìn thấy toàn bộ trải nghiệm từ client.

Không loại event chỉ vì nó xấu. Nếu timeout thuộc trải nghiệm cần bảo vệ, phải có cách ghi nhận nó trong tập hợp lệ và phân loại theo contract. Loại bỏ mọi lỗi không có HTTP response khỏi mẫu số có thể làm SLI đẹp trong lúc người dùng gặp lỗi thật.

HTTP status cũng cần được giải thích theo mục tiêu. Một `4xx` có thể là phản hồi đúng với input không hợp lệ, nhưng cũng có thể phản ánh một luồng xác thực đang hỏng. `2xx` không luôn chứng minh business transaction thành công nếu ứng dụng mã hóa lỗi theo cách khác. Không áp một mapping status chung mà chưa đọc semantics của service.

## 3. Good phải là một tập con của total

Ký hiệu trong cửa sổ W:

```text
T = số event hợp lệ thuộc total.
G = số event hợp lệ được phân loại good.
B = số event hợp lệ được phân loại bad.

Nếu good và bad chia toàn bộ tập hợp lệ, không chồng lặp:
T = G + B
SLI = G / T = G / (G + B), khi T > 0.
SLI (%) = 100 × G / T.
```

Điều kiện cần giữ:

| Điều kiện | Ý nghĩa |
|---|---|
| `G ≥ 0`, `B ≥ 0`, `T ≥ 0` | Số đếm phù hợp với contract |
| `G ≤ T` | Good thuộc cùng population với total |
| Good và bad không chồng lặp | Một event không vừa tốt vừa xấu theo cùng phép đo |
| Không bỏ phần hợp lệ chưa phân loại | Biết cách xử lý event chưa có kết quả/không rõ |
| Cùng đơn vị và ranh giới đo | Không chia request cho span hoặc attempt cho transaction |

Nếu nguồn chỉ đếm event đã hoàn tất, cần nêu phần đang chờ và các ca không bao giờ có kết quả được xử lý ra sao. Một event chưa phân loại không tự biến thành good, bad hoặc event được phép loại khỏi mục tiêu.

Nếu dùng công thức `G = T - B`, phải bảo đảm B là tập con của T. Hai metric tới từ hai nguồn với scope, timestamp hoặc sampling khác nhau có thể làm phép trừ không có ý nghĩa, kể cả khi chart trông hợp lý.

Khi thấy `G > T`, đừng chỉ chặn kết quả ở 100% để bỏ qua vấn đề. Tìm nguyên nhân như scope lệch, duplicate, nguồn đếm khác, loại metric hoặc alignment thời gian. Một tỷ lệ bị ép vào khoảng hợp lệ không tự làm phép đo hợp lệ.

## 4. Cộng số đếm trước, chia sau

Với các bucket hoặc group không chồng lặp và cùng contract:

```text
SLI toàn cửa sổ = Σ Gᵢ / Σ Tᵢ
```

Không lấy trung bình đều các tỷ lệ riêng nếu muốn đo phần trăm event tốt. Ví dụ tự dựng:

| Phần dữ liệu | Good | Total | Tỷ lệ riêng |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 990 | 990 | 100% |
| Toàn bộ | 999 | 1.000 | 99,9% |

Trung bình của 90% và 100% là 95%, khác 999/1.000 = 99,9%. Với mục tiêu theo request, phần B có nhiều event hơn nên có trọng số lớn hơn.

Cũng không cộng các phần trăm rồi chia cho số host, số endpoint hoặc số phút để thay thế phép đếm. Nếu mục tiêu thật sự là “mỗi phút tốt hay xấu”, đó là một mô hình SLI theo thời gian cần định nghĩa riêng.

Cách tính theo volume có một hệ quả cần hiểu: group ít traffic có thể đang rất xấu trong khi kết quả tổng vẫn đạt. Điều đó không làm phép tính sai; nó cho biết SLO tổng bảo vệ một population khác với mục tiêu riêng của group đó. Nếu group nhỏ là một hành trình quan trọng, cần xem mục tiêu và báo cáo phù hợp thay vì kỳ vọng một tỷ lệ tổng tự bảo đảm mọi nhóm đều đạt.

Không cộng tùy tiện các group chồng lặp. Nếu cùng request được đếm ở gateway và ở ứng dụng, cộng hai nguồn làm “total” có thể đếm một trải nghiệm nhiều lần.

## 5. Good/total trong công thức và good/bad trong giao diện

Tài liệu Datadog hiện hướng dẫn tạo **By Count** bằng hai phần good events và bad events, với `total = good + bad`. Định nghĩa total-events trực tiếp được đánh dấu legacy; tạo cấu hình kiểu total query qua API, trong khi cấu hình cũ vẫn có thể sửa qua UI/API. Xem [Metric-based SLOs — Define queries](https://docs.datadoghq.com/service_level_objectives/metric/#define-queries).

Hai cách biểu diễn tương đương về toán khi contract đúng:

| Cách khai báo | Mẫu số logic |
|---|---|
| Good và bad | `G + B` |
| Good và total | `T` |

Tên đề bài dùng tỷ lệ good/total để mô tả ý nghĩa SLI. Nó không có nghĩa mọi giao diện tạo mới đều còn một ô tên “Total events” giống các hướng dẫn cũ.

API hiện có `sli_specification.count` cho công thức good cùng bad hoặc total; chỉ cung cấp một trong hai công thức bad/total theo schema. Trường `query.numerator/denominator` cũ vẫn được giữ để tương thích. Tham khảo [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/).

Khi đọc cấu hình đang có, xác định nó dùng biểu diễn nào trước khi chỉnh. Không đưa total count vào ô bad events: làm vậy sẽ khiến mẫu số thành `good + total`, đếm phần good thêm lần nữa.

## 6. Chọn metric đếm phù hợp

Datadog yêu cầu nguồn cho metric-based SLO là COUNT, RATE hoặc DISTRIBUTION đã bật percentile theo hướng dẫn tương ứng. Không dùng một gauge phần trăm sẵn có như thể nó là số event; xem [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

COUNT và RATE mô tả lượng biến đổi theo cách khác nhau: COUNT là lượng tuyệt đối theo khoảng; RATE là lượng chuẩn hóa theo giây. Modifier `.as_count()` giúp biểu diễn đếm theo ngữ nghĩa được hỗ trợ của loại metric, không biến bất kỳ gauge nào thành event counter đúng. Xem [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

Ví dụ thiết kế nguồn lab:

| Nguồn | Cần xác minh |
|---|---|
| Counter số request hoàn tất | Mỗi event hợp lệ được ghi mấy lần và outcome được phân loại khi nào? |
| Rate request từ integration | Khoảng chuẩn hóa, timestamp và cách query thành count có đúng không? |
| Distribution duration | Mỗi observation đại diện event nào, đơn vị gì và event thất bại có được ghi không? |
| Metric sinh từ log/span | Tập dữ liệu nguồn, filter, sampling/ingestion và điểm tạo metric là gì? |

Một cumulative counter thô gửi như gauge có thể chứa tổng từ lúc process khởi động. Cộng các giá trị tuyệt đối đó qua thời gian không bằng số request trong cửa sổ. Cần xử lý loại metric và semantics đúng ở nguồn/query, gồm hành vi reset, thay vì thêm `.as_count()` theo thói quen.

Tương tự, đếm số điểm metric nhận được không phải đếm số request. Một điểm có thể đại diện 500 request trong khoảng flush; “count các datapoint” và “tổng event count” là hai phép đo khác nhau.

## 7. Ví dụ query good và bad từ cùng một metric

Giả sử lab đã có metric COUNT tên `lab.checkout.requests`. Contract quy định mỗi event hợp lệ được ghi đúng một lần, outcome chỉ nhận `good` hoặc `bad`; traffic bị loại hợp lệ không được đưa vào metric này. Cả hai outcome dùng cùng semantics về timestamp và tags.

Query good:

```text
sum:lab.checkout.requests{env:lab,service:checkout,outcome:good}.as_count()
```

Query bad:

```text
sum:lab.checkout.requests{env:lab,service:checkout,outcome:bad}.as_count()
```

Mẫu số logic là tổng good và bad. Nếu metric đúng contract chỉ chứa hai outcome của population này, một query total để đối chiếu có thể là:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_count()
```

Các query là minh họa trên metric giả định, chưa được chạy và không xác nhận dữ liệu đã tồn tại. Cần kiểm tra type, tags và dữ liệu thực trước khi dùng.

Ở nguồn, nếu một event đã được ghi good rồi lại ghi bad khi có retry/final outcome, total có thể tăng hai lần. Cần quyết định event là attempt hay transaction và phát số đếm theo quyết định đó.

Nếu dùng hai metric riêng `requests.total` và `requests.errors`, có thể tính good bằng total trừ errors khi errors là tập con cùng scope. Không chỉ dựa vào tên metric: error ở đây phải có cùng đơn vị đếm, không phải số exception bên trong một request có thể lớn hơn số request.

Modifier và aggregator không bù được contract sai. Cả tử số lẫn mẫu số cần cùng cách hiểu event, cách xử lý reset/flush và tập dimension cần thiết cho phép đo.

## 8. Cấu trúc API minh họa theo good/bad

Đoạn JSON dưới đây minh họa `sli_specification.count` hiện hành trên hai query lab. Đây là nội dung cấu hình để đọc và học, không phải request đã được gửi. Quyền tạo SLO và API/site phải theo môi trường được giao.

```json
{
  "type": "metric",
  "name": "[LAB] Checkout good events",
  "description": "Good / (good + bad) theo contract checkout lab.",
  "sli_specification": {
    "count": {
      "good_events_formula": {
        "formula": "query1"
      },
      "bad_events_formula": {
        "formula": "query2"
      },
      "queries": [
        {
          "data_source": "metrics",
          "name": "query1",
          "query": "sum:lab.checkout.requests{env:lab,service:checkout,outcome:good}.as_count()"
        },
        {
          "data_source": "metrics",
          "name": "query2",
          "query": "sum:lab.checkout.requests{env:lab,service:checkout,outcome:bad}.as_count()"
        }
      ]
    }
  },
  "thresholds": [
    {
      "target": 99.9,
      "timeframe": "30d"
    }
  ],
  "tags": [
    "env:lab",
    "service:checkout",
    "team:checkout-lab"
  ]
}
```

Đối chiếu schema chính thức tại [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object/). Target 99,9% và 30 ngày chỉ là lựa chọn của ví dụ, không được suy ra tự động từ metric.

Nếu cần biểu diễn good/total qua API, schema cũng có `total_events_formula` làm phương án thay cho `bad_events_formula`. Ví dụ logic khi `query1` là good và `query_total` là total: good formula dùng `query1`, total formula dùng `query_total`; không cộng thêm total như một nguồn bad.

Khi đọc một SLO cũ dùng `query.numerator` và `query.denominator`, hiểu numerator là good và denominator là total hợp lệ. Chỉ chuyển kiểu biểu diễn khi đã kiểm tra tương đương scope và số đếm; đổi tên field không tự bảo đảm hai cấu hình đo cùng population.

Không cần đưa API key/token vào bài học hay cấu hình JSON chia sẻ. Danh tính triển khai, nơi lưu secret và nguồn cấu hình chuẩn là trách nhiệm vận hành riêng của môi trường.

## 9. Giữ scope và group nhất quán

Một lỗi dễ gặp là tử số đo service A trong lab còn mẫu số gồm cả production hoặc nhiều service. Tỷ lệ vẫn nằm giữa 0 và 100 nhưng đã không còn trả lời câu hỏi ban đầu.

Kiểm tra theo từng lớp:

| Thành phần | Điều cần khớp |
|---|---|
| Service/environment | Good và bad/total cùng tập cần bảo vệ |
| Region/route/tenant nếu có | Cùng quy tắc đưa vào và loại ra |
| Group keys | Các phần được so hoặc cộng có cùng ngữ nghĩa, không chồng lặp |
| Cửa sổ/timestamp | Đang tính trên cùng khoảng và cùng cách gắn event vào khoảng |
| Loại metric/đơn vị | Event counts tương thích, không trộn request với điểm đo hoặc giây |
| Correction/exclusion | Biết khoảng hoặc event nào bị loại khỏi phép tính |

Metadata `env:lab` trên đối tượng SLO giúp quản trị tài nguyên, không tự thay filter trong query. Đặt tên SLO là “checkout production” cũng không làm query hết đếm lab.

Khi cần xem theo group, cấu hình phân nhóm tương ứng và xác minh group có số liệu ở các thành phần. Group tag thiếu ở một nguồn có thể tạo khoảng hở hoặc phép đối chiếu không tương đương; thêm tag lên đối tượng SLO không tự sửa dữ liệu nguồn.

Dashboard còn có thể scope kết quả SLO widget bằng filter để hiển thị mà không sửa định nghĩa SLO gốc. Xem [Scope metric-based SLO queries](https://docs.datadoghq.com/dashboards/guide/slo_graph_query/). Vì vậy, trước khi so hai màn hình khác tỷ lệ, đối chiếu filter hiển thị, group và timeframe thay vì kết luận ngay SLO tính sai.

Một SLO tổng và một hàng group trả lời hai câu hỏi có phạm vi khác nhau. Ghi rõ đang dùng kết quả nào khi thông báo tình trạng service hoặc đọc error budget.

## 10. Kiểm chứng độ phủ nguồn metric

Metric-based SLO đo trên event mà hệ thống đếm được. Để coi đó là đại diện cho trải nghiệm cần bảo vệ, phải hiểu những event nào không được ghi nhận hoặc được lấy mẫu.

Với custom counter, kiểm tra vị trí phát metric và các đường lỗi: request bị từ chối sớm, timeout, process crash hoặc retry có xuất hiện theo contract không? Không thể dùng một counter chỉ ghi khi thành công làm bằng chứng duy nhất rằng không có thất bại.

Với APM, tách trace metrics chuẩn khỏi custom metric sinh từ một tập span được chọn. Tài liệu [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/) giải thích nguồn và tương tác với sampling; cần đối chiếu đường instrument/thu thập thực đang dùng thay vì suy độ phủ từ việc có trace trong Explorer.

Với log-derived metric, hiểu tập ingest và filter tạo metric; nó không tự tương đương số log đang thấy trong một index. Xem [Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/). Đồng thời xác minh việc log có bị bỏ trước điểm tạo metric hoặc bị phát trùng theo thiết kế pipeline không.

Ví dụ tự dựng về thiên lệch:

```text
Nguồn quan sát đầy đủ theo giả định:
Good = 9.900; Bad = 100; Total = 10.000 → SLI = 99%.

Nếu đường thu thập bỏ mất 90 bad events nhưng giữ đủ good:
Good quan sát = 9.900; Bad quan sát = 10;
SLI quan sát = 9.900 / 9.910 ≈ 99,8991%.
```

Kết quả quan sát cao hơn dù chất lượng thật không đổi. Vì vậy, “cả hai query đều có dữ liệu” chưa đủ chứng minh coverage.

Nếu good và bad cùng được lấy mẫu, tỷ lệ có thể hữu ích cho mục tiêu nhất định nhưng vẫn có bất định và điều kiện về cách lấy mẫu. Không giả định việc sampling bất kỳ luôn giữ tỷ lệ đúng, hoặc áp một hệ số chung để chữa sampling thiên lệch mà chưa hiểu nguồn.

Giữ nguồn kiểm chứng phù hợp, ví dụ bộ đếm tại ranh giới khác hoặc thống kê transaction được phép đọc. Mục tiêu là phát hiện khoảng hở của phép đo, không thu thập thêm mọi dữ liệu không giới hạn.

## 11. SLO độ trễ cần đếm event đạt ngưỡng

Với mục tiêu “99% request nhanh hơn 300 ms”, cần số request đạt điều kiện, không phải lấy giá trị p99 làm tử số. Một percentile có đơn vị thời gian; good/total cần cùng đơn vị event count.

Datadog hỗ trợ threshold queries trên distribution bật percentile: dùng **count values...** với threshold và operator để đếm observation thỏa điều kiện. Xem [Distributions — Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries).

Một thiết kế latency riêng có thể là:

```text
Population: mọi observation duration hợp lệ của request theo contract.
Đơn vị metric: giây.
Good: duration < 0,300.
Bad: duration >= 0,300.
Total: good + bad trong cùng population.
```

Nếu metric dùng giây mà nhập 300 với ý nghĩ mili giây, phép đo đã thành một mục tiêu khác. Cũng cần chốt `<` hay `<=` để những event đúng tại ranh giới được phân loại rõ.

Latency SLO trên các request có duration quan sát được chưa tự là SLO “request thành công và nhanh”. Ví dụ tự dựng:

| Event | Kết quả | Duration quan sát | Good nếu mục tiêu là thành công và < 300 ms? |
|---|---|---:|---|
| 1 | Thành công | 100 ms | Có |
| 2 | Thành công | 400 ms | Không |
| 3 | Lỗi | 50 ms | Không |
| 4 | Timeout | Chưa có observation theo nguồn hiện tại | Phải được xử lý theo contract, không tự loại |

Chỉ đếm duration dưới ngưỡng có thể coi event lỗi nhanh là good và không thấy timeout thiếu observation. Nếu mục tiêu kết hợp, cần phân loại ở nguồn hoặc query với các dimension tương quan đáp ứng đúng cả hai điều kiện cho cùng event.

Không nhân tỷ lệ thành công với tỷ lệ nhanh để suy ra tỷ lệ thành công-và-nhanh khi chưa có thông tin về giao của hai tập. Hai event xấu có thể trùng hoặc không trùng; các tỷ lệ biên không xác định duy nhất số event đạt đồng thời.

## 12. Phân biệt zero traffic với thiếu dữ liệu

Về toán học, nếu `T = 0`, tỷ lệ `G/T` không xác định. Không tự gán 100% chỉ vì không quan sát thấy lỗi, cũng không tự gán 0% như đã có request thất bại.

| Tình huống | Cách hiểu cần giữ |
|---|---|
| `T > 0`, `G = 0`, nguồn hợp lệ | Các event được đếm không có event good |
| `T > 0`, `G = T`, nguồn hợp lệ | Mọi event được đếm trong tập đều good |
| `T = 0`, có bằng chứng không có traffic | Chưa có event để tính tỷ lệ ở phần dữ liệu đó |
| Query không có điểm, nguồn chưa được xác minh | Có thể là mất thu thập hoặc scope sai; chưa kết luận không traffic |
| Chỉ good hoặc bad có dữ liệu theo event-driven contract | Cần xác minh ý nghĩa không phát điểm của phía còn lại |

Đọc status/calculation error thực tế của SLO ở giao diện/API phù hợp và giữ số đếm để giải thích. Bảng trên mô tả semantics đo lường, không khẳng định mọi loại SLO hay mọi giao diện hiển thị cùng một trạng thái cho mọi trường hợp rỗng.

Nếu nguồn chỉ phát bad khi có lỗi, thiếu điểm bad có thể đúng contract. Nếu nguồn đáng lẽ phát đều nhưng dừng, cùng hình dạng thiếu điểm lại là vấn đề coverage. Cần bằng chứng về hoạt động đường thu thập, không chỉ chọn một phép fill làm kết quả có số.

Một cửa sổ 30 ngày còn số liệu cũ có thể vẫn cho ra tỷ lệ dù dữ liệu mới đã mất. Vì vậy, kiểm tra freshness/độ phủ riêng khi cần. Không dùng việc SLI vẫn có giá trị làm bằng chứng duy nhất rằng nguồn đang hoạt động.

## 13. Target và cửa sổ phải đi cùng ý nghĩa event

Datadog hỗ trợ các rolling window SLO như 7, 30 và 90 ngày theo cấu hình. Một target không có timeframe thì thiếu một phần định nghĩa; xem [Service Level Objectives — Configuration](https://docs.datadoghq.com/service_level_objectives/#configuration).

Với ví dụ `99,9% good events trong 30 ngày`, điều cần xét là số event trong cửa sổ đó. Nó không có nghĩa cho phép đúng một số phút downtime cố định bất kể traffic.

Ví dụ tự dựng: một triệu event hợp lệ với target 99,9% tương ứng tối đa 1.000 bad events để vẫn đạt theo số đếm này. Quy đổi 0,1% của 30 ngày ra phút lại là một phép đo theo thời gian khác; không thay trực tiếp cho event budget.

Rolling window cũng thay đổi liên tục. Khi những event cũ rời cửa sổ và event mới đi vào, SLI có thể thay đổi dù không có thay đổi cấu hình. Một đoạn lỗi cũ hết nằm trong cửa sổ có thể làm tỷ lệ tốt lên; việc đó không tự chứng minh đường request vừa được khắc phục tại thời điểm tỷ lệ đổi.

Nếu xem nhiều target/window, đọc đúng cặp đang hiển thị. Đừng so tỷ lệ 7 ngày với target 30 ngày mà không nói rõ phép so. Tương tự, một chart được thu hẹp bằng filter dashboard không tự đổi định nghĩa SLO gốc.

Trong mô tả nên ghi rõ múi giờ hoặc ranh giới thời gian liên quan khi đối chiếu dữ liệu, đặc biệt nếu nhóm còn có báo cáo theo kỳ lịch riêng. Khoảng thời gian của báo cáo thủ công và rolling window hiện tại có thể không trùng nhau.

## 14. Nối good/total với error budget

Gọi target dạng phân số là `p`, với `0 < p < 1`. Với một tập event đã quan sát có `T > 0`:

```text
Bad events: B = T - G.
Ngân sách bad theo tập này: E = (1 - p) × T.
Phần ngân sách còn lại theo số event: E - B.
Tỷ lệ ngân sách còn lại: (E - B) / E × 100%.
```

Ví dụ tự dựng:

| Đại lượng | Giá trị |
|---|---:|
| Total T | 1.000.000 |
| Good G | 999.200 |
| Bad B | 800 |
| SLI | 99,92% |
| Target | 99,9% |
| Bad budget E | 1.000 |
| Phần còn lại | 200 event, tức 20% budget |

Ở đây SLI đạt 99,92%, còn budget 20%. Hai số không cùng mẫu số: SLI chia cho total events; budget còn lại chia cho lượng lỗi được phép theo target.

Dùng phần trăm, Datadog nêu công thức:

```text
Error budget remaining (%) =
100 × (SLI% - target%) / (100 - target%).
```

Tham khảo [Service Level Objectives — Error budget calculation](https://docs.datadoghq.com/service_level_objectives/#configuration).

Budget remaining có thể âm khi đã vượt lượng lỗi cho phép. Target 100% làm budget bằng 0 và gây vấn đề chia cho 0 cho các phép tính/alert budget; vì vậy cần target dưới 100% để dùng cơ chế budget phù hợp theo tài liệu sản phẩm.

Con số “còn 200 event” trong ví dụ là theo T và cửa sổ hiện đã quan sát. Nó không phải khoản dự trữ cố định cho tương lai: request mới làm T thay đổi, còn rolling window loại event cũ. Không dùng nó để cam kết hệ thống được phép lỗi thêm đúng 200 lần trong mọi hoàn cảnh.

Error budget giúp diễn giải reliability so với mục tiêu. Quyết định vận hành khi budget giảm cần quy trình của nhóm và bối cảnh ảnh hưởng; một target lab không tự định ra chính sách deployment hay ngừng phát triển tính năng.

## 15. Luồng cấu hình trong Datadog

Khi môi trường đã có metric phù hợp và bài thực hành cho phép tạo SLO, có thể đi theo luồng sau:

1. Mở khu vực SLO và chọn tạo mới kiểu **By Count** theo giao diện đang dùng.
2. Chọn query good và bad của cùng contract, dùng metric type/aggregation phù hợp.
3. Đối chiếu filters, group và các count hiển thị với kỳ vọng.
4. Chọn target cùng timeframe, ví dụ của lab là 99,9% trên 30 ngày.
5. Ghi tên, mô tả population, điều kiện good/bad, đơn vị, owner và liên kết điều tra phù hợp.
6. Kiểm tra cấu hình trước khi lưu; sau khi lưu đọc lại định nghĩa và số liệu thực sự có.

Đối chiếu thao tác hiện hành tại [Metric-based SLOs — Setup](https://docs.datadoghq.com/service_level_objectives/metric/#setup). Nếu đang sửa SLO legacy dùng total-events query, nhận diện biểu diễn đó thay vì đổi ô theo trí nhớ về một giao diện khác.

Metadata có thể gồm `service:checkout`, `env:lab`, `team:checkout-lab` theo quy ước thực của tổ chức. Metadata phục vụ tìm kiếm/quản lý; filters dữ liệu vẫn nằm trong query như phần trước đã phân biệt.

Trong mô tả, ưu tiên thông tin giúp người tiếp quản hiểu semantics:

```text
Đếm một request tại ranh giới nào.
Event nào thuộc population và bị loại theo quy tắc nào.
Good/bad được phân loại ra sao, gồm timeout và retry.
Metric type, đơn vị và query/filter/group.
Target, timeframe và nguồn kiểm chứng số đếm.
Owner và các giới hạn coverage còn biết.
```

SLO là tài nguyên mục tiêu đo lường, không tự có nghĩa người trực sẽ được paging khi có một request xấu. Nếu cần cảnh báo error budget hoặc burn rate, thiết kế monitor/notification phù hợp như một bước riêng theo mục tiêu phản ứng; bài này tập trung phép đo good/total.

Khi nguồn metric thay đổi semantics, đừng chỉ giữ nguyên tên SLO rồi coi lịch sử trước/sau tương đương. Ghi phiên bản contract, thời điểm đổi và cách diễn giải dữ liệu trong cửa sổ còn chứa cả hai giai đoạn.

## 16. Kiểm chứng cả số đếm và ý nghĩa

Một kiểm tra tốt bắt đầu từ tập nhỏ có kết quả biết trước và contract rõ. Không chỉ đối chiếu phần trăm cuối cùng, vì hai lỗi có thể tạm bù nhau.

| Ca kiểm tra | Kỳ vọng toán/semantics |
|---|---|
| 100 good, 0 bad | T = 100; SLI = 100% trên tập đã đếm |
| 0 good, 100 bad | T = 100; SLI = 0% |
| 99 good, 1 bad | T = 100; SLI = 99% |
| 0 good, 0 bad, xác nhận không traffic | T = 0; không tự gán một tỷ lệ good |
| Một event được phát hai lần | Phải nhận ra vi phạm contract nếu chỉ định đếm một lần |
| Một outcome không được phân loại | Tìm cách xử lý theo contract, không lặng lẽ bỏ qua |
| Một query đổi environment | Phải nhận ra scope không còn tương đương |
| Good lớn hơn total | Điều tra dữ liệu/cấu hình trước khi tin tỷ lệ |

Với dữ liệu thật được phép đọc, chọn các khoảng đã biết gồm bình thường, có lỗi, low traffic và trường hợp thiếu telemetry. Đối chiếu counts theo cùng thời gian với nguồn kiểm chứng, giữ riêng những đoạn không đủ bằng chứng.

Một chart trông đúng không tự chứng minh request timeout đã vào mẫu số. Nếu bài thử chỉ gồm response thành công, cần ghi chưa kiểm chứng các đường lỗi.

Các correction cũng cần được thể hiện khi so số liệu. Datadog status corrections có thể loại good và bad events trong khoảng correction khỏi phép tính metric-based SLO; xem [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). Khi hai kết quả khác nhau, kiểm tra cả correction, scope và thời gian. Không dùng correction để che lỗi thu thập hoặc tùy tiện bỏ incident khỏi mục tiêu.

Nếu dùng custom metrics hoặc thêm group/tags, ghi nhu cầu điều tra thực sự trước khi mở rộng độ chi tiết. Theo dõi cấu hình và usage tương ứng của nguồn thu thập; không giả định tạo nhiều dimension đều cần thiết chỉ vì SLO có thể hiển thị nhiều hàng.

## 17. Những cách tính dễ làm SLO sai nghĩa

| Cách làm | Vấn đề cần sửa |
|---|---|
| Lấy trung bình các phần trăm theo phút | Mỗi phút có thể có số event khác nhau; cần ratio của tổng count |
| Dùng gauge `success_percent` làm good count | Phần trăm không cùng đơn vị với tổng request |
| Dùng p99 duration làm numerator | Duration không phải số good events |
| Nhập total count vào ô bad | Mẫu số thành good + total thay vì total |
| Lọc good theo một scope, total theo scope rộng hơn | Good không đại diện đúng tập cần đánh giá |
| Loại timeout vì thiếu response code | Có thể bỏ các trải nghiệm xấu thuộc mục tiêu khỏi mẫu số |
| Cộng mọi span làm total request | Một request có thể sinh nhiều span, khác ranh giới event |
| Đổi metadata SLO để thay environment | Metadata không tự đổi filter dữ liệu |
| Coi không có điểm lỗi là chắc chắn không có lỗi | Cần xác minh contract phát và đường thu thập |
| Chỉ nhìn SLI tổng để bảo đảm mọi group đều tốt | Phép tính có trọng số volume có thể che group ít traffic |
| Đổi query rồi diễn giải cửa sổ như chưa đổi contract | Cần ghi thời điểm, semantics và khả năng so sánh |
| Ép mọi kết quả vào 0–100% để bỏ qua bất thường | Có thể che scope lệch, duplicate hoặc count sai |

Không có một phép query “chữa mọi trường hợp” thay cho việc xác định event và nguồn. Khi số liệu bất thường, trở lại G, B, T và các invariants của contract trước khi chỉnh target.

## 18. Bài thực hành tính tay và đối chiếu cấu hình

Bài tập dưới đây dùng hoàn toàn số liệu tự dựng. Chọn một cửa sổ W; giả sử các phần A/B/C không chồng lặp và cùng event contract:

| Phần | Good | Bad | Total | Ghi chú |
|---|---:|---:|---:|---|
| A | 990 | 10 | 1.000 | Có dữ liệu hợp lệ |
| B | 90 | 10 | 100 | Có dữ liệu hợp lệ |
| C | 0 | 0 | 0 | Đã xác nhận không traffic |

Kết quả cần tính:

```text
G = 990 + 90 = 1.080.
B = 10 + 10 = 20.
T = 1.000 + 100 = 1.100.
SLI = 1.080 / 1.100 × 100% ≈ 98,1818%.
```

Tỷ lệ A là 99%, B là 90%; trung bình đều là 94,5%, khác SLI theo event. Phần C không thêm event vào tổng và không cần bị gán một phần trăm giả để tham gia trung bình.

Để tập đọc error budget, chọn target giả định 98% chỉ cho bài tính này:

```text
Budget bad E = (1 - 0,98) × 1.100 = 22 event.
Bad đã có = 20.
Còn 2 event theo tập quan sát này.
Budget remaining = 2 / 22 × 100% ≈ 9,09%.
```

Target 98% ở đây phục vụ số học, không phải khuyến nghị reliability cho checkout production. Nó khác target 99,9% trong ví dụ cấu hình trước; khi so kết quả phải dùng đúng cặp target và window.

Tiếp theo thêm phần D có query rỗng nhưng chưa biết không traffic hay mất dữ liệu. Không tự điền good/bad của D bằng 0 rồi kết luận SLI của toàn population đã được xác minh. Có thể báo 98,1818% cho phần dữ liệu A/B đã quan sát, đồng thời ghi coverage phần D chưa xác nhận.

Cuối cùng, viết contract và hai query minh họa cho nguồn lab, đối chiếu với JSON good/bad đã trình bày. Nếu có tài khoản và được phép thực hành, đọc số đếm trong cấu hình và so với nguồn kiểm chứng phù hợp; nếu chưa có, dừng ở bản thiết kế có kết quả kỳ vọng rõ.

Đầu ra của bài tập gồm công thức, counts, target/window, cách xử lý C/D và giới hạn của kết luận. Một phần trăm đứng riêng chưa đủ để người khác đánh giá SLO có phản ánh đúng trải nghiệm cần bảo vệ hay không.

## 19. Mẫu hồ sơ một metric-based SLO

Có thể dùng mẫu sau để bàn giao phép đo:

```text
Tên SLO / site / owner:
Trải nghiệm hoặc mục tiêu cần bảo vệ:
Đơn vị event và ranh giới đo:
Population hợp lệ và các loại trừ đã thống nhất:
Retry / timeout / cancel / outcome chưa phân loại:
Điều kiện good và bad; quy tắc T = G + B:
Metric name/type, đơn vị và điểm tạo metric:
Query/filter/group cho từng thành phần:
Kiểu biểu diễn: good/bad hoặc good/total:
Độ phủ, sampling, duplicate và freshness cần theo dõi:
Target và timeframe:
Số đếm/SLI/budget đã đối chiếu trên tập nào:
Correction hoặc thay đổi contract trong cửa sổ:
Nguồn kiểm chứng và các đường lỗi đã/chưa kiểm tra:
Tài nguyên điều tra metrics, logs, traces liên quan:
Danh tính/nguồn cấu hình quản lý và giới hạn còn lại:
```

Metric-based SLO có ý nghĩa khi good và total cùng nói về một tập event được xác định rõ. Giữ đúng contract, cộng số đếm trước khi chia và kiểm tra độ phủ giúp tỷ lệ Datadog hiển thị trở thành cơ sở hữu ích để thảo luận reliability và error budget.
