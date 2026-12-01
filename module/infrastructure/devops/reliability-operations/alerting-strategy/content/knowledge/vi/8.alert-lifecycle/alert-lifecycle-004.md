# Xử lý trạng thái không có dữ liệu và lỗi đánh giá

Một cảnh báo không bật không có nghĩa dịch vụ đang khỏe mạnh. Có thể hệ thống thực sự không phát sinh lỗi, nhưng cũng có thể target không còn được scrape, metric biến mất, pipeline bị trễ hoặc truy vấn không thể chạy. Nếu coi mọi kết quả rỗng là trạng thái bình thường, đội vận hành có thể mất khả năng quan sát đúng lúc cần nhất. Nếu coi mọi khoảng không có dữ liệu là sự cố dịch vụ, người trực sẽ nhận nhiều cảnh báo giả trong các giờ ít lưu lượng hoặc khi một thành phần vốn không phát sinh sự kiện.

Trong vòng đời cảnh báo, cần phân biệt ít nhất ba tình huống:

- **Điều kiện không thỏa mãn:** truy vấn chạy thành công và cho thấy điều kiện cảnh báo hiện không đúng.
- **Không có dữ liệu (No Data):** hệ thống đánh giá không nhận được chuỗi thời gian hoặc mẫu cần thiết để kết luận điều kiện.
- **Lỗi đánh giá (Evaluation Error):** truy vấn hoặc quá trình đánh giá không hoàn tất hợp lệ, ví dụ lỗi cú pháp, timeout, lỗi truy cập datasource hoặc lỗi thực thi.

Ba tình huống này cần cách xử lý khác nhau. Điều kiện không thỏa mãn thường là trạng thái bình thường. No Data là một trạng thái không chắc chắn cần giải thích theo từng metric. Evaluation Error cho biết chính cơ chế đánh giá đang gặp vấn đề và cần được giám sát độc lập.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giá trị bằng 0, vector rỗng, dữ liệu cũ, scrape thất bại và lỗi truy vấn.
- Giải thích vì sao một alert không firing không chứng minh rằng dịch vụ đang khỏe.
- Thiết kế truy vấn phát hiện metric hoặc target biến mất mà không báo động khi không có traffic hợp lệ.
- Giám sát độ mới dữ liệu và lỗi đánh giá rule.
- Chọn cách xử lý No Data và Error phù hợp với mức độ quan trọng của SLI.
- Kiểm thử các trạng thái Normal, Pending, Firing, No Data, Error và quá trình phục hồi.

## 1. Ba kết quả của một lần đánh giá

Một alert rule thường chạy truy vấn theo chu kỳ. Truy vấn có thể trả về một hoặc nhiều chuỗi thời gian, một tập rỗng hoặc lỗi. Trước khi chọn hành động, hãy xác định kết quả thuộc trường hợp nào.

| Kết quả | Ý nghĩa | Ví dụ | Hướng xử lý ban đầu |
|---|---|---|---|
| Có dữ liệu, điều kiện sai | Truy vấn thành công; giá trị đang nằm trong vùng cho phép | Error ratio = 0,2%, ngưỡng cảnh báo là 2% | Giữ trạng thái bình thường |
| Có dữ liệu, điều kiện đúng | Truy vấn thành công; ít nhất một chuỗi thỏa điều kiện | Queue depth = 900, ngưỡng là 500 | Chuyển Pending/Firing theo cấu hình |
| Không có dữ liệu | Truy vấn hợp lệ nhưng không trả về chuỗi hoặc mẫu cần thiết | Metric của service biến mất, không có series cho route | Xác minh telemetry, traffic và phạm vi truy vấn |
| Lỗi đánh giá | Truy vấn hoặc engine không thể đánh giá | Query timeout, datasource unavailable, expression invalid | Giám sát hệ thống alerting và xử lý lỗi đánh giá |

