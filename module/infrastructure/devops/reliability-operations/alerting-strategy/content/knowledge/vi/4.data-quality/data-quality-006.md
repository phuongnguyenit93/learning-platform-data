# Kiểm soát thay đổi tên chỉ số, nhãn và đơn vị đo

Trong **DEVOPS_ALERTING_STRATEGY**, dữ liệu đo lường là hợp đồng giữa ứng dụng phát ra tín hiệu và các hệ thống sử dụng tín hiệu đó để quan sát, đánh giá SLO và đánh thức đội trực. Một thay đổi nhỏ như đổi tên metric, đổi label hoặc chuyển đơn vị từ mili giây sang giây có thể làm dashboard trống, truy vấn trả về kết quả sai, cảnh báo ngừng kích hoạt hoặc định tuyến sự cố tới sai đội.

Vì vậy, tên chỉ số, kiểu dữ liệu, ý nghĩa, đơn vị đo và tập nhãn cần được quản lý như một giao diện có người sử dụng. Mọi thay đổi phải có chủ sở hữu, đánh giá tương thích, kế hoạch chuyển đổi và cách xác minh sau triển khai. Nguyên tắc quan trọng nhất là **không thay đổi ý nghĩa của chuỗi thời gian hiện có trong khi vẫn giữ nguyên tên và cấu trúc khiến người tiêu thụ hiểu rằng dữ liệu vẫn như cũ**.

## 1. Metric là một hợp đồng dữ liệu

Với Prometheus, một chuỗi thời gian được xác định bởi tên metric cùng toàn bộ tập cặp label và giá trị tương ứng. Ví dụ:

```text
http_requests_total{
  service="checkout",
  environment="production",
  method="POST",
  status="500"
}
```

Tên `http_requests_total` mô tả số lượng yêu cầu tích lũy; các label chia số liệu theo dịch vụ, môi trường, phương thức và mã trạng thái. Hệ thống cảnh báo có thể tính tỷ lệ lỗi bằng cách tổng hợp các chuỗi này. Dashboard, recording rule, SLO, bộ lọc, hệ thống lưu trữ dài hạn và công cụ phân tích cũng có thể phụ thuộc vào cùng hợp đồng.

Một định nghĩa metric nên ghi lại ít nhất:

- **Tên và ý nghĩa:** đại lượng được đo, phạm vi đo và sự kiện nào làm giá trị thay đổi.
- **Kiểu:** counter, gauge, histogram hoặc summary; với counter cần làm rõ đây là giá trị tích lũy và cách xử lý reset.
- **Đơn vị:** giây, byte, số yêu cầu, tỷ lệ hoặc đơn vị phù hợp khác; nêu rõ đơn vị của bucket nếu là histogram.
- **Labels:** tên label, ý nghĩa, tập giá trị hợp lệ và giới hạn cardinality dự kiến.
- **Chủ sở hữu và người tiêu thụ:** đội phát metric, dashboard, alert rule, recording rule, SLO và hệ thống tích hợp đang sử dụng nó.
- **Cam kết vận hành:** mức độ quan trọng, hành vi khi thiếu dữ liệu và quy trình thông báo thay đổi.

Tên metric và label nên mô tả khái niệm ổn định, không mã hóa chi tiết triển khai nhất thời. Nếu ứng dụng đổi thư viện hoặc cách tổ chức mã nguồn nhưng ý nghĩa đo lường không đổi, thường không cần đổi hợp đồng metric.

## 2. Kiểm soát thay đổi tên metric

Tên metric thường xuất hiện trực tiếp trong PromQL, recording rule, dashboard, cảnh báo và tài liệu runbook. Đổi tên metric làm các truy vấn tham chiếu tên cũ không còn tìm thấy chuỗi mới. Dữ liệu lịch sử dưới tên cũ vẫn tồn tại, nhưng nó không tự động trở thành dữ liệu của tên mới.

### Những trường hợp có thể cần đổi tên

- Ý nghĩa đại lượng đã thay đổi đáng kể, ví dụ trước đây đo số lần thử gửi còn nay đo số lần gửi thành công.
- Phạm vi sự kiện thay đổi, ví dụ từ số yêu cầu được nhận sang số yêu cầu hoàn tất.
- Đơn vị thay đổi và việc giữ tên cũ sẽ khiến dữ liệu lịch sử và dữ liệu mới không thể so sánh an toàn.
- Kiểu metric hoặc ngữ nghĩa counter/gauge thay đổi theo cách khiến truy vấn hiện tại diễn giải sai.
- Tên cũ không còn thể hiện đúng đại lượng hoặc vi phạm quy ước đặt tên đã thống nhất.

