# Liên kết chỉ số, nhật ký và dấu vết theo cùng khoảng thời gian

Khi một cảnh báo xuất hiện, metric cho biết điều gì đang bất thường, log ghi lại sự kiện cụ thể và trace cho thấy một yêu cầu đã đi qua những thành phần nào. Nếu xem ba nguồn ở các khoảng thời gian khác nhau, đội trực có thể kết luận sai nguyên nhân: metric đã trở lại bình thường nhưng log vẫn hiển thị sự kiện cũ; trace được mở không thuộc thời điểm lỗi; hoặc timestamp của log bị trễ so với lúc ứng dụng thực sự phát sinh sự kiện.

Trong DEVOPS_ALERTING_STRATEGY, điều tra cảnh báo cần đặt metric, log và trace trên cùng một trục thời gian, cùng phạm vi dịch vụ và cùng chiều phân loại. Việc này giúp nối tín hiệu tổng hợp với sự kiện và request cụ thể, kiểm chứng giả thuyết nguyên nhân, rồi xác nhận hành động khắc phục có hiệu quả. Bài học thuộc chương **Ngữ cảnh và xử lý**, tập trung vào quy trình tương quan dữ liệu quan sát để người trực chuyển từ cảnh báo sang điều tra có bằng chứng.

Sau bài học này, bạn có thể:

- Phân biệt metric, log và trace cũng như câu hỏi mỗi nguồn trả lời.
- Chọn một khoảng thời gian điều tra dựa trên thời điểm alert bắt đầu và cửa sổ tính metric.
- Chuẩn hóa timestamp, múi giờ và xử lý độ lệch đồng hồ hoặc độ trễ ingest.
- Dùng service, environment, region, route và các chiều chung để lọc dữ liệu.
- Liên kết log với trace bằng trace_id và span_id.
- Dùng exemplar hoặc liên kết dashboard để chuyển từ metric sang trace.
- Nhận biết giới hạn do sampling, dữ liệu thiếu và cardinality.
- Thực hiện quy trình metric → log → trace và ghi lại bằng chứng trước, trong và sau khi khắc phục.

## 1. Ba nguồn telemetry trả lời ba câu hỏi khác nhau

Metric, log và trace bổ sung cho nhau. Không nguồn nào thay thế hoàn toàn hai nguồn còn lại.

| Nguồn | Dữ liệu điển hình | Câu hỏi chính | Phạm vi quan sát |
|---|---|---|---|
| Metric | Request rate, error ratio, latency, queue depth, saturation | Điều gì thay đổi, bắt đầu khi nào và phạm vi lớn đến đâu? | Tổng hợp theo thời gian và label |
| Log | Sự kiện ứng dụng, lỗi, timeout, retry, trạng thái nghiệp vụ | Thành phần đã ghi nhận sự kiện cụ thể nào? | Từng sự kiện có timestamp và context |
| Trace | Trace, span, quan hệ parent-child, thời lượng và trạng thái từng bước | Một request đi qua đâu, chậm hoặc lỗi ở span nào? | Một request hoặc một luồng xử lý phân tán |

Ví dụ, metric cho thấy p95 latency của checkout tăng từ 300 ms lên 1,8 giây. Metric giúp xác nhận có vấn đề và thời điểm bắt đầu. Log có thể cho thấy nhiều request ghi nhận payment_dependency_timeout. Trace của một request bị lỗi có thể cho thấy span gọi payment mất 1,4 giây và chờ connection tới database.

Khi ba nguồn cùng hỗ trợ một giả thuyết, đội trực có bằng chứng mạnh hơn để chọn hành động. Nếu chúng không khớp, đó cũng là tín hiệu cần điều tra: có thể bộ lọc khác nhau, đồng hồ lệch, dữ liệu bị lấy mẫu, hoặc metric đang tổng hợp một phạm vi rộng hơn log và trace.

## 2. Chọn khoảng thời gian chung từ alert

Bắt đầu bằng thời điểm của alert, không bắt đầu bằng một log vừa nhìn thấy. Ghi lại:

- startsAt: thời điểm alert instance bắt đầu firing.
- endsAt: thời điểm kết thúc nếu alert đã resolved.
- Thời điểm đánh giá gần nhất.
- Cửa sổ của biểu thức, ví dụ rate(...[5m]).
- for hoặc thời gian xác nhận trước khi firing.
- Service, environment, region, route và các label liên quan.
- Giá trị đo, ngưỡng và dashboard/runbook được liên kết.

Ví dụ alert bắt đầu firing lúc 10:12 UTC. Biểu thức dùng rate(...[5m]) và rule có for: 3m. Tại thời điểm đánh giá 10:12, metric rate phản ánh mẫu trong khoảng xấp xỉ 10:07–10:12. Vì điều kiện phải tồn tại đủ 3 phút mới firing, bất thường có thể đã bắt đầu trước startsAt.

Không nên chỉ tìm log từ đúng 10:12. Hãy mở một cửa sổ rộng hơn để thấy diễn biến trước và sau, ví dụ 10:02–10:22 UTC, rồi thu hẹp khi đã xác định được thời điểm chuyển trạng thái. Cửa sổ này là ví dụ; độ rộng cần phù hợp với scrape interval, range window, độ trễ ingest và thời gian xử lý của dịch vụ.

### Phân biệt ba mốc thời gian

- **Thời điểm sự kiện xảy ra (event time):** lúc ứng dụng hoặc thành phần ghi nhận sự kiện.
- **Thời điểm hệ thống quan sát nhận dữ liệu (observed/ingest time):** lúc collector hoặc backend nhận sự kiện.
- **Thời điểm đánh giá alert:** lúc rule engine đánh giá biểu thức và chuyển trạng thái.

Log có thể được gửi theo batch hoặc qua hàng đợi nên ingest time muộn hơn event time. Trace có thể được export sau khi request kết thúc. Metric có thể chỉ xuất hiện ở lần scrape kế tiếp. Đối chiếu các mốc này giúp tránh xem dữ liệu đến muộn như một sự cố mới.

## 3. Chuẩn hóa timestamp và múi giờ

Tất cả nguồn cần được quy đổi về một trục thời gian thống nhất, thường dùng UTC trong hệ thống lưu trữ và truy vấn. Giao diện có thể hiển thị giờ địa phương, nhưng phải biết rõ múi giờ đang được áp dụng.

Một timestamp có múi giờ rõ ràng:

    2026-12-01T10:12:30.450Z

Ký hiệu Z cho biết thời gian UTC. Tránh timestamp dạng 10:12:30 không có ngày hoặc múi giờ, nhất là khi nhiều đội trực ở các khu vực khác nhau.

### Đồng bộ đồng hồ

Các máy chủ, container host, collector và backend nên đồng bộ đồng hồ bằng NTP hoặc dịch vụ thời gian tương đương. Nếu đồng hồ của một node nhanh hơn 90 giây, log và span từ node đó có thể xuất hiện trước các sự kiện thực tế. Điều này làm sai thứ tự nguyên nhân và kết quả.

Khi điều tra thấy timestamp bất thường:

1. So sánh thời gian hệ thống với nguồn thời gian chuẩn.
2. Kiểm tra độ lệch giữa các host hoặc region.
3. So sánh event timestamp với ingest timestamp.
4. Kiểm tra collector có buffer hoặc retry làm chậm dữ liệu không.
5. Ghi nhận độ lệch đã biết khi dựng timeline.

Không tự sắp xếp mọi sự kiện theo thời điểm ingest nếu backend cung cấp event timestamp đáng tin cậy.

### Độ rộng cửa sổ và khoảng đệm

Một quy tắc thực tế là lấy cửa sổ bao quanh alert, có khoảng đệm trước và sau. Ví dụ:

- Bắt đầu: 5–10 phút trước thời điểm metric bắt đầu xấu.
- Kết thúc: 5–10 phút sau thời điểm alert firing hoặc sau hành động giảm thiểu.
- Mở rộng thêm nếu log pipeline trễ, batch job dài hoặc sự cố có chu kỳ dài.