Điểm dễ nhầm là **giá trị 0 không giống tập kết quả rỗng**. Nếu metric tồn tại và có giá trị `0`, truy vấn có thể kết luận rằng số lỗi bằng 0. Nếu không có chuỗi nào, truy vấn không có đủ thông tin để kết luận số lỗi bằng 0. Trong một số dashboard, cả hai có thể được hiển thị thành khoảng trống hoặc số 0 tùy cách cấu hình, vì vậy cần kiểm tra dữ liệu gốc và ngữ nghĩa của truy vấn.

## 2. Vòng đời trạng thái và ý nghĩa của No Data/Error

Trong Prometheus, alert instance được tạo khi biểu thức trả về một chuỗi thỏa điều kiện. Tùy rule, nó có thể ở trạng thái pending trong thời gian `for` trước khi chuyển sang firing. Khi chuỗi không còn xuất hiện hoặc điều kiện không còn đúng, alert có thể trở về inactive sau khi áp dụng các cơ chế giữ trạng thái liên quan.

Một số nền tảng alerting có thêm trạng thái **No Data** và **Error** ở cấp rule hoặc query:

- **Normal/OK:** đánh giá thành công và không có điều kiện cảnh báo nào đang đúng.
- **Pending:** điều kiện đúng nhưng chưa đủ thời gian duy trì.
- **Firing/Alerting:** điều kiện đúng và đã đủ thời gian duy trì.
- **No Data:** truy vấn chạy được nhưng không trả về dữ liệu mà rule cần để đánh giá.
- **Error:** truy vấn hoặc quá trình đánh giá thất bại.

Tên trạng thái và cách chuyển đổi phụ thuộc sản phẩm. Prometheus alerting rules không có một trạng thái rule No Data/Error giống hệt mọi giao diện quản lý cảnh báo; một số nền tảng như Grafana Unified Alerting cung cấp cách xử lý No Data và Error riêng. Khi cấu hình, hãy kiểm tra tài liệu và phiên bản của hệ thống đang dùng.

Không nên gộp No Data và Error vào Normal. Nếu hệ thống không thể đánh giá, người vận hành cần biết rằng kết luận về sức khỏe dịch vụ hiện không đáng tin cậy. Cũng không nên tự động biến mọi No Data thành page mức cao: một truy vấn về số đơn hàng có thể rỗng trong giờ không có giao dịch, trong khi truy vấn heartbeat của pipeline quan trọng mà rỗng lại là dấu hiệu cần xử lý.

## 3. Vì sao dữ liệu có thể biến mất?

No Data có nhiều nguyên nhân. Cần xác định nguồn gốc trước khi quyết định alert.

### 3.1. Không có sự kiện hoặc traffic hợp lệ

Một dịch vụ có thể không nhận request trong một khoảng thời gian. Ví dụ, API báo cáo nội bộ chỉ được gọi vào giờ làm việc. Khi không có request, counter có thể không tăng; một metric theo nhãn route có thể không có series cho route chưa từng được gọi kể từ khi process khởi động.

Đây có thể là trạng thái bình thường nếu hệ thống không cam kết có traffic liên tục. Không nên phát page chỉ vì không có request nếu không có yêu cầu về lưu lượng hoặc synthetic probe. Nếu traffic thấp bất thường là một tín hiệu kinh doanh quan trọng, hãy so sánh với mức nền theo giờ/ngày và định nghĩa riêng một cảnh báo lưu lượng.

### 3.2. Target không được scrape

Prometheus có metric `up` cho target đã được cấu hình scrape:

- `up = 1`: lần scrape gần nhất thành công.
- `up = 0`: target tồn tại trong cấu hình nhưng lần scrape gần nhất thất bại.
- Không có series `up`: target có thể đã biến mất khỏi service discovery hoặc cấu hình scrape, hoặc chính dữ liệu giám sát không còn được thu thập.

