# Đánh giá độ bao phủ theo hành trình người dùng và kịch bản lỗi

Trong module **DEVOPS_ALERTING_STRATEGY**, độ bao phủ cảnh báo cần được đánh giá theo những việc người dùng cố gắng hoàn thành và những cách hệ thống có thể làm họ thất bại. Một service có thể có dashboard đầy đủ CPU, bộ nhớ và HTTP 5xx nhưng vẫn không phát hiện được trường hợp người dùng đăng nhập thành công rồi không thể thanh toán, hoặc nhận phản hồi HTTP 200 nhưng đơn hàng không được tạo. Đếm số alert rule vì vậy không cho biết các hành trình quan trọng đã được bảo vệ đến đâu.

Bài học này hướng dẫn lập bản đồ hành trình, liệt kê kịch bản lỗi, liên kết từng kịch bản với tín hiệu và cảnh báo, đánh giá khoảng trống theo mức ảnh hưởng, rồi kiểm thử đường đi từ triệu chứng người dùng đến đúng đội trực và runbook.

## 1. Bắt đầu từ hành trình người dùng

Một hành trình người dùng là chuỗi bước cần hoàn tất để đạt một kết quả có ý nghĩa. Hãy mô tả hành trình bằng ngôn ngữ sản phẩm trước khi chọn metric hoặc alert.

Ví dụ hành trình thanh toán:

1. Người dùng mở ứng dụng và tải trang checkout.
2. Hệ thống xác thực phiên và quyền truy cập.
3. Người dùng xem giỏ hàng và tính phí.
4. Checkout tạo yêu cầu thanh toán.
5. Payment provider xử lý giao dịch.
6. Hệ thống ghi nhận kết quả và tạo đơn hàng.
7. Người dùng nhận xác nhận đơn hàng.

Một hành trình có thể đi qua nhiều service, region, queue và nhà cung cấp bên ngoài. Alert theo từng service cho biết thành phần nào có dấu hiệu lỗi; alert theo hành trình cho biết người dùng có hoàn tất mục tiêu hay không.

### Sơ đồ hành trình và điểm quan sát

```mermaid
flowchart LR
  A[Open checkout] --> B[Authenticate]
  B --> C[Load cart and price]
  C --> D[Create payment]
  D --> E[Payment provider]
  E --> F[Persist order]
  F --> G[Show confirmation]
  B -. telemetry .-> M[Journey SLI]
  C -. telemetry .-> M
  D -. telemetry .-> M
  E -. telemetry .-> M
  F -. telemetry .-> M
  G -. synthetic / RUM .-> M
  M --> N[Alert evaluation]
  N --> O[On-call route and runbook]
```

Đánh dấu rõ điểm bắt đầu, điểm kết thúc, điều kiện thành công và những bước có thể được retry. Nếu không định nghĩa được “hoàn tất”, tỷ lệ thành công sẽ khác nhau giữa các đội và dễ bị làm đẹp bằng cách loại bỏ những trường hợp thất bại.

## 2. Chọn hành trình cần ưu tiên

Không phải mọi màn hình hay API đều cần một alert riêng. Ưu tiên hành trình dựa trên hậu quả đối với người dùng và mục tiêu kinh doanh:

- **Tính trọng yếu:** hành trình có liên quan đến đăng nhập, thanh toán, đặt hàng, gia hạn hoặc thao tác bảo mật không?
- **Phạm vi ảnh hưởng:** một lỗi có thể ảnh hưởng bao nhiêu người dùng, tenant, giao dịch hoặc khu vực?
- **Mức độ mất chức năng:** người dùng bị chậm, phải thử lại, nhận kết quả sai hay không thể hoàn thành?
- **Thời gian chịu đựng:** dữ liệu hoặc thao tác có thể chờ bao lâu trước khi gây hậu quả?
- **Khả năng phát hiện:** có metric nghiệp vụ, synthetic check, RUM hoặc event xác nhận kết quả không?
- **Khả năng hành động:** có đội sở hữu và biện pháp giảm tác động cụ thể không?

Lập danh sách hành trình theo mức ưu tiên, ví dụ:

| Hành trình | Kết quả người dùng mong đợi | Mức ưu tiên minh họa |
|---|---|---|
| Đăng nhập | Tạo phiên hợp lệ và truy cập được tài khoản | Critical |
| Thanh toán | Giao dịch và đơn hàng được ghi nhận chính xác | Critical |
| Tìm kiếm | Trả kết quả phù hợp trong thời gian chấp nhận được | High |
| Xem lịch sử | Hiển thị dữ liệu mới và đúng quyền | High |
| Nhận thông báo | Thông báo đến đúng người trong thời hạn | Medium/High tùy nghiệp vụ |