Khoảng đệm không phải giá trị cố định. Với một API có scrape mỗi 15 giây, vài phút có thể đủ. Với pipeline batch chạy mỗi giờ, cần cửa sổ dài hơn để nhìn được cả chu kỳ xử lý.

## 4. Dùng cùng chiều phân loại để nối các nguồn

Ngoài thời gian, các nguồn cần có một số thuộc tính chung để xác định cùng phạm vi. Những chiều thường hữu ích:

- service hoặc service.name: tên dịch vụ.
- environment hoặc deployment.environment.name: môi trường.
- region hoặc cloud.region: vùng triển khai.
- cluster hoặc k8s.cluster.name: cluster.
- namespace: namespace workload.
- route: route template đã chuẩn hóa.
- instance hoặc service.instance.id: instance nếu cần điều tra cấp máy.

Tên trường cụ thể phụ thuộc schema telemetry và công cụ. Điều quan trọng là các đội thống nhất ngữ nghĩa và mapping. Ví dụ prod và production không nên được xem là hai giá trị khác nhau nếu chúng đại diện cùng một environment.

Không phải mọi nguồn phải có tất cả chiều. Metric có thể tổng hợp theo service và region, log có route và instance, trace có service name và span attributes. Hãy dùng tập chiều giao nhau để thu hẹp phạm vi, rồi dùng trace ID để đi tới một request cụ thể.

### Không đưa trace_id vào label metric

trace_id, span_id, request ID và user ID có số lượng giá trị rất lớn. Đưa chúng vào label của metric có thể tạo cardinality bùng nổ. Metric nên giữ các chiều có miền giá trị được kiểm soát như service, route template, region và status class.

Trace ID phù hợp hơn trong log field, trace backend hoặc exemplar. Nhờ đó có thể đi từ một mẫu metric tới một trace đại diện mà không tạo một time series riêng cho mỗi request.

## 5. Chuẩn hóa log để có thể liên kết

Log phục vụ tương quan cần có cấu trúc, tối thiểu gồm:

- Timestamp sự kiện.
- Service và environment.
- Severity hoặc level.
- Tên logger hoặc component.
- Message hoặc event name.
- Trace ID và span ID nếu request có trace context.
- Route template hoặc operation đã chuẩn hóa.
- Region, cluster hoặc instance khi hữu ích.
- Error type hoặc status code được phân loại.

Ví dụ log JSON:

    {
      "timestamp": "2026-12-01T10:12:30.450Z",
      "severity": "ERROR",
      "service.name": "checkout",
      "deployment.environment.name": "production",
      "cloud.region": "ap-southeast-1",
      "http.route": "/orders/{order_id}/pay",
      "http.response.status_code": 502,
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
      "span_id": "00f067aa0ba902b7",
      "event.name": "payment_dependency_timeout",
      "message": "Payment dependency timed out"
    }

Tên field trong ví dụ thể hiện ngữ nghĩa; hệ thống có thể dùng tên khác theo schema đã thống nhất. Không ghi thông tin nhạy cảm, token, dữ liệu thẻ hoặc nội dung cá nhân vào log để phục vụ correlation. Chỉ ghi những thuộc tính cần thiết và tuân thủ chính sách dữ liệu.

### Log field và log stream label

Với hệ thống như Loki, cần phân biệt label của log stream với field nằm trong nội dung log hoặc structured metadata. Những chiều có cardinality cao như trace ID, request ID và user ID thường nên là field hoặc structured metadata, không phải stream label.

Ví dụ truy vấn minh họa:

    {service_name="checkout", environment="production"}
      |= "payment_dependency_timeout"
      | json
      | trace_id != ""

Truy vấn trước tiên chọn stream theo service và environment, sau đó lọc message, parse JSON và yêu cầu có trace_id. Cú pháp cụ thể phụ thuộc pipeline và tên label thực tế. Tránh tạo stream label cho từng trace ID.

## 6. Liên kết log với trace bằng trace_id và span_id

Distributed tracing gán một trace ID cho toàn bộ luồng xử lý và span ID cho từng công đoạn. Khi một request đi qua gateway, checkout, payment và database, các span thường có quan hệ cha-con hoặc quan hệ liên kết.

