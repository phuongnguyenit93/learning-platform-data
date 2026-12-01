# Sử dụng chỉ số, nhật ký, dấu vết phân tán và sự kiện

Một hệ thống cảnh báo vận hành đáng tin cậy cần nhiều góc nhìn về cùng một dịch vụ. Chỉ số (metrics) cho biết sức khỏe đang thay đổi như thế nào theo thời gian; nhật ký (logs) ghi lại điều gì đã xảy ra; dấu vết phân tán (distributed traces) cho thấy một yêu cầu đi qua những thành phần nào và mất thời gian ở đâu; sự kiện (events) đánh dấu các thay đổi hoặc mốc quan trọng trong vòng đời hệ thống và nghiệp vụ. Kết hợp đúng cách, bốn loại tín hiệu giúp phát hiện tác động đến người dùng, tìm nguyên nhân và xác nhận phục hồi.

Trong DEVOPS_ALERTING_STRATEGY, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì thế, cần phân biệt tín hiệu dùng để quyết định khi nào phải phản ứng với tín hiệu dùng để giải thích điều gì đã xảy ra. Một cảnh báo thường được kích hoạt từ phép đo ổn định, có thể đánh giá liên tục; các nhật ký, dấu vết và sự kiện liên quan giúp người trực hiểu tình huống và chọn bước xử lý.

## 1. Bốn loại tín hiệu trả lời bốn câu hỏi khác nhau

| Loại tín hiệu | Câu hỏi chính | Dạng dữ liệu | Cách dùng trong vận hành |
|---|---|---|---|
| Metrics — chỉ số | Điều gì đang tăng, giảm hoặc vượt mục tiêu? | Giá trị số theo thời gian, thường đã được tổng hợp | Theo dõi SLI, SLO, xu hướng, ngưỡng và tốc độ tiêu thụ ngân sách lỗi |
| Logs — nhật ký | Một sự kiện cụ thể đã xảy ra với chi tiết gì? | Bản ghi có thời điểm, mức độ, thông điệp và thuộc tính | Điều tra lỗi, xác định mã lỗi, đầu vào liên quan và kết quả xử lý |
| Traces — dấu vết phân tán | Một yêu cầu đi qua đâu và chậm hoặc lỗi ở bước nào? | Cây các span liên kết theo một trace | Tìm thành phần gây độ trễ, lỗi phụ thuộc và đường đi của yêu cầu |
| Events — sự kiện | Có thay đổi hoặc mốc quan trọng nào vừa xảy ra? | Bản ghi sự kiện rời rạc có loại, nguồn và thời điểm | Đặt sự cố vào ngữ cảnh triển khai, thay đổi cấu hình, failover hoặc nghiệp vụ |

Không có một loại tín hiệu nào thay thế hoàn toàn ba loại còn lại. Metrics phù hợp để quan sát xu hướng và kích hoạt cảnh báo trên diện rộng. Logs cung cấp chi tiết của từng lần xảy ra. Traces nối các bước trong một yêu cầu xuyên qua nhiều dịch vụ. Events giúp đối chiếu thời điểm bất thường với một thay đổi hoặc mốc nghiệp vụ. Cần chọn tín hiệu theo câu hỏi vận hành, thay vì thu thập mọi thứ rồi mong rằng cảnh báo sẽ tự xuất hiện.

Một luồng xử lý điển hình có thể hình dung như sau:

```mermaid
flowchart TD
    A[Ứng dụng và hạ tầng] --> B[Instrument: metrics, logs, traces, events]
    B --> C[Collector và pipeline telemetry]
    C --> D[Kho metrics]
    C --> E[Kho logs]
    C --> F[Kho traces]
    C --> G[Kho hoặc luồng events]
    D --> H[Đánh giá SLI, SLO và điều kiện cảnh báo]
    H --> I[Alert routing và đội trực]
    I --> J[Runbook và điều tra]
    E --> J
    F --> J
    G --> J
    J --> K[Xác nhận tác động và phục hồi]
```

