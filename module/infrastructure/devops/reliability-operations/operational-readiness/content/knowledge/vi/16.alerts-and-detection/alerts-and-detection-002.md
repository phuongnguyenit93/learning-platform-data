# Thiết kế cảnh báo theo ảnh hưởng người dùng và mục tiêu dịch vụ

Một hệ thống có thể phát ra hàng nghìn cảnh báo mỗi ngày nhưng vẫn bỏ lỡ sự cố nghiêm trọng. CPU cao có thể chỉ là một đợt xử lý batch bình thường; ngược lại, tỷ lệ checkout thất bại tăng có thể ảnh hưởng trực tiếp đến doanh thu dù CPU và bộ nhớ vẫn ở mức thấp. Cảnh báo hữu ích phải giúp đội vận hành nhận ra dịch vụ đang gây ảnh hưởng gì cho người dùng, mức độ khẩn cấp ra sao và cần hành động nào để giảm tác động.

Thiết kế cảnh báo theo ảnh hưởng người dùng bắt đầu từ các luồng nghiệp vụ và mục tiêu dịch vụ (SLI/SLO), sau đó mới xác định tín hiệu, ngưỡng, thời gian đánh giá, mức độ ưu tiên và người nhận. Mỗi cảnh báo cần có ý nghĩa vận hành rõ ràng: một người hoặc một đội có thể hành động, hành động đó có thể làm giảm tác động, và kết quả có thể được xác minh.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, cảnh báo là một phần của khả năng vận hành production. Dịch vụ cần có ownership, SLI/SLO, error budget, dashboard, on-call, runbook và quy trình ứng phó sự cố. Operational Readiness Review (ORR) cần xác minh rằng các cảnh báo quan trọng phản ánh trải nghiệm người dùng, được chuyển đến đúng người và đã được kiểm thử trong điều kiện gần với vận hành thực tế.

## 1. Bắt đầu từ tác động người dùng

Mục tiêu của cảnh báo là rút ngắn thời gian phát hiện và xử lý sự cố có ý nghĩa. Cảnh báo không phải danh sách mọi metric vượt một ngưỡng kỹ thuật. Một chỉ số chỉ đáng đánh thức on-call khi nó cho thấy người dùng hoặc mục tiêu dịch vụ đang bị ảnh hưởng, hoặc có nguy cơ cao sắp bị ảnh hưởng và cần hành động ngay.

### 1.1. Phân biệt triệu chứng và nguyên nhân

Triệu chứng (symptom) mô tả điều người dùng hoặc hệ thống nghiệp vụ đang trải qua. Nguyên nhân (cause) giải thích vì sao triệu chứng xảy ra.

| Loại tín hiệu | Ví dụ | Cách sử dụng |
|---|---|---|
| User-facing symptom | Checkout success rate giảm, API latency vượt SLO, đăng nhập thất bại | Thường phù hợp để tạo page khi tác động đủ lớn và cần phản ứng ngay |
| Business outcome | Số đơn hoàn tất giảm bất thường, payment authorization lỗi tăng | Phát hiện lỗi nghiệp vụ mà metric hạ tầng có thể bỏ sót |
| Dependency symptom | Database query timeout, payment provider latency tăng | Cần đánh giá xem dependency có đang ảnh hưởng luồng người dùng không |
| Resource/cause signal | CPU cao, memory tăng, disk gần đầy, thread pool saturation | Thường dùng để chẩn đoán hoặc cảnh báo sớm; page khi đã có nguy cơ tác động rõ ràng |
| Predictive/capacity signal | Dự báo disk sẽ đầy trong 2 giờ, certificate sắp hết hạn | Tạo ticket hoặc page theo thời gian còn lại và khả năng can thiệp |

CPU 95% không tự động có nghĩa dịch vụ đang hỏng. Nếu latency, error rate và throughput vẫn đạt mục tiêu, cảnh báo page có thể tạo nhiễu. Tuy nhiên, CPU cao kéo dài kết hợp với queue age tăng và headroom thấp có thể báo trước một sự cố cần xử lý. Tín hiệu nguyên nhân vẫn hữu ích, nhưng nên gắn với mức độ tác động và hành động cụ thể.

### 1.2. Xác định journey và critical user action

Một dịch vụ thường có nhiều endpoint, nhưng người dùng quan tâm đến việc hoàn thành một hành trình:

- Đăng nhập và xác thực.
- Tìm kiếm hoặc xem thông tin.
- Thêm sản phẩm vào giỏ.
- Tạo đơn và xác nhận thanh toán.
- Theo dõi trạng thái giao dịch.
- Nhận thông báo hoặc tải kết quả.

Một endpoint có thể trả HTTP 200 nhưng thao tác nghiệp vụ vẫn thất bại. Ví dụ, API tạo đơn trả thành công nhưng payment authorization không hoàn tất; hoặc API đọc trạng thái trả dữ liệu cũ khiến người dùng không biết giao dịch đã được xử lý chưa. Cần định nghĩa SLI theo kết quả nghiệp vụ, không chỉ theo mã trạng thái HTTP.