- trace_id nhận diện toàn bộ trace.
- span_id nhận diện một span cụ thể.
- parent_span_id hoặc quan hệ parent-child giúp dựng cây thực thi.
- service.name cho biết thành phần tạo span.
- start_time và end_time cho biết khoảng thực thi.
- status và event attributes mô tả lỗi hoặc kết quả.

Một log có cùng trace_id với trace cho phép mở đúng request trong trace backend. Nếu có span_id, có thể tìm chính xác span đã phát log hoặc liên kết log với vị trí trong trace.

### Truyền context xuyên dịch vụ

Với HTTP, W3C Trace Context thường truyền context qua header traceparent. Các thư viện instrumentation đọc context đến, tạo span con và truyền context tiếp cho downstream. Với message queue, ứng dụng cần truyền trace context qua message headers hoặc metadata tương đương để luồng bất đồng bộ vẫn giữ quan hệ.

Nếu một service không truyền context, trace có thể bị đứt thành nhiều trace độc lập. Khi đó log ở downstream không thể nối với request ban đầu bằng trace_id. Hãy kiểm tra instrumentation, middleware và propagation format giữa các ngôn ngữ hoặc framework.

Không tự tạo trace ID mới ở từng service nếu đã có context hợp lệ từ upstream. Một trace xuyên dịch vụ chỉ hữu ích khi các thành phần cùng tiếp tục context hoặc tạo quan hệ link phù hợp cho xử lý bất đồng bộ.

## 7. Từ metric sang log bằng cùng khoảng thời gian

Metric giúp xác định lúc nào và ở đâu cần điều tra. Hãy bắt đầu từ alert expression và giữ nguyên các label quan trọng.

Ví dụ truy vấn request rate:

    sum by (service, region, route) (
      rate(http_server_requests_total{
        service="checkout",
        environment="production"
      }[5m])
    )

Ví dụ error ratio:

    (
      sum by (service, region, route) (
        rate(http_server_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m])
      )
      /
      sum by (service, region, route) (
        rate(http_server_requests_total{
          service="checkout",
          environment="production"
        }[5m])
      )
    )

Khi truy vấn cho thấy route /orders/{order_id}/pay ở region ap-southeast-1 có error ratio tăng, dùng cùng service, environment, region, route và khoảng thời gian để lọc log. Không mở toàn bộ log production rồi tìm thủ công nếu đã biết phạm vi.

Một bộ lọc log nên trả lời:

- Lỗi bắt đầu ở phút nào?
- Component nào ghi nhận lỗi đầu tiên?
- Lỗi có cùng event name hoặc error type không?
- Có dependency hoặc route nào tập trung bất thường?
- Có thay đổi deployment hoặc cấu hình trùng thời điểm không?
- Trace ID nào đại diện cho request lỗi hoặc request chậm?

Metric tổng hợp không cho biết mọi request riêng lẻ. Log và trace giúp chọn mẫu cụ thể để điều tra sâu.

## 8. Từ log sang trace và kiểm tra đường đi của request

Khi log có trace_id, mở trace tương ứng trong trace backend. Xác minh:

- Trace có đúng service, environment và khoảng thời gian không?
- Trace có chứa route hoặc operation bị ảnh hưởng không?
- Span nào có thời lượng tăng bất thường?
- Span nào có status error hoặc exception event?
- Dependency nào được gọi ngay trước khi request chậm hoặc thất bại?
- Thời lượng chờ nằm ở ứng dụng, network, database hay external service?
- Có retry làm request tổng thể kéo dài không?

Ví dụ một trace của request thanh toán:

    API Gateway
       |
       v
    Checkout Handler       35 ms
       |
       v
    Payment Client        1,420 ms
       |
       +----> Connection Pool Wait    900 ms
       |
       +----> Payment DB Query       470 ms
       |
       v
    HTTP 502

Trace giúp nhận ra phần lớn thời gian nằm ở chờ connection pool, không phải ở logic handler. Log có thể cung cấp thông tin về pool saturation và timeout. Metric pool utilization theo cùng thời điểm giúp xác nhận đây là hiện tượng trên nhiều request hay chỉ một request cá biệt.