Pipeline có thể dùng OpenTelemetry SDK và OpenTelemetry Collector để thu thập, xử lý và chuyển tiếp telemetry tới các backend phù hợp. Collector giúp chuẩn hóa thuộc tính tài nguyên, lọc dữ liệu nhạy cảm, định tuyến và áp dụng chính sách xử lý tập trung. Tuy nhiên, việc đưa dữ liệu vào backend không tự đảm bảo chất lượng: ứng dụng vẫn phải phát ra tín hiệu đúng nghĩa, nhất quán và đủ ngữ cảnh.

## 2. Metrics: nền tảng để đo sức khỏe và kích hoạt cảnh báo

Metric là phép đo số được ghi nhận theo thời gian. Một metric thường đi kèm tên, đơn vị, tập nhãn (labels) và các điểm dữ liệu. Tên phải mô tả đại lượng được đo; đơn vị phải rõ ràng; nhãn phải có số lượng giá trị hữu hạn và có ý nghĩa khi phân tích.

Các kiểu metric phổ biến gồm:

- **Counter:** chỉ tăng trong suốt vòng đời tiến trình và có thể trở về đầu khi tiến trình khởi động lại. Dùng cho tổng số yêu cầu, lỗi, lần retry hoặc công việc hoàn tất. Khi đánh giá tốc độ phát sinh, dùng `rate()` hoặc `increase()` trên một cửa sổ thời gian thay vì so sánh giá trị counter thô.
- **Gauge:** có thể tăng hoặc giảm. Dùng cho số kết nối đang mở, số công việc trong hàng đợi, mức sử dụng bộ nhớ hoặc số worker đang hoạt động.
- **Histogram:** ghi nhận phân bố của một đại lượng bằng các bucket, tổng và số lượng quan sát. Phù hợp với độ trễ hoặc kích thước payload khi cần tổng hợp qua nhiều instance và tính phân vị từ bucket.
- **Summary:** thường cung cấp số lượng, tổng và các phân vị được tính tại nơi instrument. Các phân vị summary không thể cộng gộp chính xác giữa nhiều instance theo cách thông thường; hãy cân nhắc histogram khi cần tổng hợp phân vị ở cấp dịch vụ.

Đối với chiến lược cảnh báo, hãy ưu tiên metric phản ánh kết quả người dùng hoặc SLI đã thống nhất. Ví dụ, tỷ lệ giao dịch thanh toán thành công có ý nghĩa trực tiếp hơn mức CPU của một pod. CPU vẫn hữu ích để chẩn đoán hoặc phát hiện nguy cơ cạn tài nguyên, nhưng không tự động chứng minh người dùng đang gặp lỗi.

Ví dụ Prometheus dưới đây tính tỷ lệ yêu cầu lỗi từ một counter có nhãn `result` với tập giá trị giới hạn:

```promql
sum(rate(checkout_requests_total{result="error"}[5m]))
/
clamp_min(sum(rate(checkout_requests_total[5m])), 1)
```

Biểu thức là ví dụ minh họa; metric và quy tắc tính phải khớp với cách dịch vụ định nghĩa một yêu cầu logic. Nếu mỗi lần retry cũng tăng counter, tỷ lệ có thể phản ánh số lần gọi thay vì tỷ lệ giao dịch thất bại. Điều kiện không có lưu lượng và metric biến mất cần được xử lý riêng, vì không có mẫu đo không đồng nghĩa với dịch vụ khỏe.

