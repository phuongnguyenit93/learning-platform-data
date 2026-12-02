# Thiết kế dashboard theo RED, USE và hành trình người dùng

Một dashboard hữu ích giúp người trực trả lời được ba câu hỏi liên tiếp: người dùng đang bị ảnh hưởng ở đâu, service nào thay đổi và tài nguyên nào cần điều tra. Nhiều biểu đồ CPU đặt cạnh một số request chưa tạo thành luồng trả lời đó. Cần chọn tín hiệu, thống nhất cách đo và sắp xếp chúng theo quyết định mà người đọc sẽ đưa ra.

Trong bài thực hành này, bạn thiết kế dashboard Datadog cho hành trình checkout. RED mô tả hành vi request của API, USE giúp kiểm tra tài nguyên phục vụ request, còn hành trình người dùng cho biết tác động ở các bước mua hàng. Dashboard cũng có đường chuyển sang logs, traces và RUM để kiểm chứng giả thuyết.

Các tên service, custom metrics, tags và số liệu dưới đây là hợp đồng dữ liệu của hệ thống mẫu. Chúng không mặc định tồn tại trong tài khoản Datadog. Khi áp dụng, tạo dữ liệu trong môi trường học tập hoặc ánh xạ sang telemetry thực tế có cùng ý nghĩa; không thay tên rồi giữ nguyên công thức nếu cách đo khác.

## 1. Xác định người đọc và quyết định cần hỗ trợ

Người đọc chính là kỹ sư trực checkout. Trong vài phút đầu, họ cần biết:

- Có người dùng hoặc giao dịch bị ảnh hưởng không, ở bước nào?
- Mức lỗi và độ trễ của API thay đổi cùng thời điểm nào?
- Tình trạng đó tập trung ở route, instance hoặc phiên bản nào?
- Có bằng chứng tài nguyên bão hòa hoặc chờ đợi không?
- Cần mở nguồn dữ liệu nào để tìm bằng chứng tiếp theo?

Người quản lý sản phẩm có thể dùng hàng hành trình để xem một thay đổi ảnh hưởng conversion ra sao. Người vận hành hạ tầng dùng hàng USE để khoanh vùng. Hai vai trò này không cần mọi chi tiết xuất hiện cùng lúc ở phần đầu.

### 1.1. Ba cách nhìn bổ sung cho nhau

| Cách nhìn | Đối tượng đo | Câu hỏi | Ví dụ trong checkout |
| --- | --- | --- | --- |
| RED | Request của service | Có bao nhiêu request, lỗi bao nhiêu, mất bao lâu? | RPS, tỷ lệ server error, p95 request duration |
| USE | Tài nguyên có giới hạn | Đang sử dụng bao nhiêu, có việc phải chờ không, có lỗi tài nguyên không? | Connection pool usage, pending acquisitions, pool timeouts |
| Hành trình | Các bước có ý nghĩa với người dùng | Người dùng tới bước nào, rời ở đâu, hoàn thành ra sao? | Bắt đầu checkout, gửi thanh toán, thấy xác nhận đơn |