Nếu chỉ sửa lỗi chính tả nhưng tên cũ đã được nhiều hệ thống sử dụng, vẫn cần xử lý như một thay đổi giao diện. Đừng giả định rằng tên metric chỉ là chi tiết nội bộ của mã nguồn.

### Quy ước đặt tên

Chọn tên nhất quán, dễ tìm kiếm và nêu rõ đại lượng. Với Prometheus, tên thường dùng chữ thường, dấu gạch dưới để phân tách từ và hậu tố đơn vị cho các đại lượng vật lý, chẳng hạn:

| Đại lượng | Tên gợi ý | Ý nghĩa |
|---|---|---|
| Thời gian xử lý | `request_duration_seconds` | Thời lượng tính bằng giây |
| Dung lượng bộ nhớ | `process_memory_bytes` | Dung lượng tính bằng byte |
| Tổng số yêu cầu | `http_requests_total` | Counter tích lũy số yêu cầu |
| Số kết nối hiện tại | `database_connections` | Gauge biểu diễn số kết nối tại thời điểm đo |
| Số sự kiện trong hàng đợi | `queue_messages` | Gauge nếu biểu diễn số lượng hiện có |

Tên cần phản ánh đúng bản chất. Ví dụ, một giá trị đang là số yêu cầu mỗi giây không nên được đặt tên như một tổng counter; tốc độ thường được tính từ counter bằng `rate()` hoặc `irate()` trong truy vấn. Không đổi tên chỉ để thêm tên đội hoặc tên máy chủ vì những chiều phân tích đó thuộc label.

### Không tái sử dụng tên cũ cho ý nghĩa mới

Giả sử `request_duration_seconds` trước đây đo thời gian từ lúc nhận request đến lúc gửi response, nhưng sau thay đổi lại chỉ đo thời gian xử lý bên trong ứng dụng. Dù cả hai đều tính bằng giây, hai đại lượng không còn cùng ý nghĩa. Giữ nguyên tên có thể khiến biểu đồ xu hướng và SLO trông liên tục trong khi định nghĩa đã đổi.

Hãy tạo metric có tên mô tả đúng đại lượng mới, cập nhật hợp đồng và chuyển người tiêu thụ sang tên mới. Lịch sử của hai metric chỉ nên được so sánh khi đã xác nhận chúng đo cùng một khái niệm hoặc đã có phương pháp quy đổi đáng tin cậy.

## 3. Kiểm soát thay đổi label

Label giúp chia nhỏ dữ liệu theo các chiều có ý nghĩa. Ví dụ `service`, `environment`, `region`, `method` và `status_code` thường hữu ích nếu tập giá trị được kiểm soát. Tuy nhiên, mỗi tổ hợp label tạo ra một chuỗi thời gian riêng. Số chuỗi tăng nhanh có thể làm tăng chi phí lưu trữ, truy vấn và vận hành.

### Thêm, xóa hoặc đổi tên label

| Thay đổi | Tác động có thể xảy ra | Cách xử lý |
|---|---|---|
| Thêm label | Tạo thêm chuỗi thời gian theo chiều mới; có thể tăng cardinality và làm thay đổi kết quả tổng hợp | Kiểm tra tập giá trị, chi phí và mọi truy vấn có giả định về tập label |
| Xóa label | Các chiều phân tích biến mất; những chuỗi trước đây khác nhau có thể được tổng hợp chung trong truy vấn | Xác định người tiêu thụ còn cần chiều đó không; chuyển truy vấn và dashboard trước khi ngừng phát |
| Đổi tên label | Bộ lọc, phép nối và quy tắc nhóm theo tên cũ không còn khớp | Coi như thay đổi breaking; phát cả hai tên trong giai đoạn chuyển tiếp nếu cần |
| Đổi ý nghĩa label | Cùng tên nhưng giá trị mang nghĩa khác, làm sai phân tích lịch sử và định tuyến | Chuẩn hóa lại hợp đồng; dùng label mới hoặc metric mới khi ý nghĩa không còn tương thích |
| Đổi cách viết giá trị | Tạo nhóm chuỗi mới, ví dụ `prod` và `production` cùng tồn tại | Chuẩn hóa giá trị và xử lý truy vấn có thể gặp cả hai dạng |

