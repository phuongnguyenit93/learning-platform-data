# Chọn tín hiệu theo lưu lượng, lỗi, độ trễ và mức bão hòa

## 1. Vì sao phải chọn tín hiệu trước khi dựng dashboard?

Một dashboard Grafana hữu ích bắt đầu từ câu hỏi vận hành: **dịch vụ có đang phục vụ người dùng bình thường không, và nếu không thì cần kiểm tra ở đâu trước?** Việc có hàng trăm metrics không đồng nghĩa với khả năng trả lời câu hỏi đó. Một bảng điều khiển chỉ chứa CPU, RAM và số pod có thể báo “xanh” trong khi thanh toán của khách hàng liên tục thất bại; ngược lại, CPU cao có thể là trạng thái xử lý tải hoàn toàn bình thường.

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, chúng ta thiết kế dashboard để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Ở chương **Tư duy dashboard**, cách tiếp cận là **chọn tín hiệu theo triệu chứng người dùng và năng lực hệ thống**, rồi mới quyết định panel, truy vấn, biến và đường đi điều tra. Bốn nhóm tín hiệu thường được gọi là *Four Golden Signals*:

| Tín hiệu | Câu hỏi cần trả lời | Chỉ số điển hình | Đơn vị/kiểu hiển thị |
| --- | --- | --- | --- |
| **Lưu lượng (Traffic)** | Hệ thống đang nhận và xử lý bao nhiêu công việc? | Requests/giây, messages/giây, jobs/phút | `req/s`, `msg/s`; đồ thị thời gian |
| **Lỗi (Errors)** | Bao nhiêu công việc không đạt kết quả mong muốn? | Tỷ lệ yêu cầu thất bại, số job lỗi, tỷ lệ timeout | `%` và số lỗi/giây; time series/stat |
| **Độ trễ (Latency)** | Người dùng phải chờ bao lâu? | p50/p95/p99 thời gian phản hồi, thời gian chờ hàng đợi | `ms`/`s`; time series, phân vị |
| **Mức bão hòa (Saturation)** | Tài nguyên hoặc giới hạn xử lý đã gần đầy chưa? | In-flight/capacity, queue depth/khả năng tiêu thụ, CPU throttling | `%` công suất, độ dài queue; time series |

Đây là **khung đặt câu hỏi**, không phải quy định rằng mỗi dịch vụ luôn có đúng bốn metrics. Một API HTTP, Kafka consumer và cơ sở dữ liệu có thể cần chỉ số đại diện rất khác nhau. Độ trễ tăng chưa chắc do bão hòa; lỗi tăng có thể do dependency hoặc một lần triển khai mới. Bốn tín hiệu giúp nhận diện diễn biến và đặt giả thuyết, còn việc xác minh cần thêm logs, traces và ngữ cảnh hệ thống.

## 2. Xác định phạm vi quan sát và ý nghĩa của “công việc”

Trước khi viết PromQL, hãy ghi rõ:

1. **Đối tượng:** người dùng, hành trình nghiệp vụ, endpoint, service hay cụm hạ tầng? Với checkout, thanh toán thành công có thể quan trọng hơn sức khỏe trung bình của cả cluster.
2. **Đơn vị công việc:** HTTP request, RPC call, một message được xử lý hay một đơn hàng được xác nhận? Tách “nhận vào”, “đang xử lý” và “xử lý thành công”.
3. **Mẫu số:** chỉ tính yêu cầu hợp lệ thuộc cam kết dịch vụ, hay gồm health check, synthetic traffic và retry? Mẫu số của tỷ lệ lỗi phải được định nghĩa ổn định.
4. **Phạm vi phân tách:** production/staging, region, cluster, service, endpoint đã chuẩn hóa (`/orders/{id}` thay vì ID thật), operation, consumer group. Chỉ chọn nhãn có giá trị chẩn đoán và cardinality kiểm soát được.
5. **Cửa sổ và chuẩn kỳ vọng:** thời điểm giờ cao điểm, khoảng thời gian thông thường, SLI/SLO nếu có, cùng sự kiện deploy hoặc thay đổi lưu lượng.

