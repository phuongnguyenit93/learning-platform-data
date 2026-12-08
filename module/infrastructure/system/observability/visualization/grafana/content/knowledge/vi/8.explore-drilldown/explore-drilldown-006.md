# Chuyển từ truy vấn khám phá sang panel phục vụ theo dõi lâu dài

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **truy vấn khám phá trong Grafana Explore** với **truy vấn được duy trì trong dashboard panel**.
- Chọn truy vấn có giá trị theo dõi lâu dài, chuẩn hóa data source, phạm vi, cửa sổ thời gian, nhãn, biến và đơn vị trước khi đưa lên dashboard.
- Thực hiện quy trình đưa truy vấn từ Explore sang panel mới hoặc panel có sẵn; kiểm tra xem kết quả có giữ đúng ý nghĩa sau khi chuyển.
- Thiết kế điểm chuyển tiếp từ metrics sang logs và traces thay vì cố đưa mọi dữ liệu điều tra vào một biểu đồ.
- Kiểm tra hiệu năng, quyền, tính nhất quán, cảnh báo và vòng đời thay đổi của panel được sử dụng hằng ngày.

## 1. Explore và dashboard phục vụ hai mục đích khác nhau

Grafana giúp trực quan hóa dữ liệu quan sát từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Trong đó, **Explore** phù hợp để đặt giả thuyết và thử nhiều truy vấn khi chưa biết chính xác nguyên nhân của sự cố. **Dashboard panel** phù hợp để theo dõi lặp lại một câu hỏi vận hành đã được xác định.

| Khía cạnh | Truy vấn trong Explore | Truy vấn trong dashboard panel |
| --- | --- | --- |
| **Mục tiêu** | Khám phá dữ liệu, kiểm chứng giả thuyết | Theo dõi tín hiệu quan trọng một cách lặp lại |
| **Vòng đời** | Có thể thay đổi liên tục trong một phiên điều tra | Cần ổn định, có người phụ trách và được bảo trì |
| **Bộ lọc** | Thường rất cụ thể: một instance, request ID hoặc khoảng thời gian sự cố | Dùng variables và nhãn ổn định để tái sử dụng |
| **Thời gian** | Chọn khoảng tuyệt đối quanh sự cố | Thường dùng khung tương đối của dashboard, có thể có override rõ ràng |
| **Hiển thị** | Ưu tiên xem dữ liệu chi tiết và sửa query nhanh | Có tiêu đề, đơn vị, legend, ngưỡng và bố cục nhất quán |
| **Quyền và chia sẻ** | Người điều tra cần quyền query ở data source | Người xem dashboard cần quyền phù hợp với panel và liên kết |
| **Hiệu năng** | Một truy vấn thử nghiệm có thể tốn chi phí trong phạm vi kiểm soát | Truy vấn chạy lặp lại khi nhiều người mở hoặc dashboard refresh |

Ví dụ: trong một sự cố checkout, người trực thử truy vấn log chứa chuỗi `timeout` và lọc vào một pod. Truy vấn ấy rất hữu ích trong thời điểm điều tra, nhưng một panel gắn cứng pod vừa bị thay thế hoặc timestamp ngày xảy ra sự cố sẽ nhanh chóng mất giá trị. Điều cần duy trì có thể là **tỷ lệ HTTP 5xx của checkout theo endpoint**, kèm liên kết tới Explore để tìm logs và traces cụ thể khi bất thường tái diễn.

**Nguyên tắc:** Chuyển truy vấn thành panel là **chuẩn hóa một câu hỏi đã được chứng minh là hữu ích**, không đơn thuần chép lại một câu lệnh.

## 2. Xác định xem truy vấn có đáng trở thành panel hay không

Trước khi lưu, hãy trả lời sáu câu hỏi:

1. **Câu hỏi vận hành là gì?** Ví dụ: “Endpoint nào của checkout đang phát sinh HTTP 5xx và từ lúc nào?”
2. **Người dùng cần xem lại thường xuyên không?** Ví dụ: người trực on-call cần theo dõi mọi ca trực; một trace ID riêng lẻ thường không cần panel cố định.
3. **Tín hiệu có định nghĩa ổn định không?** Metric, nhãn và đơn vị đã được thống nhất giữa các phiên bản ứng dụng?
4. **Có đủ dữ liệu để giải thích không?** Truy vấn có dễ gây nhầm giữa `No data` và 0, hay phần trăm và số lỗi tuyệt đối?
5. **Chi phí truy vấn có hợp lý khi chạy lặp lại không?** Một truy vấn quét nhiều tháng log không nên mặc định refresh mỗi vài giây.
6. **Có thể đào sâu tiếp không?** Người dùng có mở được Explore, logs hoặc trace liên quan với cùng thời gian và môi trường?

Phân loại một số truy vấn:

| Truy vấn khám phá | Nên đưa lên dashboard? | Hướng xử lý |
| --- | --- | --- |
| HTTP 5xx requests/s theo route | **Thường có** | Chuẩn hóa thời gian, labels, legend và variables |
| p95 latency của checkout | **Thường có** | Dùng metric histogram phù hợp, ghi percentile và đơn vị |
| Log chứa timeout của một request ID cụ thể | **Thường không** | Giữ làm đường điều tra trong Explore hoặc liên kết từ panel |
| Danh sách 100.000 dòng logs của một ngày | **Không nên là panel mặc định** | Thu hẹp dữ liệu; dùng link tới Explore theo nhu cầu |
| Trace ID của một giao dịch thất bại | **Không nên cố định** | Mở trong Tempo và chia sẻ liên kết điều tra phù hợp |
| Số dòng timeout theo service trong 5 phút | **Có thể** | Hiểu rằng đây là log lines, chưa chắc là số requests thất bại |
| Một truy vấn khó tái hiện, phụ thuộc pod đã bị hủy | **Chưa** | Thay bằng nhãn service/namespace ổn định nếu có thể |

Không có quy tắc “truy vấn nào cũng phải lưu thành panel”. Dashboard tốt thường chứa ít câu hỏi quan trọng và có đường đi rõ đến chi tiết.

## 3. Từ tín hiệu bất thường tới truy vấn khám phá có bằng chứng

Giả sử lúc **14:10**, dịch vụ checkout ở production phát sinh nhiều HTTP 5xx. Đội vận hành có:

- Prometheus thu thập metrics từ ứng dụng.
- Loki lưu logs.
- Tempo lưu traces.
- Grafana đã cấu hình các data source `metrics-prod`, `logs-prod` và `traces-prod`.

Các UID và tên metric trong bài chỉ là **ví dụ minh họa**. Trong hệ thống thật, hãy kiểm tra tên metric, label, resource attribute và data source thực tế. Không mặc định instrumentation nào cũng xuất chính xác các tên này.

### 3.1. Bắt đầu bằng một truy vấn Prometheus trong Explore

Trong Explore, chọn đúng Prometheus data source và khoảng thời gian bao quanh 14:10:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Biểu thức tính **HTTP 5xx requests/second theo route**, dùng cửa sổ 5 phút. Nó không phải tỷ lệ lỗi phần trăm; không nên gắn tên panel “Error rate (%)” cho kết quả này.

Kiểm tra các vấn đề trước khi quyết định lưu:

1. Metric `http_requests_total` có tồn tại và là counter không?
2. Label `route` đã được chuẩn hóa thành tuyến như `/orders/{id}`, hay chứa ID riêng từng request?
3. Label `status` thực tế chứa HTTP code dưới dạng `500`, `502`... hay có tên khác như `status_code`?
4. Số chuỗi có phù hợp với mục đích so sánh route không?
5. Cửa sổ 5 phút có đủ mẫu và phản ánh điều cần quan sát không?
6. Kết quả có xuất hiện ở thời điểm có sự cố đã được xác nhận không?

Nếu chỉ cần xem một route để kiểm chứng, có thể thêm filter tạm thời. Tuy nhiên, **filter quá cụ thể cho một sự cố thường cần được gỡ hoặc biến thành variable trước khi chuyển lên dashboard**.

### 3.2. Dùng logs/traces kiểm chứng ý nghĩa chỉ số

Trong cùng khoảng thời gian, chọn Loki trong Explore:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

Một log message chứa “timeout” chỉ chứng minh đã có dòng log phù hợp; nó chưa khẳng định mọi HTTP 5xx do timeout. LogQL phụ thuộc nhãn stream thực tế và thông điệp được ghi. Dùng request ID hoặc trace ID (nếu có) để tìm ngữ cảnh.

Nếu có trace ID, mở trace tương ứng trong Tempo để xem spans. Ví dụ truy vấn tìm kiếm theo service:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Truy vấn tìm kiếm traces hữu ích khi điều tra, nhưng không tự trở thành time series phục vụ SLO hay cảnh báo. Nếu muốn metrics tổng hợp từ spans, cần nguồn span metrics/service graph metrics hoặc tính năng tương ứng **đã được cấu hình và lưu vào backend metrics**; không giả định Tempo mặc nhiên cung cấp tất cả các chuỗi ấy.

Sau khi đối chiếu, nếu HTTP 5xx/s theo route có khả năng chỉ ra vấn đề tái diễn, đó là ứng viên cho panel lâu dài. Logs và traces có thể là **đích drilldown** của panel thay vì dữ liệu cố định trên màn hình chính.

## 4. Chuẩn hóa truy vấn trước khi lưu

Chuyển truy vấn tạm thời thành truy vấn sử dụng lâu dài cần xem lại ít nhất **định danh nguồn**, **bộ lọc**, **thời gian**, **đơn vị** và **nhãn đầu ra**.

### 4.1. Chọn data source theo UID đúng môi trường

Trước khi lưu, đối chiếu:

| Thuộc tính | Ví dụ cần xác nhận |
| --- | --- |
| Data source type | `prometheus` |
| Data source UID | `metrics-prod` |
| Đích dữ liệu | Backend Prometheus production, không phải staging |
| Phạm vi metric | Dịch vụ checkout và labels đã định nghĩa |
| Vai trò truy cập | Người xem dashboard có quyền đọc kết quả liên quan |

Một panel trỏ UID sai có thể chạy truy vấn thành công nhưng vẽ dữ liệu của môi trường khác. **Tên panel “Production” không bảo đảm UID và endpoint thực sự trỏ tới production**.

### 4.2. Thay các giá trị cứng bằng variables có kiểm soát

Nếu dashboard dùng cho nhiều dịch vụ, có thể tạo variables như `environment`, `cluster`, `service`, `route`. Ví dụ với lựa chọn một service và một environment:

~~~promql
sum by (route) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Ở đây, `$service`, `$environment` là Grafana dashboard variables cần được tạo với giá trị hợp lệ; `$__rate_interval` là macro của Grafana cho Prometheus, được tính theo interval và scrape interval được cấu hình. Đây không phải cú pháp PromQL chạy trực tiếp trong Prometheus nếu chưa được Grafana nội suy.

Khi cho phép **multi-value** hoặc **All**, điều kiện exact match `=` có thể không còn phù hợp. Có thể dùng regex matcher và bộ định dạng regex do Grafana hỗ trợ:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Ví dụ trên cần được Grafana nội suy trước khi gửi tới Prometheus. Kiểm tra giá trị variable thực tế, cách escape và quyền truy cập dữ liệu; một lựa chọn **All** quá rộng có thể tạo nhiều series và làm chậm panel. Đừng dùng variable ở giao diện như biện pháp phân quyền thay cho chính sách ở backend.

### 4.3. Xác định cửa sổ tính toán và độ phân giải

Trong Explore, người điều tra có thể thử `rate(...[1m])` để thấy thay đổi nhanh. Khi đưa lên dashboard rộng 24 giờ, cửa sổ một phút có thể nhiễu hoặc thiếu mẫu nếu Prometheus scrape thưa. Với Prometheus, `$__rate_interval` thường được ưu tiên cho `rate`/`increase` trong dashboard để tránh cửa sổ quá ngắn; song cửa sổ này **có thể thay đổi theo độ phân giải**.

Phân biệt rõ:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Time range** | Dashboard đang xem bao lâu? | Last 1 hour |
| **Query step** | Các thời điểm đánh giá cách nhau bao lâu? | 30 giây |
| **Rate window** | Mỗi điểm tính trên lịch sử dài bao lâu? | 5 phút hoặc macro `$__rate_interval` |
| **Refresh** | Dashboard gửi lại truy vấn bao lâu một lần? | 30 giây |
| **Scrape interval** | Prometheus thu mẫu thô bao lâu một lần? | 15 giây |

Giảm query step không làm Prometheus tự thu thập thêm mẫu. Khi so sánh một biểu đồ từ Explore với panel mới, cần kiểm tra cả **step** và **cửa sổ rate**, bởi vì hai giá trị khác nhau có thể làm đồ thị nhìn khác dù truy vấn có vẻ giống nhau.

Đối với alert rules, thường cần định nghĩa rõ khung tính và chu kỳ đánh giá của cảnh báo thay vì dựa vào hành vi tự động khi panel đổi độ rộng.

### 4.4. Giữ nhãn đủ để phân biệt các series

Ở biểu thức `sum by (route)`, đầu ra có một chuỗi cho mỗi route, nhưng đã mất nhãn service, environment và instance. Điều đó hợp lý nếu dashboard chỉ quan sát một service ở một environment. Nếu người dùng có thể chọn nhiều service, cần cân nhắc `sum by (service, route)` để các đường không bị cộng lẫn.

Legend của panel có thể dùng:

~~~text
{{service}} · {{route}} · 5xx/s
~~~

Chỉ sử dụng `{{service}}` nếu nhãn này **còn trong kết quả sau phép tổng hợp**. Một query chỉ gộp theo route thì legend nên là `{{route}} · 5xx/s`, còn service/environment phải được nêu ở tiêu đề hoặc bộ lọc đang hiển thị.

Tránh gắn request ID hoặc user ID vào metric label để phân biệt từng request; điều đó tạo cardinality rất cao. Chi tiết từng request nên tra trong logs/traces.

### 4.5. Tránh những phép gộp đánh lừa

Giả sử muốn chuyển truy vấn sang **tỷ lệ lỗi (%) theo route**:

~~~promql
100 *
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Biểu thức minh họa có ý nghĩa khi metric và nhãn phản ánh đúng tổng và lỗi cùng scope. Nếu không có traffic, mẫu số 0 khiến tỷ lệ không có nghĩa. Nếu HTTP 5xx không có series riêng, kết quả có thể rỗng thay vì hiển thị 0. Trước khi triển khai panel phần trăm, cần xác định **chính sách xử lý No data và chia cho 0**; không tùy tiện biến mọi trường hợp thiếu dữ liệu thành 0% là hệ thống khỏe mạnh.