Vì vậy, `up == 0` chỉ phát hiện target còn được biết đến nhưng scrape thất bại. Nó không phát hiện mọi trường hợp target biến mất hoàn toàn. Với target quan trọng, cần kiểm tra cả số lượng target kỳ vọng hoặc một inventory/service-discovery độc lập.

### 3.3. Exporter hoặc instrumentation ngừng xuất metric

Ứng dụng có thể vẫn chạy nhưng instrumentation bị xóa, đổi tên, đổi label hoặc không khởi tạo metric cho đến khi có sự kiện đầu tiên. Khi tên metric hoặc nhãn thay đổi, truy vấn cũ có thể trả vector rỗng dù exporter vẫn scrape thành công.

Ví dụ, metric `payment_failures_total` chỉ được tạo sau lần lỗi đầu tiên. Trước lần lỗi đầu tiên, chuỗi có thể chưa tồn tại. Nếu alert dùng `payment_failures_total == 0`, biểu thức có thể không trả kết quả thay vì trả giá trị 0. Với counter cần có giá trị ban đầu, ứng dụng nên khởi tạo metric cho các nhãn hợp lệ hoặc truy vấn cần dùng cơ chế tạo giá trị mặc định có kiểm soát.

### 3.4. Pipeline hoặc datasource bị trễ/hỏng

Metric có thể bị trễ do collector, remote write, message queue, xử lý batch, lưu trữ hoặc datasource. Dữ liệu cũ vẫn xuất hiện trên dashboard nhưng không còn phản ánh trạng thái hiện tại. Một truy vấn có thể trả mẫu cũ trong khoảng lookback rồi biến mất khi mẫu vượt quá thời gian lookback.

Đối với chỉ số nghiệp vụ đến từ pipeline bất đồng bộ, cần theo dõi watermark hoặc timestamp của lần xử lý thành công gần nhất. Chỉ nhìn thấy một chuỗi thời gian không đủ để kết luận dữ liệu mới.

### 3.5. Lỗi truy vấn hoặc đánh giá

Truy vấn có thể thất bại do cú pháp không hợp lệ, tên metric sai, kiểu dữ liệu không tương thích, cardinality quá cao, timeout, giới hạn tài nguyên hoặc datasource không truy cập được. Đây là Evaluation Error. Hệ thống cần ghi nhận lỗi và cung cấp tín hiệu để người vận hành biết rule nào không thể đánh giá.

## 4. Phân biệt zero, empty vector và stale data trong PromQL

Trong PromQL, biểu thức so sánh thường trả về các chuỗi thỏa điều kiện. Nếu không có chuỗi nào thỏa, kết quả có thể là vector rỗng. Ví dụ:

```promql
payment_failures_total == 0
```

Nếu metric có giá trị 0, chuỗi được trả về. Nếu metric chưa tồn tại, truy vấn có thể trả vector rỗng. Không có kết quả không đồng nghĩa với giá trị bằng 0.

### 4.1. Dùng `absent()` khi cần phát hiện metric không tồn tại

`absent()` trả về một chuỗi nếu biểu thức đầu vào không có chuỗi nào:

```promql
absent(up{job="checkout-api"})
```

Truy vấn này có thể phát hiện không còn series `up` nào khớp với job. Nó hữu ích khi toàn bộ nhóm target biến mất. Tuy nhiên, nếu job có nhiều target và chỉ một target biến mất trong khi target khác vẫn tồn tại, `absent()` không phát hiện riêng target bị thiếu.

Với metric ứng dụng, có thể kiểm tra sự biến mất của một metric:

```promql
absent(checkout_requests_total{service="checkout"})
```

Chỉ dùng cách này khi metric được kỳ vọng luôn tồn tại. Nếu metric chỉ xuất hiện sau sự kiện đầu tiên hoặc service có thể scale về 0 hợp lệ, cần một nguồn inventory hoặc heartbeat độc lập để xác định kỳ vọng.