Với histogram độ trễ, có thể tính p95 từ bucket như sau:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
```

Phân vị giúp nhìn thấy phần yêu cầu chậm mà giá trị trung bình có thể che khuất. Cần kiểm tra bucket có độ phân giải phù hợp quanh ngưỡng SLO và metric được phát ra trên toàn bộ instance liên quan. Nếu chỉ theo dõi trung bình, một số ít yêu cầu rất chậm có thể không làm trung bình thay đổi đáng kể dù trải nghiệm của nhóm người dùng đó đã xấu đi.

### Tránh bùng nổ cardinality

Mỗi tổ hợp nhãn tạo ra một chuỗi thời gian riêng. Nhãn như `service`, `environment`, `region`, `route` dạng mẫu, `method` hoặc `result` thường có thể kiểm soát. Nhãn như `user_id`, `order_id`, `request_id`, địa chỉ IP, URL thô hoặc `trace_id` có số lượng giá trị rất lớn và có thể làm tăng mạnh chi phí lưu trữ, truy vấn và độ trễ hệ thống metrics.

Không đưa định danh từng người dùng hoặc từng yêu cầu vào nhãn metric. Đặt chi tiết đó trong logs hoặc traces khi có nhu cầu điều tra và có chính sách bảo vệ dữ liệu phù hợp. Với đường dẫn HTTP, dùng route template như `/orders/{orderId}` thay vì đường dẫn thực tế chứa mã đơn hàng. Khi cần phân đoạn, ưu tiên một tập nhãn nhỏ, ổn định và gắn với quyết định vận hành.

### Từ metric đến cảnh báo

Metric chỉ trở thành cảnh báo khi có điều kiện kích hoạt, thời gian duy trì, mức độ và hành động rõ ràng. Ví dụ:

```yaml
groups:
  - name: checkout-service
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(checkout_requests_total{result="error"}[5m]))
          /
          clamp_min(sum(rate(checkout_requests_total[5m])), 1)
          > 0.02
        for: 10m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi thanh toán đang tăng"
          description: "Tỷ lệ yêu cầu lỗi vượt 2% trong ít nhất 10 phút."
          runbook_url: "https://runbooks.example/checkout-errors"