RED là Rate, Errors và Duration của request; Tom Wilkie trình bày phương pháp này như một mẫu instrument service nhất quán. [Bài trình bày RED Method tại CNCF](https://www.youtube.com/watch?v=TJLpYXbnfQ4).

USE là Utilization, Saturation và Errors của từng tài nguyên. Brendan Gregg cũng nêu việc áp dụng cho tài nguyên phần mềm và các giới hạn do phần mềm đặt ra. [Phương pháp USE của Brendan Gregg](https://www.brendangregg.com/usemethod.html).

Tỷ lệ lỗi HTTP thấp chưa chứng minh người dùng mua hàng được: frontend có thể lỗi trước khi gọi API. CPU chưa cao cũng chưa loại trừ nghẽn connection pool. Dashboard cần giữ cả ba góc nhìn và cho người đọc đối chiếu cùng khoảng thời gian.

### 1.2. Tiêu chí thành công của dashboard

Dashboard đạt mục tiêu khi một người không tham gia xây dựng có thể đọc được phạm vi, hiểu mẫu số, tìm đúng phần thay đổi và mở dữ liệu chi tiết phù hợp. Việc biểu đồ có dữ liệu chỉ là điều kiện ban đầu.

Trong bài này, kết quả cần có là bố cục dashboard, các truy vấn đã ánh xạ đúng nguồn, mô tả định nghĩa và một ghi nhận điều tra ngắn từ tình huống kiểm thử. Không cần gây lỗi trên sản xuất hoặc mở chia sẻ công khai để hoàn thành thực hành.

## 2. Hệ thống mẫu và ranh giới của từng tín hiệu

```mermaid
flowchart LR
    U[Người dùng trên web] --> W[shop-web]
    W --> A[checkout-api]
    A --> P[Connection pool]
    P --> D[Database]
    W --> R[RUM views actions errors]
    A --> T[Request metrics logs traces]
    P --> M[Pool gauges và timeout counts]
    H[Host chạy API] --> S[System metrics]
    R --> B[Dashboard checkout]
    T --> B
    M --> B
    S --> B
```

Luồng người dùng được chọn là mở checkout, gửi thanh toán và thấy xác nhận đơn. API nhận và xử lý request; database được truy cập qua connection pool. Hạ tầng mẫu là host Linux có Agent gửi system metrics.

Tên mẫu:

```text
env:lab
team:storefront
API service: checkout-api
Web service: shop-web
Host: lab-node-a
Journey: checkout
Route nghiệp vụ chuẩn hóa: checkout_confirm
Pool: orders
```

Sơ đồ là kiến trúc bài thực hành. Hệ thống có payment provider, message queue hoặc nhiều services cần bổ sung quan hệ và telemetry tương ứng, không gộp chúng thành một khối rồi quy mọi lỗi vào database.

### 2.1. Điều kiện dữ liệu trước khi dựng widget

Cần có quyền tạo hoặc sửa dashboard và đọc những nguồn dữ liệu sẽ dùng. Agent phải gửi system metrics từ host mẫu; ứng dụng hoặc một bộ phát dữ liệu học tập phải gửi custom metrics theo hợp đồng ở phần tiếp theo.

Nếu làm phần hành trình bằng RUM, cần một application RUM có các views/actions liên quan và quyền truy cập phù hợp. Khi chưa có RUM, vẫn hoàn thành được phần RED và USE, nhưng phải đánh dấu phần hành trình còn thiếu dữ liệu quan sát thực tế; backend request count không tự thay thế funnel của người dùng.

Trước khi thêm nhiều widgets, mở Metrics Explorer và kiểm tra từng metric có xuất hiện, đúng type, unit, tags và cửa sổ thời gian hay chưa. Chọn một khoảng có traffic mẫu đã biết để đối chiếu. Đừng dùng màu xanh để che việc truy vấn chưa có dữ liệu.

### 2.2. Chọn nguồn đo chính, tránh cộng trùng

Bài dùng custom request metrics làm nguồn RED chính để định nghĩa rõ phạm vi. Nếu môi trường đã có APM request metrics phù hợp, có thể ánh xạ sang chúng và bỏ nguồn custom trùng nghĩa.

Không cộng APM hits với custom request counts nếu cả hai mô tả cùng request. Cũng không dùng số spans còn được tìm thấy trong Trace Explorer làm mặc định cho tổng traffic; nguồn thống kê và nguồn trace chi tiết cần có hợp đồng riêng về sampling và phạm vi.

Một request có thể phát sinh nhiều spans hoặc retry downstream. Rate ở ingress của API, số lượt gọi database và số đơn hàng là ba đại lượng khác nhau.

## 3. Viết hợp đồng dữ liệu cho mỗi số sẽ hiển thị

### 3.1. Custom metrics của bài thực hành

| Metric mẫu | Cách gửi/loại | Đơn vị và ngữ nghĩa |
| --- | --- | --- |
| `shop.requests` | DogStatsD COUNT, tăng khi request kết thúc | Request hoàn tất tại API ingress, đúng một lần mỗi request |
| `shop.request.duration` | DISTRIBUTION | Seconds, từ lúc API nhận tới lúc request kết thúc |
| `shop.pool.in_use` | GAUGE | Số connection đang được sử dụng trong một pool instance |
| `shop.pool.capacity` | GAUGE | Số connection tối đa được cấu hình cho cùng pool instance |
| `shop.pool.pending` | GAUGE | Số lượt đang chờ lấy connection của cùng pool instance |
| `shop.pool.timeouts` | DogStatsD COUNT | Một lần tăng cho mỗi acquisition timeout |
| `shop.checkout.started` | DogStatsD COUNT | Một lần tăng khi backend chấp nhận bắt đầu một checkout attempt |
| `shop.checkout.completed` | DogStatsD COUNT | Một lần tăng khi một đơn được xác nhận, có chống tăng trùng |
| `shop.checkout.duration` | DISTRIBUTION | Seconds từ bắt đầu tới xác nhận, chỉ với attempts đã hoàn thành |

COUNT gửi qua DogStatsD có thể được lưu dưới dạng RATE trong Datadog, nên cần kiểm tra submission type và in-app type thay vì suy từ tên metric. [Tài liệu DogStatsD Metric Submission](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

Các gauges pool phải có cùng nhịp quan sát, phạm vi và bộ định danh instance. `capacity` là mức cấu hình hiện tại, không phải số connection đã từng được tạo. Khi capacity bằng 0 hoặc không biết, tỷ lệ sử dụng chưa có ý nghĩa và cần được ghi rõ.

### 3.2. Quy ước lỗi và duration của API

Với `shop.requests`, chọn các tags có miền giá trị được kiểm soát:

```text
env:lab
service:checkout-api
version:demo-v1
route:checkout_confirm
outcome:ok | error
```

Trong hợp đồng bài này, `outcome:error` là request trả server error hoặc kết thúc bằng lỗi chưa được xử lý. Các phản hồi còn lại thuộc `outcome:ok`; quy ước này không khẳng định mọi 4xx là trải nghiệm tốt. Một payment decline hoặc validation failure cần được phân tích ở hành trình nghiệp vụ nếu có ảnh hưởng tới người dùng.

Mọi request đã kết thúc đều tăng đúng một nhánh outcome. Thời gian request, kể cả request lỗi, đi vào distribution. Nếu chỉ ghi duration cho request thành công, widget phải có tên mô tả giới hạn đó và không được diễn giải là độ trễ của toàn bộ API.

Pseudocode diễn tả hợp đồng, không phải SDK code có thể chạy trực tiếp:

```text
when API request finishes:
    outcome = classify_using_documented_rule(result)
    increment shop.requests with outcome and normalized route
    observe elapsed_seconds in shop.request.duration
```

Request chưa kết thúc chưa xuất hiện trong completion count. Vì vậy rate trong bài là tốc độ request hoàn tất; khi hệ thống treo, nó có thể giảm trong lúc pending work tăng. Cần đọc RED cùng hàng chờ và các tín hiệu đầu vào nếu muốn phân biệt thiếu traffic với xử lý không kịp.

### 3.3. Tags phục vụ truy vấn và điều tra

| Phạm vi | Tags cần cho bài | Lưu ý |
| --- | --- | --- |
| API RED | `env`, `service`, `version`, `route`, `outcome` | Route là tên chuẩn hóa, không chứa order ID |
| Pool | `env`, `service`, `pool`, `host`, `instance` | Ghép các gauges trên cùng một instance |
| System metrics | `env`, `host`, `team` theo tagging host | Có thể không có tag service của ứng dụng |
| Checkout metrics | `env`, `service`, `journey` | Định nghĩa chống tăng trùng nằm ở nơi phát metric |
| RUM | Application, environment, views/actions và thuộc tính đã kiểm tra | Web service có thể khác tên API service |

Không thêm `request_id`, `order_id`, email, raw URL hoặc session ID làm metric tags để tiện drill-down. Dùng tags có số giá trị hữu hạn cho dashboard; cần định danh chi tiết thì tìm trong nguồn phù hợp với chính sách dữ liệu của đội.

Datadog xác định custom metric từ tổ hợp tên và tag values, bao gồm host. Thêm chiều có nhiều giá trị làm thay đổi số tổ hợp cần quản lý. [Tài liệu Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

### 3.4. Hợp đồng cho sự kiện hành trình

Ba sự kiện RUM mẫu:

| Sự kiện/action | Thời điểm phát | Điều không được suy ra |
| --- | --- | --- |
| `checkout_started` | Người dùng bắt đầu checkout theo quy tắc thống nhất | Chưa chắc backend đã nhận attempt |
| `payment_submitted` | Người dùng thực hiện bước gửi thanh toán | Chưa chứng minh thanh toán được chấp nhận |
| `order_confirmed` | UI có trạng thái xác nhận theo quy tắc ứng dụng | Chưa tự đối soát với sổ giao dịch nghiệp vụ |

Tên ổn định và ngữ nghĩa nhất quán quan trọng hơn việc tự động thu thật nhiều clicks. Double-click hoặc rerender không được làm tăng event nghiệp vụ một cách ngoài dự kiến.

RUM cho biết phần trải nghiệm được quan sát trong cấu hình thu hiện tại. Đối chiếu sampling, consent, trình chặn và phạm vi thiết bị trước khi diễn giải mức bao phủ. Dữ liệu hành trình quan sát được và số đơn xác nhận ở backend có thể khác nhau mà chưa có lỗi trong công thức.

## 4. Vẽ bố cục theo thứ tự câu hỏi

Bố cục đề xuất cho bài:

```text
[Tiêu đề, owner, phạm vi, định nghĩa lỗi, ghi chú dữ liệu]
[env] [api_service] [host] [journey] [global time]

A. Tác động và hành trình
   Checkout started | Confirmed orders | Link funnel / kết quả funnel
   Duration của completed checkout | Frontend errors ở bước checkout

B. RED của API
   Completed RPS | Error count + error % | p50/p95 duration
   Routes/versions cần xem tiếp

C. USE của tài nguyên
   Pool in-use / capacity | Pending | Acquisition timeouts
   Host CPU user+system | Host load chuẩn hóa, có chú thích giới hạn

D. Bằng chứng và hành động tiếp theo
   Links logs / traces / RUM / host | Timeline thay đổi | Runbook và giới hạn
```

Đây là bố cục để hiện thực bằng các widgets phù hợp, không phải một JSON có thể import trực tiếp. Giữ hàng đầu đủ ngắn để người đọc biết tác động và phạm vi trước khi cuộn xuống tài nguyên.

### 4.1. Mỗi widget phải có một câu hỏi

| Widget | Câu hỏi | Kiểu biểu diễn phù hợp |
| --- | --- | --- |
| Checkout started/completed | Lưu lượng nghiệp vụ trong kỳ thay đổi ra sao? | Counts theo thời gian hoặc Query Value tổng kỳ |
| Funnel | Người dùng được quan sát rời ở bước nào? | Funnel nếu hỗ trợ, hoặc link analysis đã lưu |
| Completed request rate | API đang hoàn tất bao nhiêu request mỗi giây? | Timeseries |
| Errors | Lỗi là bao nhiêu và chiếm tỷ lệ nào? | Count và percentage trong widgets riêng hoặc panel rõ unit |
| Request duration | Đuôi độ trễ có thay đổi không? | p50 và p95 timeseries |
| Pool utilization | Instance nào gần giới hạn? | Timeseries theo instance hoặc table |
| Pending/timeouts | Có bằng chứng chờ và thất bại khi lấy connection không? | Gauge timeseries và count bars |
| Host CPU/load | Host nào cần điều tra thêm? | Timeseries theo host |

Không ghép mọi đơn vị lên một trục chỉ để giảm số widgets. Nếu đặt request rate cạnh error percentage, cần giữ unit và scale rõ ràng; hai đường cao ngang nhau không có ý nghĩa về mức độ bằng nhau.

### 4.2. Tiêu đề phải nói đủ ý nghĩa

Tên `Errors` chưa cho biết đó là count hay phần trăm, của đâu và trong khoảng nào. Dùng tiêu đề như `API server errors / completed requests (%)` hoặc `Pool acquisition timeouts (count per bucket)`.

Chú thích phần đầu ghi mặc định môi trường `lab`, owner, định nghĩa lỗi, metric nguồn và các phần chưa được thu. Với duration, ghi rõ đơn vị seconds và phạm vi request/completed checkout, tránh để người đọc tự đoán từ độ lớn số.

## 5. Tạo dashboard và bộ lọc có phạm vi rõ

Tạo một dashboard trong không gian làm việc của môi trường học tập, đặt tên có mục đích như `Checkout — Journey, RED, USE`. Thêm phần mô tả ở đầu và các nhóm theo bố cục đã vẽ. Tên nút có thể khác theo phiên bản giao diện; điều cần giữ là nguồn truy vấn, cách aggregate và phạm vi mỗi widget.

Datadog cho phép chọn visualization, metric, filter, time aggregation, space aggregation và functions trong graph editor. [Tài liệu Dashboard Querying](https://docs.datadoghq.com/dashboards/querying/).

### 5.1. Tạo template variables từ tags thực có

| Tên variable | Tag nguồn | Mặc định của bài | Widgets sử dụng |
| --- | --- | --- | --- |
| `env` | `env` | `lab` | Mọi nguồn có trường/tag tương ứng đã ánh xạ |
| `api_service` | `service` | `checkout-api` | API RED, pool, backend checkout metrics |
| `host` | `host` | `*` | System metrics và nhóm điều tra theo host |
| `journey` | `journey` | `checkout` | Backend journey metrics; RUM khi đã có thuộc tính tương ứng |

Trong ví dụ truy vấn, `$env` và `$api_service` là template variables đã tạo trong dashboard. Variable `api_service` dùng tag `service`; tên variable không phải một tag mới.

Datadog hỗ trợ template variables để lọc/group widgets và lưu các lựa chọn thành saved views. [Tài liệu Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Không thêm cùng một filter vào mọi nguồn theo thói quen. Host system metrics có thể không mang tag `service:checkout-api`; RUM của web mang service khác. Nếu ép tag API vào hai nguồn đó, chúng có thể biến mất dù hệ thống vẫn có dữ liệu.

### 5.2. Thử query cố định trước, thêm variable sau

Bắt đầu với query có scope cố định:

```text
sum:shop.requests{env:lab,service:checkout-api}.as_rate()
```

Khi đã đối chiếu được dữ liệu, thay filters bằng template variables được graph editor nhận diện:

```text
sum:shop.requests{$env,$api_service}.as_rate()
```

Trong UI, chọn variable ở phần filter và kiểm tra query hiển thị. Ví dụ dùng `$env` như một bộ lọc template hoàn chỉnh; không tự biến nó thành một đoạn chuỗi chứa tag lặp nếu editor đã xử lý tag và giá trị.

Tạo saved view cho `lab / checkout-api / all hosts`, sau đó kiểm tra thêm một host cụ thể. Việc thay `host` chỉ tác động những widgets được thiết kế dùng host; cần ghi rõ điều đó ngay gần bộ lọc hoặc nhóm liên quan.

### 5.3. Giữ cửa sổ thời gian nhất quán

Dùng global time cho những widgets cần so sánh trong sự cố. Một widget riêng có time override phải ghi rõ khoảng đó trong tiêu đề hoặc mô tả. Khi chụp bằng chứng, ghi mốc tuyệt đối và timezone thay vì chỉ ghi “last 15m”.

Nếu xem 15 phút rồi chuyển sang một ngày, độ phân giải và bucket có thể thay đổi. Datadog tự rollup theo khung thời gian; custom rollup không thể buộc độ phân giải nhỏ hơn mức query cho phép. [Tài liệu Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Đừng kết luận đỉnh lỗi đã giảm chỉ vì đường biểu diễn mượt hơn sau khi zoom out. Giữ một khoảng ngắn để xem diễn biến và một khoảng dài để xem bối cảnh, với unit và cách aggregate được hiểu rõ.

## 6. Dựng hàng RED của API

### 6.1. Rate: tổng request hoàn tất mỗi giây

Query:

```text
sum:shop.requests{$env,$api_service}.as_rate()
```

Chọn timeseries, unit request/second và tiêu đề `API completed requests / second`. Không chia thêm cho 60 chỉ vì trục X đang dùng phút.

`as_rate()` thể hiện biến thiên theo giây; `as_count()` thể hiện lượng trong interval, với hành vi phụ thuộc type và interval metadata. [Tài liệu Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

Nếu nguồn mẫu hoàn tất đều 120 request mỗi phút, tốc độ trung bình mong đợi khoảng 2 request/second. Dùng phép đối chiếu đơn giản này trước khi đọc biến động phức tạp.

Khi cần tìm route nào thay đổi, thêm widget riêng:

```text
sum:shop.requests{$env,$api_service} by {route}.as_rate()
```

Giới hạn số đường và chọn route có ý nghĩa. Không đưa hàng trăm routes lên cùng một biểu đồ rồi dựa vào legend để điều tra.

### 6.2. Errors: giữ count và tỷ lệ cùng mẫu số

Tạo hai queries trong widget tỷ lệ:

```text
a = sum:shop.requests{$env,$api_service}.as_count()
b = sum:shop.requests{$env,$api_service,outcome:error}.as_count()
```

Trong ô formula, nhập:

```text
100 * b / a
```

Ở đây `a = ...` và `b = ...` mô tả tên query và nội dung tương ứng; khi nhập vào editor, đặt tên query riêng, không dán cả phép gán vào ô metric. Đơn vị formula là percent.

Hai queries phải dùng cùng phạm vi và bucket thời gian. `b` là tập con của `a`, với cùng định nghĩa request hoàn tất. Nếu group theo route, cả hai phải có cùng group-by; không chia một vector theo routes cho một tổng không có cùng ý nghĩa rồi gọi đó là tỷ lệ lỗi từng route.

Thêm widget error count dùng query `b`, unit requests per bucket. Tỷ lệ 50% từ 2 request và tỷ lệ 5% từ 100.000 request mô tả hai tình huống có mức ảnh hưởng khác nhau.

Khi mẫu số bằng 0, tỷ lệ không xác định. Khi dữ liệu thiếu, cũng chưa biết tỷ lệ. Giữ cách hiển thị phù hợp như no data/N/A và ghi chú; đừng biến cả hai thành “0% lỗi” bằng một phép điền mặc định không có bằng chứng.

### 6.3. Không lấy trung bình tỷ lệ để tính tổng kỳ

Ví dụ hai buckets có traffic khác nhau:

| Bucket | Requests | Errors | Error percentage |
| --- | ---: | ---: | ---: |
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |
| Tổng | 1.010 | 15 | Khoảng 1,49% |

Tỷ lệ lỗi toàn kỳ là `100 × 15 / 1.010`, không phải trung bình `1%` và `50%` bằng `25,5%`.

Timeseries formula ở trên là tỷ lệ theo bucket. Nếu thêm một số tổng kỳ, cần tính từ tổng error count và tổng request count của cùng kỳ trước khi chia. Không chọn reducer `avg` của đường phần trăm rồi đặt tên `Overall error rate`.

Để bài thực hành dễ kiểm chứng, có thể dùng hai Query Value hiển thị tổng requests và tổng errors, rồi đối chiếu tỷ lệ toàn kỳ từ hai tổng đó. Nếu cấu hình thêm formula cho số toàn kỳ, dùng chính bộ dữ liệu A/B để xác minh thứ tự aggregate thực tế của widget trước khi nghiệm thu.

Query Value có các lựa chọn rút gọn như `avg`, `sum`, `max` và `last`; cần chọn theo ý nghĩa số muốn hiển thị. [Tài liệu Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

### 6.4. Duration: dùng distribution và percentile đúng tập dữ liệu

Query mẫu:

```text
p50:shop.request.duration{$env,$api_service}
p95:shop.request.duration{$env,$api_service}
```

Chọn hai đường có legend rõ, unit seconds. Nếu dùng millisecond để hiển thị, kiểm tra đổi đơn vị trong widget; không vừa nhân 1.000 trong formula vừa áp một bước chuyển đổi nữa.

Distribution hỗ trợ percentiles trên tập dữ liệu được aggregate, và cần bật khả năng percentile tương ứng trong Metrics Catalog. Không gửi cùng tên metric dưới type khác. [Tài liệu Distributions](https://docs.datadoghq.com/metrics/distributions/).

p95 cho biết mức mà khoảng 95% giá trị trong tập được xét không vượt quá. Nó không phải thời gian của “request thứ 95” trong thứ tự nhận, không phải maximum và không phải phần trăm request lỗi.

Nếu mỗi host đã tự tính một p95 rồi gửi thành gauge, trung bình các gauges đó không trở thành p95 của toàn service. Muốn percentile toàn service, dùng nguồn có khả năng aggregate distribution phù hợp. Tương tự, trung bình p95 theo phút không mặc định là p95 của cả ngày.

Khi traffic ít, p95 có thể thay đổi nhiều theo vài mẫu. Đọc nó cùng số lượng request và mở các traces đại diện nếu cần kiểm tra loại request đang chậm.

### 6.5. Tách route và version khi có câu hỏi

Một route ít traffic nhưng rất chậm có thể bị che trong số tổng. Thêm bảng/top list theo `route` cho latency hoặc errors, rồi drill-down vào scope đã chọn.

So sánh phiên bản cần giữ route, môi trường và loại traffic phù hợp. Phiên bản mới xử lý traffic khác không phải một phép thử đối chứng tự nhiên. Đặt deployment marker để giúp tìm mốc, nhưng không kết luận nguyên nhân chỉ từ việc hai đường đổi cùng lúc.

## 7. Dựng hàng USE cho connection pool và host

Connection pool là tài nguyên có giới hạn rõ, thuận tiện để thấy khác nhau giữa utilization và saturation. Host metrics cung cấp góc nhìn hạ tầng song song; chúng không thay thế số đo chờ connection.

### 7.1. Utilization của từng pool instance

Hai queries:

```text
a = max:shop.pool.in_use{$env,$api_service,pool:orders} by {host,instance,pool}
b = max:shop.pool.capacity{$env,$api_service,pool:orders} by {host,instance,pool}
```

Formula:

```text
100 * a / b
```

Tiêu đề `Orders pool in-use / configured capacity (%)`, group theo cùng định danh instance. Trong hợp đồng này, mỗi group có một nguồn đo; `max` ở space aggregation không được dùng để ghép các nguồn trùng hoặc sửa dữ liệu mâu thuẫn.

Ví dụ instance A dùng 18/20 connections thì utilization là 90%. Instance B dùng 1/20 thì là 5%. Một số trung bình của fleet có thể làm người đọc bỏ qua A, nên giữ bảng hoặc đường theo instance.

Nếu cần tỷ lệ fleet, phép `sum(in_use) / sum(capacity)` trả lời câu hỏi khác với instance cao nhất. Ghi rõ phạm vi và dùng các mẫu được lấy trong cùng khoảng; không lấy `max in_use` ở một thời điểm chia cho `min capacity` ở thời điểm khác rồi gọi đó là một phép đo đồng thời.

### 7.2. Saturation: số lượt đang chờ

Query:

```text
max:shop.pool.pending{$env,$api_service,pool:orders} by {host,instance,pool}
```

Đơn vị là pending acquisition, không phải percent. Dùng timeseries để thấy thời gian bắt đầu, độ dài và instance tập trung. Nếu có metric wait duration phù hợp, thêm nó để biết các lượt chờ kéo dài bao lâu.

Utilization cao mà pending bằng 0 chưa chứng minh người dùng đã phải chờ. Pending tăng là bằng chứng trực tiếp hơn về việc có nhu cầu chưa được phục vụ ở pool đang đo. Tuy nhiên, vẫn cần traces/logs hoặc số đo database để tìm vì sao connection chưa được trả về.

### 7.3. Errors của tài nguyên: acquisition timeouts

Query:

```text
sum:shop.pool.timeouts{$env,$api_service,pool:orders} by {host,instance,pool}.as_count()
```

Tiêu đề `Orders pool acquisition timeouts (count per bucket)`. Đây là lỗi lấy tài nguyên theo hợp đồng, không phải error percentage của API.

Một pool timeout có thể được ứng dụng retry hoặc chuyển thành phản hồi lỗi. Số pool timeouts và số failed requests không nhất thiết bằng nhau; không cộng hai số để tạo một chỉ số “tổng lỗi hệ thống”.

### 7.4. Bổ sung CPU và load của host

Với hệ thống host Linux mẫu, tạo:

```text
a = avg:system.cpu.user{$env,$host} by {host}
b = avg:system.cpu.system{$env,$host} by {host}
```

Formula `a + b`, tiêu đề `Host CPU user + system (%)`. Hai metrics có đơn vị percent; không nhân 100 lần nữa. Đây là tổng hai trạng thái CPU được chọn, không mô tả mọi trạng thái như steal hoặc I/O wait.

Thêm widget:

```text
avg:system.load.norm.1{$env,$host} by {host}
```

Datadog định nghĩa `system.load.norm.1` là load trung bình một phút chuẩn hóa theo số CPUs và chỉ có trên Linux; `system.cpu.user`/`system.cpu.system` là percent của trạng thái tương ứng. [Tài liệu System Check](https://docs.datadoghq.com/integrations/system/).

Ghi load là tín hiệu bổ sung cần diễn giải, không dán nhãn nó là độ dài CPU run queue đo trực tiếp. Load thay đổi có thể cần kiểm tra thêm nguồn chờ khác; một ngưỡng số đơn lẻ chưa chứng minh CPU là nguyên nhân.

System widgets dùng `$env` và `$host`, không bắt buộc `$api_service`. Nếu một host chạy nhiều services, CPU host không tự cho biết checkout đã dùng bao nhiêu. Muốn phân bổ tới container/process cần nguồn và phép đo tương ứng.

### 7.5. Ghi những ô USE chưa có số đo

Bài minh họa đủ U/S/E cho pool và một phần tín hiệu host. Nó không phải checklist đầy đủ cho CPU, memory, disk, network và mọi dependency. Với tài nguyên chưa có metric saturation hoặc error đáng tin, ghi `chưa có số đo` và đường điều tra tiếp.

Không gắn server error HTTP vào ô CPU Errors chỉ để bảng USE trông đủ ba cột. Một lỗi ứng dụng không tự mô tả lỗi phần cứng hoặc lỗi cấp phát tài nguyên.

## 8. Dựng hàng hành trình người dùng

### 8.1. Hiển thị lưu lượng nghiệp vụ backend

Queries:

```text
sum:shop.checkout.started{$env,$api_service,$journey}.as_count()
sum:shop.checkout.completed{$env,$api_service,$journey}.as_count()
```

Dùng bars theo thời gian hoặc Query Value với `sum` cho tổng trong kỳ, unit attempts/orders. Ghi rõ completed là đơn được xác nhận trong kỳ, không phải mọi attempt đã bắt đầu trong kỳ đó đều đã được xử lý xong.

Ví dụ 15 phút hiện tại có 100 starts nhưng 110 completions vì một số attempts bắt đầu trước cửa sổ. Phép `completed / started` có thể vượt 100%; đó không phải conversion của một cohort chung.

Nếu muốn conversion theo attempt, cần theo dõi cùng một nhóm bắt đầu, quy tắc kết thúc, deduplication và thời gian chờ kết quả. Không sửa con số bằng cách chặn tỷ lệ ở 100% rồi giữ tên conversion.

### 8.2. Tạo funnel từ các bước RUM

Trong RUM Explorer, chọn đúng web application, môi trường và khoảng thời gian. Xác nhận có ba actions đã định nghĩa trước khi dựng funnel:

```text
checkout_started → payment_submitted → order_confirmed
```

RUM hỗ trợ phân tích funnel từ các views/actions và cho biết chuyển đổi qua workflow. [Tài liệu RUM Visualize — Funnels](https://docs.datadoghq.com/real_user_monitoring/explorer/visualize/#funnels).

Đọc rõ đơn vị đếm, quy tắc nối bước và cửa sổ chuyển đổi mà công cụ đang dùng. Nếu nền tảng phân tích không biểu diễn được cohort nghiệp vụ bạn cần, ghi giới hạn; không tự đổi ý nghĩa kết quả thành số đơn hoàn thành theo attempt.

Khi giao diện/tài khoản hỗ trợ đưa visualization phù hợp lên dashboard, kiểm tra lại scope sau khi thêm. Nếu không hỗ trợ trực tiếp, đặt link tới phân tích đã lưu và ghi các điều kiện cần giữ. Một link có phạm vi đúng hữu ích hơn một bar chart ba event counts được đặt tên là funnel dù chưa nối hành trình.

### 8.3. Tìm action và frontend errors của bước checkout

Với event type Action và dữ liệu mẫu đã có, một filter minh họa là:

```text
env:lab @action.name:payment_submitted
```

Tên custom action được thể hiện trong `action.name`; chọn application đúng và kiểm tra event thực tế trước khi dùng filter. [Tài liệu Browser RUM Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#action-attributes).

Để xem frontend errors, chọn event type Error và scope tới views/bước checkout bằng thuộc tính thực tế đã xác nhận. Không dán action filter sang errors nếu schema nguồn không có trường đó. Custom attributes dùng để phân tích có thể cần khai báo facet/measure phù hợp. [Tài liệu Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Một widget event count trả lời có bao nhiêu errors được quan sát. Muốn “tỷ lệ session có lỗi”, cần tử số là các sessions có lỗi và mẫu số là cùng tập sessions được quan sát; số error events chia pageviews là đại lượng khác.

### 8.4. Duration của checkout đã hoàn thành

Query:

```text
p95:shop.checkout.duration{$env,$api_service,$journey}
```

Đơn vị seconds, tên `Completed checkout duration p95`. Metric chỉ có samples của attempts hoàn thành, nên không bao gồm thời gian chờ của attempts vẫn đang treo hoặc đã rời bỏ.

Có thể thấy duration của completed attempts giảm trong lúc conversion giảm vì những attempts chậm nhất không hoàn thành. Đọc duration cùng funnel và throughput; một đường latency đẹp hơn chưa chứng minh toàn bộ trải nghiệm tốt hơn.

## 9. Nối dashboard với logs, traces và thay đổi triển khai

### 9.1. Mỗi hàng có một đường điều tra tiếp

| Điểm bắt đầu | Nguồn mở tiếp | Ngữ cảnh cần giữ |
| --- | --- | --- |
| Error percentage tăng ở một route | Logs và traces của API | Env, service, route, thời gian |
| p95 tăng trên một version | Traces đại diện của version đó | Route, version và phạm vi duration |
| Pool pending tăng ở instance A | Pool/application logs, traces, dữ liệu database | Host/instance/pool, thời gian |
| CPU host A thay đổi | Host/process/container view phù hợp | Host và thời gian |
| Funnel rơi ở payment step | RUM events/views/errors | Application, môi trường, bước và thời gian |

Context links của Datadog có thể nối widget sang các trang dữ liệu khác và truyền filters/time range khi phù hợp; một click trên timeseries có thể mang phạm vi bucket được chọn. [Tài liệu Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Sau khi thêm link, mở thử từ một series cụ thể và đọc filter thực tế ở trang đích. Nếu khoảng bucket quá hẹp để xem chuỗi trước/sau lỗi, mở rộng có chủ đích và ghi lại khoảng mới. Đừng cho rằng link có tên `Logs` thì mặc định đã có mọi filter bạn cần.

### 9.2. Giữ ngữ cảnh mà không làm lộ dữ liệu

Dùng các trường scope cần thiết trong link; tránh đưa tokens, email, raw query parameters của người dùng hoặc bí mật cấu hình vào URL. Link có thể được sao chép cùng dashboard hoặc ghi lại trong lịch sử trình duyệt.

Một link tĩnh tới runbook cần có owner và nội dung phù hợp với triệu chứng. Một link tới toàn bộ Log Explorer không có scope là điểm xuất phát yếu hơn link đã được kiểm tra từ env/service/route hiện tại.

Logs/traces chỉ giúp nối sâu khi việc instrument và correlation đã có. Nếu không có trace ID trong log hoặc không còn trace tương ứng, ghi giới hạn và dùng timestamp cùng các thuộc tính đáng tin; không khẳng định đã nối đúng request chỉ vì hai sự kiện xảy ra gần nhau.

### 9.3. Đặt timeline thay đổi cạnh bằng chứng

Thêm events/annotations về deployment, thay đổi cấu hình hoặc mốc thử nghiệm khi có nguồn ghi nhận phù hợp. Ghi thời điểm, phạm vi và phiên bản; tránh đặt một marker chung cho mọi services nếu rollout diễn ra nhiều đợt.

Hai tín hiệu đổi gần nhau giúp chọn giả thuyết. Muốn kết luận thay đổi triển khai gây lỗi, cần thêm bằng chứng như khác biệt giữa nhóm, trace chậm, lỗi cụ thể hoặc kết quả tái hiện có kiểm soát.

Không dùng một marker deployment thay cho nhãn version trong dữ liệu nếu mục tiêu là so sánh request giữa phiên bản cũ và mới.

## 10. Chọn cách trình bày để đọc đúng trong lúc có sự cố

### 10.1. Đơn vị, trục và reducer phải nhất quán

Một đường rate có unit requests/second, count có unit requests/bucket, gauge có unit tại thời điểm quan sát. Không gắn cùng nhãn `requests` cho cả ba rồi kỳ vọng người đọc hiểu từ hình dạng.

Với Query Value, ghi đó là tổng trong kỳ, giá trị cuối hay giá trị lớn nhất. `Last` không thay thế tổng và `max` không mô tả thời gian hệ thống ở mức đó bao lâu. Nếu hiển thị một duration percentile của cả kỳ, dùng cách tính trên tập distribution của kỳ được hỗ trợ; không rút gọn bằng trung bình các percentile theo bucket.

Khi đặt một đường tham chiếu, ghi đơn vị và nguồn của nó. Ví dụ đường `0,5 seconds` là mục tiêu minh họa của lab, không phải chuẩn mặc định cho mọi checkout API. Quyết định mục tiêu thực tế cần dựa trên nhu cầu người dùng và đặc điểm service.

### 10.2. Màu sắc hỗ trợ ngữ nghĩa

Có thể dùng một bảng màu ổn định: traffic màu trung tính, latency một màu dễ nhận, errors màu cảnh báo. Giữ legend và nhãn để nội dung vẫn đọc được khi không phân biệt rõ màu.

Không tô xanh những widget chưa có dữ liệu. Không tô đỏ utilization chỉ vì nó cao hơn một con số tùy chọn khi chưa có mục tiêu và ngữ cảnh tài nguyên. Một connection pool dùng 90% trong khoảng ngắn có thể cần theo dõi, nhưng pending và timeout mới giúp hiểu ảnh hưởng đang thấy.

Màu của Query Value không tự tạo monitor. Alerting cần định nghĩa riêng về phép đo, cửa sổ, mẫu số tối thiểu và hành động; dashboard chỉ cung cấp ngữ cảnh quan sát.

### 10.3. Top list và group-by có giới hạn

Dùng top list để tìm nhóm cần mở tiếp, không mô tả nó là toàn bộ hệ thống. Tổng các dòng đang thấy có thể không bằng tổng mọi nhóm nếu chỉ hiển thị một phần.

Một route thiếu tag hoặc một instance không phát metric có thể không nằm trong danh sách. Khi dùng group-by, kiểm tra dữ liệu thiếu chiều và ghi rõ đường về view tổng. Tăng số groups đến mức không đọc được không giải quyết vấn đề thiếu dữ liệu.

### 10.4. Phân biệt zero, no traffic và no data

| Trạng thái | Ý nghĩa cần kiểm tra | Cách trình bày |
| --- | --- | --- |
| Có requests, zero errors đã được xác nhận | Hệ thống có xử lý trong phạm vi và chưa ghi lỗi theo quy tắc | Có thể hiển thị 0 theo hợp đồng nguồn |
| Không có requests trong kỳ | Tỷ lệ lỗi chưa có mẫu số | Không trình bày là 100% thành công |
| Metric không tới hoặc filter không khớp | Chưa có bằng chứng cho phạm vi đang xem | No data/N/A và hướng kiểm tra nguồn |
| Có requests nhưng không có error series | Có thể chưa từng phát series, có thể thiếu telemetry | Xác minh emission trước khi điền zero |
| RUM không quan sát được một nhóm | Chưa biết hành trình của nhóm đó | Ghi giới hạn coverage, không suy là không có người dùng |

Nếu nguồn count cần biểu diễn zero rõ ràng, thiết kế việc phát số đo và kiểm tra nhịp thu tương ứng. Việc thay gap bằng zero ở widget chỉ được dùng khi hợp đồng dữ liệu và trạng thái thu hỗ trợ cách hiểu đó.

## 11. Thực hành bằng các tình huống có kiểm soát

Thực hiện trong môi trường lab với dữ liệu giả. Có thể dùng bộ phát số đo mẫu theo hợp đồng hoặc một ứng dụng demo có tính năng mô phỏng lỗi. Không cần tái hiện mọi lỗi bằng thao tác vào hạ tầng thật để học cách đọc dashboard.

Mỗi tình huống ghi mốc bắt đầu/kết thúc, scope, giả thuyết và bằng chứng mong đợi trước khi chạy. Kết thúc thì trả môi trường về trạng thái ban đầu và giữ một khoảng baseline để so sánh.

### 11.1. Baseline: số liệu dễ tính bằng tay

Chọn một cửa sổ hoàn chỉnh có số request đã biết. Ví dụ dữ liệu giả của lab trong 10 phút:

```text
Requests hoàn tất: 1.200
Server errors theo hợp đồng: 12
Tốc độ hoàn tất trung bình: 2 requests/second
Tỷ lệ lỗi toàn kỳ: 1%
Pool instance A: 4/20 connections đang dùng, pending 0
Pool timeouts: 0 theo dữ liệu nguồn đã xác nhận
```

Đối chiếu tổng count và unit rate. Không yêu cầu mọi bucket hiển thị đúng 2 nếu traffic không phát đều; điều cần phân biệt là số trung bình của kỳ với giá trị tại từng bucket.

Latency cần distribution mẫu riêng, không tính được chỉ từ hai con số request và errors. Đừng ghi một p95 kỳ vọng nếu chưa định nghĩa tập duration được phát.

### 11.2. Pool chờ tăng trong khi CPU chưa cao

Tạo một tình huống mẫu mà pool có nhiều connections đang dùng, pending tăng và một số acquisition timeouts. Có thể mô phỏng trực tiếp các số đo để kiểm tra dashboard; nếu tạo tải thật, giới hạn scope và cơ chế dừng trong lab.

Luồng đọc mong đợi:

1. Kiểm tra hành trình: số completed hoặc funnel có thay đổi không?
2. RED: latency/error thay đổi lúc nào và route nào tập trung?
3. USE: instance nào gần capacity, pending và timeouts diễn biến ra sao?
4. Host CPU có thay đổi đồng thời không?
5. Mở traces/logs để phân biệt DB chậm, connection giữ lâu hoặc pool cấu hình chưa phù hợp.

Không kết luận cần tăng pool size chỉ từ utilization cao. Một pool lớn hơn có thể chuyển áp lực xuống database; quyết định xử lý cần bằng chứng của tài nguyên phía sau và mục tiêu vận hành.

### 11.3. Frontend lỗi trước khi gửi thanh toán

Dùng một lỗi demo có kiểm soát hoặc bộ events mẫu khiến người dùng bắt đầu checkout nhưng không tới `payment_submitted`. Backend API có thể vẫn có error percentage thấp vì những người dùng đó chưa gửi request tới nó.

Hàng hành trình phải giúp thấy thay đổi bước, cùng frontend errors hoặc events liên quan. Hàng RED cần được đọc theo traffic thực nhận, không dùng nó để phủ nhận triệu chứng frontend.

Mở một hành trình đại diện trong phạm vi RUM được quan sát, kiểm tra view/action và mốc lỗi. Nếu chỉ có event counts rời rạc, ghi rằng chưa có bằng chứng đủ để nối toàn bộ hành trình của cùng một người/attempt.

### 11.4. Một instance có vấn đề bị che trong tổng

Tạo hoặc phát dữ liệu cho hai pool instances: A gần giới hạn và pending cao, B còn nhiều capacity. View fleet có thể trông tương đối ổn trong khi A bị nghẽn.

Widget theo `host,instance,pool` phải giúp chọn A. Chuyển filter host và mở link tới đúng dữ liệu của A; xác minh scope tại trang đích. Không dùng trung bình utilization của hai instances làm kết luận cho mọi request.

### 11.5. Kiểm tra biến mất dữ liệu

Dừng bộ phát dữ liệu mẫu hoặc chọn một scope chắc chắn không có dữ liệu, rồi quan sát cách dashboard hiển thị. Bài tập nhằm xác minh rằng gaps không trở thành “không lỗi, độ trễ bằng 0” và người đọc biết bước kiểm tra nguồn tiếp theo.

Sau đó khôi phục phát dữ liệu và xác nhận telemetry mới xuất hiện. Đừng thay query thành toàn bộ môi trường chỉ để widget có đường vẽ mà bỏ mất scope đã chọn.

## 12. Nghiệm thu dashboard của bài thực hành

### 12.1. Kiểm tra các phạm vi bằng một ma trận nhỏ

| Thao tác | Điều cần quan sát |
| --- | --- |
| Chọn `env=lab` | Các widgets đọc đúng nguồn của lab, phần không ánh xạ được có chú thích |
| Chọn API service | RED/pool/backend journey đổi đúng scope; RUM không bị ép tên API |
| Chọn một host | Host widgets đổi đúng; phần service tổng còn lại được mô tả rõ |
| Chọn một route ở view điều tra | Error numerator/denominator và latency giữ cùng route |
| Đổi 15 phút thành một giờ | Counts, rates và độ phân giải vẫn được hiểu đúng |
| Mở logs/traces từ một series | Scope và thời gian tại đích khớp hoặc giới hạn được nêu |
| Chọn khoảng không có traffic | Tỷ lệ không được trình bày như thành công chắc chắn |

Đây là tiêu chí người học dùng để nghiệm thu sản phẩm của bài. Khi chưa có dữ liệu cho một ô, đánh dấu chưa thực hiện và nêu phần cần chuẩn bị; không ghi PASS theo suy đoán từ cấu hình.

### 12.2. Hồ sơ bàn giao tối thiểu

Một ghi nhận ngắn nên gồm:

```text
Dashboard và owner:
Mục tiêu / người đọc chính:
Môi trường và saved view dùng khi kiểm tra:
Khoảng thời gian tuyệt đối, timezone:
Nguồn RED, định nghĩa errors, unit duration:
Nguồn USE và tài nguyên chưa có số đo:
Các bước journey, nguồn funnel, quy tắc đếm:
Kết quả đối chiếu count/rate/ratio:
Tình huống đã thử và bằng chứng quan sát:
Links điều tra đã mở thử:
Giới hạn, phần còn thiếu, bước tiếp theo:
```

Nếu có ảnh chụp, giữ tên dashboard, scope và thời gian đọc được. Ảnh không thay thế link tới dashboard hoặc truy vấn nguồn; một ảnh cắt mất bộ lọc dễ làm người sau hiểu sai phạm vi.

### 12.3. Tiêu chí đánh giá sản phẩm

| Nội dung | Đạt khi |
| --- | --- |
| Tác động người dùng | Có bước journey rõ, không đồng nhất API health với checkout thành công |
| RED | Rate, error count/tỷ lệ và duration có định nghĩa cùng unit đúng |
| USE | Tài nguyên được chỉ rõ, utilization tách saturation, error có ý nghĩa với tài nguyên |
| Phép tổng hợp | Biết khác nhau giữa count/rate/gauge, ratio theo bucket/tổng kỳ và percentile |
| Bộ lọc | Mỗi nguồn có scope đúng, thiếu tag không bị che bằng query quá rộng |
| Điều tra | Có đường tới logs/traces/RUM hoặc view tài nguyên đã kiểm tra |
| Dữ liệu thiếu | Zero, no traffic và no data được phân biệt |
| Chi phí và dữ liệu | Tags có phạm vi được kiểm soát, không đưa định danh cá nhân vào metrics |
| Bàn giao | Người khác biết cách mở view, đọc giới hạn và chọn bước tiếp theo |

Không đánh giá dashboard chỉ bằng số widgets. Một bản ngắn nhưng đúng nghĩa và có đường điều tra cụ thể có thể hỗ trợ tốt hơn một màn hình dài mà không rõ mẫu số hoặc phạm vi.

## 13. Duy trì dashboard sau lần thực hành đầu

Gắn owner cho dashboard và cập nhật mô tả khi đổi metric, route, service hoặc bước nghiệp vụ. Một thay đổi instrument làm lỗi từ “5xx” thành “mọi phản hồi không 2xx” là thay đổi ngữ nghĩa, cần ghi mốc để người đọc không so sánh hai kỳ như cùng định nghĩa.

Khi thêm widget, viết câu hỏi nó trả lời và nguồn cần dùng. Nếu không giúp một quyết định cụ thể hoặc trùng với biểu đồ hiện có, xem lại bố cục trước khi thêm chiều group-by mới.

Theo dõi các tags có nhiều giá trị và những metrics không còn phục vụ câu hỏi nào. Giữ request/order identifiers trong nguồn chi tiết phù hợp thay vì tăng metric cardinality để thuận tiện cho một lần điều tra. Không tăng mức thu logs/traces/RUM chỉ để làm dashboard đầy hơn khi chưa biết câu hỏi cần trả lời.

Sau mỗi tình huống thực hành hoặc sự cố, ghi nơi người đọc đã bị mất scope, hiểu nhầm unit hoặc phải tìm dữ liệu ngoài dashboard. Dùng những phát hiện đó để cập nhật đường điều tra và định nghĩa. Dashboard tốt giúp chuyển từ tác động người dùng tới bằng chứng service và tài nguyên, đồng thời nói rõ điều telemetry hiện có chưa thể kết luận.