Mức ưu tiên phải được thống nhất với product owner và service owner. Một hành trình ít lượt dùng nhưng liên quan đến bảo mật hoặc giao dịch có thể có mức ưu tiên cao hơn hành trình phổ biến nhưng không trọng yếu.

## 3. Xác định điểm bắt đầu, kết thúc và SLI

Với mỗi hành trình, định nghĩa:

- **Eligible start:** lần bắt đầu hợp lệ được đưa vào mẫu số.
- **Successful completion:** điều kiện nghiệp vụ chứng minh mục tiêu đã hoàn tất.
- **Failed completion:** kết quả thất bại đã xác định, ví dụ lỗi nghiệp vụ, timeout hoặc hết hạn.
- **Abandoned/unknown:** người dùng rời đi hoặc không có đủ tín hiệu kết luận; phải quy định cách xử lý riêng.
- **Time window:** cửa sổ tổng hợp phù hợp với tốc độ lưu lượng và mục tiêu SLO.

Ví dụ, thanh toán chỉ được tính thành công khi giao dịch đã được xác nhận và đơn hàng có trạng thái hợp lệ. HTTP 200 từ endpoint tạo payment intent chưa đủ chứng minh người dùng đã thanh toán thành công.

Một SLI theo tỷ lệ hoàn tất có thể được định nghĩa:

SLI_journey = (số hành trình hoàn tất thành công) / (số hành trình bắt đầu hợp lệ)

Định nghĩa phải thống nhất cách xử lý retry, giao dịch bị hủy hợp lệ, duplicate event và người dùng bắt đầu lại hành trình. Không tính một retry thành một người dùng mới nếu nó thuộc cùng một hành trình; cũng không coi thao tác bị hủy có chủ đích là lỗi hệ thống nếu hợp đồng sản phẩm xác định đó là kết quả hợp lệ.

Ngoài tỷ lệ hoàn tất, theo dõi thời gian hoàn tất p50/p95/p99, tỷ lệ timeout, tỷ lệ lỗi theo từng bước và độ mới của kết quả bất đồng bộ. Một journey SLI tổng hợp không thay thế các SLI thành phần: nó cho biết có vấn đề, còn các tín hiệu theo bước giúp khoanh vùng.

## 4. Lập danh mục kịch bản lỗi

Với từng bước, hãy hỏi “điều gì có thể khiến người dùng không hoàn tất hoặc nhận kết quả sai?”. Không chỉ liệt kê lỗi process hoặc máy chủ. Bao gồm lỗi chức năng, phụ thuộc, dữ liệu và phạm vi triển khai.

| Nhóm lỗi | Ví dụ | Biểu hiện với người dùng |
|---|---|---|
| Availability | API trả 5xx, DNS/TLS lỗi, service không phản hồi | Không truy cập hoặc không gửi được yêu cầu |
| Latency | Database chậm, queue backlog, provider timeout | Chờ lâu, thao tác hết hạn hoặc phải thử lại |
| Functional correctness | HTTP 200 nhưng đơn hàng không được ghi, giá tính sai | Nhận kết quả thiếu hoặc sai |
| Authentication/authorization | Token hết hạn, policy sai, permission bị từ chối | Không đăng nhập hoặc không thực hiện được thao tác |
| Dependency | Cache, database, queue, payment provider hoặc identity service suy giảm | Một bước trong journey thất bại |
| Data freshness/consistency | Event đến muộn, replica lag, trạng thái chưa đồng bộ | Người dùng thấy dữ liệu cũ hoặc trạng thái mâu thuẫn |
| Capacity/saturation | Connection pool cạn, worker hết slot, rate limit | Lỗi tăng theo tải hoặc chỉ ở giờ cao điểm |
| Deployment/configuration | Release lỗi, feature flag sai, schema không tương thích | Chỉ phiên bản hoặc cohort mới gặp lỗi |
| Regional/segment | Một region, platform, tenant tier hoặc client version bị lỗi | Chỉ một nhóm người dùng bị ảnh hưởng |
| Notification/communication | Alert không tới đội trực hoặc thông báo sản phẩm không gửi | Người dùng hoặc người vận hành không nhận được thông tin cần thiết |