Ví dụ, với dịch vụ checkout, các câu hỏi vận hành có thể là: số yêu cầu thanh toán mỗi giây có biến động không; tỷ lệ 5xx/timeout ra sao; p95 có vượt mục tiêu trải nghiệm không; worker xử lý thanh toán có gần hết số slot đồng thời không? Với một consumer, “traffic” lại là tốc độ nhận/xử lý message và “latency” có thể là **thời gian message chờ trước khi được xử lý**, không phải độ trễ HTTP.

**Nguyên tắc:** chọn tín hiệu theo **triệu chứng quan sát được và quyết định cần đưa ra**, thay vì lấy mọi metric có sẵn đưa lên cùng một màn hình.

## 3. Lưu lượng (Traffic): lượng công việc và hình dạng tải

Traffic cho biết mức cầu mà hệ thống đang phục vụ. Với HTTP API, thường dùng tốc độ request (RPS); với pipeline dữ liệu, dùng sự kiện/giây; với batch, dùng số job hoàn thành/phút. Một số chỉ số có ý nghĩa khác nhau:

| Tín hiệu | Giúp phân biệt điều gì? |
| --- | --- |
| Request đến/giây | Tải đầu vào tăng, giảm hoặc biến mất bất thường |
| Request thành công/giây | Khả năng thực sự cung cấp kết quả, đặc biệt khi lỗi tăng |
| Request theo route/operation | Một luồng nghiệp vụ bất thường có bị che bởi traffic tổng? |
| Accepted/completed jobs/giây | Producer gửi nhanh hơn consumer xử lý hay không? |
| In-flight requests | Số tác vụ đang xử lý tại một thời điểm; đây là tín hiệu áp lực, không phải thông lượng |

Với Prometheus, counter như `http_requests_total` nên được chuyển thành tốc độ bằng `rate()` thay vì lấy số tích lũy. Giả sử metric có nhãn `service`, `environment`, `status`, hai biến Grafana `$service` và `$environment` cho phép chọn **một giá trị** mỗi lần:

```promql
sum(
  rate(http_requests_total{
    service="$service", environment="$environment"
  }[$__rate_interval])
)
```

`$__rate_interval` là khoảng tính tốc độ do Grafana đề xuất theo độ phân giải truy vấn và scrape interval; nên dùng cho panel time series của Prometheus. Đơn vị panel là **requests/second**. Nếu muốn so sánh các route, thay phép cộng tổng bằng `sum by (route) (...)`, nhưng chỉ khi `route` là nhãn đã chuẩn hóa, số giá trị hữu hạn.

**Cách đọc:** giảm traffic có thể do mất khách hàng, gateway chặn request, sự cố upstream hoặc đơn giản là hết giờ cao điểm. Traffic tăng cùng lỗi và độ trễ là dấu hiệu khác với traffic giảm cùng lỗi. Vì vậy traffic là ngữ cảnh thiết yếu cho hai tín hiệu sau, không tự nó kết luận sức khỏe dịch vụ.

## 4. Lỗi (Errors): đo tác động lên kết quả

Lỗi phải được định nghĩa từ góc nhìn của công việc đang được cam kết. Với API, mã 5xx thường thể hiện lỗi phía server; timeout, kết nối hỏng, response không hợp lệ hay giao dịch bị từ chối sai cũng có thể ảnh hưởng trải nghiệm nhưng không nhất thiết xuất hiện trong counter 5xx. Mã 4xx thường là lỗi đầu vào mong đợi, song các trường hợp như 429 có thể được tính là lỗi khả dụng theo SLO của hệ thống. Vì vậy không có quy tắc “mọi 4xx đều tốt” hoặc “mọi 5xx đều là toàn bộ lỗi”.