Với mỗi journey, ghi rõ:

- Người dùng bắt đầu từ đâu và kỳ vọng kết quả gì.
- Bước nào là bắt buộc, bước nào có thể suy giảm hoặc chạy chậm.
- Điều kiện nào được tính là thành công.
- Lỗi nào ảnh hưởng một người dùng, một tenant, một vùng hay toàn dịch vụ.
- Mức độ và thời gian ảnh hưởng có thể chấp nhận.
- Ai sở hữu journey và ai có quyền điều phối xử lý.

### 1.3. Định nghĩa user impact có thể đo

Các cách đo thường dùng:

- Tỷ lệ request hoặc giao dịch thất bại.
- Số người dùng hoặc tenant bị ảnh hưởng trong một khoảng thời gian.
- Tỷ lệ giao dịch hoàn tất so với số giao dịch bắt đầu.
- Latency ở phân vị p95/p99 so với ngưỡng trải nghiệm.
- Số request bị từ chối hoặc timeout.
- Thời gian người dùng không thể hoàn thành một hành động quan trọng.
- Số lượng tác vụ bị tồn đọng và tuổi của tác vụ cũ nhất.

Không phải mọi dịch vụ đều có thể xác định người dùng bị ảnh hưởng trực tiếp. Khi đó, dùng request class, tenant, region, endpoint hoặc business event làm đại diện, đồng thời ghi rõ giới hạn đo.

## 2. Xây dựng SLI và SLO làm nền cho cảnh báo

SLI (Service Level Indicator) là chỉ số đo một khía cạnh chất lượng dịch vụ. SLO (Service Level Objective) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Cảnh báo nên dựa trên việc dịch vụ đang hoặc sắp không đạt mục tiêu, thay vì chọn ngưỡng tùy ý sau khi nhìn dashboard.

### 2.1. Chọn SLI có ý nghĩa

Các nhóm SLI phổ biến:

| Nhóm SLI | Cách đo | Ví dụ |
|---|---|---|
| Availability | Tỷ lệ sự kiện hợp lệ được xử lý thành công | Tỷ lệ request checkout thành công |
| Latency | Tỷ lệ request hoàn thành dưới một ngưỡng thời gian | 99% truy vấn đơn hàng dưới 500 ms |
| Correctness | Tỷ lệ kết quả đúng theo quy tắc nghiệp vụ | Tỷ lệ đơn không có sai lệch tổng tiền |
| Freshness | Độ trễ dữ liệu so với thời điểm nguồn thay đổi | 99% event được xử lý trong 2 phút |
| Durability | Tỷ lệ dữ liệu đã xác nhận vẫn tồn tại và có thể truy xuất | Tỷ lệ bản ghi giao dịch không bị mất |
| Throughput/capacity | Khả năng xử lý tải trong giới hạn mục tiêu | Số giao dịch hoàn tất mỗi phút ở latency mục tiêu |

Một SLI tốt có định nghĩa rõ tử số, mẫu số, bộ lọc, cửa sổ và nguồn dữ liệu. Ví dụ, availability của API có thể loại trừ request sai định dạng do client, nhưng không được loại các lỗi 5xx do dependency nếu người dùng vẫn chịu tác động.

### 2.2. Chọn SLO và cửa sổ đánh giá

Ví dụ:

- Availability: 99.9% giao dịch hợp lệ thành công trong 30 ngày.
- Latency: 95% request quan trọng hoàn thành trong 400 ms trong 7 ngày.
- Freshness: 99% message được xử lý trong 2 phút trong 30 ngày.

Các mục tiêu này chỉ minh họa cách diễn đạt. Service Owner cần thống nhất mục tiêu với Product Owner, khách hàng nội bộ và các đội phụ thuộc. SLO phải phản ánh kỳ vọng thực tế, không chỉ là mức mà hệ thống hiện tại dễ đạt.

Chọn cửa sổ đủ dài để đo độ tin cậy theo thời gian, đồng thời có cửa sổ ngắn hơn để phát hiện sự cố nhanh. Cửa sổ 30 ngày phù hợp để quản lý error budget tháng; cửa sổ 5 phút hoặc 1 giờ có thể dùng để phát hiện sự cố đang diễn ra.

### 2.3. Error budget

Error budget là phần lỗi được phép trong một cửa sổ SLO. Nếu availability SLO là 99.9%, error budget tương ứng là 0.1% số sự kiện hợp lệ trong cửa sổ đó.

Error budget giúp liên kết vận hành với quyết định phát hành:

- Khi budget còn nhiều, đội có thể tiếp tục các thay đổi trong chính sách rủi ro đã thống nhất.
- Khi budget bị tiêu thụ nhanh, cần ưu tiên độ tin cậy, giảm tốc độ phát hành hoặc tăng kiểm soát.
- Khi budget cạn, tổ chức có thể tạm dừng thay đổi không khẩn cấp cho đến khi độ tin cậy phục hồi.

Error budget không phải chỉ số để đổ lỗi cho on-call. Nó là cơ chế giúp các bên thống nhất đánh đổi giữa tốc độ thay đổi và độ ổn định.