Thêm label không phải lúc nào cũng làm truy vấn PromQL hỏng ngay: một selector không nhắc tới label mới vẫn có thể khớp. Tuy nhiên, phép tổng hợp, phép nối vector, recording rule và số nhóm cảnh báo có thể thay đổi. Ví dụ `sum by (service)` sẽ gộp các giá trị theo dịch vụ, trong khi một truy vấn giữ nguyên label mới có thể tạo ra nhiều chuỗi đầu ra hơn. Cần kiểm tra kết quả thực tế của từng truy vấn quan trọng.

### Giữ cardinality trong giới hạn

Cardinality của một metric là số tổ hợp label đang tạo ra chuỗi thời gian. Nếu có 10 vùng, 5 phương thức, 6 mã trạng thái và 1.000.000 giá trị `user_id`, tổ hợp tiềm năng có thể tăng rất lớn. Những label có giá trị không giới hạn hoặc thay đổi liên tục thường gây vấn đề:

- `user_id`, `session_id`, `request_id`, email hoặc mã giao dịch.
- URL đầy đủ chứa ID, query string hoặc dữ liệu người dùng.
- Nội dung lỗi tùy ý, stack trace hoặc tên file sinh động.
- Giá trị timestamp, số ngẫu nhiên hoặc chuỗi duy nhất cho mỗi request.

Thay vì dùng URL thô, hãy dùng route template như `/orders/{order_id}`. Thay vì lưu từng mã người dùng, hãy dùng một chiều phân loại có tập giá trị nhỏ nếu thực sự cần thiết. Với HTTP status, có thể chọn mã chuẩn hoặc nhóm như `2xx`, `4xx`, `5xx` tùy mục tiêu truy vấn. Không đưa dữ liệu cá nhân hoặc bí mật vào label.

Đối với label dùng trong cảnh báo, hãy ưu tiên các chiều ổn định có ích cho hành động: `service`, `team`, `environment`, `region` hoặc một nhóm nghiệp vụ được kiểm soát. Label có giá trị thay đổi theo từng request có thể tạo ra hàng nghìn cảnh báo riêng lẻ, phá vỡ grouping và làm người trực khó nhận ra một sự cố chung.

### Chuẩn hóa tên và giá trị label

Đặt quy ước thống nhất cho chữ hoa/thường, dấu phân tách, giá trị mặc định và cách biểu diễn trường không xác định. Ví dụ, chọn một giá trị chuẩn cho môi trường production thay vì để nhiều biến thể `prod`, `production`, `prd`. Không dùng lúc thì `status`, lúc thì `status_code` cho cùng một khái niệm trong các metric tương đương.

Không nên phát label rỗng, thiếu hoặc dùng một giá trị tùy tiện nếu hệ thống tiêu thụ phân biệt các trường hợp đó. Hãy quy định rõ cách biểu diễn `unknown`, `other` hoặc trường không áp dụng, đồng thời bảo đảm các giá trị này có ý nghĩa ổn định.

## 4. Kiểm soát đơn vị đo và kiểu dữ liệu

Đơn vị là một phần của ý nghĩa metric. Cùng một số `250` có thể là 250 mili giây, 250 giây, 250 byte hoặc 250 yêu cầu. Nếu thay đổi đơn vị mà không đổi tên hoặc không cập nhật toàn bộ người tiêu thụ, ngưỡng cảnh báo có thể sai hàng nghìn lần.

### Dùng đơn vị cơ sở nhất quán

Với metric thời gian, nên dùng giây; với dung lượng, nên dùng byte. Tên metric cần thể hiện đơn vị, ví dụ `request_duration_seconds` và `cache_size_bytes`. Chuyển đổi đơn vị trước khi phát metric hoặc tại một lớp đo lường được kiểm soát rõ ràng, rồi giữ một quy ước nhất quán trong toàn bộ hệ thống.

Ví dụ chuyển từ mili giây sang giây:

\[
250\text{ ms} = 0{,}25\text{ s}
\]

Nếu ngưỡng cảnh báo cũ là 300 ms thì ngưỡng tương đương theo giây là 0,3 giây. Không được chỉ đổi metric sang giây mà giữ nguyên điều kiện `> 300`; khi đó cảnh báo sẽ gần như không bao giờ kích hoạt.

### Không trộn đơn vị trong cùng một metric