Đối với mỗi kịch bản, ghi nguyên nhân có thể có, triệu chứng quan sát được, phạm vi, thời gian chịu đựng và hành động giảm tác động. Một kịch bản có thể có nhiều nguyên nhân nhưng chỉ cần một tín hiệu triệu chứng đủ tin cậy để page; nguyên nhân cụ thể có thể được bổ sung qua dashboard, log và trace.

## 5. Xây ma trận bao phủ

Ma trận là công cụ chính để phát hiện khoảng trống. Mỗi hàng nên đại diện cho một cặp hành trình và kịch bản lỗi có thể kiểm thử độc lập.

| Hành trình/bước | Kịch bản lỗi | Tác động | Tín hiệu | Alert/owner | Runbook/test |
|---|---|---|---|---|---|
| Đăng nhập | Identity provider timeout | Không tạo được phiên | Login success ratio, latency, synthetic login | Auth availability / Identity team | Login outage |
| Tải giỏ hàng | Cache miss tăng và DB chậm | Giỏ hàng tải chậm | p95 latency, DB pool, error ratio | Cart latency / Commerce team | Cache/DB degradation |
| Tạo thanh toán | Provider trả timeout | Giao dịch pending hoặc thất bại | Payment completion, timeout ratio | Payment failure / Payments team | Provider timeout |
| Ghi đơn hàng | Consumer dừng xử lý event | Đơn hàng chưa được xác nhận | Oldest event age, queue lag, order state age | Order pipeline lag / Data platform | Consumer stopped |
| Hiển thị xác nhận | API đọc replica cũ | Người dùng thấy trạng thái cũ | Read-after-write success, freshness | Order freshness / Order team | Replica lag |
| Toàn hành trình | Một cohort sau rollout thất bại | Một nhóm người dùng không hoàn tất | Journey success theo version/cohort | Journey regression / Release owner | Canary rollback |

Một hàng chỉ được xem là có độ bao phủ vận hành đầy đủ khi có đủ các phần: định nghĩa triệu chứng, telemetry đáng tin cậy, điều kiện alert, owner/route, hướng dẫn xử lý và bằng chứng kiểm thử. Dashboard đơn thuần là quan sát được, chưa phải phát hiện có thể hành động.

## 6. Đánh giá nhiều chiều của độ bao phủ

Độ bao phủ không chỉ là số lượng journey có ít nhất một alert. Đánh giá ít nhất năm chiều:

1. **Functional-step coverage:** mỗi bước quan trọng có tín hiệu xác nhận kết quả hay không?
2. **Failure-mode coverage:** availability, latency, correctness, dependency, saturation và missing data đã được xem xét chưa?
3. **Segment coverage:** có phân biệt region, platform, version, cohort hoặc nhóm khách hàng có ý nghĩa không?
4. **Temporal coverage:** có kiểm tra giờ cao điểm, giờ thấp điểm, batch window, thời gian deploy và các đợt tải bất thường không?
5. **Operational coverage:** cảnh báo có được gửi đúng đội, acknowledge, mở runbook và dẫn tới hành động đã kiểm thử không?

Nên phân biệt ba trạng thái:

- **Observed:** có metric, log, trace hoặc synthetic result để nhìn thấy vấn đề.
- **Alerted:** có rule với ngưỡng và điều kiện rõ ràng.
- **Operationally tested:** alert đã được kiểm thử từ triệu chứng đến notification, owner, runbook và xác nhận xử lý.

Chỉ số tổng hợp có thể dùng để theo dõi tiến độ, nhưng phải công bố cách tính. Ví dụ, gán mỗi kịch bản trọng yếu một trọng số rủi ro w_i, và mức trưởng thành s_i từ 0 đến 4:

| Điểm | Mức trưởng thành |
|---:|---|
| 0 | Chưa được lập bản đồ |
| 1 | Đã xác định và có tín hiệu quan sát |
| 2 | Có alert rule và ngưỡng |
| 3 | Có owner, routing và runbook |
| 4 | Đã kiểm thử đầu cuối và có bằng chứng |

Có thể tính chỉ số tiến độ có trọng số:

CoverageScore = [sum_i (w_i * s_i / 4) / sum_i w_i] * 100%

Đây là chỉ số quản trị tiến độ, không phải xác suất hệ thống sẽ phát hiện sự cố. Luôn báo cáo riêng các kịch bản critical còn ở điểm 0–3; một điểm trung bình cao không được che khuất một hành trình thanh toán chưa có cảnh báo.