### 2.4. Không nhầm SLO với SLA

SLO là mục tiêu vận hành nội bộ hoặc mục tiêu chất lượng được thống nhất. SLA là cam kết dịch vụ có thể kèm hậu quả thương mại hoặc điều khoản hợp đồng. Một SLO nội bộ thường cần có biên an toàn so với SLA để đội có thời gian phát hiện và khắc phục trước khi vi phạm cam kết bên ngoài.

## 3. Thiết kế cảnh báo theo error budget và burn rate

Ngưỡng cảnh báo cố định như “error rate lớn hơn 5%” có thể bỏ lỡ sự cố ở dịch vụ có SLO rất cao hoặc page quá nhiều ở dịch vụ có baseline lỗi khác. Burn rate liên kết tốc độ tiêu thụ error budget với SLO.

### 3.1. Burn rate là gì?

Burn rate cho biết error budget đang bị tiêu thụ nhanh gấp bao nhiêu lần tốc độ cho phép theo SLO.

~~~text
Burn rate = observed error rate / allowed error rate
~~~

Với availability SLO 99.9%, error rate cho phép là 0.1%. Nếu error rate quan sát được là 1%, burn rate là 10x. Nếu mức đó kéo dài, budget sẽ cạn nhanh hơn nhiều so với kế hoạch.

Một cách ước lượng tỷ lệ budget bị tiêu thụ trong một cửa sổ:

~~~text
Budget consumed = burn rate x (alert window / SLO period)
~~~

Ví dụ, burn rate 6x trong 6 giờ trên SLO period 30 ngày tiêu thụ xấp xỉ 5% error budget tháng. Công thức giả định error budget phân bổ đều theo thời gian và SLI được tính nhất quán; khi dùng thực tế cần xử lý lưu lượng biến động và định nghĩa sự kiện hợp lệ.

### 3.2. Vì sao cần nhiều cửa sổ thời gian

Một cửa sổ ngắn giúp phát hiện sự cố nhanh nhưng dễ bị nhiễu bởi burst nhỏ. Một cửa sổ dài ổn định hơn nhưng có thể làm chậm phát hiện. Multi-window alert kết hợp:

- Cửa sổ ngắn để xác nhận tác động đang xảy ra.
- Cửa sổ dài để xác nhận xu hướng đủ bền và có ý nghĩa.

Ví dụ, chỉ page khi burn rate vượt ngưỡng trong cả cửa sổ 5 phút và 1 giờ. Điều kiện đồng thời giảm cảnh báo do một spike rất ngắn, nhưng vẫn phát hiện khi sự cố kéo dài. Các ngưỡng cụ thể phải được chọn theo SLO period, mức budget muốn tiêu thụ trước khi phản ứng và tốc độ xử lý của đội.

### 3.3. Ví dụ ngưỡng burn rate

Một mô hình tham khảo cho SLO 30 ngày:

| Mức cảnh báo | Burn rate ví dụ | Cửa sổ ngắn/dài | Hành động |
|---|---:|---|---|
| Fast burn | 14.4x | 5 phút và 1 giờ | Page ngay; sự cố có thể tiêu thụ khoảng 2% budget trong 1 giờ |
| High burn | 6x | 30 phút và 6 giờ | Page hoặc high-priority alert; khoảng 5% budget có thể mất trong 6 giờ |
| Moderate burn | 3x | 2 giờ và 1 ngày | Page theo chính sách hoặc ticket ưu tiên; cần điều tra trước khi budget suy giảm nhiều |
| Slow burn | 1.5x | 6 giờ và 3 ngày | Ticket/engineering action; xu hướng kéo dài có thể tiêu thụ budget đáng kể |

Các mức trên là ví dụ phổ biến để minh họa cách chọn multi-window, không phải giá trị mặc định cho mọi dịch vụ. Điều chỉnh theo lưu lượng, SLO, độ trễ phát hiện, khả năng on-call và mức budget tổ chức muốn dành cho sự cố.

### 3.4. Cảnh báo theo latency

Latency SLO có thể được biểu diễn bằng tỷ lệ request nhanh hơn ngưỡng:

~~~text
Latency SLI = requests below threshold / eligible requests
~~~

Nếu 95% request phải hoàn thành dưới 400 ms, phần vượt ngưỡng là bad events theo định nghĩa SLI. Cần tránh chỉ cảnh báo khi p99 tăng mà không xem tỷ lệ request bị ảnh hưởng, bởi p99 có thể biến động khi mẫu nhỏ. Ngược lại, p50 vẫn tốt trong khi p99 rất xấu có thể cho thấy một nhóm người dùng hoặc một luồng cụ thể đang bị ảnh hưởng.

### 3.5. Cảnh báo theo số lượng tối thiểu

Ở dịch vụ có traffic thấp, một hoặc hai request lỗi có thể làm error rate tăng rất cao nhưng không đại diện cho một sự cố diện rộng. Kết hợp tỷ lệ với số mẫu tối thiểu, hoặc dùng synthetic check cho luồng quan trọng. Không đặt điều kiện số mẫu quá cao đến mức sự cố ở dịch vụ ít traffic không bao giờ được phát hiện.