Đừng kết luận nguyên nhân chỉ từ một trace. Chọn nhiều trace đại diện trong cùng cửa sổ, so sánh request thành công và thất bại, rồi đối chiếu với metric tổng hợp.

## 9. Dùng exemplar để đi từ metric tới trace

Exemplar là một mẫu quan sát được gắn với một trace reference, thường được dùng với histogram hoặc metric latency. Khi backend và instrumentation hỗ trợ, người điều tra có thể chọn một điểm trên biểu đồ metric và mở trace tương ứng.

Luồng điển hình:

1. Dashboard hiển thị histogram hoặc latency theo service/route.
2. Một exemplar gắn với sample có trace ID xuất hiện trong khoảng đang xem.
3. Người trực mở exemplar.
4. Trace backend hiển thị trace có liên quan.
5. Từ trace, người trực xem span và log có cùng trace ID.

Exemplar là cầu nối hữu ích nhưng không bảo đảm mọi sample metric đều có trace. Cần xác minh instrumentation có ghi exemplar, Prometheus có scrape và lưu exemplar, dashboard có cấu hình data source liên kết, và trace backend còn giữ trace được tham chiếu.

Không nên coi exemplar là thay thế cho truy vấn log hoặc trace theo thời gian. Nếu không có exemplar, vẫn có thể tìm log có trace_id trong cùng cửa sổ và mở trace theo ID.

## 10. Ví dụ điều tra: p95 checkout tăng

Giả sử alert CheckoutHighLatency firing lúc 10:12 UTC. Rule tính p95 trên histogram trong cửa sổ 5 phút và yêu cầu điều kiện duy trì 3 phút. Alert có labels:

    alertname="CheckoutHighLatency"
    service="checkout"
    environment="production"
    region="ap-southeast-1"
    route="/orders/{order_id}/pay"

Quy trình:

1. **Xác nhận metric:** mở biểu đồ từ 10:02 đến 10:22 UTC. Kiểm tra p95, request rate, error ratio và số lượng request theo cùng service, region và route.
2. **Xác định thời điểm chuyển trạng thái:** tìm lúc p95 bắt đầu tăng, không chỉ thời điểm alert chuyển firing. Ghi lại deployment hoặc thay đổi cấu hình gần đó.
3. **Lọc log:** dùng cùng cửa sổ thời gian và các chiều service, environment, region, route. Tìm timeout, connection wait, retry và lỗi downstream.
4. **Chọn trace:** lấy trace ID từ log hoặc exemplar. Mở nhiều trace lỗi và một số trace thành công làm đối chứng.
5. **Đối chiếu span:** xác định span có latency cao, lỗi hoặc retry. Kiểm tra dependency và thời lượng chờ.
6. **Đối chiếu metric dependency:** xem connection pool, database latency, queue hoặc network trong đúng khoảng đó.
7. **Đưa ra giả thuyết:** ví dụ pool wait tăng sau deployment làm request chờ lâu và một phần timeout.
8. **Thực hiện giảm thiểu theo runbook:** rollback hoặc điều chỉnh pool nếu có bằng chứng và quyền thực hiện.
9. **Xác nhận sau hành động:** dùng cửa sổ thời gian mới để kiểm tra p95, error ratio, log timeout và trace mới.
10. **Ghi timeline:** lưu thời điểm, bằng chứng, hành động, kết quả và các giả thuyết đã loại trừ.

Điểm quan trọng là mỗi bước giữ cùng service, environment, region, route và trục thời gian. Nếu chuyển sang log của một region khác hoặc trace ngoài khoảng điều tra, kết luận có thể không còn liên quan tới alert.

## 11. So sánh trước, trong và sau sự cố

Để xác định một tín hiệu là bất thường, cần có baseline và đối chứng.