Giả sử một phiên bản ứng dụng phát `request_duration_seconds` với giá trị tính bằng mili giây, còn phiên bản mới phát cùng tên với giá trị tính bằng giây. Trong thời gian rolling deployment, bộ thu có thể nhận cả hai loại giá trị và lưu chúng vào cùng một họ metric. Kết quả tổng hợp sẽ vô nghĩa vì chuỗi thời gian không còn cùng đơn vị.

Khi đơn vị thay đổi, cần đổi tên metric để biểu thị hợp đồng mới hoặc thực hiện chuyển đổi ở một lớp tương thích bảo đảm dữ liệu lưu trữ vẫn có cùng đơn vị. Không để hai phiên bản phát hai đơn vị khác nhau dưới cùng một tên trong lúc triển khai cuốn chiếu.

### Giữ đúng kiểu và ngữ nghĩa metric

- **Counter:** chỉ tăng hoặc reset về 0 khi tiến trình khởi động lại. Dùng `rate()` hoặc `increase()` để tính tốc độ hoặc mức tăng trong khoảng thời gian. Không biến counter thành gauge nhưng vẫn giữ tên và kỳ vọng truy vấn cũ.
- **Gauge:** có thể tăng hoặc giảm, ví dụ số kết nối đang mở hoặc độ dài hàng đợi hiện tại. Không áp dụng `rate()` một cách máy móc cho mọi gauge.
- **Histogram:** ghi nhận phân phối qua các bucket tích lũy, thường có các chuỗi `_bucket`, `_sum` và `_count`. Ranh giới bucket phải cùng đơn vị với đại lượng đo.
- **Summary:** cung cấp số đếm, tổng và các quantile được tính ở phía client; cách tổng hợp giữa nhiều instance khác với histogram.

Chuyển từ histogram sang summary, hoặc thay đổi ý nghĩa của counter/gauge, có thể làm truy vấn và SLO không còn hợp lệ. Hãy coi đây là thay đổi hợp đồng cần đánh giá và chuyển đổi có kiểm soát.

### Đổi đơn vị của histogram

Với histogram thời gian, tên như `request_duration_seconds` cho biết bucket được biểu diễn bằng giây. Nếu đổi sang mili giây, phải chuyển đổi tất cả ranh giới bucket, không chỉ đổi nhãn tên metric. Một bucket `le="0.5"` trước đây có thể nghĩa là 0,5 giây; nếu chỉ đổi cách ghi thành `le="500"` mà không đổi hợp đồng, các truy vấn tính phân vị sẽ thay đổi cách diễn giải.

Các truy vấn như `histogram_quantile()` phụ thuộc vào cấu trúc bucket và đơn vị. Sau khi thay đổi, hãy kiểm tra cả phân vị, tổng thời gian, số lượng quan sát và ngưỡng SLO tương ứng.

## 5. Đánh giá ảnh hưởng tới cảnh báo và định tuyến

Một thay đổi metric không dừng ở dashboard. Cần rà soát toàn bộ đường đi của dữ liệu tới người trực:

1. **Thu thập:** exporter, instrumentation, scrape target, pipeline OpenTelemetry hoặc bộ chuyển đổi có nhận đúng tên, kiểu và đơn vị mới không?
2. **Lưu trữ:** hệ thống time-series, remote write, federation và quy tắc relabel có giữ lại hoặc đổi tên label nào không?
3. **Truy vấn:** PromQL, recording rule, dashboard, SLI và phép tính error budget có tham chiếu metric hoặc label bị đổi không?
4. **Cảnh báo:** điều kiện kích hoạt, thời gian duy trì, nhãn đầu ra và annotations có còn chính xác không?
5. **Định tuyến:** label như `service`, `team`, `severity` hoặc `environment` có được giữ đúng để chọn receiver, grouping và inhibition không?
6. **Runbook và tích hợp:** liên kết dashboard, hướng dẫn xử lý, báo cáo và hệ thống bên ngoài có sử dụng tên cũ không?

Đặc biệt, label của alert có thể tham gia vào fingerprint, grouping và inhibition. Nếu đổi `team` thành `owner` nhưng Alertmanager route hoặc inhibition rule vẫn so khớp `team`, cảnh báo có thể đi vào receiver mặc định hoặc không còn bị ức chế như dự kiến. Nếu label định danh thay đổi, một cảnh báo đang hoạt động có thể được xem là một alert khác, làm phát sinh thông báo mới hoặc gây trùng lặp.