Hai đồ thị trả lời câu hỏi khác nhau: **lỗi/giây** biểu thị số lần yêu cầu thất bại theo thời gian, còn **tỷ lệ lỗi** cho biết chất lượng trong tương quan với lưu lượng. Số lần lỗi không nhất thiết bằng số người dùng bị ảnh hưởng vì một người có thể gửi nhiều request hoặc retry. Ví dụ 10 lỗi/giây trên 10.000 requests/giây và 10 lỗi/giây trên 20 requests/giây là hai mức tác động rất khác nhau.

Ví dụ tỷ lệ 5xx (%) cho một service, trên giả định cùng counter và cùng tập request đủ điều kiện ở tử số/mẫu số:

```promql
100 *
(
  sum(rate(http_requests_total{
    service="$service", environment="$environment", status=~"5.."
  }[$__rate_interval]))
  or vector(0)
)
/
sum(rate(http_requests_total{
  service="$service", environment="$environment"
}[$__rate_interval]))
```

`or vector(0)` giúp hiển thị 0 khi không có chuỗi 5xx trong phạm vi đã chọn. Khi không có **bất kỳ traffic nào**, mẫu số bằng 0 hoặc không tồn tại: cần hiển thị/đọc như **không đủ dữ liệu để kết luận tỷ lệ lỗi**, không xem là “0% khỏe mạnh”. Nếu instrument dùng nhãn `code`, `http_response_status_code` hoặc một định nghĩa lỗi nghiệp vụ khác, phải sửa truy vấn theo metric thực tế.

Với một endpoint hay tenant quan trọng, nên có breakdown theo nhóm **có ý nghĩa vận hành**; tỷ lệ lỗi tổng của cả service có thể che một route đang hỏng. Không nên dùng `user_id`, request ID hoặc URL thô làm nhãn metric để tránh bùng nổ chuỗi thời gian. Với SLI, hãy ghi rõ tập request **eligible** và tiêu chí **good**, thay vì suy diễn SLO từ panel lỗi HTTP thuần túy.

## 5. Độ trễ (Latency): đo thời gian chờ của người dùng

Độ trễ cần đo từ mốc bắt đầu và kết thúc có ý nghĩa. HTTP server duration chỉ đo thời gian xử lý tại server; client end-to-end latency còn có mạng, gateway, retry và quá trình render. Với consumer, thời gian trong queue và thời gian xử lý là hai đại lượng khác nhau. Vì vậy tên panel cần nói rõ *độ trễ của bước nào*.

Trung bình (mean) thường che đuôi chậm: một số ít yêu cầu rất chậm có thể làm người dùng khó chịu trong khi trung bình vẫn đẹp. Phân vị p50/p95/p99 giúp quan sát phân bố, nhưng chỉ đáng tin khi có đủ mẫu. Cần tránh so sánh p99 của một endpoint hiếm request với p99 của hệ thống tải cao như thể chúng có độ chắc chắn như nhau.