| Giai đoạn | Metric | Log | Trace |
|---|---|---|---|
| Trước sự cố | Baseline rate, latency, error ratio, saturation | Mức lỗi và event bình thường | Thời lượng span và dependency bình thường |
| Trong sự cố | Độ lệch so với baseline và phạm vi ảnh hưởng | Event/error tăng, component và error type | Span chậm, lỗi, retry hoặc dependency bất thường |
| Sau giảm thiểu | SLI có trở lại vùng khỏe không? | Lỗi có giảm trong log mới không? | Trace mới có thời lượng và status bình thường không? |

Đừng so sánh log ingest time sau sự cố với metric event window trước sự cố. Hãy chọn cùng event-time range và ghi rõ nếu nguồn nào có độ trễ hoặc sampling khác biệt.

Khi cần xác nhận phục hồi, dùng một cửa sổ sau hành động đủ dài để bao phủ scrape interval, range window và traffic thực tế. Không dùng một trace thành công đơn lẻ để kết luận toàn dịch vụ đã khỏe.

## 12. Dữ liệu thiếu, sampling và các giới hạn tương quan

Ba nguồn telemetry có cách thu thập khác nhau. Sự vắng mặt của dữ liệu không nhất thiết có cùng ý nghĩa.

### Trace sampling

Trace backend có thể chỉ lưu một phần request. Nếu không tìm thấy trace lỗi, có thể trace chưa được sample, bị loại bởi tail-sampling policy, đã hết retention hoặc context propagation bị đứt. Điều đó không chứng minh request không xảy ra.

Đối với dịch vụ quan trọng, cân nhắc sampling policy ưu tiên giữ trace có lỗi, latency cao hoặc trạng thái bất thường. Vẫn cần kiểm soát chi phí và không giả định mọi trace đều được lưu.

### Log pipeline trễ hoặc mất sự kiện

Log có thể bị buffer, retry, drop hoặc đến backend chậm. Kiểm tra event timestamp, observed timestamp, collector health và ingestion delay. Nếu log thiếu trong khi metric cho thấy traffic vẫn hoạt động, hãy kiểm tra pipeline trước khi kết luận ứng dụng không phát log.

### Metric không đủ chi tiết

Metric thường tổng hợp theo service hoặc route, không giữ trace ID. Điều đó là có chủ đích để giới hạn cardinality. Dùng exemplar hoặc log/trace để đi sâu, không thêm trace ID vào label metric.

### Trace và log không cùng context

Nếu service không truyền trace context, trace ID có thể thay đổi giữa các service. Dùng request/correlation ID ổn định nếu hệ thống có chuẩn hóa và bảo vệ phù hợp, đồng thời sửa propagation để các request mới có thể liên kết đúng.

### Clock skew và xử lý bất đồng bộ

Một message có thể được tạo lúc 10:12, xử lý lúc 10:18 và log ở consumer lúc 10:18. Trace của producer và consumer có thể dùng quan hệ link thay vì span cha-con trực tiếp. Khi điều tra, cần phân biệt thời điểm tạo message, thời điểm nhận, thời điểm xử lý và thời điểm ingest.

## 13. Bảo vệ dữ liệu và kiểm soát cardinality

Tương quan dữ liệu không phải lý do để thu thập mọi thông tin. Chỉ dùng những thuộc tính cần thiết để điều tra và tuân thủ chính sách dữ liệu.

- Không ghi token, mật khẩu, thông tin thẻ, dữ liệu cá nhân hoặc payload nhạy cảm vào log.
- Không dùng user ID, request ID, trace ID làm metric label.
- Giữ trace ID và span ID trong log field hoặc structured metadata theo schema.
- Chuẩn hóa route thành template, loại query string và định danh động.
- Áp dụng quyền truy cập theo vai trò cho log và trace backend.
- Đặt retention phù hợp với mục đích điều tra và yêu cầu tổ chức.
- Không chia sẻ link trace hoặc log chứa dữ liệu nội bộ ra kênh không được phép.

Trace ID giúp liên kết các nguồn nhưng không nên được xem là bí mật xác thực. Dù vậy, trace và log có thể chứa thông tin nội bộ nhạy cảm; quyền truy cập vẫn cần được kiểm soát.

## 14. Gắn liên kết điều tra vào alert