## 4. Chọn page, ticket hay chỉ ghi nhận

Không phải mọi alert đều cần đánh thức người trực. Phân loại theo mức khẩn cấp, tác động và hành động cần thực hiện.

### 4.1. Page

Page khi:

- Người dùng đang bị ảnh hưởng đáng kể hoặc có nguy cơ tức thời.
- Error budget bị tiêu thụ nhanh.
- Sự cố có thể lan rộng nếu không can thiệp ngay.
- Có hành động giảm tác động mà on-call có thể thực hiện.
- Chờ đến giờ làm việc tiếp theo sẽ làm tình hình xấu hơn.

Một page tốt trả lời: điều gì đang hỏng, ai bị ảnh hưởng, bắt đầu khi nào, mức độ ra sao và bước đầu tiên nên làm gì.

### 4.2. Ticket hoặc cảnh báo trong giờ làm việc

Dùng ticket khi:

- Có xu hướng suy giảm nhưng chưa ảnh hưởng đáng kể đến SLO.
- Capacity hoặc certificate cần xử lý trước một deadline.
- Cần điều tra hoặc sửa code nhưng không cần phản ứng ngay trong đêm.
- Một dependency có dấu hiệu rủi ro nhưng có fallback và headroom đủ.

Ticket cần owner, deadline, mức ưu tiên và điều kiện đóng. Nếu không có owner hoặc hạn xử lý, ticket dễ trở thành backlog không được giải quyết.

### 4.3. Informational event

Chỉ ghi nhận hoặc đưa lên dashboard khi sự kiện không yêu cầu hành động ngay, ví dụ deployment thành công, autoscaling bình thường hoặc một job định kỳ hoàn tất. Informational event vẫn hữu ích cho tương quan timeline nhưng không nên gửi cùng kênh page.

### 4.4. Ma trận ưu tiên tham khảo

| Mức | Tác động | Phản ứng |
|---|---|---|
| SEV 1 / Critical | Toàn dịch vụ hoặc luồng trọng yếu không sử dụng được; dữ liệu hoặc an toàn có nguy cơ nghiêm trọng | Page ngay, mở incident, gọi incident commander |
| SEV 2 / High | Một phần đáng kể người dùng/tenant/region bị ảnh hưởng; SLO đang burn nhanh | Page on-call, điều tra và cập nhật theo nhịp incident |
| SEV 3 / Medium | Suy giảm giới hạn, có workaround hoặc headroom còn đủ | Ticket ưu tiên hoặc page theo lịch trực của đội |
| SEV 4 / Low | Tín hiệu sớm, rủi ro tương lai hoặc sự kiện không ảnh hưởng hiện tại | Ticket thường hoặc dashboard |

Mức severity cần được định nghĩa thống nhất với quy trình incident của tổ chức. Không gán SEV chỉ dựa trên tên metric hoặc component; cùng một lỗi database có thể là SEV 1 với dịch vụ giao dịch nhưng chỉ là SEV 3 với báo cáo nền.

## 5. Thiết kế một alert rule có thể hành động

Một alert rule cần có điều kiện rõ ràng, thời gian đánh giá, nhãn định tuyến và nội dung đủ để người nhận bắt đầu xử lý.

### 5.1. Các thành phần của alert

| Thành phần | Nội dung cần xác định |
|---|---|
| Signal | SLI, metric, log-derived metric, synthetic result hoặc event |
| Scope | Service, environment, region, tenant class, endpoint hoặc journey |
| Condition | Ngưỡng, burn rate, số mẫu tối thiểu và phép kết hợp |
| Duration | Thời gian điều kiện phải duy trì trước khi kích hoạt |
| Severity | Page, high, warning, ticket hoặc informational |
| Owner/route | Đội và lịch on-call nhận cảnh báo |
| Runbook | Hướng dẫn chẩn đoán và hành động giảm tác động |
| Context | Baseline, dashboard, release ID, dependency và thời điểm |
| Recovery | Điều kiện tự resolve hoặc xác nhận thủ công |

### 5.2. Đặt thời gian duy trì điều kiện

Tham số kiểu pending duration giúp tránh page do spike ngắn. Tuy nhiên, thời gian chờ phải nhỏ hơn khoảng thời gian có thể gây tác động nghiêm trọng. Một cảnh báo fast burn không nên chờ quá lâu chỉ để giảm nhiễu.

Với sự kiện tức thời có hậu quả nghiêm trọng như mất primary region hoặc phát hiện dữ liệu sai, có thể cần cảnh báo ngay theo event hoặc synthetic check. Với xu hướng như disk growth, có thể dùng thời gian duy trì và dự báo để tránh báo động do dao động ngắn.

### 5.3. Ví dụ rule dựa trên burn rate

Đoạn YAML sau minh họa cấu trúc logic, không gắn với một hệ thống rule engine cụ thể:

~~~yaml
alert:
  name: CheckoutAvailabilityFastBurn
  service: checkout
  sli: successful_eligible_requests
  slo:
    target: 0.999
    period: 30d
  condition:
    burn_rate_short: 14.4
    short_window: 5m
    burn_rate_long: 14.4
    long_window: 1h
    require_both_windows: true
    minimum_request_count: 100
  severity: page
  route: checkout-oncall
  annotations:
    summary: "Checkout đang tiêu thụ error budget nhanh"
    runbook: "runbooks/checkout-availability.md"
~~~

Trong triển khai thực tế, cần kiểm tra cách rule engine tính tỷ lệ, xử lý mẫu bằng 0, missing data, counter reset và label. Không để phép chia cho mẫu số bằng 0 tạo NaN hoặc trạng thái alert không xác định. Cũng cần xác minh rule dùng đúng định nghĩa eligible request của SLI.

### 5.4. Ví dụ PromQL minh họa

~~~promql
(
  sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
  /
  sum(rate(http_requests_total{service="checkout"}[5m]))
) / 0.001
~~~

Biểu thức trên ước lượng burn rate 5 phút cho availability SLO 99.9%, với giả định metric và label đã phân loại đúng request lỗi và tổng request hợp lệ. Trong hệ thống thật, nên lọc theo journey/endpoint, xử lý traffic thấp, và ghép điều kiện cửa sổ dài trước khi page.

### 5.5. Missing data và telemetry failure

Không có dữ liệu không đồng nghĩa với không có lỗi. Alert rule cần quy định rõ:

- Không có sample trong thời gian dự kiến: báo telemetry gap hoặc unknown state.
- Exporter/collector mất heartbeat: cảnh báo observability riêng.
- Query backend lỗi: phân biệt query error với metric bằng 0.
- Một region mất dữ liệu: không coi tổng service vẫn xanh nếu region đó quan trọng.
- Dữ liệu trễ: dùng freshness/ingest lag để đánh dấu kết quả chưa đáng tin.

Alerting system cần có monitoring-of-monitoring và kênh dự phòng để phát hiện khi chính pipeline cảnh báo không hoạt động.

## 6. Gắn cảnh báo với owner và runbook

Một alert không có owner thường chỉ tạo thêm thông báo. Mỗi alert cần route đến đội chịu trách nhiệm và có người thay thế khi primary on-call không phản hồi.

### 6.1. Ownership

Thông tin ownership tối thiểu:

- Service Owner hoặc team sở hữu SLI/SLO.
- On-call schedule và escalation contact.
- Dependency owner nếu cảnh báo thuộc một hệ thống dùng chung.
- Người có quyền thay đổi traffic, cấu hình hoặc feature flag.
- Incident commander hoặc vai trò điều phối cho sự cố lớn.

Không route tất cả alert đến một đội vận hành chung nếu đội đó không có quyền hoặc kiến thức để xử lý. Có thể dùng một đầu mối tiếp nhận nhưng phải có quy tắc chuyển cấp và thời gian phản hồi.

### 6.2. Nội dung page

Một page nên chứa:

- Tên dịch vụ, environment, region và journey bị ảnh hưởng.
- Mô tả triệu chứng bằng ngôn ngữ vận hành.
- Mức SLO hiện tại, burn rate hoặc mức vượt ngưỡng.
- Thời điểm bắt đầu và thời gian kéo dài.
- Số lượng request/giao dịch hoặc nhóm người dùng bị ảnh hưởng.
- Release/config change gần nhất nếu có.
- Link dashboard và truy vấn đã lọc đúng scope.
- Link runbook, owner và kênh incident.

Tránh đưa secret, token hoặc dữ liệu cá nhân vào alert payload. Link dashboard cần hoạt động với quyền của on-call; runbook cần có bản truy cập được khi dashboard chính gặp sự cố.

### 6.3. Runbook phải bắt đầu từ hành động

Runbook gắn với alert nên hướng dẫn:

1. Xác minh triệu chứng và phạm vi ảnh hưởng.
2. Kiểm tra SLI/SLO, baseline và các dashboard liên quan.
3. Xác định release, dependency hoặc thay đổi gần nhất.
4. Thực hiện hành động giảm tác động an toàn: pause rollout, giảm tải, tắt feature hoặc chuyển traffic nếu phù hợp.
5. Xác minh người dùng đã phục hồi.
6. Mở rộng điều tra nguyên nhân và cập nhật incident.

Runbook không nên chỉ liệt kê hàng chục dashboard. Nó cần giúp on-call quyết định bước tiếp theo và biết khi nào phải chuyển cấp.

## 7. Giảm nhiễu và quản lý vòng đời cảnh báo

Alert fatigue xuất hiện khi người trực nhận quá nhiều cảnh báo không hành động được, lặp lại hoặc không liên quan đến tác động. Hệ quả là phản ứng chậm, bỏ qua page quan trọng và mất niềm tin vào hệ thống.

### 7.1. Deduplication và grouping