Giả sử ứng dụng xuất **classic Prometheus histogram** `http_request_duration_seconds_bucket` với nhãn `le`, `service`, `environment`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="$service", environment="$environment"
    }[$__rate_interval])
  )
)
```

Truy vấn tính p95 ước lượng theo bucket, trả về **giây**; cấu hình unit Grafana là thời gian tương ứng (`s`, hoặc hiển thị tự đổi sang `ms`). Không lấy trung bình các giá trị p95 từng pod: phân vị không thể cộng/trung bình theo cách đó. Nếu muốn thấy tuyến nào chậm, giữ `route` trong `sum by (le, route)` và hiển thị riêng theo route, với điều kiện histogram có nhãn này và số route được giới hạn.

**Lưu ý về loại metric:** công thức trên dành cho *classic histogram*. Native histograms dùng cách tổng hợp không có `le`; summary quantiles phía client không thể gộp tùy tiện qua nhiều instance. Cần xác nhận loại metric và các bucket có phù hợp độ trễ thực tế trước khi chốt panel. Nên đặt traffic gần p95 để nhận ra khi phân vị thiếu dữ liệu trong khung rất ít request.

## 6. Mức bão hòa (Saturation): áp lực so với khả năng phục vụ

Bão hòa cho thấy một tài nguyên hoặc giới hạn đang tiến gần ngưỡng khiến hàng đợi, độ trễ hoặc lỗi tăng. **Mức sử dụng cao không tự động là bão hòa**: CPU 85% có thể bình thường nếu ứng dụng vẫn còn dư công suất, nhưng 30% CPU toàn node cũng có thể đi kèm pod bị throttling do CPU limit. Cần đo áp lực **gắn với giới hạn thực tế**.

| Loại hệ thống | Tín hiệu áp lực cần cân nhắc | Dấu hiệu liên quan |
| --- | --- | --- |
| API hoặc worker pool | In-flight requests/giới hạn concurrency, queue waiting time | Độ trễ tăng trước khi timeout |
| CPU trong container | Thời gian/chu kỳ bị throttling, CPU dùng so với quota | CPU giới hạn làm tăng thời gian xử lý |
| Bộ nhớ | Memory working set so với limit, OOM/restart | Request lỗi hoặc pod khởi động lại |
| Cơ sở dữ liệu | Kết nối đang dùng/maximum connections, thời gian chờ pool, lock wait | Query delay, timeout |
| Message consumer | Backlog, tuổi message cũ nhất, tốc độ consume so với produce | Độ trễ xử lý tăng dần |
| Đĩa/mạng | I/O queue, latency, số kết nối, packet drop theo capacity | Throughput không tăng dù tải tăng |

Ví dụ ứng dụng tự xuất hai **gauge minh họa** có tập nhãn khớp nhau trên từng instance: `app_worker_inflight` (số tác vụ đang xử lý) và `app_worker_capacity` (số tác vụ có thể xử lý đồng thời):

```promql
100 *
app_worker_inflight{service="$service", environment="$environment"}
/
app_worker_capacity{service="$service", environment="$environment"}
```

Panel hiển thị **% công suất từng instance**; cần giữ nhãn `instance` khi xem nhiều worker. Đây là metric ví dụ, không phải metric mặc định của Grafana/Prometheus. Nếu tập nhãn hai vế khác nhau, phải điều chỉnh vector matching sau khi kiểm tra dữ liệu thực. Một tỷ lệ 95% kéo dài kèm queue tăng và p95 tăng là bằng chứng bão hòa mạnh hơn việc nhìn mức sử dụng CPU đơn lẻ. Một queue có thể tăng dù worker không đầy vì dependency chậm hoặc thao tác bị khóa; khi đó cần xem traces và logs.

## 7. Ghép bốn tín hiệu để đặt giả thuyết

Tín hiệu có giá trị nhất khi được **đặt cạnh nhau trên cùng trục thời gian**. Bảng sau là gợi ý điều tra, không phải phép chẩn đoán chắc chắn:

| Quan sát đồng thời | Giả thuyết ban đầu | Kiểm tra tiếp |
| --- | --- | --- |
| Traffic ↑, p95 ↑, saturation ↑ | Công suất xử lý chưa theo kịp tải | Queue, concurrency, CPU throttling, connection pool |
| Traffic ổn định, errors ↑ đột ngột, saturation bình thường | Deploy, cấu hình hoặc dependency có lỗi | Deployment annotations, error logs, traces lỗi |
| Traffic ↓ bất thường, lỗi phía server ít | Request có thể bị chặn trước service hoặc upstream gặp sự cố | Gateway, load balancer, client-side metrics |
| Traffic ↑, errors thấp, p95 ổn định, saturation còn dư | Hệ thống có thể đang hấp thụ tải tốt | Tiếp tục theo dõi xu hướng và khả năng dự phòng |
| Traffic thấp, p99 nhảy mạnh, samples ít | Nhiễu thống kê hoặc số ít request thực sự chậm | Số mẫu histogram, exemplar và trace cụ thể |
| Consumer input ↑, completed rate không tăng, backlog/age ↑ | Xử lý không theo kịp hoặc dependency chậm | Worker concurrency, retry, downstream latency |

Quy trình khám phá một sự cố có thể được diễn đạt như sau:

```mermaid
flowchart TD
    A[Phát hiện thay đổi SLI hoặc phản ánh từ người dùng] --> B[Đặt traffic, errors, latency cạnh nhau]
    B --> C{Có dấu hiệu bão hòa?}
    C -->|Có| D[Xem queue, quota, pool và dependency]
    C -->|Không hoặc chưa rõ| E[Xem deploy, cấu hình, upstream và lỗi nghiệp vụ]
    D --> F[Drill down sang logs và traces]
    E --> F
    F --> G[Xác minh giả thuyết, khắc phục và theo dõi hồi phục]