Nếu định nghĩa lỗi nghiệp vụ khác HTTP 5xx, hãy viết truy vấn theo định nghĩa SLI/SLO thực tế. Panel lâu dài cần có định nghĩa được đội vận hành thống nhất.

## 5. Chuyển từ Explore sang panel trong Grafana

Giao diện và vị trí các thao tác có thể thay đổi theo phiên bản Grafana, plugin và quyền người dùng. Một số phiên bản cung cấp thao tác tương tự **Add to dashboard** từ Explore; có phiên bản/nguồn mà người dùng cần tự tạo panel và sao chép truy vấn.

### Cách A — Dùng thao tác chuyển trực tiếp nếu có

1. Trong Explore, chọn đúng data source và chạy truy vấn đã được kiểm chứng.
2. Kiểm tra query ở dạng cuối cùng: không còn request ID, pod tạm hoặc thời gian hardcode không cần thiết.
3. Dùng **Add to dashboard** hoặc thao tác tương đương nếu giao diện cung cấp; chọn dashboard đích hoặc tạo dashboard mới theo quyền được cấp.
4. Mở trình chỉnh sửa panel và kiểm tra **data source, query, Ref ID, visualization, time range và query options** sau khi chuyển.
5. Đặt tiêu đề, đơn vị, legend, description và các liên kết điều tra.
6. Áp dụng và **Save dashboard** theo luồng của phiên bản đang dùng. Chuyển truy vấn vào trình chỉnh sửa panel chưa chắc đã lưu bền vững dashboard.
7. Mở dashboard ở chế độ xem thông thường và kiểm chứng kết quả với variables/time range thực tế.

### Cách B — Tạo panel thủ công khi không có nút chuyển

1. Mở dashboard phù hợp; thêm visualization/panel theo giao diện được cung cấp.
2. Chọn đúng data source UID như trong Explore.
3. Dán biểu thức truy vấn đã chuẩn hóa và thiết lập query options.
4. Chọn **Time series** nếu đầu ra là chuỗi thời gian; dùng **Stat**, **Table**, **Logs** hoặc kiểu khác nếu phù hợp câu hỏi và dữ liệu.
5. Kiểm tra các nhãn và giá trị đầu ra, thiết lập unit và legend.
6. Lưu panel/dashboard, sau đó so kết quả với Explore khi cả hai dùng cùng scope và cùng định nghĩa tính toán.

Không nên chỉ nhìn thông báo “đã thêm panel” và kết luận hoàn tất. **Thứ cần kiểm chứng là query sống trong dashboard đã lưu**, chứ không chỉ query trong một phiên chỉnh sửa.

### 5.1. Chọn loại panel theo kết quả

| Kết quả từ Explore | Gợi ý panel | Điều phải ghi rõ |
| --- | --- | --- |
| Requests/s, errors/s, p95 theo thời gian | Time series | Đơn vị, cửa sổ rate, labels, time range |
| Giá trị hiện tại/tóm tắt 5 phút | Stat | Phép reduce, khoảng thời gian, cách xử lý No data |
| Top routes có tổng số hoặc tỷ lệ lỗi | Bar chart/Table | Tiêu chí xếp hạng, mẫu số và top N |
| Dòng log cần đọc nhanh | Logs panel nếu được hỗ trợ | Bộ lọc, privacy, số dòng và time range |
| Trace ID của một yêu cầu | Explore/Tempo trace view | Liên kết đến trace, phạm vi và quyền |
| Kết quả nhiều queries đã nối bảng | Table + transformations | Khóa join, cột/đơn vị và phép biến đổi |

Nếu người trực thường xuyên cần log riêng của một request, hãy tạo **data link** hoặc đường mở Explore có ngữ cảnh phù hợp. Không cố đưa hàng nghìn dòng log vào trang tổng quan chỉ vì query đã có trong Explore.

## 6. Ví dụ hoàn chỉnh: từ PromQL điều tra thành panel tái sử dụng

### 6.1. Định nghĩa panel

| Thuộc tính | Thiết kế minh họa |
| --- | --- |
| **Tên panel** | Checkout – HTTP 5xx requests/s by route |
| **Câu hỏi** | Route nào phát sinh nhiều HTTP 5xx trên mỗi giây, tăng từ lúc nào? |
| **Data source** | Prometheus production, UID `metrics-prod` |
| **Visual** | Time series |
| **Variables** | `service`, `environment`; có thể thêm `cluster` nếu được instrument |
| **Unit** | requests/second |
| **Legend** | `{{service}} · {{route}} · 5xx/s` |
| **Time range** | Kế thừa dashboard; chọn khung thích hợp với người trực |
| **Refresh** | Phù hợp scrape interval và chi phí truy vấn |
| **Drilldown** | Explore Loki/Tempo theo cùng service, environment và time range |