### 4.2. Dùng `absent_over_time()` để kiểm tra khoảng thời gian

`absent_over_time()` trả về một chuỗi nếu range vector không chứa mẫu trong toàn bộ cửa sổ:

```promql
absent_over_time(checkout_heartbeat_timestamp_seconds[10m])
```

Biểu thức này có thể phát hiện heartbeat không xuất hiện trong 10 phút. Cửa sổ cần dài hơn chu kỳ cập nhật bình thường, cộng thêm độ trễ và khoảng dung sai của pipeline. Nếu heartbeat phát mỗi phút, cửa sổ 10 phút có thể phù hợp làm ví dụ khởi đầu; hãy hiệu chỉnh theo SLO và hành vi thật.

### 4.3. Phát hiện scrape thất bại

```promql
up{job="checkout-api"} == 0
```

Điều kiện trên phát hiện các target còn trong danh sách scrape nhưng lần scrape gần nhất thất bại. Nếu muốn yêu cầu lỗi kéo dài, dùng `for` trong alert rule. Cần có một cảnh báo riêng cho trường hợp toàn bộ series `up` biến mất hoặc số target thấp hơn kỳ vọng.

### 4.4. Theo dõi độ mới của dữ liệu

Với metric timestamp do ứng dụng hoặc pipeline xuất ra, có thể so sánh thời gian hiện tại với thời điểm thành công gần nhất:

```promql
time() - payment_pipeline_last_success_timestamp_seconds > 600
```

Ví dụ này phát hiện pipeline không ghi nhận lần thành công nào trong hơn 10 phút. Metric timestamp phải biểu diễn Unix time theo giây và được cập nhật khi xử lý thành công. Nếu metric này cũng biến mất, cần một cảnh báo riêng để phát hiện sự thiếu vắng của chính heartbeat.

Không nên chỉ dùng timestamp của lần scrape để đại diện cho độ mới nghiệp vụ. Exporter có thể được scrape đều trong khi dữ liệu bên trong đã cũ. Hãy đo thời điểm sự kiện hoặc batch nghiệp vụ được xử lý thành công.

## 5. Phân biệt không có traffic với mất telemetry

Hai tình huống có thể cùng tạo ra một truy vấn request rate không có kết quả, nhưng hành động khác nhau.

| Dấu hiệu | Không có traffic hợp lệ | Mất telemetry |
|---|---|---|
| `up` của target | Thường vẫn bằng 1 | Có thể bằng 0 hoặc biến mất |
| Heartbeat exporter | Vẫn cập nhật | Có thể ngừng cập nhật |
| Counter request | Không tăng; có thể không có series | Có thể không scrape được hoặc series biến mất |
| Log ứng dụng | Không có request mới | Có thể có log nhưng không được chuyển tới hệ thống giám sát |
| Hành động | So sánh với lịch và mức nền; không page nếu hợp lệ | Điều tra scrape, exporter, collector, pipeline và datasource |

Một cách thiết kế an toàn là tách ba tín hiệu:

1. **Sức khỏe telemetry:** target có scrape thành công và heartbeat còn mới không?
2. **Lưu lượng nghiệp vụ:** request hoặc event có xuất hiện theo kỳ vọng không?
3. **Chất lượng dịch vụ:** tỷ lệ lỗi, latency hoặc tác vụ thất bại có vượt ngưỡng không?

Nhờ tách riêng, đội trực có thể biết hệ thống không có traffic, hệ thống mất khả năng quan sát hay người dùng đang gặp lỗi.

## 6. Xử lý No Data theo mức độ quan trọng

Không có một chính sách No Data phù hợp cho mọi alert. Hãy quyết định theo ý nghĩa của SLI và khả năng xác định trạng thái bình thường.

### 6.1. No Data có thể là bình thường