Phân biệt **label của metric** với **label của alert**. Metric label mô tả chuỗi thời gian; alert rule có thể tổng hợp hoặc ánh xạ chúng thành tập label của alert. Không phải mọi label trên metric đều nên được đưa nguyên vẹn vào alert. Hãy giữ các label cần thiết để xác định dịch vụ, môi trường, đội chịu trách nhiệm và phạm vi ảnh hưởng; tránh đưa các chiều cardinality cao vào alert.

## 6. Thực hiện thay đổi tương thích theo từng giai đoạn

Với thay đổi có thể làm hỏng người tiêu thụ, hãy triển khai theo giai đoạn để có thời gian so sánh và quay lui.

### Giai đoạn 1: Lập danh sách phụ thuộc

Tìm mọi nơi dùng metric, label hoặc đơn vị sắp thay đổi: mã ứng dụng, exporter, recording rule, alert rule, dashboard, SLO, route, inhibition, runbook và báo cáo. Xác định đội sở hữu từng nơi và người xác nhận kết quả.

### Giai đoạn 2: Định nghĩa hợp đồng mới

Ghi rõ tên, ý nghĩa, kiểu, đơn vị, label, tập giá trị và cardinality dự kiến. Nêu cụ thể điểm khác biệt so với hợp đồng cũ. Đối với thay đổi đơn vị hoặc ý nghĩa, xác định metric mới có thể so sánh với dữ liệu lịch sử ở mức nào.

### Giai đoạn 3: Phát song song nếu cần

Với metric đổi tên, ứng dụng có thể phát đồng thời tên cũ và tên mới trong thời gian chuyển tiếp, miễn là cả hai có cùng ý nghĩa và đơn vị tương ứng. Một recording rule tương thích cũng có thể cung cấp tên cũ từ dữ liệu mới nếu việc ánh xạ bảo toàn ngữ nghĩa và nhãn.

Ví dụ, trong giai đoạn chuyển từ `checkout_requests_total` sang `http_requests_total`, nếu hai metric đo đúng cùng tập sự kiện, có thể phát cả hai trong thời gian giới hạn. Truy vấn chuyển đổi cần tránh cộng cả hai metric vì sẽ đếm đôi:

```promql
# Truy vấn mới sau khi metric mới đã được xác minh
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu cần một biểu thức tương thích tạm thời, có thể dùng `or` để chọn chuỗi hiện có theo từng nhóm phù hợp; phải xác minh không có hai nguồn cùng xuất hiện cho cùng một nhóm và cùng khoảng thời gian. Không dùng phép cộng trực tiếp giữa metric cũ và mới khi chúng đại diện cho cùng sự kiện.

Phát song song không an toàn nếu hai phiên bản đang phát cùng tên metric nhưng khác đơn vị hoặc khác ý nghĩa. Trong trường hợp đó, cần tên metric riêng cho hợp đồng mới và chuyển đổi người tiêu thụ có kiểm soát.

### Giai đoạn 4: Chuyển người tiêu thụ và so sánh

Cập nhật recording rule, truy vấn cảnh báo, SLI, dashboard, route, inhibition và runbook. Trong thời gian chạy song song, so sánh số lượng, tốc độ, phân vị và kết quả cảnh báo giữa hai cách đo. Chênh lệch phải được giải thích bằng định nghĩa hoặc cách lấy mẫu, không chỉ được bỏ qua vì biểu đồ trông gần giống nhau.

### Giai đoạn 5: Ngừng hợp đồng cũ

Chỉ ngừng metric hoặc label cũ khi đã xác nhận không còn người tiêu thụ quan trọng phụ thuộc vào chúng, cảnh báo mới hoạt động đúng và có thời gian quan sát đủ dài. Ghi rõ thời điểm loại bỏ, phiên bản ứng dụng liên quan và cách khôi phục nếu phát hiện lỗi.

## 7. Ví dụ thay đổi đơn vị và ngưỡng cảnh báo

Một dịch vụ checkout trước đây phát độ trễ theo mili giây bằng metric `checkout_latency_ms`. Đội phát triển chuẩn hóa sang giây và tên `checkout_request_duration_seconds`.

| Thành phần | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Metric | `checkout_latency_ms` | `checkout_request_duration_seconds` |
| Đơn vị | mili giây | giây |
| Ngưỡng cảnh báo tương đương | p95 > 300 ms | p95 > 0,3 s |
| Dashboard | Trục Y ghi ms | Trục Y ghi s |
| SLO | Hoàn tất dưới 300 ms | Hoàn tất dưới 0,3 s |

Truy vấn histogram sau chuyển đổi có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

Trước khi chuyển cảnh báo, cần xác minh histogram mới có bucket phù hợp quanh 0,3 giây, metric được phát theo giây trên mọi instance, truy vấn trả về đơn vị giây và ngưỡng được cập nhật. Nếu một phần instance vẫn phát mili giây dưới cùng tên mới, giá trị phân vị sẽ sai dù truy vấn hợp lệ về cú pháp.

## 8. Kiểm thử chất lượng hợp đồng metric

Thay đổi nên được kiểm tra trước khi triển khai rộng và sau khi đưa vào production. Các kiểm tra hữu ích gồm:

- **Kiểm tra exposition:** metric có tên, kiểu, đơn vị và tập label đúng hợp đồng; không xuất hiện tên trùng với ý nghĩa khác.
- **Kiểm tra cardinality:** số chuỗi theo metric và từng label nằm trong giới hạn dự kiến; không xuất hiện label chứa ID hoặc dữ liệu tùy ý.
- **Kiểm tra đơn vị:** giá trị mẫu và bucket có đúng đơn vị; phép chuyển đổi cho kết quả đã biết, ví dụ 250 ms tương đương 0,25 s.
- **Kiểm tra truy vấn:** PromQL và recording rule trả về dữ liệu, đơn vị và nhóm label mong đợi; các phép tổng hợp không vô tình đếm đôi.
- **Kiểm tra cảnh báo:** dùng dữ liệu mẫu để xác nhận điều kiện kích hoạt, phục hồi, mức độ và annotations.
- **Kiểm tra định tuyến:** xác nhận alert label khớp receiver, grouping và inhibition; thử cả tình huống thiếu hoặc có giá trị label mới.
- **Kiểm tra dashboard và SLO:** đơn vị trục, ngưỡng, phân vị và phép tính error budget vẫn đúng sau thay đổi.
- **So sánh production:** theo dõi khoảng thời gian phát song song, số chuỗi, giá trị phân vị, tỷ lệ lỗi và số alert được tạo trước khi loại bỏ hợp đồng cũ.

Ví dụ kiểm tra bằng mắt thường với metric thời gian: nếu dashboard hiển thị p95 là `0.25` nhưng đơn vị trục vẫn ghi `ms`, người xem có thể hiểu sai thành 0,25 ms thay vì 250 ms. Kiểm tra phải bao gồm cả giá trị số và cách trình bày đơn vị.

## 9. Quy trình rà soát trước khi phát hành

Trước khi merge hoặc triển khai thay đổi metric, hãy xác nhận:

- [ ] Có lý do rõ ràng và chủ sở hữu phê duyệt thay đổi hợp đồng.
- [ ] Tên mới phản ánh đúng đại lượng, kiểu và đơn vị.
- [ ] Label được chuẩn hóa, có tập giá trị hữu hạn và không chứa dữ liệu nhạy cảm hoặc định danh từng request.
- [ ] Ảnh hưởng tới cardinality và chi phí lưu trữ đã được đánh giá.
- [ ] Tất cả truy vấn, recording rule, dashboard, SLI và alert rule phụ thuộc đã được tìm và cập nhật.
- [ ] Alert label, route, grouping và inhibition vẫn hoạt động đúng.
- [ ] Có kế hoạch phát song song, so sánh, loại bỏ metric cũ và quay lui khi cần.
- [ ] Có kiểm thử xác nhận đơn vị, kiểu, giá trị, cardinality và hành vi cảnh báo.
- [ ] Runbook và tài liệu cho đội trực đã được cập nhật.

Sau phát hành, tiếp tục quan sát lỗi truy vấn, metric vắng mặt, cardinality tăng đột biến, cảnh báo không kích hoạt hoặc kích hoạt quá nhiều, và sai lệch giữa dashboard với tín hiệu nghiệp vụ. Nếu phát hiện hai phiên bản tạo dữ liệu không cùng đơn vị hoặc không cùng ý nghĩa dưới một tên, cần khôi phục hợp đồng an toàn trước khi tiếp tục chuyển đổi.

Quản lý tốt thay đổi tên metric, label và đơn vị đo giúp dữ liệu lịch sử có thể diễn giải, cảnh báo giữ đúng ngữ nghĩa và đội trực nhận được tín hiệu đáng tin cậy. Hãy xem mỗi thay đổi như một lần cập nhật hợp đồng có người tiêu thụ, có kiểm thử và có kế hoạch chuyển tiếp rõ ràng.