### 6.2. Truy vấn để triển khai

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="$service",
      environment="$environment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Truy vấn minh họa này dự kiến variables chỉ chọn **một** giá trị. Nếu biến cho phép nhiều lựa chọn hoặc All, cần sửa matcher tương ứng và kiểm tra số series sau nội suy.

Trong ví dụ, route không được đưa vào filter vì mục đích panel là **so sánh route**. Khi cần khoanh vùng một route cụ thể, người xem có thể mở Explore từ panel, chọn series ấy rồi lọc tiếp.

### 6.3. Trích đoạn JSON giúp đọc tham chiếu

~~~json
{
  "title": "Checkout - HTTP 5xx requests/s by route",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service, route) (rate(http_requests_total{service=\"$service\",environment=\"$environment\",status=~\"5..\"}[$__rate_interval]))",
      "legendFormat": "{{service}} · {{route}} · 5xx/s"
    }
  ]
}
~~~

Đây là **trích đoạn mô tả những trường quan trọng**, không phải dashboard JSON hoàn chỉnh để import. `refId: A` là mã query trong panel; `datasource.uid` là định danh kết nối tới backend. Chúng không thay thế nhau. Khi dùng dashboard-as-code, nên xuất cấu trúc thực từ phiên bản Grafana đang triển khai và xác nhận UID tồn tại ở môi trường đích.

### 6.4. Điều cần kiểm tra sau khi thêm

- Có đúng các route mong đợi không, hay phát sinh hàng nghìn series từ URL chứa ID?
- Title ghi “5xx requests/s”, legend và unit có phản ánh cùng phép đo?
- Cửa sổ rate thay đổi ra sao khi xem 15 phút so với 24 giờ?
- Nếu `$service` chuyển từ checkout sang inventory, biểu đồ vẫn có nghĩa không?
- Nếu time range không có request, có hiển thị No data/0 rõ ràng và đúng định nghĩa?
- Người trực có quyền mở dashboard, data source và liên kết Explore hay không?

## 7. Chuyển truy vấn LogQL sang panel: thay đổi câu hỏi cho rõ

Trong Explore, người điều tra có thể dùng:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

Truy vấn này trả về **các dòng log phù hợp**. Nếu muốn theo dõi xu hướng dài hạn, một câu hỏi khác có thể là: *Mỗi 5 phút có bao nhiêu dòng log chứa timeout?* Khi đó dùng LogQL metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="production"} |= "timeout" [5m]
  )
)
~~~

Gợi ý panel: **Checkout – số dòng log chứa timeout trong 5 phút**, dùng Time series nếu muốn thấy diễn biến. Đây là **log lines/5-minute window**, không phải tỷ lệ HTTP timeout, không phải số yêu cầu lỗi nếu một yêu cầu có nhiều dòng log hoặc logging không đầy đủ.

Nếu muốn số **dòng log/giây**, cần chọn hàm/định nghĩa phù hợp như `rate` trong LogQL và đặt đơn vị rõ ràng; không gọi số dòng trong mỗi cửa sổ 5 phút là lines/s.

Khi chuyển thành panel, phải xem xét:

- Nhãn Loki có ổn định giữa các lần deploy và môi trường hay không?
- Truy vấn có đang quét log trên phạm vi quá rộng, gây chậm mỗi lần refresh?
- Time range mặc định, độ dài cửa sổ và số series có phù hợp không?
- Đường link có mở được những log lines gốc đã tạo ra đợt tăng số đếm không?
- Có nguy cơ hiển thị dữ liệu nhạy cảm trên dashboard chia sẻ rộng không?

Trong nhiều trường hợp chỉ nên đặt **metric đếm log** trên dashboard và giữ raw logs trong Explore để người trực lọc sâu khi cần.

## 8. Traces: từ bằng chứng đơn lẻ tới theo dõi có tính lặp

Trace ID là định danh của một yêu cầu/traces cụ thể. Nó rất giá trị để giải thích vì sao một request chậm, nhưng thường **không có ý nghĩa làm biến cố định trong một panel theo dõi lâu dài**.

Với Tempo, trong Explore có thể tìm theo:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Tùy khả năng plugin/Tempo, kết quả có thể hiển thị danh sách traces phù hợp và chi tiết spans. Để xây chỉ số theo thời gian về traffic, errors hoặc latency từ traces, cần xác nhận hạ tầng đã tạo các metrics có định nghĩa rõ, chẳng hạn span metrics qua thành phần metrics generator hoặc pipeline tương ứng, rồi truy vấn chúng qua backend metrics được cấu hình. Không chỉ sao chép một TraceQL search vào time series và mặc định sẽ có chuỗi SLI sử dụng được.

Một thiết kế lâu dài thực tế:

1. Panel Prometheus cho error rate và p95 latency.
2. Một đường mở Explore Loki với service, environment và time range.
3. Từ log có trace ID, mở trace tương ứng trong Tempo nếu có derived field hoặc data link phù hợp.
4. Nếu có exemplars/trace correlation trong metrics, dùng liên kết để mở một trace mẫu; không giả định mọi điểm metric đều có exemplar.

Các liên kết cần được kiểm tra theo UID nguồn đích, quyền, time range, tenant và ID tương quan. Một link chỉ đưa đến trang Tempo nhưng không chỉ đúng trace **chưa hoàn thành mục tiêu drilldown**.

## 9. Bố cục, ngưỡng và transformations sau khi chuyển

### 9.1. Sắp xếp panel để hỗ trợ quyết định

Nếu dashboard đã có requests/s, p95, tỷ lệ lỗi và tài nguyên, hãy đặt panel mới ở vị trí giúp người trực so sánh. Ví dụ, đặt **5xx/s theo route** bên dưới phần tổng quan RED (rate, errors, duration), không đặt cạnh một panel không liên quan chỉ vì còn chỗ trống.

Mỗi panel cần có:

- Tiêu đề cụ thể, có đối tượng và đơn vị.
- Legend phân biệt các series sau `sum by` hoặc phép tổng hợp tương tự.
- Thang đơn vị đúng, không nhân 100 hai lần.
- No data/Null handling được hiểu đúng; dữ liệu rỗng không mặc nhiên là 0.
- Mốc thời gian/annotations nếu cần đối chiếu deploy.
- Link tới Explore hoặc dashboard chi tiết nếu người trực phải tiếp tục điều tra.

### 9.2. Transformations phải giữ ngữ nghĩa dữ liệu

Khi chuyển nhiều query từ Explore sang một Table panel, có thể cần Join, Organize fields hoặc những transformations được hỗ trợ. Ví dụ ghép **requests/s** và **HTTP 5xx/s** theo route để tính phần trăm. Nếu hai truy vấn có tập nhãn hoặc độ hạt thời gian khác nhau, phép join có thể tạo giá trị không chính xác.

Trước khi lưu:

1. Đối chiếu khóa join thực sự, ví dụ service + route + time nếu cần.
2. Kiểm tra mẫu số khi tính tỷ lệ.
3. Đặt tên các cột sau biến đổi: Requests/s, HTTP 5xx/s, Error rate (%).
4. Kiểm tra khi dữ liệu chỉ tồn tại ở một query hoặc không có series lỗi.
5. Xem transformations có tạo thêm tải khi dữ liệu hoặc số series tăng không.

**Đặt tên trường đẹp hơn không sửa được một phép tính sai.**

### 9.3. Ngưỡng trong panel và alert rule

Panel có thể dùng thresholds để biểu diễn mức độ bất thường nhưng **threshold màu không tự trở thành cảnh báo chủ động**. Nếu chỉ số cần alert, hãy thiết kế alert rule riêng hoặc qua cơ chế được Grafana hỗ trợ, xác định:

- Nguồn dữ liệu/UID và câu truy vấn ổn định.
- Chu kỳ đánh giá và cửa sổ thời gian cụ thể.
- Điều kiện ngưỡng liên quan SLI/SLO hoặc mức tác động.
- Xử lý No data và query execution error.
- Routing thông báo, người phụ trách và kiểm tra alert theo chính sách vận hành.

Alert không nhất thiết dùng y hệt câu query có macro nội suy theo độ rộng panel; biểu thức cảnh báo cần có định nghĩa thời gian và kết quả phù hợp với cơ chế evaluate của alerting.

## 10. Kiểm chứng panel khi vận hành dài hạn

Một truy vấn qua được Explore trong một phút chưa bảo đảm nó phù hợp để hàng chục người dùng mở và refresh trong nhiều tuần. Sau khi lưu, kiểm tra theo các nhóm sau:

| Nhóm | Câu hỏi kiểm chứng | Dấu hiệu đạt |
| --- | --- | --- |
| **Nguồn** | Data source UID có đúng môi trường không? | Panel dùng đúng UID/backend và quyền |
| **Ý nghĩa** | Query có đúng định nghĩa SLI/metric không? | Tên, đơn vị, labels và phép tính thống nhất |
| **Phạm vi** | Variables và filter có đúng nhiều lựa chọn không? | Không gộp nhầm service, cluster hoặc tenant |
| **Thời gian** | 15 phút, 1 giờ, 24 giờ có còn hợp lý không? | Time range/step/rate window được hiểu rõ |
| **No data** | Mất telemetry và thực sự bằng 0 có bị nhầm không? | Không tô xanh tình huống thiếu dữ liệu |
| **Hiệu năng** | Query có quá nhiều series hoặc quét log rộng không? | Thời gian và tải chấp nhận được theo nhu cầu |
| **Drilldown** | Từ panel có tới đúng log/trace không? | Giữ service, environment, time range và ID nếu có |
| **Quyền** | Người dùng vận hành có mở được panel và đích link không? | Không cần tài khoản admin cho thao tác bình thường |
| **Duy trì** | Ai chịu trách nhiệm và kiểm soát thay đổi? | Có owner, mô tả và quy trình cập nhật |