Ví dụ: metric số đơn hàng thất bại không có series trong giờ không có đơn hàng. Nếu service vẫn scrape bình thường, heartbeat mới và không có traffic theo lịch, có thể xem đây là khoảng không có sự kiện. Không nên page.

Có thể hiển thị No Data trên dashboard hoặc ghi nhận trạng thái theo dõi, nhưng không được thay bằng 0 nếu điều đó làm sai ý nghĩa của chỉ số. Nếu cần một chuỗi luôn tồn tại, hãy khởi tạo metric bằng 0 ở instrumentation hoặc kết hợp với inventory đã biết.

### 6.2. No Data là cảnh báo khi telemetry bắt buộc phải có

Ví dụ: hệ thống xử lý thanh toán phải cập nhật heartbeat mỗi phút. Nếu không có heartbeat trong 10 phút, pipeline giám sát có thể đã dừng hoặc dữ liệu không còn được cập nhật. Đây là tình huống cần định tuyến tới đội sở hữu pipeline hoặc observability.

### 6.3. No Data làm mất khả năng đánh giá SLO

Nếu SLI không có dữ liệu trong khi service vẫn nhận traffic, không thể kết luận SLO đạt. Cần cảnh báo chất lượng dữ liệu SLI và hiển thị trạng thái đo lường không đáng tin cậy. Nếu có nguồn đo độc lập như synthetic probe hoặc log giao dịch, dùng nguồn đó để kiểm tra tác động người dùng trong lúc khôi phục pipeline.

### 6.4. Cấu hình No Data/Error trong nền tảng alerting

Với nền tảng hỗ trợ chính sách No Data và Error, hãy chọn hành vi có chủ đích:

- Chuyển sang trạng thái No Data riêng để đội ngũ nhận biết phép đo đang thiếu.
- Chuyển No Data thành alert chỉ với các rule mà dữ liệu bắt buộc phải hiện diện.
- Giữ trạng thái trước đó trong một khoảng ngắn nếu có độ trễ dữ liệu đã biết, nhưng đặt giới hạn rõ ràng.
- Chuyển Error thành trạng thái cần xử lý riêng và giám sát lỗi đánh giá ở cấp hệ thống.
- Không tự động coi No Data hoặc Error là OK đối với SLI quan trọng.

Tên tùy chọn, hành vi khi No Data/Error và cách resolve khác nhau giữa các nền tảng. Cần kiểm tra cấu hình của sản phẩm đang dùng và kiểm thử trước khi triển khai.

## 7. Phát hiện lỗi đánh giá rule

Một rule có thể không được đánh giá vì query timeout, lỗi datasource, lỗi cú pháp hoặc engine quá tải. Nếu chỉ giám sát alert nghiệp vụ, chính hệ thống tạo cảnh báo có thể ngừng hoạt động mà không ai biết.

Hãy theo dõi ít nhất:

- Số lần rule evaluation thất bại.
- Thời lượng đánh giá và số lần vượt chu kỳ đánh giá.
- Thời điểm đánh giá thành công gần nhất của từng rule group hoặc datasource.
- Tình trạng Prometheus/Grafana, datasource và đường truyền thông báo.
- Số lượng alert đang pending/firing và lỗi gửi thông báo.

Trong Prometheus, có thể theo dõi metric tự giám sát như:

```promql
increase(prometheus_rule_evaluation_failures_total[5m]) > 0
```

Tên metric và nhãn có thể khác theo phiên bản hoặc cấu hình. Hãy xác minh metric thực tế trên endpoint của Prometheus trước khi sử dụng. Cần bảo đảm rule giám sát này được đánh giá bởi một đường giám sát độc lập hoặc có cảnh báo dự phòng; nếu cùng một engine và datasource gặp lỗi, cảnh báo tự giám sát có thể cũng không gửi được.