## 7. Chọn tín hiệu ở cấp hành trình và từng bước

Kết hợp nhiều nguồn quan sát:

- **Business event:** xác nhận kết quả thật, ví dụ order created, payment settled hoặc account session established.
- **Application metrics:** request rate, error ratio, latency histogram, timeout và saturation.
- **Distributed tracing:** theo dõi đường đi qua nhiều service, thời gian tại từng span và lỗi dependency.
- **Synthetic monitoring:** chạy hành trình đại diện từ vị trí bên ngoài và dùng tài khoản/dữ liệu thử nghiệm.
- **Real User Monitoring (RUM):** quan sát trải nghiệm thực tế theo browser, platform, version và region ở dạng tổng hợp phù hợp chính sách riêng tư.
- **Queue/data metrics:** backlog, oldest event age, consumer throughput, freshness và dead-letter count.

Không dùng log hoặc trace làm metric có cardinality cao. Dùng chúng để điều tra sau khi alert đã khoanh vùng. Synthetic test phải tránh tạo giao dịch thật hoặc tác động dữ liệu khách hàng; dùng sandbox, test tenant hoặc luồng canary có cơ chế hoàn tác.

### Tín hiệu tổng thể và tín hiệu cục bộ

Journey success ratio phát hiện người dùng không hoàn tất, còn tín hiệu theo bước giúp tìm nơi lỗi. Ví dụ, nếu payment success giảm nhưng payment API 5xx không tăng, kiểm tra provider callback, trạng thái bất đồng bộ và logic xác nhận giao dịch.

Đừng chỉ lấy trung bình toàn bộ người dùng. Một cohort nhỏ có thể bị lỗi 100% trong khi tổng thể vẫn đạt SLO. Phân đoạn theo chiều có giá trị vận hành, giữ cardinality có kiểm soát và không đưa email, user ID hoặc dữ liệu cá nhân vào metric labels.

## 8. Ví dụ PromQL cho tỷ lệ hoàn tất hành trình

Giả sử instrumentation xuất counter user_journey_started_total và user_journey_completed_total, có labels journey, environment, region và client_platform. Ví dụ sau tính tỷ lệ hoàn tất theo journey và region trong 10 phút:

```promql
sum by (journey, region) (
  increase(user_journey_completed_total{
    environment="prod"
  }[10m])
)
/
sum by (journey, region) (
  increase(user_journey_started_total{
    environment="prod"
  }[10m])
)
```

Trong thực tế, cần bảo đảm completion và start được ghép theo cùng định nghĩa cohort và cửa sổ. Hành trình có thể bắt đầu trong cửa sổ trước nhưng hoàn tất trong cửa sổ hiện tại; với journey dài, hãy cân nhắc event correlation hoặc cohort theo thời điểm bắt đầu thay vì chia hai counter độc lập một cách máy móc.

Ví dụ cảnh báo tỷ lệ hoàn tất thấp khi có đủ số hành trình bắt đầu:

```promql
(
  sum by (journey, region) (
    increase(user_journey_completed_total{
      environment="prod"
    }[10m])
  )
  /
  sum by (journey, region) (
    increase(user_journey_started_total{
      environment="prod"
    }[10m])
  )
) < 0.98
and on (journey, region)
sum by (journey, region) (
  increase(user_journey_started_total{
    environment="prod"
  }[10m])
) >= 100
```

Ngưỡng 98% và mẫu tối thiểu 100 chỉ là ví dụ. Hãy đặt theo SLO của từng hành trình. Biểu thức cũng cần xử lý riêng mẫu số bằng 0 và missing series; nếu không có journey start trong giờ ít tải, không thể suy ra journey đang khỏe hay hỏng chỉ từ phép chia.

Ví dụ kiểm tra synthetic journey theo region, giả định journey_probe_success là gauge 0/1 được cập nhật định kỳ:

```promql
avg_over_time(
  journey_probe_success{
    journey="checkout",
    environment="prod"
  }[10m]
) < 0.9
and
count_over_time(
  journey_probe_success{
    journey="checkout",
    environment="prod"
  }[10m]
) >= 5
```

Metric synthetic cần được phát ra từ probe độc lập và có timestamp cập nhật. Thêm alert riêng khi probe series biến mất; không để query không có dữ liệu bị hiểu thành thành công.

## 9. Kịch bản lỗi theo từng tầng hành trình

Với mỗi bước, xây các kịch bản có thể quan sát và kiểm thử:

### Truy cập và xác thực