### 10.1. Kiểm chứng bằng Query inspector

Nếu kết quả panel khác Explore, có thể mở **Query inspector** của panel (vị trí giao diện phụ thuộc phiên bản) để xem request, response hoặc các thống kê mà plugin cung cấp. Đối chiếu:

- Query sau khi Grafana nội suy variables và macros.
- Data source và UID được sử dụng.
- From/to, step, interval và cửa sổ tính toán.
- Số series, nhãn và lượng dữ liệu trả về.
- Lỗi từ backend, timeout hoặc giới hạn kết quả.

Chỉ so hai biểu đồ khi **cùng định nghĩa, cùng data source, cùng filter và cùng khoảng thời gian**. Một panel rộng và một cửa sổ Explore hẹp có thể khác step hoặc `$__rate_interval`; khác biệt lúc đó chưa chắc là lỗi Grafana.

### 10.2. Kiểm tra độ bền của bộ lọc

Một panel có vẻ hoạt động khi `service=checkout` nhưng có thể gặp vấn đề nếu:

- Người dùng chọn nhiều service và legend không giữ nhãn service.
- Variable All mở ra hàng chục nghìn series.
- Một phiên bản mới đổi label `route` thành `http_route`.
- Một endpoint xuất URL chứa ID, tạo cardinality lớn.
- Bộ lọc cứng `environment="production"` nhưng dashboard chia sẻ cho staging.
- Không có metrics hoặc số request trong khoảng quan sát.

Hãy chủ động thử một lựa chọn khác, một khoảng khác và tình huống không có dữ liệu. Panel theo dõi lâu dài cần có hành vi dễ hiểu trong cả điều kiện bình thường và điều kiện lỗi.

## 11. Lưu trữ, chia sẻ và duy trì dashboard

Sau khi tạo panel:

**Đặt owner và mô tả.** Ghi metric/định nghĩa, unit, source, chiều lọc quan trọng, cửa sổ và mục đích sử dụng. Mô tả nên đủ để người trực mới không cần hỏi người đã viết query.

**Phân quyền đúng.** Người xem dashboard cần quyền Grafana và backend tương ứng. Không cho rằng quyền xem dashboard đồng nghĩa quyền truy vấn mọi data source. Một panel logs có thể hiển thị thông tin nhạy cảm, nên quyền dashboard/folder và việc kiểm soát dữ liệu backend cần được cân nhắc.

**Quản lý thay đổi.** Nếu dashboard được provision từ file/triển khai tự động, cần sửa cấu hình gốc trong quy trình được phép; chỉnh sửa trực tiếp trên UI có thể bị cấu hình từ hệ thống quản lý ghi đè. Với dashboard khác, dùng version history hoặc quy ước review được đội hỗ trợ.

**Giữ UID ổn định.** Dashboard JSON thường tham chiếu UID của data source. Khi chuyển môi trường, cần bảo đảm UID tương ứng với backend có cùng ý nghĩa; cùng tên hiển thị không đủ.

**Rà soát định kỳ.** Khi instrumentation, naming labels, backend hoặc SLO thay đổi, panel và link phải được kiểm tra lại. Dashboard mất dữ liệu sau một lần triển khai cần được xử lý như sự cố observability, không lặng lẽ để panel rỗng.

## 12. Kịch bản thực hành: đưa một truy vấn lên dashboard

**Bối cảnh:** Lab có dashboard checkout, Prometheus cung cấp counter HTTP requests, Loki có logs và Tempo có traces. Mục tiêu là tạo panel giúp người trực nhận biết sự tăng HTTP 5xx theo route rồi tìm chi tiết khi có sự cố.

### Phần A — Khám phá

1. Mở Explore, chọn data source metrics đúng môi trường.
2. Thử query HTTP 5xx/s theo route với cửa sổ 5 phút và time range có request thật.
3. Xem nhãn và số series; điều chỉnh bộ lọc nếu có quá nhiều route hoặc nhãn không đúng.
4. Mở Loki cùng thời gian để tìm một log liên quan; nếu có trace ID, mở trong Tempo.
5. Ghi lại câu hỏi panel phải trả lời và lý do chỉ số này cần theo dõi lặp lại.

### Phần B — Chuẩn hóa và tạo panel

6. Tạo `service` và `environment` variables nếu dashboard cho phép người dùng thay phạm vi. Chọn single-value hay multi-value có chủ đích.
7. Chuyển truy vấn từ Explore sang panel bằng thao tác phù hợp của phiên bản, hoặc tạo panel thủ công.
8. Dùng Time series; đặt title, unit, legend và mô tả cửa sổ tính toán.
9. Đối chiếu query đã nội suy trong panel với Explore bằng cùng data source và time range.
10. Tạo link tới Explore Loki/Tempo nếu cấu hình liên kết và quyền cho phép; giữ đúng ngữ cảnh.
11. Save dashboard; mở lại trong chế độ xem thông thường để xác nhận thay đổi đã lưu.