Với Grafana hoặc hệ thống quản lý rule khác, hãy theo dõi trạng thái evaluation error, query timeout, datasource health và lịch sử đánh giá theo từng rule. Không xem một lỗi đánh giá là bằng chứng điều kiện nghiệp vụ đã đúng; nó chỉ cho biết chưa thể kết luận.

## 8. Ví dụ cấu hình cảnh báo cho telemetry

### 8.1. Target scrape thất bại liên tục

```yaml
groups:
  - name: telemetry-health
    rules:
      - alert: CheckoutTargetScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Checkout target scrape is failing"
          description: "Prometheus cannot scrape {{ $labels.instance }} for 5 minutes."
```

Rule này phát hiện target còn được scrape discovery biết tới nhưng scrape thất bại liên tục. Nếu target biến mất khỏi discovery, `up` cũng biến mất và rule này không tạo alert. Cần rule kiểm tra inventory hoặc số target kỳ vọng.

### 8.2. Heartbeat của pipeline bị cũ

```yaml
groups:
  - name: pipeline-health
    rules:
      - alert: PaymentPipelineHeartbeatStale
        expr: time() - payment_pipeline_last_success_timestamp_seconds > 600
        for: 2m
        labels:
          severity: page
          team: payments-platform
        annotations:
          summary: "Payment pipeline heartbeat is stale"
          description: "No successful pipeline update has been recorded for more than 10 minutes."
```

Rule này giả định metric timestamp tồn tại và được cập nhật sau mỗi lần pipeline thành công. Nếu metric hoàn toàn biến mất, biểu thức có thể không trả chuỗi; cần thêm rule `absent()` hoặc một heartbeat độc lập để phát hiện trường hợp đó.

### 8.3. Metric bắt buộc biến mất

```yaml
groups:
  - name: application-metrics
    rules:
      - alert: CheckoutRequestMetricMissing
        expr: absent_over_time(checkout_requests_total{service="checkout"}[10m])
        for: 2m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout request metric is missing"
          description: "No checkout request metric sample has been observed for 10 minutes."
```

Chỉ dùng rule này nếu metric được kỳ vọng xuất hiện trong mọi cửa sổ 10 phút. Nếu service có thể scale về 0 hoặc không có traffic theo lịch, hãy kiểm tra heartbeat/inventory thay vì giả định metric request luôn tồn tại.

Các URL, team và ngưỡng trong ví dụ cần được thay bằng quy ước thực tế của tổ chức. Hãy kiểm tra cú pháp bằng công cụ kiểm tra rule, xác nhận metric và nhãn có thật, rồi thử nghiệm hành vi khi metric có giá trị, bằng 0, biến mất và trở lại.

## 9. Quy trình điều tra khi alert chuyển sang No Data hoặc Error

Khi một rule quan trọng chuyển sang No Data hoặc Error, người trực có thể đi theo trình tự:

1. **Xác định phạm vi:** chỉ một rule, một datasource, một service hay toàn bộ hệ thống alerting?
2. **Kiểm tra lần đánh giá gần nhất:** truy vấn có chạy thành công không, thời gian đánh giá bao lâu, có timeout hoặc lỗi cú pháp không?
3. **Kiểm tra target và scrape:** `up` đang là 0, 1 hay không có series? Service discovery có còn target kỳ vọng không?
4. **Kiểm tra độ mới:** heartbeat, timestamp của batch hoặc watermark có còn nằm trong giới hạn cho phép không?
5. **Kiểm tra instrumentation:** metric có đổi tên, đổi label, không được khởi tạo hoặc bị loại bởi relabeling không?
6. **Phân biệt traffic với telemetry:** có request thật không? Log hoặc nguồn đo độc lập có xác nhận hoạt động không?
7. **Khôi phục và xác minh:** sửa scrape, exporter, pipeline, datasource hoặc truy vấn; xác nhận dữ liệu mới trở lại và alert chuyển về trạng thái mong đợi.
8. **Ghi nhận ảnh hưởng:** xác định khoảng thời gian SLI không đo được, nguồn thay thế đã dùng và liệu báo cáo SLO có cần đánh dấu dữ liệu thiếu hay không.