```

Không suy ra quan hệ nhân quả từ thứ tự trên đồ thị. Nếu p95 tăng ngay sau deploy, đó là tín hiệu để kiểm tra deploy, không phải bằng chứng đủ để rollback.

## 8. Chuyển tín hiệu thành dashboard Grafana có thể hành động

Một bố cục ban đầu cho dashboard **dịch vụ** có thể gồm ba nhóm panel:

| Khu vực | Panel đề xuất | Mục đích/đường đi tiếp theo |
| --- | --- | --- |
| **Triệu chứng người dùng** | RPS; error rate (%); errors/s; latency p50/p95/p99 | Nhận biết thay đổi, đối chiếu tác động và lưu lượng |
| **Nguyên nhân khả dĩ** | Worker capacity; queue age/depth; CPU throttling; DB pool wait | Kiểm tra nguồn bão hòa, tìm thành phần liên quan |
| **Điều tra** | Bảng top route lỗi/chậm; liên kết sang Explore, Loki và Tempo; deploy annotations | Chuyển từ số liệu tổng hợp sang sự kiện và request cụ thể |

Thực hiện theo trình tự:

1. **Đặt câu hỏi trước panel.** Ví dụ: “Tỷ lệ checkout thất bại có tăng so với traffic không?” → chọn tỷ lệ lỗi và số lỗi/giây. Nếu không hình dung được hành động sau khi panel đổi màu, cân nhắc bỏ panel khỏi màn hình chính.
2. **Chọn datasource và metric đúng.** Trong Grafana, thử truy vấn ở **Explore** với Prometheus; kiểm tra series, labels, scrape gaps, ý nghĩa counter/gauge/histogram và đối chiếu số liệu với instrument.
3. **Chuẩn hóa thời gian, đơn vị và tiêu đề.** Time series dùng chung khung giờ, timezone và đơn vị rõ ràng (`req/s`, `%`, `ms`, `s`). Tránh đặt hai thang đo khác đơn vị trên một trục gây hiểu nhầm.
4. **Tạo variables có giới hạn.** Ưu tiên `environment`, `cluster`, `namespace`, `service`, `route` nếu labels thực có; dùng single-select khi truy vấn mẫu giả định một service. Khi bật multi-select, đổi matcher `=` thành `=~` và giữ nhóm `by (service)` nếu cần so sánh; tránh cộng các service khác mục đích rồi gọi đó là “p95 checkout”.
5. **Thêm ngưỡng có cơ sở.** Ngưỡng màu và cảnh báo nên dựa trên SLO, capacity hoặc baseline đã xác nhận, không lấy 80% CPU hay 500 ms làm chuẩn cho mọi dịch vụ. Với traffic thưa, bổ sung điều kiện đủ mẫu/trạng thái no-data trước khi diễn giải hoặc alert.
6. **Thiết kế đường đi drill-down.** Từ panel lỗi hoặc p95, liên kết tới Explore với các biến và khoảng thời gian được bảo toàn; mở logs Loki, tìm trace trong Tempo bằng trace ID/exemplar nếu hệ thống được cấu hình. Dashboard nên chỉ ra bước điều tra tiếp theo.
7. **Kiểm tra chi phí và độ đúng.** Hạn chế labels cardinality cao; tránh query quét quá nhiều series và dashboard tự refresh quá nhanh. Với truy vấn nặng phổ biến, xem xét recording rules ở phía metrics backend trước khi dùng transformations trong Grafana.

**PromQL và transformations phục vụ mục đích khác nhau:** ưu tiên tính `rate`, tổng hợp histogram và mẫu số lỗi ở nguồn truy vấn theo đúng ngữ nghĩa. Grafana transformations phù hợp để đổi tên trường, sắp xếp bảng, ghép kết quả hiển thị hoặc trình bày dữ liệu; nếu join các series có nhãn/chu kỳ lấy mẫu khác nhau, có thể tạo hàng rỗng hay giá trị sai. Luôn kiểm tra kết quả ở Explore trước khi dùng panel làm căn cứ quyết định.

## 9. Dùng metrics, logs và traces bổ trợ cho nhau

Metrics thường trả lời **khi nào, bao nhiêu, ở đâu**; logs cung cấp **thông điệp/sự kiện cụ thể**; traces cho thấy **một yêu cầu đi qua các bước nào, mất thời gian ở đâu**. Chúng cần có nhãn/ngữ cảnh liên kết nhất quán (`service`, `environment`, `route` ở metrics; `service_name`/resource attributes ở telemetry; `trace_id` trong logs nếu có). Tên label phụ thuộc pipeline thực tế, không mặc định giống nhau giữa Prometheus, Loki và Tempo.

Ví dụ, khi dashboard cho thấy lỗi checkout tăng, mở Explore với Loki và dùng nhãn/log pipeline tương ứng hệ thống đã triển khai. Truy vấn sau chỉ **minh họa** cho log stream có label `service_name` và log JSON chứa trường `level`:

```logql
{service_name="checkout"} | json | level="error"
```

Lọc log bằng khoảng thời gian của sự cố, route, request ID hoặc trace ID nếu các trường này tồn tại. Để kiểm tra một request chậm, dùng exemplars trên metrics histogram hoặc liên kết trace ID trong logs mở trace Tempo; kiểm tra các spans, dependency, retry và thời gian chờ. Một ví dụ TraceQL có thể dùng khi Tempo nhận resource attribute dịch vụ và trạng thái span:

```traceql
{ resource.service.name = "checkout" && status = error }
```

Kết quả tìm trace phụ thuộc instrumentation, sampling và retention: **không tìm thấy trace không chứng minh request không tồn tại**. Tương tự, số dòng `error` trong log không phải tự động là tỷ lệ request thất bại; một request có thể sinh nhiều log hoặc không sinh log nào. Tỷ lệ lỗi vận hành nên có mẫu số từ metrics hoặc sự kiện nghiệp vụ được đo nhất quán.

## 10. Tình huống thực hành: checkout chậm lúc cao điểm

Giả sử trong hệ thống minh họa, từ 09:20 đến 09:35, dashboard ghi nhận:

| Tín hiệu | Trước 09:20 | Sau 09:20 |
| --- | --- | --- |
| Requests/giây | Khoảng 100 | Khoảng 260 |
| Tỷ lệ lỗi 5xx | 0,2% | 2,5% |
| p95 server latency | 180 ms | 1,4 s |
| Worker concurrency | 45% công suất | 97% công suất, queue tăng |

Một cách điều tra hợp lý là xác minh RPS tăng ở route nào, tỷ lệ lỗi có cùng phạm vi với metric traffic hay không, và worker nào gần hết slot. Tiếp theo xem traces của request chậm để xác định thời gian nằm ở queue, database, cổng thanh toán hoặc logic trong service; đối chiếu logs để xem timeout/retry; xem cả thay đổi deploy và capacity cùng thời điểm. Nếu trace cho thấy phần lớn thời gian chờ kết nối DB, tăng worker một cách mù quáng có thể làm pool cạn nhanh hơn. Sau hành động khắc phục, theo dõi **cả bốn tín hiệu** để biết lỗi, độ trễ và áp lực đã phục hồi thực sự hay chưa.

Trong ca này, traffic là bối cảnh; errors/latency cho thấy tác động lên người dùng; saturation định hướng điều tra về năng lực xử lý. **Giả thuyết chỉ trở thành kết luận sau khi được kiểm chứng** bằng số liệu và dấu vết cụ thể.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Chỉ xem CPU/RAM, bỏ qua lỗi và độ trễ | Không nhìn thấy sự cố nghiệp vụ | Đặt tín hiệu người dùng ở đầu dashboard |
| Đếm lỗi tuyệt đối mà thiếu traffic | Hiểu sai quy mô và tỷ lệ ảnh hưởng | Đặt errors/s cạnh error rate (%) và RPS |
| Dùng `http_requests_total` trực tiếp như tốc độ | Counter tăng mãi, reset làm đồ thị sai | Dùng `rate()`/`increase()` với cửa sổ thích hợp |
| Trung bình p95 của nhiều instance | Phân vị tổng hợp sai | Gộp buckets trước `histogram_quantile()` |
| Dùng p99 khi chỉ có vài request | Đồ thị nhiễu, kết luận thiếu cơ sở | Xem số mẫu, cân nhắc cửa sổ dài hơn hoặc dữ liệu trace |
| Gộp mọi route/service vào một đường | Che mất lỗi ở luồng quan trọng | Cho phép breakdown theo route/service có giới hạn |
| Gọi CPU utilization là saturation | Dễ nhận định sai điểm nghẽn | Kết hợp quota, throttling, backlog, pool wait |
| Coi 0 traffic là 0% lỗi và kết luận khỏe | Mất kết nối hoặc mất request bị che | Có panel traffic và xử lý trạng thái no-data |
| Dùng quá nhiều nhãn động hoặc panel | Query tốn tài nguyên, khó đọc | Chọn nhãn ổn định, tập trung câu hỏi cần hành động |

## 12. Checklist hoàn thành bài học

Một dashboard đã chọn tín hiệu hợp lý khi người vận hành có thể:

- Nói rõ **người dùng/công việc nào** được đo, các request nào được tính vào mẫu số.
- Chỉ ra một metric phù hợp cho từng tín hiệu **traffic, errors, latency, saturation**, và giải thích đơn vị/cửa sổ đo.
- Đọc lỗi và độ trễ **cùng với lưu lượng**, nhận ra lúc ít mẫu hoặc không có dữ liệu.
- Chọn phân tách `environment`, `service`, `route` có ích mà không tạo nhãn cardinality cao.
- Dùng Explore kiểm tra truy vấn, mở logs/traces từ panel để kiểm chứng giả thuyết, và phân biệt metric đo được với điều còn chưa biết.
- Liên hệ ngưỡng, SLI/SLO và capacity thực tế trước khi đặt màu hoặc cảnh báo.

**Bài tập tự kiểm tra:** Với một service đang vận hành, viết bốn câu hỏi tương ứng bốn tín hiệu; chọn metric và PromQL cho traffic, error rate, p95 (nếu có histogram) và một dấu hiệu bão hòa có giới hạn rõ ràng. Dựng bốn panel dùng cùng time range, giả lập tình huống traffic tăng nhưng p95 giữ ổn định, rồi tình huống traffic ổn định nhưng errors tăng. Mỗi lần hãy ghi **giả thuyết, dữ liệu cần kiểm chứng trong Loki/Tempo và hành động tiếp theo**, thay vì kết luận chỉ từ một panel.