- DNS resolve chậm hoặc sai.
- TLS certificate hết hạn hoặc handshake thất bại.
- Identity provider timeout hoặc trả lỗi.
- Token hết hạn, clock skew hoặc policy authorization thay đổi.
- Một region hoặc một client version không thể đăng nhập.

Tín hiệu: synthetic login success, auth error ratio, token exchange latency, DNS/TLS probe và phân đoạn theo region/client version.

### Đọc và xử lý dữ liệu

- Database connection pool cạn.
- Cache miss tăng làm backend quá tải.
- Query chậm hoặc trả dữ liệu cũ.
- Replica lag làm read-after-write thất bại.
- Schema hoặc migration khiến một nhóm record không đọc được.

Tín hiệu: p95/p99 latency, pool saturation, cache hit ratio, query error, replication age và business correctness check.

### Giao dịch và phụ thuộc bên ngoài

- Payment provider timeout hoặc rate limit.
- Callback đến trễ, đến trùng hoặc sai thứ tự.
- Request được chấp nhận nhưng giao dịch không settled.
- Idempotency key bị xử lý sai.
- Provider chỉ lỗi ở một region hoặc loại phương thức thanh toán.

Tín hiệu: completion theo trạng thái cuối, pending age, callback lag, duplicate/reconciliation count và synthetic transaction trong sandbox.

### Xử lý bất đồng bộ và xác nhận

- Queue backlog tăng.
- Consumer dừng hoặc rebalance liên tục.
- Dead-letter queue tăng.
- Event được xử lý nhưng không cập nhật read model.
- Notification hoặc confirmation không được gửi.

Tín hiệu: oldest message age, consumer throughput, retry/dead-letter count, state transition age và end-to-end synthetic confirmation.

## 10. Kiểm thử ma trận hành trình và lỗi

Một test plan nên kết hợp bước, lỗi, phân đoạn và bằng chứng. Ví dụ:

| Hành trình | Fault injection | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| Đăng nhập | Identity provider timeout | Synthetic fail, auth alert firing, đúng đội nhận page | Probe result, alert event, acknowledgement |
| Thanh toán | Payment provider latency tăng | Journey success/latency vi phạm ngưỡng; alert chỉ rõ region | SLI graph, trace, notification |
| Tạo đơn | Consumer dừng | Oldest event age tăng, alert backlog firing | Queue metric, runbook action |
| Xác nhận | Replica trễ | Read-after-write fail hoặc freshness alert firing | Business check, replica lag |
| Toàn hành trình | Rollout lỗi ở cohort mới | Alert theo cohort/version dù aggregate toàn hệ thống còn tốt | Canary result, version label |
| Thông báo | Notification receiver lỗi | Alert delivery path báo lỗi và fallback được kích hoạt | Provider status, delivery receipt |

Thực hiện từng fault trong staging hoặc môi trường diễn tập trước. Với production, chỉ dùng canary có giới hạn, test account và cửa sổ đã thống nhất; không cố ý làm hỏng payment provider thật hoặc tạo giao dịch thật để kiểm tra alert.

Mỗi test cần có:
1. Điều kiện ban đầu và dữ liệu thử nghiệm.
2. Fault được đưa vào và thời điểm bắt đầu.
3. Metric hoặc synthetic result dự kiến thay đổi.
4. Thời gian alert phải firing.
5. Receiver và người trực dự kiến nhận.
6. Runbook và hành động giảm tác động.
7. Điều kiện phục hồi, resolve và rollback.
8. Log bằng chứng để tái hiện test.

## 11. Kiểm tra cảnh báo có thể hành động

Một scenario có alert vẫn chưa hoàn chỉnh nếu thông báo không giúp người trực quyết định. Kiểm tra các trường sau:

- service, environment, journey, step, region hoặc cohort có ý nghĩa.
- severity phản ánh tác động người dùng và mức khẩn cấp.
- summary mô tả triệu chứng theo hành trình.
- description nêu giá trị hiện tại, ngưỡng, cửa sổ và số mẫu.
- runbook_url dẫn đến bước xác minh và giảm tác động.
- dashboard_url mở đúng phân đoạn.
- team hoặc owner ánh xạ tới lịch trực đang hoạt động.

Không tạo page cho mọi lỗi dependency nếu chưa có tác động hoặc hành động cần thiết. Có thể dùng warning/ticket cho tín hiệu hỗ trợ điều tra và page cho vi phạm journey SLO hoặc tình huống có nguy cơ gây tác động lớn. Grouping cần giữ riêng các hành trình, vùng hoặc cohort có thể cần xử lý độc lập; inhibition không được che cảnh báo của một hành trình khác chỉ vì chúng cùng phụ thuộc một service.