```

Đây là cấu hình minh họa, không phải ngưỡng mặc định cho mọi hệ thống. Ngưỡng 2% và `for: 10m` phải được thay bằng mục tiêu SLO, mức lưu lượng, độ quan trọng của hành trình và thời gian phản ứng đã thống nhất. Nhãn cảnh báo cần có các chiều ổn định phục vụ grouping và routing; annotation nên nêu tác động, truy vấn hoặc dashboard và runbook.

## 3. Logs: ghi lại chi tiết của điều đã xảy ra

Log là bản ghi về một sự kiện tại một thời điểm. Log hữu ích khi cần trả lời câu hỏi một yêu cầu cụ thể đã đi qua nhánh xử lý nào, vì sao thất bại, hệ thống nhận được phản hồi gì hoặc một thao tác quản trị đã diễn ra ra sao.

Nên dùng structured logging thay vì chỉ ghi chuỗi văn bản tự do. Mỗi bản ghi cần có thời điểm, mức độ, tên dịch vụ, môi trường, phiên bản và thông điệp có thể hiểu được. Khi có liên quan, bổ sung `trace_id`, `span_id`, loại lỗi, mã kết quả, tên phụ thuộc hoặc route template. Ví dụ:

```json
{
  "timestamp": "2026-12-01T09:15:30.125Z",
  "severity": "ERROR",
  "service.name": "checkout",
  "deployment.environment": "production",
  "service.version": "2.8.1",
  "event.name": "payment.authorization.failed",
  "error.type": "ProviderTimeout",
  "provider.name": "payment-gateway",
  "http.route": "/payments/{paymentId}/authorize",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Không nhận được phản hồi xác nhận trong thời hạn"
}
```

Đây là ví dụ cấu trúc; tên trường có thể khác tùy hệ thống. Điều quan trọng là trường có kiểu dữ liệu ổn định, ý nghĩa thống nhất và có thể lọc hoặc tổng hợp. Một dòng log nên mô tả một sự kiện có ý nghĩa, tránh ghi cả một khối dữ liệu không cấu trúc khó truy vấn.

### Mức độ log và nội dung cần ghi

- `DEBUG`: chi tiết phục vụ phát triển hoặc điều tra có kiểm soát; thường không bật rộng trong production nếu chi phí hoặc dữ liệu quá lớn.
- `INFO`: mốc vận hành bình thường cần theo dõi, chẳng hạn một tác vụ hoàn tất hoặc một lần chuyển trạng thái quan trọng.
- `WARN`: tình huống bất thường nhưng hệ thống vẫn có thể tiếp tục hoạt động, hoặc đã áp dụng cơ chế dự phòng.
- `ERROR`: một thao tác hoặc đơn vị công việc đã thất bại và cần điều tra hoặc xử lý.
- `FATAL`/`CRITICAL` (nếu quy ước của tổ chức có dùng): tình huống khiến tiến trình hoặc năng lực thiết yếu không thể tiếp tục.

Không dùng mức `ERROR` cho mọi nhánh lỗi nghiệp vụ dự kiến, chẳng hạn người dùng nhập sai dữ liệu hoặc một giao dịch bị từ chối hợp lệ. Ghi mức độ theo ý nghĩa vận hành để người trực không bị ngập trong những lỗi bình thường. Tránh ghi cùng một exception ở mọi tầng của cùng một request; chọn tầng có đủ ngữ cảnh để ghi nhận lỗi, các tầng khác có thể bổ sung thông tin mà không tạo bản sao ồn ào.

### Log-based alerting

Có thể tạo cảnh báo từ logs khi sự kiện rời rạc không được biểu diễn tốt bằng metric, chẳng hạn phát hiện một loại lỗi bảo mật, một thao tác quản trị không mong đợi hoặc một thông báo lỗi hiếm nhưng nghiêm trọng. Tuy vậy, điều kiện cảnh báo nên dựa trên trường có cấu trúc như `event.name`, `error.type`, `severity` và số lần xuất hiện trong một cửa sổ; tránh phụ thuộc vào tìm kiếm một cụm từ trong thông điệp tự do dễ thay đổi.

Với lỗi thường xuyên hoặc SLI, metric tổng hợp thường phù hợp hơn để đánh giá liên tục. Có thể tạo metric từ logs trong pipeline, nhưng phải kiểm soát việc log bị lấy mẫu, gửi trễ hoặc mất trong quá trình vận chuyển. Nếu cảnh báo phụ thuộc hoàn toàn vào logs mà pipeline log ngừng hoạt động, hệ thống có thể im lặng đúng lúc cần phát hiện sự cố. Hãy theo dõi sức khỏe pipeline và kiểm tra độ đầy đủ dữ liệu.

### Bảo vệ dữ liệu trong logs

Không ghi mật khẩu, token truy cập, khóa bí mật, thông tin thanh toán đầy đủ, dữ liệu cá nhân không cần thiết hoặc nội dung nhạy cảm vào log. Che hoặc loại bỏ trường nhạy cảm trước khi lưu trữ và chuyển tiếp. Giới hạn quyền truy cập, thời gian lưu giữ và khả năng xuất dữ liệu theo chính sách tổ chức. Không đưa thông tin nhạy cảm vào thông điệp cảnh báo vì nội dung này có thể được gửi tới nhiều kênh và người nhận.

## 4. Distributed traces: theo dõi một yêu cầu xuyên qua nhiều thành phần

Trace mô tả đường đi của một yêu cầu qua một hoặc nhiều dịch vụ. Một trace gồm nhiều span; mỗi span đại diện cho một thao tác có thời gian bắt đầu, kết thúc, quan hệ cha-con, trạng thái và các thuộc tính. Ví dụ, một yêu cầu thanh toán có thể đi qua API gateway, checkout service, payment service, cơ sở dữ liệu và nhà cung cấp thanh toán.

Trace giúp trả lời các câu hỏi khó suy ra từ metrics: bước nào chiếm phần lớn độ trễ? Lỗi xuất hiện ở dịch vụ nội bộ hay phụ thuộc bên ngoài? Một lần retry xảy ra ở đâu? Có nhiều lời gọi phụ thuộc nối tiếp khiến tổng thời gian tăng lên không?

Một trace minh họa:

```text
checkout POST /payments                 820 ms  [root span]
├── checkout.validate                    12 ms
├── payment.authorize                   760 ms
│   ├── payment-db.read                  18 ms
│   └── provider.authorize               710 ms  [timeout]
└── checkout.write-result                22 ms
```

Trong ví dụ, span gọi nhà cung cấp chiếm phần lớn thời gian. Người trực có thể mở trace để xem thuộc tính của span, trạng thái lỗi, thời gian chờ và các span con. Trace cho biết một yêu cầu cụ thể bị chậm ở đâu; metrics cho biết tình trạng đó phổ biến đến mức nào. Một trace chậm đơn lẻ chưa chắc cần page, nhưng p95 tăng trên nhiều yêu cầu có thể là tín hiệu cảnh báo đáng tin cậy.

### Context propagation và liên kết với logs

Để nối span qua nhiều dịch vụ, các thành phần phải truyền trace context qua ranh giới HTTP, RPC hoặc hàng đợi theo cơ chế thống nhất. W3C Trace Context với header `traceparent` là một chuẩn phổ biến. Khi một dịch vụ nhận request, nó tiếp tục trace hiện tại hoặc tạo trace mới nếu chưa có context hợp lệ.

Log được ghi trong lúc xử lý span nên chứa `trace_id` và `span_id` tương ứng. Từ một log lỗi, người trực có thể mở trace; từ một span lỗi, họ có thể tìm các log liên quan trong cùng khoảng thời gian và trace. Cần giữ định dạng ID nhất quán và không biến các ID này thành nhãn metric.

Các thuộc tính span nên mô tả thao tác và phụ thuộc với giá trị có thể kiểm soát: `service.name`, môi trường, phiên bản, HTTP method, route template, mã trạng thái, tên dịch vụ đích và loại lỗi. Không đưa payload nhạy cảm, token, nội dung request đầy đủ hoặc định danh người dùng vào span nếu không có nhu cầu hợp lệ và biện pháp bảo vệ tương ứng.

### Lấy mẫu trace

Trace có thể tạo lượng dữ liệu lớn. Head sampling quyết định lấy mẫu sớm khi trace bắt đầu, tiết kiệm tài nguyên nhưng có thể bỏ lỡ trace lỗi hoặc chậm nếu quyết định lấy mẫu không biết kết quả cuối. Tail sampling đợi có thêm thông tin trước khi giữ trace, có thể ưu tiên lỗi và độ trễ cao nhưng cần bộ nhớ, năng lực xử lý và cấu hình collector phù hợp.

Không giả định mọi request đều có trace được lưu. Khi điều tra, cần biết tỷ lệ lấy mẫu, quy tắc ưu tiên lỗi hoặc latency cao, thời gian lưu và khả năng mất trace. Metrics vẫn phải cung cấp góc nhìn tổng thể để cảnh báo không phụ thuộc vào việc có một trace mẫu cụ thể hay không.

## 5. Events: đặt thay đổi và mốc quan trọng vào dòng thời gian

Event là bản ghi một việc đã xảy ra tại một thời điểm. Trong vận hành, event có thể đến từ hệ thống triển khai, nền tảng điều phối, dịch vụ, nhà cung cấp hoặc nghiệp vụ. Ví dụ:

- Một phiên bản mới được triển khai hoặc rollback.
- Cấu hình timeout, feature flag hoặc giới hạn tài nguyên thay đổi.
- Một pod được khởi động lại, node bị thay thế hoặc workload được reschedule.
- Cơ sở dữ liệu chuyển primary, replica bị lag hoặc một vùng chuyển sang chế độ dự phòng.
- Nhà cung cấp bên ngoài thông báo gián đoạn hoặc khôi phục.
- Một lô đối soát bắt đầu, kết thúc hoặc thất bại.

Event giúp người trực đối chiếu một thay đổi với thời điểm metric bắt đầu xấu đi. Nếu tỷ lệ lỗi tăng ngay sau một lần rollout, đó là đầu mối điều tra có giá trị. Tuy nhiên, sự kiện triển khai không tự chứng minh deployment là nguyên nhân. Cần kiểm tra traces, logs, metrics và phạm vi ảnh hưởng trước khi kết luận hoặc rollback.

Một event có cấu trúc nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `id` | Mã duy nhất để phân biệt event |
| `type` | Loại event ổn định, ví dụ `deployment.completed` |
| `source` | Thành phần hoặc hệ thống phát event |
| `subject` | Tài nguyên hoặc đối tượng liên quan |
| `time` | Thời điểm xảy ra, có múi giờ rõ ràng, ưu tiên UTC |
| `data` | Nội dung có cấu trúc về thay đổi, kết quả hoặc nguyên nhân |

Ví dụ event rollout:

```json
{
  "id": "evt-20261201-0042",
  "type": "deployment.completed",
  "source": "delivery-platform",
  "subject": "production/checkout",
  "time": "2026-12-01T09:14:00Z",
  "data": {
    "service": "checkout",
    "version": "2.8.1",
    "environment": "production",
    "result": "success",
    "change_id": "release-1842"
  }
}
```

Event cũng có thể được thể hiện như span event bên trong một trace, tức là một mốc có thời gian và thuộc tính gắn với span đang chạy. Cần phân biệt điều này với event độc lập của nền tảng hoặc nghiệp vụ: span event giúp giải thích một trace; event độc lập có thể được tìm kiếm trên dòng thời gian toàn hệ thống.

### Khi nào event nên tạo cảnh báo?

Một event đơn lẻ thường phù hợp để chú thích dashboard hoặc bổ sung ngữ cảnh. Chỉ tạo cảnh báo trực tiếp khi bản thân sự kiện đòi hỏi hành động, ví dụ một lần failover ngoài kế hoạch, một lần triển khai thất bại theo chính sách hoặc một thao tác đặc quyền không được phép. Nếu chỉ có nhiều event restart, hãy cân nhắc tổng hợp thành metric về số lần restart hoặc tỷ lệ restart theo cửa sổ để đặt ngưỡng ổn định.

Đối với cảnh báo dựa trên event, xác định event type, nguồn đáng tin cậy, tính duy nhất, khả năng gửi trùng, thứ tự đến và thời gian xảy ra. Pipeline có thể nhận event trễ hoặc lặp lại; nên dùng ID hoặc khóa idempotency để tránh tạo nhiều page cho cùng một thay đổi. Đồng hồ của các hệ thống cần được đồng bộ để timeline không gây hiểu nhầm về thứ tự nguyên nhân và kết quả.

## 6. Liên kết bốn tín hiệu để điều tra một sự cố

Giá trị lớn nhất xuất hiện khi các tín hiệu có thể được nối với nhau. Hãy thống nhất các thuộc tính tài nguyên trên toàn hệ thống, chẳng hạn:

- `service.name`: tên dịch vụ ổn định.
- `deployment.environment`: môi trường như `production` hoặc `staging`.
- `service.version`: phiên bản đang chạy.
- `cloud.region` hoặc nhãn khu vực tương đương.
- `k8s.namespace.name` và `k8s.pod.name` khi cần ngữ cảnh Kubernetes.
- `trace_id` và `span_id` trên logs/traces để liên kết một request.

Không phải trường nào cũng cần có trên mọi tín hiệu. Metrics nên dùng một tập nhãn có cardinality thấp. Logs và traces có thể giữ thêm chi tiết theo chính sách. Events nên có nguồn, đối tượng và thời điểm rõ ràng. Tên và ý nghĩa trường phải nhất quán giữa các dịch vụ để truy vấn liên dịch vụ không cần viết lại cho từng nhóm.

Một quy trình điều tra thực tế có thể đi theo thứ tự:

1. **Xác nhận tác động bằng metrics:** kiểm tra SLI, tỷ lệ lỗi, phân vị độ trễ, lưu lượng và phạm vi theo khu vực hoặc kênh. Xác định cảnh báo có còn hoạt động và có đủ dữ liệu hay không.
2. **Đặt sự cố vào dòng thời gian bằng events:** xem rollout, thay đổi cấu hình, failover, thay đổi lưu lượng hoặc thông báo phụ thuộc quanh thời điểm bắt đầu.
3. **Tìm yêu cầu đại diện bằng traces:** mở trace lỗi hoặc chậm, xác định span có trạng thái lỗi hoặc thời lượng lớn, lần theo dịch vụ phụ thuộc.
4. **Đọc logs liên quan:** lọc theo trace ID, span ID, dịch vụ, phiên bản và khoảng thời gian để xem mã lỗi và chi tiết xử lý.
5. **Kiểm tra giả thuyết:** đối chiếu với một nhóm request bình thường, xác nhận phạm vi và nguyên nhân có bằng chứng; sau đó thực hiện bước giảm thiểu trong runbook.
6. **Xác nhận phục hồi bằng metrics:** kiểm tra SLI trở lại mục tiêu trong khoảng thời gian cần thiết, các hàng đợi hoặc công việc tồn được xử lý và cảnh báo đã đóng theo điều kiện phục hồi.

Ví dụ, cảnh báo cho biết p95 của checkout tăng và tỷ lệ lỗi thanh toán vượt ngưỡng. Event cho thấy phiên bản mới được triển khai vài phút trước đó. Trace chỉ ra span gọi payment gateway chờ lâu, trong khi logs cho thấy timeout tăng ở phiên bản mới. Chuỗi bằng chứng này giúp đội trực kiểm tra thay đổi mới và trạng thái phụ thuộc. Sau khi rollback hoặc áp dụng biện pháp giảm thiểu đã được phê duyệt, metrics xác nhận trải nghiệm phục hồi; events ghi lại rollback; logs và traces hỗ trợ xác nhận lỗi đã giảm.

## 7. Thiết kế cảnh báo và thông báo có thể hành động

Một cảnh báo không nên đính kèm mọi log và mọi trace. Nội dung thông báo cần đủ ngắn để người trực hiểu tác động và bắt đầu điều tra; các liên kết dẫn đến nơi có chi tiết sâu hơn. Mẫu nội dung hữu ích gồm:

| Trường trong cảnh báo | Mục đích |
|---|---|
| Tên và mức độ | Nhận biết nhanh loại tình huống và mức phản ứng |
| Dịch vụ, môi trường, khu vực | Xác định phạm vi |
| SLI và giá trị hiện tại | Thấy điều gì đang suy giảm và mức độ so với ngưỡng |
| Thời điểm bắt đầu, thời gian duy trì | Đánh giá diễn biến |
| Event liên quan gần thời điểm bắt đầu | Gợi ý thay đổi cần kiểm tra |
| Dashboard metrics | Xem xu hướng và phạm vi |
| Truy vấn logs và traces | Điều tra một request hoặc nhóm lỗi đại diện |
| Runbook và đội sở hữu | Biết hành động đầu tiên và nơi chuyển cấp |

Trong Alertmanager hoặc hệ thống tương đương, grouping nên dựa trên nhãn ổn định như `alertname`, `service`, `environment`, `region` và `severity` tùy cấu trúc tổ chức. Không group theo `trace_id`, `request_id`, `pod_uid` hoặc nhãn biến động liên tục nếu mục tiêu là gộp các cảnh báo của cùng một sự cố. Nhãn quá chi tiết làm mất tác dụng grouping và tạo nhiều thông báo rời rạc.

Inhibition có thể ngăn cảnh báo triệu chứng cấp thấp khi cảnh báo nguyên nhân hoặc sự cố cấp cao hơn đã được xác nhận, ví dụ một sự cố toàn vùng đang hoạt động thì không cần gửi riêng hàng trăm cảnh báo instance mất kết nối. Quy tắc inhibition phải dựa trên nhãn chung có ý nghĩa và được kiểm thử để không che khuất một sự cố độc lập ở dịch vụ hoặc khu vực khác.

Routing nên dựa trên dịch vụ sở hữu, môi trường, khu vực và mức độ. Cảnh báo cần can thiệp ngay được gửi tới người trực; cảnh báo cần theo dõi có thể vào kênh hoặc ticket phù hợp. Runbook phải nói rõ cách xác nhận tác động, dashboard cần mở, truy vấn logs/traces, events cần đối chiếu, bước giảm thiểu an toàn và điều kiện chuyển cấp. Một cảnh báo chỉ có giá trị khi người nhận biết việc gì cần làm tiếp theo.

## 8. Kiểm soát chất lượng và sức khỏe của pipeline telemetry

Tín hiệu chỉ hữu ích nếu được phát ra, vận chuyển, lưu trữ và truy vấn đúng lúc. Cần theo dõi chính pipeline telemetry như một phần của vận hành dịch vụ:

- Tỷ lệ metric scrape hoặc export thành công, số target mất dữ liệu và độ trễ cập nhật.
- Số lượng log bị loại bỏ, lỗi gửi, hàng đợi exporter và độ trễ từ lúc ghi đến lúc truy vấn được.
- Số lượng trace nhận được, tỷ lệ lấy mẫu, lỗi export và số span bị loại do giới hạn tài nguyên.
- Số event đến trễ, trùng lặp, sai schema hoặc không xác định được nguồn.
- Tình trạng đồng bộ thời gian của các node và dịch vụ.

Đặt cảnh báo cho các lỗi telemetry có thể làm mất khả năng phát hiện. Ví dụ, một dịch vụ không có metric mới trong khi vẫn có lưu lượng cần được nhận biết; một collector đầy hàng đợi cần được xử lý trước khi logs và traces bị mất; một event rollout không có thời gian hoặc service owner hợp lệ cần bị phát hiện ở khâu kiểm tra schema.

Sampling, filtering và retention phải được thiết kế theo mục đích. Không lấy mẫu logs hoặc traces một cách tùy tiện nếu điều đó làm mất toàn bộ bản ghi lỗi hiếm. Có thể ưu tiên giữ lỗi, trace chậm hoặc các loại sự kiện có giá trị cao. Dù vậy, metric tổng hợp vẫn cần đủ đại diện để đánh giá SLO ngay cả khi chỉ lưu một phần chi tiết logs và traces.

## 9. Kiểm thử đường đi từ tín hiệu đến người trực

Trước khi đưa cảnh báo vào production, kiểm thử cả nội dung dữ liệu và luồng phản ứng:

1. **Kiểm tra instrumentation:** tạo một request thành công, một request lỗi và một request chậm; xác nhận metrics tăng đúng, logs có cấu trúc và trace có đủ span cần thiết.
2. **Kiểm tra tương quan:** lấy một trace ID và xác nhận có thể tìm được logs liên quan; kiểm tra service, environment, version và thời gian nhất quán giữa các backend.
3. **Kiểm tra events:** phát một event triển khai hoặc thay đổi cấu hình mẫu; xác nhận dashboard thể hiện đúng thời điểm và không phát cảnh báo trùng khi event được gửi lại.
4. **Kiểm tra điều kiện cảnh báo:** phát dữ liệu vượt ngưỡng trong khoảng thời gian đủ dài, sau đó trả về bình thường; xác nhận cảnh báo mở và đóng theo điều kiện đã định nghĩa.
5. **Kiểm tra thiếu dữ liệu:** dừng hoặc làm lỗi exporter trong môi trường thử nghiệm; xác nhận hệ thống phát hiện vấn đề telemetry thay vì diễn giải im lặng là khỏe mạnh.
6. **Kiểm tra grouping, inhibition và routing:** tạo một nhóm cảnh báo liên quan, xác nhận thông báo được gộp đúng, cảnh báo phụ chỉ bị inhibit trong phạm vi dự kiến và đội trực nhận đúng mức độ.
7. **Diễn tập runbook:** để người trực khác người viết cảnh báo thực hiện các bước xác nhận tác động, mở dashboard, tìm trace/log, đối chiếu event và xác nhận phục hồi.

Sau diễn tập, ghi nhận tín hiệu nào thiếu, trường nào không thống nhất, truy vấn nào quá chậm, liên kết nào không truy cập được và hành động nào chưa rõ. Điều chỉnh instrumentation, schema, ngưỡng hoặc runbook rồi kiểm thử lại phần bị ảnh hưởng.

## 10. Mẫu thiết kế tín hiệu cho một yêu cầu phát hiện

Có thể dùng mẫu dưới đây khi thiết kế telemetry cho một hành trình hoặc dịch vụ:

```text
Hành trình/tác động người dùng:
SLI và mục tiêu SLO:
Metrics cần có:
  - Tên, loại metric, đơn vị:
  - Labels có cardinality thấp:
  - Cửa sổ và phép tính:
Logs cần có:
  - Event name, severity, error type:
  - Resource attributes:
  - Trace ID / Span ID:
  - Trường nhạy cảm cần loại bỏ:
Traces cần có:
  - Ranh giới span và quan hệ cha-con:
  - Context propagation:
  - Thuộc tính và chính sách sampling:
Events cần có:
  - Event type, source, subject, timestamp:
  - Quy tắc chống trùng và xử lý event trễ:
Điều kiện cảnh báo và mức độ:
Grouping, inhibition và routing:
Dashboard, truy vấn và runbook:
Kịch bản kiểm thử tín hiệu và đường truyền:
Chủ sở hữu và ngày xem xét lại:
```

Khi hoàn tất thiết kế, hãy xác nhận metrics đo đúng tác động và có thể đánh giá SLO; logs đủ chi tiết để hiểu một lần xảy ra; traces nối được các bước qua dịch vụ; events cung cấp dòng thời gian đáng tin cậy; và tất cả đều có thuộc tính chung để liên kết. Cảnh báo nên dựa trên điều kiện ổn định, có mức độ và người sở hữu rõ ràng, còn logs, traces và events giúp người trực điều tra, giảm thiểu và xác nhận phục hồi. Đó là cách biến telemetry thành năng lực phát hiện và phản ứng có thể hành động.