Nhiều instance có thể phát cùng một triệu chứng. Thay vì gửi một page cho mỗi pod, nhóm theo service, region, journey hoặc incident fingerprint. Tuy nhiên, không gộp các sự cố độc lập có owner hoặc hành động khác nhau.

Grouping key cần đủ ổn định để deduplicate nhưng vẫn giữ được chiều phân tích quan trọng. Ví dụ, nhóm theo service và region có thể hợp lý; nhóm toàn bộ tenant có thể che một tenant lớn đang bị ảnh hưởng riêng.

### 7.2. Inhibition và dependency suppression

Nếu một dependency gốc bị down, hàng loạt service downstream có thể phát alert. Inhibition có thể giảm thông báo thứ cấp khi đã có alert nguyên nhân gốc. Cần giữ tín hiệu user impact của từng dịch vụ nếu chúng giúp xác định phạm vi và mức độ.

Không suppress tất cả alert downstream chỉ vì database có alert. Có thể database lỗi nhưng chỉ một luồng bị ảnh hưởng; hoặc một service có fallback nên không cần page riêng. Quy tắc suppression phải được kiểm thử để tránh che incident độc lập.

### 7.3. Maintenance window và silence

Silence có thể dùng trong maintenance đã được phê duyệt, nhưng cần:

- Owner, lý do, phạm vi và thời gian kết thúc.
- Giới hạn service/alert cụ thể.
- Tự hết hạn và có audit.
- Giữ lại các cảnh báo an toàn hoặc user-impact quan trọng nếu cần.
- Kiểm tra alert trở lại sau maintenance.

Không dùng silence vô thời hạn để xử lý alert nhiễu. Nếu một cảnh báo thường xuyên bị mute, cần sửa signal, threshold hoặc hệ thống gây ra nó.

### 7.4. Auto-resolve và recovery notification

Alert nên tự resolve khi điều kiện phục hồi đủ ổn định, nhưng tránh dao động giữa firing và resolved. Dùng recovery threshold, thời gian ổn định hoặc hysteresis khi phù hợp. Khi alert resolve, cập nhật người nhận và incident record; không tự đóng incident nếu còn hành động khắc phục hoặc đánh giá dữ liệu.

### 7.5. Review định kỳ

Mỗi alert cần được xem xét:

- Có từng kích hoạt không?
- Có dẫn đến hành động hữu ích không?
- Có page nhầm hoặc bỏ lỡ sự cố thật không?
- Owner và runbook còn đúng không?
- Ngưỡng có phù hợp với SLO và baseline mới không?
- Có thể chuyển page thành ticket hoặc bỏ alert không?
- Alert có trùng với alert khác hoặc bị suppression sai không?

Alert không bao giờ kích hoạt không nhất thiết là alert tốt; có thể rule sai, metric thiếu hoặc điều kiện không thể xảy ra. Cần test có kiểm soát.

## 8. Cảnh báo capacity và rủi ro trước khi ảnh hưởng người dùng

Không phải cảnh báo nào cũng dựa trực tiếp trên SLO. Một số tín hiệu cần phát hiện sớm vì nếu chờ đến lúc người dùng bị ảnh hưởng thì không còn đủ thời gian khắc phục.

Ví dụ:

- Disk dự kiến đầy trước lần backup kế tiếp.
- Certificate hết hạn trước cửa sổ bảo trì gần nhất.
- Queue age tăng liên tục và dự báo vượt SLA xử lý.
- Database connection headroom giảm trong lúc traffic tăng.
- Backup restore point tiến gần RPO.
- Secret hoặc credential sắp hết hạn.
- Error budget còn ít và lịch phát hành có thay đổi rủi ro cao.

Với predictive alert, cần ghi rõ mô hình dự báo, dữ liệu đầu vào, độ tin cậy và thời gian lead. Cảnh báo “disk sẽ đầy trong 3 giờ” chỉ hữu ích nếu có owner và hành động có thể hoàn tất trước 3 giờ. Nếu dự báo quá nhiễu, dùng ticket theo xu hướng và ngưỡng capacity thực tế.

## 9. Kiểm thử cảnh báo trước production

Không nên đợi sự cố thật mới biết alert có hoạt động. Kiểm thử cần xác minh từ metric đến người nhận, bao gồm rule, routing, escalation và runbook.

### 9.1. Unit test cho rule

Kiểm tra các trường hợp:

- Giá trị ngay dưới, bằng và trên ngưỡng.
- Cửa sổ ngắn đạt nhưng cửa sổ dài không đạt.
- Cửa sổ dài đạt nhưng cửa sổ ngắn không đạt.
- Traffic bằng 0 hoặc mẫu quá nhỏ.
- Missing data, stale data và counter reset.
- Label thiếu, sai service hoặc sai environment.
- Recovery threshold và thời gian ổn định.

### 9.2. Integration test cho alert path

Tạo tín hiệu canary hoặc event thử để xác minh:

1. Metric/log/synthetic được ingest.
2. Rule evaluator nhận dữ liệu và chuyển trạng thái.
3. Alert manager grouping/dedup/inhibition đúng.
4. Notification provider nhận yêu cầu.
5. Đúng on-call hoặc route thử nhận thông báo.
6. Link dashboard và runbook mở được với quyền thực tế.
7. Recovery event được gửi khi điều kiện phục hồi.