Alert nên cung cấp đủ context để người trực mở đúng dashboard và khoảng thời gian. Không nên buộc người trực tự dựng lại mọi bộ lọc từ đầu.

Ví dụ annotation:

    annotations:
      summary: Checkout p95 latency is high
      description: |
        p95 latency exceeded the service objective.
        Check request rate, error ratio and dependency spans.
      dashboard_url: https://monitoring.example.invalid/d/checkout-sli
      runbook_url: https://runbooks.example.invalid/checkout/high-latency

Các URL trên là placeholder, cần thay bằng địa chỉ nội bộ. Dashboard có thể dùng biến service, environment, region, route và time range để mở đúng phạm vi. Nếu nền tảng hỗ trợ link động, hãy truyền thời điểm alert bắt đầu và cửa sổ điều tra theo cách an toàn, được kiểm tra với template của nền tảng.

Một alert hữu ích nên cung cấp:

- Tên alert và trạng thái.
- Service, environment, region và route đã chuẩn hóa.
- Giá trị, ngưỡng, cửa sổ tính và thời điểm bắt đầu.
- Link dashboard metric với time range phù hợp.
- Link log explorer đã lọc theo chiều chung.
- Link runbook và incident record.
- Hướng dẫn lấy trace ID từ log hoặc exemplar.

Không nhúng truy vấn dài hoặc dữ liệu nhạy cảm vào label. Dùng annotation hoặc link có kiểm soát quyền truy cập.

## 15. Quy trình triage có thể lặp lại

Khi nhận một alert cần điều tra, thực hiện theo thứ tự:

1. **Đọc alert context:** alertname, startsAt, labels, value, threshold, expression window và owner.
2. **Chọn time range:** bao quanh thời điểm bắt đầu bất thường, có buffer cho scrape và ingest delay.
3. **Kiểm tra metric:** xác nhận phạm vi, xu hướng, baseline và các metric liên quan.
4. **Lọc log:** dùng cùng thời gian, service, environment, region và route.
5. **Tìm trace context:** lấy trace_id từ log hoặc exemplar.
6. **Đọc trace:** xác định span chậm/lỗi và dependency liên quan.
7. **Đối chiếu dependency metrics/logs:** kiểm tra giả thuyết ở thành phần downstream.
8. **Ghi nhận bằng chứng:** lưu query, time range, trace reference, event và kết quả.
9. **Thực hiện hành động theo runbook:** chỉ thay đổi khi có đủ quyền và bằng chứng.
10. **Xác nhận sau xử lý:** dùng dữ liệu mới trong cửa sổ sau hành động và kiểm tra cả ba nguồn.
11. **Cập nhật incident:** ghi rõ tác động, nguyên nhân đã xác minh, phần còn chưa chắc chắn và người chịu trách nhiệm.

Một bản ghi triage tốt cho phép người nhận ca tiếp theo tái hiện được cách đi từ alert đến nguyên nhân mà không phải hỏi lại toàn bộ quá trình.

## 16. Kiểm thử khả năng liên kết metric, log và trace

Trước khi dựa vào correlation trong production, hãy kiểm tra các trường hợp:

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Timestamp cùng UTC | Tạo metric, log và trace trong một test request | Các nguồn hiển thị trong cùng time range |
| Đồng hồ lệch | Mô phỏng host có clock skew trong môi trường thử | Sai lệch được phát hiện hoặc ghi nhận |
| Log có trace_id | Gửi request có trace context | Có thể mở trace tương ứng từ log |
| Span con qua service khác | Gọi downstream có propagation | Trace giữ quan hệ xuyên service |
| Queue bất đồng bộ | Truyền context qua message metadata | Consumer trace liên kết hoặc có span link đúng |
| Trace bị sample | Giảm sampling trong test | Không diễn giải trace không tìm thấy là request không xảy ra |
| Log ingest trễ | Buffer log trước khi gửi | Event time vẫn được giữ và truy vấn theo đúng thời điểm |
| Route động | Gửi nhiều URL có ID khác nhau | Metric dùng route template, log/trace có chiều tương quan phù hợp |
| Exemplar | Tạo histogram observation có trace reference | Dashboard mở đúng trace nếu stack hỗ trợ |
| Thiếu trace context | Gọi service không có propagation | Khoảng đứt được phát hiện qua thiếu trace_id hoặc trace mới |
| Sau khắc phục | Tạo traffic mới sau hành động | Metric, log và trace mới phản ánh trạng thái phục hồi |