Không tự điền số 0 vào khoảng thiếu dữ liệu chỉ để làm biểu đồ liền mạch. Nếu không thể chứng minh service không có lỗi trong khoảng đó, cần ghi nhận đây là khoảng không đo được và xử lý theo chính sách SLO đã thống nhất.

## 10. Kiểm thử trạng thái và đường truyền

Một bộ kiểm thử cần chứng minh từng trạng thái có hành vi đúng:

| Kịch bản | Kết quả mong đợi | Điều cần xác nhận |
|---|---|---|
| Metric tồn tại, giá trị dưới ngưỡng | Normal | Query chạy thành công và không tạo alert |
| Metric tồn tại, giá trị bằng 0 | Normal nếu 0 là kết quả hợp lệ | Không nhầm giá trị 0 với No Data |
| Metric biến mất trong khi vẫn bắt buộc | No Data hoặc alert missing-metric theo chính sách | Có phát hiện mất series và định tuyến đúng |
| Target scrape thất bại | Alert scrape failure | `up == 0` được phát hiện sau thời gian duy trì |
| Target biến mất khỏi discovery | Alert inventory/target missing | Không phụ thuộc duy nhất vào `up == 0` |
| Heartbeat cũ nhưng metric vẫn scrape | Alert stale data | Độ mới nghiệp vụ được đo độc lập với scrape health |
| Query timeout hoặc datasource lỗi | Error/evaluation failure | Có ghi nhận lỗi, không coi là Normal |
| Dữ liệu trở lại | Resolve hoặc Normal theo chính sách | Không còn alert cũ và độ mới dữ liệu đã phục hồi |

Thử cả trạng thái Pending và Firing, thời gian `for`, độ trễ scrape, cửa sổ lookback và khoảng thời gian resolve. Nếu nền tảng hỗ trợ No Data/Error riêng, kiểm tra cả chính sách chuyển trạng thái, thông báo, grouping và escalation.

Nên dùng staging, dữ liệu giả lập hoặc datasource kiểm thử để tạo missing series và query error. Không làm hỏng exporter, datasource hoặc pipeline production chỉ để thử nghiệm nếu chưa có kế hoạch diễn tập được phê duyệt.

## 11. Những lỗi thường gặp

- **Coi vector rỗng là 0:** metric biến mất làm truy vấn không trả chuỗi nhưng dashboard có thể hiển thị khoảng trống như 0. Kiểm tra kết quả PromQL và dữ liệu gốc.
- **Chỉ dùng `up == 0`:** rule không phát hiện target đã biến mất khỏi discovery. Bổ sung kiểm tra inventory hoặc số target kỳ vọng.
- **Coi không có traffic là mất telemetry:** dịch vụ ít lưu lượng có thể hợp lệ không phát sinh request. Đối chiếu heartbeat, lịch hoạt động và mức nền.
- **Coi scrape thành công là dữ liệu nghiệp vụ mới:** exporter vẫn hoạt động nhưng pipeline bên trong có thể bị treo. Theo dõi timestamp hoặc watermark nghiệp vụ.
- **Dùng `absent()` cho metric vốn chỉ xuất hiện khi có event:** metric chưa từng phát sinh có thể không có series dù hệ thống khỏe. Khởi tạo metric hoặc dùng nguồn heartbeat độc lập.
- **Gộp No Data/Error thành Normal:** hệ thống không thể đánh giá nhưng dashboard vẫn xanh. Giữ trạng thái không chắc chắn hiển thị rõ ràng.
- **Page mọi No Data:** khoảng không có sự kiện hợp lệ tạo nhiễu. Xác định kỳ vọng dữ liệu cho từng metric.
- **Không giám sát engine đánh giá:** query có thể timeout hoặc datasource hỏng trong khi alert nghiệp vụ im lặng. Tạo giám sát độc lập cho evaluation và notification pipeline.
- **Điền dữ liệu thiếu bằng 0:** báo cáo SLO có thể sai lệch và che mất khoảng không đo được. Giữ ngữ nghĩa missing data và áp dụng chính sách dữ liệu thiếu.