Không chỉ kiểm tra provider trả về “accepted”. Khi cần chứng minh on-call thực sự nhận, dùng test schedule hoặc diễn tập đã thống nhất và có xác nhận.

### 9.3. Game day và fault injection

Có thể mô phỏng:

- Tăng latency ở một dependency trong môi trường kiểm thử.
- Làm một nhóm request trả lỗi có kiểm soát.
- Tạo queue backlog hoặc dừng consumer thử.
- Tăng tải để kiểm tra saturation alert.
- Ngắt telemetry exporter để kiểm tra monitoring-of-monitoring.
- Làm hỏng notification route thử để kiểm tra kênh dự phòng.

Game day cần phạm vi, người điều phối, ngưỡng dừng và kế hoạch khôi phục. Không gây lỗi có chủ ý trên production nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

### 9.4. Tiêu chí chấp nhận

Một cảnh báo quan trọng chỉ được coi là sẵn sàng khi:

- Signal phản ánh đúng user impact hoặc rủi ro dịch vụ.
- Điều kiện, cửa sổ và threshold phù hợp SLI/SLO.
- Không page quá mức do traffic thấp hoặc missing data.
- Alert đến đúng owner trong thời gian mục tiêu.
- Nội dung có context, dashboard và runbook.
- Người nhận biết hành động đầu tiên và có quyền thực hiện.
- Recovery/resolve hoạt động đúng.
- Alert pipeline có kiểm tra độc lập và fallback phù hợp.

## 10. Ví dụ: thiết kế alert cho checkout

Giả sử checkout có availability SLO 99.9% trong 30 ngày và latency SLO yêu cầu 95% request hoàn thành dưới 700 ms. Luồng quan trọng gồm tạo đơn và authorization thanh toán.

**SLI availability:** số giao dịch hợp lệ hoàn tất thành công chia cho tổng số giao dịch hợp lệ bắt đầu. Request bị lỗi do payment provider vẫn tính là lỗi nếu người dùng không thể hoàn thành giao dịch. Request sai đầu vào có thể được phân loại riêng nếu định nghĩa SLI loại trừ rõ ràng.

**SLI latency:** tỷ lệ request thuộc luồng checkout hoàn tất dưới 700 ms. Theo dõi thêm p95/p99 để chẩn đoán nhưng quyết định SLO dựa trên định nghĩa đã công bố.

**Fast burn:** nếu error budget bị tiêu thụ 14.4 lần tốc độ cho phép trong cả cửa sổ 5 phút và 1 giờ, page checkout on-call. Page gồm burn rate, số giao dịch lỗi, region, dependency và release gần nhất.

**Latency regression:** nếu tỷ lệ request dưới 700 ms giảm dưới mục tiêu trong cửa sổ đủ mẫu, tạo page hoặc high-priority alert tùy mức độ và budget burn. Nếu chỉ p99 tăng trong một nhóm nhỏ nhưng SLI vẫn đạt, có thể tạo ticket điều tra thay vì page.

**Dependency alert:** payment provider timeout tăng là tín hiệu nguyên nhân. Nếu checkout success rate vẫn đạt nhờ fallback hoặc provider phụ, có thể là warning; nếu success rate giảm và burn rate tăng, page theo user impact.

**Capacity alert:** connection pool sử dụng trên 85% liên tục và queue wait tăng có thể tạo cảnh báo sớm cho team checkout/platform. Ngưỡng 85% chỉ là ví dụ; cần xác định theo headroom và hành vi autoscaling.

**Ownership:** checkout service owner chịu trách nhiệm SLO; checkout on-call tiếp nhận page; payment integration owner hỗ trợ dependency; incident commander điều phối khi nhiều vùng hoặc nhiều dịch vụ bị ảnh hưởng.

Ví dụ cho thấy nhiều tín hiệu có thể cùng mô tả một incident. Alert theo user impact quyết định mức phản ứng; alert nguyên nhân hỗ trợ tìm cách khắc phục.

## 11. Đưa cảnh báo vào quy trình Operational Readiness Review

ORR cần xác minh cảnh báo bao phủ các rủi ro quan trọng, có người chịu trách nhiệm và đã được thử nghiệm. Một dashboard nhiều biểu đồ không phải bằng chứng rằng on-call sẽ phát hiện và xử lý được sự cố.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| User journey | Journey map, critical action và impact definition | Đã xác định điều gì người dùng không thể hoàn thành chưa? |
| SLI/SLO | Định nghĩa metric, source, window và target | Chỉ số có đo đúng trải nghiệm và nghiệp vụ không? |
| Error budget | Budget policy, burn-rate calculation và review | Có biết tốc độ tiêu thụ budget và quyết định tương ứng không? |
| Alert rules | Rule config, threshold, duration, sample handling | Alert có phát hiện sự cố đủ sớm và tránh nhiễu không? |
| Severity | Ma trận page/ticket/info và incident policy | Mức ưu tiên có phản ánh tác động không? |
| Ownership | Service owner, on-call schedule, escalation | Có đúng người nhận và người thay thế không? |
| Alert content | Payload, dashboard link, runbook link và context | Người trực có đủ thông tin để hành động không? |
| Noise management | Dedup, grouping, inhibition, silence audit | Có giảm nhiễu mà không che incident không? |
| Testing | Rule test, notification test, game day result | Đường từ signal đến on-call đã được xác minh chưa? |
| Recovery | Resolve condition và post-incident action | Alert có đóng đúng và giữ lại action chưa hoàn tất không? |
| Monitoring-of-monitoring | Heartbeat, canary và fallback channel | Có phát hiện khi chính alert pipeline bị lỗi không? |