Kiểm tra cả request thành công và thất bại. Một pipeline chỉ liên kết được trace lỗi nhưng không có baseline thành công có thể khiến đội khó xác định điều gì khác biệt.

## 17. Những sai lầm thường gặp

- **Dùng các time range khác nhau.** Dữ liệu không còn mô tả cùng một sự kiện.
- **Chỉ tìm log từ thời điểm alert firing.** Điều kiện có thể đã xấu trước đó do for hoặc range window.
- **Dùng ingest time thay event time mà không kiểm tra.** Log đến muộn có thể bị xếp sai thứ tự.
- **Không đồng bộ đồng hồ.** Timestamp giữa host và collector lệch nhau.
- **Không chuẩn hóa service/region/route.** Các nguồn không thể lọc cùng phạm vi.
- **Đưa trace_id vào metric label.** Cardinality tăng mạnh.
- **Giả định mọi request đều có trace.** Sampling hoặc propagation có thể làm thiếu trace.
- **Kết luận từ một trace.** Một request đơn lẻ có thể không đại diện cho xu hướng tổng thể.
- **Không truyền context qua queue.** Trace bị đứt ở ranh giới bất đồng bộ.
- **Không phân biệt event time và processing time.** Message cũ được xử lý muộn có thể bị hiểu là lỗi mới.
- **Chia sẻ log/trace không kiểm soát.** Có thể làm lộ dữ liệu nhạy cảm.
- **Không lưu bằng chứng triage.** Ca trực sau không thể tái hiện kết luận.

## 18. Tự kiểm tra

1. Metric, log và trace trả lời những câu hỏi khác nhau nào?
2. Vì sao startsAt không nhất thiết là thời điểm metric bắt đầu bất thường?
3. Phân biệt event time, ingest time và alert evaluation time.
4. Vì sao phải đồng bộ đồng hồ giữa các host và collector?
5. Những label chung nào hữu ích để lọc metric, log và trace cùng phạm vi?
6. Vì sao trace_id nên nằm trong log field hoặc exemplar thay vì metric label?
7. Làm thế nào dùng trace_id và span_id để nối log với trace?
8. Vì sao không tìm thấy trace không chứng minh request không xảy ra?
9. Làm thế nào giữ trace context qua message queue?
10. Cần kiểm tra những gì sau khi thực hiện hành động khắc phục?

**Gợi ý trả lời:** Metric mô tả xu hướng tổng hợp, log ghi sự kiện và trace mô tả đường đi của request. startsAt là lúc alert firing; metric có thể xấu trước đó do range window và for. Event time là lúc sự kiện xảy ra, ingest time là lúc backend nhận dữ liệu, evaluation time là lúc rule được đánh giá. Đồng bộ đồng hồ giúp sắp xếp sự kiện đúng thứ tự. Service, environment, region, route và cluster là các chiều chung hữu ích nếu được chuẩn hóa. Trace ID có cardinality cao nên không phù hợp làm metric label; log field và exemplar hỗ trợ liên kết. Trace ID tìm toàn bộ trace, span ID xác định công đoạn. Sampling, retention hoặc propagation lỗi có thể khiến trace không tồn tại trong backend. Với queue, truyền trace context trong message headers hoặc metadata và tạo span/link phù hợp. Sau khắc phục, kiểm tra metric mới, log mới và trace mới trong một cửa sổ xác nhận đủ dài.

Liên kết metric, log và trace theo cùng khoảng thời gian giúp đội trực kiểm chứng giả thuyết bằng nhiều loại bằng chứng. Khi timestamp được chuẩn hóa, phạm vi label nhất quán, trace context được truyền xuyên dịch vụ và giới hạn sampling được hiểu đúng, quá trình triage trở nên có thể lặp lại, bàn giao được và đáng tin cậy hơn.