## 12. Checklist trước khi đưa rule vào vận hành

- [ ] Đã ghi rõ metric có bắt buộc phải xuất hiện liên tục hay không.
- [ ] Đã phân biệt giá trị 0, vector rỗng, dữ liệu cũ và lỗi đánh giá.
- [ ] Đã xác định nguyên nhân No Data có thể là traffic thấp, target mất, exporter lỗi hay pipeline trễ.
- [ ] Có kiểm tra `up`, target inventory hoặc heartbeat phù hợp.
- [ ] Có metric hoặc watermark để đo độ mới dữ liệu nghiệp vụ nếu cần.
- [ ] Có chính sách No Data và Error riêng theo mức độ quan trọng của SLI.
- [ ] Có giám sát lỗi đánh giá rule, datasource và đường truyền thông báo.
- [ ] Có owner, severity, dashboard, runbook và hành động đầu tiên cho alert telemetry.
- [ ] Đã thử missing series, scrape failure, target disappearance, query error và phục hồi.
- [ ] Báo cáo SLO không tự động xem khoảng thiếu dữ liệu là không có lỗi.

### Bài tập vận dụng

Một dịch vụ thanh toán có ba tín hiệu trong cùng thời điểm:

- `up{job="payment-api"}` bằng 1.
- `payment_requests_total` không xuất hiện trong kết quả truy vấn 10 phút.
- `payment_pipeline_last_success_timestamp_seconds` đã cũ hơn 15 phút.

Hãy trả lời:

1. Có thể kết luận API payment đã ngừng hoạt động không?
2. Vì sao `up = 1` chưa chứng minh dữ liệu nghiệp vụ đang mới?
3. Cần kiểm tra những thành phần nào và cảnh báo nào nên được tạo?
4. Nếu hệ thống không có giao dịch theo lịch trong khoảng này, cần thêm bằng chứng gì trước khi xem No Data là bình thường?

**Gợi ý đáp án:** Chưa thể kết luận API đã ngừng hoạt động vì `up = 1` cho biết scrape endpoint thành công. Tuy nhiên, metric request biến mất và timestamp pipeline cũ cho thấy dữ liệu nghiệp vụ không được cập nhật. Kiểm tra instrumentation, counter có được khởi tạo hay không, pipeline, watermark, lịch traffic và nguồn log/trace độc lập. Có thể phát cảnh báo stale pipeline tới đội sở hữu dữ liệu; nếu metric request bắt buộc phải tồn tại thì phát cảnh báo missing metric. Nếu không có giao dịch theo lịch, cần xác nhận lịch vận hành, heartbeat exporter và trạng thái pipeline vẫn khỏe để phân biệt khoảng yên lặng hợp lệ với mất telemetry.

## Kết luận

Điều kiện không thỏa mãn, No Data và Evaluation Error là ba kết quả khác nhau. Giá trị 0 là dữ liệu hợp lệ; vector rỗng có nghĩa không có chuỗi phù hợp; dữ liệu cũ cho biết phép đo có thể không còn phản ánh hiện tại; lỗi đánh giá cho biết hệ thống không thể thực thi truy vấn. Hãy định nghĩa kỳ vọng dữ liệu cho từng metric, theo dõi target và heartbeat, đo độ mới nghiệp vụ, giám sát engine đánh giá và kiểm thử đầy đủ đường phục hồi. Nhờ đó, trạng thái không có dữ liệu trở thành tín hiệu vận hành có ý nghĩa thay vì khoảng trống bị hiểu nhầm là dịch vụ khỏe mạnh.