### Checklist readiness

- [ ] Các journey và thao tác quan trọng của người dùng đã được xác định.
- [ ] SLI đo đúng thành công, latency, correctness hoặc freshness của journey.
- [ ] SLO có target, cửa sổ, nguồn dữ liệu và owner được thống nhất.
- [ ] Error budget và burn-rate alert được tính theo SLO thực tế.
- [ ] Có cửa sổ ngắn/dài và số mẫu tối thiểu phù hợp.
- [ ] Alert page dựa trên user impact hoặc rủi ro cần phản ứng ngay.
- [ ] Ticket và informational event được tách khỏi page.
- [ ] Severity, owner, on-call route và escalation rõ ràng.
- [ ] Alert payload có context, dashboard và runbook; không chứa secret.
- [ ] Grouping, deduplication, inhibition và silence có kiểm soát.
- [ ] Missing telemetry và alert pipeline failure có cảnh báo riêng.
- [ ] Rule và notification path đã được kiểm thử end-to-end.
- [ ] Runbook có hành động giảm tác động và điều kiện chuyển cấp.
- [ ] Alert được review định kỳ dựa trên lịch sử kích hoạt và incident.
- [ ] Các rủi ro còn mở có owner, deadline và quyết định chấp nhận rõ ràng.

Nếu chưa có SLI/SLO hoặc owner, cảnh báo chưa thể được xem là hoàn chỉnh. Cần ghi nhận khoảng trống và xác định người chịu trách nhiệm bổ sung trước khi dịch vụ được bàn giao vận hành.

## 12. Những sai lầm thường gặp

- **Page theo mọi metric cao:** tạo alert fatigue và bỏ lỡ tác động thật. Bắt đầu từ user journey và SLO.
- **Chỉ theo dõi CPU/memory:** tài nguyên có thể bình thường trong khi nghiệp vụ lỗi. Bổ sung business SLI và synthetic checks.
- **Dùng ngưỡng tuyệt đối không có baseline:** một ngưỡng có thể quá nhạy hoặc quá trễ. Kết hợp SLO, burn rate và mức nền.
- **Chỉ dùng cửa sổ ngắn:** spike nhỏ gây page liên tục. Kết hợp cửa sổ dài và số mẫu tối thiểu.
- **Chỉ dùng cửa sổ dài:** phát hiện chậm khi sự cố đang diễn ra. Bổ sung fast-burn alert.
- **Không xử lý traffic thấp:** một request lỗi làm tỷ lệ tăng đột biến hoặc sự cố ít traffic bị bỏ qua. Dùng minimum sample và synthetic signal.
- **Không phân biệt page với ticket:** mọi tín hiệu đều đánh thức on-call. Định nghĩa rõ hành động và thời gian phản ứng.
- **Alert không có owner hoặc runbook:** người nhận không biết phải làm gì. Gắn ownership và bước đầu tiên.
- **Suppress theo nguyên nhân gốc quá rộng:** có thể che ảnh hưởng độc lập ở downstream. Kiểm thử inhibition và giữ user-impact alert cần thiết.
- **Silence không hết hạn:** sự cố có thể bị che trong thời gian dài. Dùng scope hẹp, owner và audit.
- **Không kiểm thử notification:** rule firing nhưng không ai nhận. Kiểm tra đến recipient và escalation.
- **Không theo dõi chính alert pipeline:** mất monitoring nhưng không ai biết. Dùng heartbeat và kênh độc lập.
- **Không review alert sau incident:** cảnh báo nhiễu hoặc thiếu vẫn tồn tại. Đưa action cải thiện alert vào post-incident review.

Thiết kế cảnh báo theo ảnh hưởng người dùng và mục tiêu dịch vụ giúp đội vận hành ưu tiên đúng sự cố, phản ứng theo tốc độ tiêu thụ error budget và giảm thời gian khôi phục. Khi SLI/SLO rõ ràng, alert có điều kiện đo được, page được route đến owner và runbook hướng dẫn hành động, hệ thống cảnh báo trở thành một phần đáng tin cậy của khả năng vận hành production. Bằng chứng từ rule test, notification test, game day và ORR giúp xác nhận rằng dịch vụ có thể phát hiện vấn đề trước khi tác động lan rộng và xử lý theo trách nhiệm đã thống nhất.