## 12. Phân tích khoảng trống và ưu tiên cải tiến

Sau khi lập ma trận, đánh dấu từng ô:

- **No signal:** chưa có dữ liệu chứng minh hành vi.
- **Signal only:** có dashboard hoặc metric nhưng không có alert.
- **Alert without owner:** có rule nhưng không có route hoặc đội chịu trách nhiệm.
- **Alert without action:** có page nhưng thiếu runbook hoặc bước giảm tác động.
- **Untested:** chưa chứng minh alert và notification hoạt động trong kịch bản thực tế.
- **Covered:** có tín hiệu, rule, owner, runbook và test đầu cuối.

Ưu tiên khoảng trống theo mức độ ảnh hưởng, khả năng xảy ra và thời gian phát hiện. Một cách xếp hạng đơn giản là dùng thang điểm nội bộ cho impact, likelihood và detection gap; ghi rõ cách chấm và người duyệt. Không coi điểm số là xác suất chính xác. Các kịch bản critical chưa được kiểm thử phải được đưa ra riêng trong review, kể cả khi coverage score tổng thể cao.

Kế hoạch cải tiến nên có owner, ngày hoàn thành, bằng chứng mong đợi và tiêu chí đóng. Ví dụ: “Thêm synthetic checkout từ region B, page khi 2 trong 3 lần chạy thất bại trong 5 phút, route tới Payments on-call, kiểm thử bằng provider sandbox và đính kèm delivery receipt.”

## 13. Nhịp review và duy trì độ bao phủ

Độ bao phủ thay đổi khi sản phẩm, kiến trúc và lưu lượng thay đổi. Rà soát ma trận khi:

- Thêm hoặc bỏ bước trong journey.
- Thêm service, queue, region hoặc provider mới.
- Thay đổi authentication, payment flow hoặc data contract.
- Triển khai feature flag hoặc cohort rollout.
- Có incident hoặc near miss chưa được phát hiện đúng lúc.
- SLO, nhóm khách hàng hoặc mức độ trọng yếu thay đổi.
- Alert bị silence lâu, không có owner hoặc thường xuyên false positive.

Sau mỗi incident, hỏi: người dùng đã trải nghiệm điều gì, tín hiệu nào phát hiện, tín hiệu nào bị thiếu, alert có tới đúng người, runbook có giúp giảm tác động và test nào cần bổ sung? Cập nhật ma trận cùng rule, dashboard và runbook để bài học được chuyển thành thay đổi có thể kiểm chứng.

## 14. Checklist nghiệm thu độ bao phủ

- [ ] Hành trình được mô tả bằng điểm bắt đầu, các bước và kết quả hoàn tất.
- [ ] Có owner sản phẩm và service owner cho từng journey trọng yếu.
- [ ] SLI phản ánh kết quả nghiệp vụ, không chỉ HTTP status hoặc trạng thái process.
- [ ] Đã liệt kê failure modes về availability, latency, correctness, dependency, data và deployment.
- [ ] Mỗi scenario có impact, segment, tín hiệu và ngưỡng.
- [ ] Đã xem xét region, platform, version và cohort có ý nghĩa.
- [ ] Có cách phân biệt zero, no traffic và missing telemetry.
- [ ] Critical scenario có alert, route, runbook và owner.
- [ ] Synthetic test không tạo giao dịch thật hoặc dữ liệu khách hàng không cần thiết.
- [ ] Đã kiểm thử alert firing, notification, acknowledgement, resolve và rollback.
- [ ] Coverage score công bố cách tính và không che kịch bản critical chưa được bảo vệ.
- [ ] Khoảng trống có owner, thời hạn và bằng chứng đóng.

## Kết luận

Đánh giá độ bao phủ theo hành trình giúp xác nhận hệ thống phát hiện những thất bại mà người dùng thực sự trải nghiệm, kể cả khi từng service vẫn có vẻ khỏe. Hãy định nghĩa kết quả nghiệp vụ, lập ma trận journey–failure mode, kết hợp metric thành phần với synthetic và business signal, rồi xác minh alert, owner, runbook và notification bằng test đầu cuối. Review định kỳ và đóng các khoảng trống critical sẽ giữ cho chiến lược cảnh báo theo kịp sản phẩm và kiến trúc.