### Phần C — Kiểm tra như người vận hành

12. Chọn Last 15 minutes rồi Last 24 hours, giải thích khác biệt độ phân giải.
13. Thử service thứ hai hoặc variable All (nếu có) và xem legend có còn rõ nghĩa không.
14. Thử một khoảng không có dữ liệu; xác nhận không bị hiểu thành “không có lỗi”.
15. Kiểm tra bằng tài khoản/role được cấp cho người trực, bao gồm khả năng mở links.
16. Ghi thông tin owner, source UID, query, đơn vị, kiểm tra hiệu năng và phần nào chưa được xác nhận.

### Bảng đánh giá bài làm

| Tiêu chí | Cách tự đánh giá |
| --- | --- |
| **Đúng ý nghĩa** | Panel ghi rõ HTTP 5xx/s; không gọi nhầm là error percentage |
| **Đúng dữ liệu** | UID, metric, labels, scope và thời gian đã đối chiếu |
| **Dùng lại được** | Không gắn cứng pod/trace ID/timestamp của một sự cố |
| **Đọc được** | Title, legend, unit, No data nhất quán |
| **Có đường điều tra** | Mở được logs/traces liên quan khi dữ liệu và quyền hỗ trợ |
| **Có thể duy trì** | Dashboard đã save, truy vấn hợp lý, owner và mô tả rõ |

Nếu chưa có backend thực tế, vẫn có thể thiết kế query và panel mẫu, nhưng phải phân biệt **thiết kế** với **kiểm chứng đã chạy**. Đừng tuyên bố hoàn tất kiểm tra dữ liệu, quyền hoặc drilldown khi chưa có bằng chứng.

## 13. Những lỗi thường gặp khi chuyển Explore sang panel

| Sai lầm | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Chép nguyên query có pod ID, trace ID hoặc timestamp cứng | Panel chỉ hữu ích trong một sự cố cũ | Dùng nhãn ổn định, variables và dashboard time range |
| Quên data source UID | Panel lấy staging thay vì production | Đối chiếu UID và backend trước khi lưu |
| Chỉ đưa kết quả metric thử vào dashboard mà không chuẩn hóa phép tính | Tên panel sai đơn vị hoặc khoảng tính | Ghi rõ requests/s, %, p95, window và nhóm labels |
| `sum by (route)` nhưng legend dùng `{{service}}` | Tên chuỗi thiếu/trùng | Giữ nhãn service khi cần hoặc sửa legend |
| Coi `No data` là 0 lỗi | Có thể che lỗi telemetry hoặc thiếu series | Kiểm tra mẫu số, sample, query và chính sách hiển thị |
| Chép query quét logs rộng với refresh nhanh | Dashboard chậm, backend tốn tài nguyên | Đặt mục tiêu đếm log rõ, giới hạn phạm vi, dùng Explore cho raw logs |
| Cố định một trace ID trong panel | Hết giá trị khi request thay đổi | Sử dụng links và Tempo Explore cho trace cụ thể |
| Đặt threshold màu nhưng tưởng đã có cảnh báo | Không nhận thông báo chủ động khi lỗi | Thiết kế alert rule độc lập với điều kiện phù hợp |
| Không kiểm tra multi-value variables | Series bị gộp hoặc query không hợp lệ | Dùng đúng matcher, giữ labels và thử các giá trị |
| Chỉ Apply mà không Save dashboard | Thay đổi không tồn tại sau khi mở lại | Lưu dashboard và xác nhận trạng thái sau reload |
| Sửa dashboard provisioned trực tiếp | Thay đổi có thể bị ghi đè | Cập nhật nguồn cấu hình theo quy trình quản lý |
| Link logs/traces mất thời gian hoặc environment | Không tìm thấy dữ liệu liên quan | Giữ time range, service, tenant và ID khi chuyển |

## 14. Ghi nhớ

**Explore là nơi kiểm chứng giả thuyết; dashboard panel là một câu hỏi đã được chuẩn hóa để xem lại nhiều lần.** Một truy vấn nên được chuyển lên panel khi mục tiêu theo dõi rõ ràng, dữ liệu và đơn vị đáng tin cậy, bộ lọc có thể tái sử dụng, chi phí phù hợp và có cách đi sâu tới logs/traces.

Quy trình cần nhớ là **khám phá → kiểm chứng → chuẩn hóa query → chọn visualization → thêm vào dashboard → lưu → kiểm tra lại → duy trì**. Không phải mọi truy vấn Explore đều cần một panel cố định. Các điều tra bằng LogQL và TraceQL có thể kết thúc ở một đường drilldown; panel lâu dài chỉ giữ những tín hiệu giúp người trực nhận diện sớm và quyết định đúng khi sự cố quay lại.
