# Thiết lập ngân sách, cảnh báo và quota theo nhóm

Internal Developer Platform (IDP) giúp các nhóm tự tạo service, database, queue, workload và những tài nguyên dùng chung. Self-service làm giảm thời gian chờ cấp phát, nhưng cũng khiến tốc độ tạo tài nguyên tăng lên. Nếu không có cách phân bổ chi phí và giới hạn tiêu thụ rõ ràng, một nhóm có thể vô tình tạo nhiều môi trường, tăng replica, giữ database không dùng hoặc đẩy tải sang dịch vụ dùng chung. Chi phí tăng bất ngờ, capacity bị chiếm dụng và platform team khó xác định ai cần xử lý.

**Ngân sách (budget)** đặt mục tiêu chi tiêu trong một kỳ và giúp phát hiện nguy cơ vượt mức. **Cảnh báo (alert)** thông báo khi chi tiêu, dự báo hoặc mức sử dụng tiến gần ngưỡng cần chú ý. **Quota** giới hạn lượng tài nguyên hoặc tốc độ tiêu thụ mà một nhóm được phép sử dụng. Ba cơ chế bổ sung cho nhau: budget thể hiện giới hạn tài chính, alert tạo tín hiệu để hành động, còn quota thực thi giới hạn tài nguyên tại thời điểm yêu cầu.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, platform team cần cho mỗi nhóm thấy chi phí và capacity họ đang sử dụng, biết giới hạn còn lại, nhận cảnh báo đúng lúc và yêu cầu ngoại lệ qua một quy trình minh bạch. Ngân sách và quota phải gắn với owner, service, environment và cost center; dữ liệu phân bổ cần có nguồn gốc; policy phải được thực thi ở API/controller thay vì chỉ hiển thị trên dashboard.

## Phân biệt budget, alert và quota

Ba khái niệm có liên quan nhưng giải quyết những vấn đề khác nhau.

| Cơ chế | Mục đích | Ví dụ | Tác động |
|---|---|---|---|
| Budget | Đặt mục tiêu hoặc giới hạn chi tiêu theo kỳ | Team Commerce có ngân sách 20.000 USD/tháng | Theo dõi actual và forecast |
| Alert | Báo khi mức chi hoặc mức dùng đạt điều kiện | Cảnh báo ở 70%, 90% hoặc dự báo vượt ngân sách | Tạo hành động cho owner |
| Quota | Giới hạn tài nguyên hoặc tốc độ sử dụng | Team có tối đa 40 vCPU và 2 TiB storage | Chấp nhận, từ chối hoặc yêu cầu approval |

Budget không tự động ngăn chi phí tăng. Một budget threshold 100% chỉ tạo tín hiệu nếu hệ thống được cấu hình như vậy; nó không tự dừng workload. Quota có thể ngăn tạo thêm tài nguyên vượt giới hạn nhưng không đảm bảo hóa đơn nằm trong budget, vì giá, network egress, license, request volume và dịch vụ dùng chung có thể thay đổi.

Cần tránh dùng một khái niệm thay cho khái niệm khác. Ví dụ, quota 100 vCPU không tương đương budget 10.000 USD vì workload khác nhau có giá và thời gian chạy khác nhau. Ngược lại, một budget còn dư không có nghĩa nhóm có thể tạo vô hạn resource nếu capacity cluster đã cạn.

## Mô hình chi phí và capacity trong IDP

IDP thường tạo hoặc quản lý nhiều loại tài nguyên:

- Compute: VM, container, CPU, memory, GPU và worker.
- Storage: block volume, object storage, snapshot và backup.
- Database: instance, storage, IOPS, replica và backup retention.
- Network: load balancer, NAT gateway, IP, DNS, private endpoint và egress.
- Messaging: queue, topic, partition và throughput.
- Platform services: secret store, CI runner, artifact registry, observability và control plane.
- SaaS/license: monitoring, security scanning, developer tools và external API plans.

Một số chi phí tỷ lệ theo thời gian chạy, một số theo dung lượng, số request, throughput hoặc dữ liệu truyền. Capacity cũng có nhiều chiều: vCPU, memory, storage, connection, worker concurrency, queue backlog và giới hạn provider.

### Cost dimensions

Mỗi khoản chi cần có các chiều phân bổ ổn định:

- Organization hoặc business unit.
- Team, cost center và owner.
- Service/application.
- Environment: development, staging, production.
- Resource type và resource ID.
- Cloud account/project/subscription.
- Region và availability zone.
- Product/platform capability.
- Charge category: direct, shared, reserved, license hoặc one-time.

Các dimension cần được gắn vào resource khi tạo và đồng bộ sang hệ thống billing. Nếu chỉ dựa vào tên resource hoặc tag do developer tự nhập, dữ liệu sẽ thiếu hoặc sai. Owner và team nên được resolve từ service catalog/identity directory, sau đó platform controller áp dụng tag bắt buộc.

### Direct cost và shared cost

Direct cost có thể gắn trực tiếp vào một service hoặc team, ví dụ database riêng của orders-api. Shared cost phục vụ nhiều consumer, ví dụ cluster Kubernetes, CI runners, observability backend hoặc platform control plane.

Shared cost cần một phương pháp phân bổ có thể giải thích:

| Phương pháp | Cách phân bổ | Ví dụ |
|---|---|---|
| Usage-based | Theo mức sử dụng đo được | CPU-hours, GB-month, log ingestion |
| Capacity-reserved | Theo capacity được giữ trước | vCPU/memory reservation |
| Request-based | Theo số request hoặc job | CI minutes, API calls |
| Equal share | Chia đều cho các consumer đủ điều kiện | Phí license theo số developer |
| Fixed allocation | Tỷ lệ đã thống nhất | 30% cho team A, 70% cho team B |
| Hybrid | Kết hợp fixed base và usage variable | Phí nền cluster cộng phần CPU thực dùng |

Không có một cách phân bổ phù hợp cho mọi shared service. Cần chọn driver phản ánh nguyên nhân phát sinh chi phí và công bố cách tính. Nếu không có metric tin cậy, có thể dùng allocation tạm thời theo tỷ lệ thống nhất nhưng phải ghi rõ đây là estimate.

## Thiết kế ngân sách theo nhóm

Budget nên gắn với một phạm vi chịu trách nhiệm và một kỳ rõ ràng. Có thể tổ chức theo cây:

- Organization budget.
- Business unit hoặc cost center budget.
- Team budget.
- Service budget.
- Environment budget hoặc project budget.

Budget ở cấp thấp nên nằm trong hạn mức được phân bổ ở cấp trên. Tổng budget của các team không nên vượt organization envelope trừ khi có cơ chế reserve hoặc central pool được định nghĩa riêng.

### Chọn kỳ ngân sách

Kỳ thường gặp là tháng hoặc quý. Một số workload biến động theo mùa có thể cần annual plan và monthly forecast. Budget cần xác định:

- Currency và timezone của kỳ.
- Start/end date.
- Budget owner và approver.
- Actual spend được tính theo invoice, accrued usage hay amortized cost.
- Credits, discounts và commitments được xử lý thế nào.
- Shared cost được phân bổ vào kỳ nào.
- Forecast dùng dữ liệu nào và cập nhật bao lâu một lần.
- Carry-over có được phép không.

So sánh phải dùng cùng cơ sở kế toán. Nếu dashboard hiển thị amortized cost nhưng invoice dùng billed cost, hai con số có thể khác nhau mà không có nghĩa dữ liệu sai. UI nên nói rõ loại chi phí đang xem.

### Budget envelope và phân bổ xuống team

Ví dụ organization có ngân sách vận hành nền tảng 100.000 USD/tháng. Một phần được giữ cho shared platform, một phần cho các team và một phần dự phòng:

~~~text
Organization budget:        100,000 USD
Shared platform allocation:  20,000 USD
Central contingency:         10,000 USD
Team allocation pool:        70,000 USD
~~~

Từ pool 70.000 USD, finance và platform owners phân bổ cho các team theo kế hoạch. Tổng hạn mức team không vượt pool. Team có thể chia tiếp budget cho service hoặc environment, nhưng không được tự tăng tổng mức được cấp.

Budget hierarchy cần xác định cách xử lý unused budget. Nếu team A dùng ít, phần dư có tự động chuyển sang team B không? Thường nên yêu cầu quy trình reallocation để tránh các nhóm tiêu hết budget chỉ vì sợ bị cắt ở kỳ sau.

### Budget baseline và forecast

Actual spend cho biết đã tiêu bao nhiêu; forecast ước tính chi phí đến cuối kỳ. Một team mới chỉ tiêu 40% budget ở giữa tháng nhưng có forecast 115% vẫn cần cảnh báo sớm.

Một cách đơn giản để dự báo tuyến tính:

\[
Forecast = \frac{ActualSpend}{ElapsedPeriod} \times TotalPeriod
\]

Cách này chỉ phù hợp khi mức chi tương đối ổn định. Workload theo batch, seasonal traffic hoặc chi phí one-time cần forecast dựa trên usage trend, lịch rollout, capacity reservation và kế hoạch phát hành.

Dashboard nên hiển thị actual, budget, forecast, variance và confidence/coverage của forecast. Không nên đưa một con số dự báo như cam kết chắc chắn khi dữ liệu billing bị trễ hoặc một số cost dimension chưa được phân bổ.

## Ngân sách cho environment và service

Phân bổ budget theo environment giúp nhìn rõ chi phí production và non-production. Development và preview environment thường có thể áp dụng TTL, auto-stop hoặc giới hạn profile thấp hơn; production cần capacity headroom và availability.

Ví dụ team Commerce có budget tháng 20.000 USD:

| Phạm vi | Budget | Mục tiêu |
|---|---:|---|
| Production | 14.000 USD | Duy trì SLO và capacity dự phòng |
| Staging | 2.500 USD | Kiểm thử trước phát hành |
| Development | 2.000 USD | Làm việc hàng ngày |
| Preview environments | 1.000 USD | Tự động hết hạn |
| Team reserve | 500 USD | Xử lý nhu cầu bất thường |

Đây là ví dụ phân bổ. Budget production không nên bị giảm tự động chỉ vì forecast vượt ngưỡng; cần owner đánh giá nguyên nhân và tác động đến SLO. Với preview environment, nền tảng có thể tự động cảnh báo owner, dừng tài nguyên sau TTL và xóa theo retention policy đã công bố.

## Thiết lập cảnh báo hữu ích

Alert cần tạo cơ hội hành động trước khi vấn đề trở nên nghiêm trọng. Một cảnh báo tốt cho biết phạm vi, ngưỡng, actual/forecast, nguyên nhân chính, owner và hành động tiếp theo.

### Các loại alert

| Loại | Điều kiện | Ví dụ |
|---|---|---|
| Budget threshold | Actual đạt tỷ lệ budget | 70%, 90%, 100% |
| Forecast breach | Forecast vượt budget | Dự báo cuối tháng 112% |
| Spend anomaly | Chi tiêu lệch khỏi baseline | Chi phí NAT tăng 3 lần so với trung vị |
| Usage threshold | Resource usage gần quota | Storage đã dùng 85% |
| Capacity pressure | Capacity pool gần bão hòa | Cluster memory còn 8% headroom |
| Idle resource | Resource không hoạt động lâu | Preview DB không có connection 14 ngày |
| Commitment coverage | Mức dùng thấp hơn commitment | Reservation utilization dưới mục tiêu |
| Allocation gap | Chi phí chưa có owner/dimension | 6% chi phí tháng chưa phân bổ |

Threshold có thể khác theo mức độ rủi ro. Một team production quan trọng có thể cần cảnh báo forecast sớm hơn một team sandbox. Không nên chỉ gửi email khi đạt 100%, vì lúc đó nhóm có thể không còn thời gian điều chỉnh.

### Threshold và hysteresis

Alert threshold nên tránh dao động liên tục quanh ngưỡng. Có thể dùng hysteresis: kích hoạt khi usage vượt 90%, chỉ clear khi xuống dưới 85%. Với anomaly detection, cần tối thiểu một khoảng thời gian hoặc nhiều điểm dữ liệu liên tiếp để giảm false positive.

Ví dụ:

- Warning: actual hoặc forecast đạt 70%.
- Action required: forecast vượt 90%.
- Critical: actual đạt 100% hoặc forecast vượt 110%.
- Recovery: actual/forecast xuống dưới ngưỡng clear đã định và có xác nhận owner.

Các mức chỉ minh họa. Ngưỡng cần được hiệu chỉnh theo độ trễ billing, khả năng điều chỉnh workload và mức độ critical của service.

### Alert routing và escalation

Alert cần gửi đúng người:

- Team owner nhận cảnh báo của team/service.
- Platform on-call nhận cảnh báo capacity pool hoặc shared service.
- Finance/cost owner nhận forecast breach và allocation gap.
- Security hoặc compliance owner nhận vi phạm policy có liên quan.
- Approver nhận yêu cầu tăng budget hoặc quota.

Alert không nên gửi một kênh chung mà không có owner. Mỗi alert cần severity, deduplication key, first-seen/last-seen, acknowledgement state, escalation deadline và runbook link.

### Tránh alert fatigue

Một alert chỉ hữu ích khi có hành động. Nên gộp sự kiện cùng nguyên nhân, đặt cooldown, phân biệt warning với actionable breach và theo dõi tỷ lệ alert được acknowledge. Không phát cảnh báo mới mỗi lần metric vẫn ở cùng trạng thái.

Nếu dữ liệu billing chưa cập nhật, dashboard nên hiển thị last updated và freshness state. Không gửi cảnh báo vượt budget dựa trên dữ liệu stale mà không nói rõ độ tin cậy.

## Quota theo nhóm và resource scope

Quota giới hạn lượng tài nguyên được phép sử dụng. IDP nên hỗ trợ quota theo organization, team, service, environment và resource type. Quota cần có owner, thời hạn và cách tính rõ ràng.

### Các chiều quota thường gặp

| Loại quota | Đơn vị | Ví dụ |
|---|---|---|
| Compute | vCPU, GiB RAM, GPU | Team tối đa 80 vCPU |
| Workload | Replica, pod, VM | Tối đa 60 replica |
| Storage | GiB/TiB | 3 TiB persistent storage |
| Database | Instance, vCPU, storage, connection | 5 database instance |
| Network | Load balancer, IP, egress | 4 load balancer |
| Messaging | Queue, partition, throughput | 30 partition |
| CI/CD | Concurrent runner, minutes | 10 runner đồng thời |
| Observability | Log/trace ingestion | 500 GB log/tháng |
| Secret/certificate | Binding, certificate count | 100 binding |
| API usage | Request rate, operation concurrency | 20 provisioning operation đồng thời |

Quota stock giới hạn số lượng hoặc capacity đang tồn tại. Quota rate giới hạn tốc độ yêu cầu trong một cửa sổ thời gian. Quota concurrency giới hạn số operation đang chạy cùng lúc. Các loại này cần được quản lý riêng vì một nhóm có thể có tổng resource nhỏ nhưng tạo hàng nghìn request liên tục, hoặc ngược lại.

### Hard quota và soft quota

- **Hard quota:** request vượt hạn mức bị từ chối hoặc chờ approval.
- **Soft quota:** request được chấp nhận nhưng tạo cảnh báo hoặc yêu cầu owner xác nhận.
- **Burst allowance:** cho phép vượt tạm thời trong một giới hạn và thời gian xác định.
- **Reserved quota:** capacity được giữ cho workload quan trọng hoặc nhu cầu đã cam kết.

Production critical service có thể cần reserved quota và headroom. Development environment có thể dùng hard quota để ngăn resource không kiểm soát. Một soft quota không nên được mô tả như giới hạn thực thi nếu API vẫn cho phép vượt.

### Hierarchical quota

Quota có thể được kế thừa từ cấp organization xuống team và service. Effective quota cần tính đến tất cả parent limits và policy:

\[
EffectiveQuota = \min(ParentAvailable, TeamAvailable, ServiceAvailable)
\]

Công thức này chỉ là cách nhìn đơn giản khi các quota cùng đơn vị và không có reservation phức tạp. Với multi-dimensional quota, mỗi dimension cần được tính độc lập và kiểm tra cùng một transaction/reservation.

Ví dụ organization có 500 vCPU, team được cấp 100 vCPU, service được giới hạn 40 vCPU. Nếu team đã dùng 70 vCPU và service đang dùng 30, service chỉ còn 10 vCPU khả dụng theo giới hạn cục bộ, đồng thời team còn 30 vCPU. Effective headroom của service là phần nhỏ hơn trong các giới hạn liên quan.

## Reservation và kiểm tra quota khi cấp phát

Provisioning thường bất đồng bộ. Nếu API chỉ kiểm tra quota lúc nhận request rồi worker thực thi sau, hai request đồng thời có thể cùng thấy còn capacity và cùng tạo tài nguyên vượt hạn mức.

Cần cơ chế reservation:

1. Resolve owner, tenant, environment và resource scope.
2. Tính quota cost của request.
3. Kiểm tra effective quota và capacity thực tế.
4. Reserve quota atomically với operation ID.
5. Enqueue provisioning operation.
6. Khi provider tạo resource thành công, chuyển reservation thành usage thực tế.
7. Khi thất bại hoặc hủy, release reservation.
8. Reconcile định kỳ giữa quota ledger và provider inventory.

Reservation cần có TTL để tránh giữ capacity mãi nếu worker chết. Nếu operation đang chạy lâu, worker có thể renew lease. Khi lease hết hạn, reconciler phải xác minh provider side effect trước khi release; không được giải phóng quota trong khi resource đã được tạo nhưng chưa ghi nhận.

### Race condition và atomicity

Ví dụ team còn 10 vCPU. Hai request đồng thời mỗi request xin 8 vCPU. Nếu cả hai đọc available=10 trước khi ghi reservation, cả hai có thể được chấp nhận và tổng thành 16 vCPU.

Giải pháp có thể dùng transaction/conditional update trong quota ledger, compare-and-swap hoặc một reservation service có serialization theo quota key. Việc kiểm tra và reserve phải là một thao tác nguyên tử đối với cùng phạm vi quota.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Q as Quota service
    participant W as Provisioning worker

    A->>Q: Reserve 8 vCPU
    B->>Q: Reserve 8 vCPU
    Q->>Q: Atomic check against 10 vCPU remaining
    Q-->>A: Reservation granted
    Q-->>B: Quota exceeded
    A->>W: Enqueue operation with reservation ID
    W->>Q: Commit actual usage after provider success
~~~

Quota service nên trả lý do có thể hành động: limit, used, reserved, requested và thời điểm có thể thử lại. Không tiết lộ dữ liệu của team khác khi trả lỗi.

## Budget và quota cần phối hợp

Budget và quota thường có quan hệ nhưng không nên quy đổi trực tiếp một cách cứng nhắc. Chi phí phụ thuộc provider, region, utilization, commitment, traffic và thời gian. Quota giới hạn capacity, còn budget kiểm soát mục tiêu chi tiêu.

Một policy có thể kết hợp:

- Budget forecast vượt 90%: thông báo owner và yêu cầu review.
- Budget actual vượt 100%: chặn tạo mới tài nguyên non-production có chi phí cao nếu policy cho phép.
- Team còn budget nhưng quota compute hết: từ chối request compute và gợi ý giải phóng hoặc xin quota.
- Quota còn nhưng forecast vượt budget: yêu cầu approval cho resource mới.
- Production critical service cần scale để giữ SLO: cho phép emergency exception có audit và hậu kiểm.

Không nên tự động dừng production chỉ vì budget threshold bị vượt. Hành động phải xét criticality, SLO, dữ liệu, availability và quyền của owner. Có thể ưu tiên dừng preview environment hết TTL, giảm non-production idle resource hoặc chặn tạo mới, trong khi giữ workload production đang phục vụ.

## Cost estimation trước khi tạo resource

Self-service API có thể hiển thị estimate trước khi cấp phát. Estimate giúp developer hiểu tác động tài chính của lựa chọn plan, region, storage, retention và replica count.

Một estimate cần nêu:

- Resource configuration và quantity.
- Provider/region và pricing catalog version.
- Đơn vị giá và thời gian tính.
- Assumption về utilization/uptime.
- Network egress, backup, snapshot và license nếu có.
- Discount/commitment được áp dụng hay không.
- Shared cost có được tính không.
- Estimate range và độ tin cậy.

Ví dụ, portal có thể hiển thị database plan ước tính 120 USD/tháng khi chạy liên tục, chưa gồm network egress và backup vượt mức. Đây là estimate, không phải giá cam kết. Pricing catalog cần version và timestamp; provider thay giá hoặc currency conversion có thể làm estimate thay đổi.

### Unit economics

Ngoài tổng chi phí, IDP nên theo dõi chi phí trên một đơn vị giá trị:

- Cost per service.
- Cost per deployment.
- Cost per build minute.
- Cost per API request hoặc transaction.
- Cost per active developer.
- Cost per tenant hoặc environment.
- Cost per GiB-month hoặc vCPU-hour.

Unit economics giúp so sánh efficiency qua thời gian. Ví dụ tổng compute cost tăng 20% nhưng số request tăng 60% có thể cho thấy cost per request đã giảm. Cần dùng cùng định nghĩa và phạm vi để tránh so sánh sai.

## Showback và chargeback

**Showback** hiển thị chi phí được phân bổ cho team để họ hiểu mức sử dụng, nhưng chưa trực tiếp chuyển chi phí vào ngân sách tài chính của team. **Chargeback** phân bổ chi phí vào cost center hoặc tài khoản tài chính theo quy trình của tổ chức.

| Mô hình | Mục tiêu | Yêu cầu |
|---|---|---|
| Showback | Minh bạch chi phí và khuyến khích tối ưu | Cost attribution và dashboard đáng tin |
| Chargeback | Gắn trách nhiệm tài chính chính thức | Allocation rules, finance approval, reconciliation và audit |

Nhiều tổ chức bắt đầu bằng showback để cải thiện chất lượng dữ liệu trước khi chargeback. Nếu allocation còn nhiều chi phí không phân bổ hoặc estimate không ổn định, chargeback có thể tạo tranh chấp thay vì hành vi tối ưu.

Dashboard theo team nên hiển thị direct cost, shared allocation, budget, forecast, quota usage, idle resources và xu hướng theo thời gian. Developer cần drill down từ team tới service/resource để hiểu nguyên nhân.

## Capacity planning và headroom

Quota theo nhóm không thể chỉ dựa vào budget. Một cluster có thể hết memory dù tổng chi phí vẫn thấp; một database pool có thể bão hòa connection dù còn storage.

Capacity planning cần theo dõi:

- Allocatable capacity và actual usage.
- Requests/limits đã cấp và mức sử dụng thực.
- Peak, percentile và trend thay vì chỉ average.
- Headroom dành cho failover và rollout.
- Reserved capacity và commitment.
- Growth rate theo team/service.
- Provider quota và regional limit.
- Dependency bottleneck như database connection hoặc network throughput.

Một nhóm có quota 100 vCPU không có nghĩa cluster chắc chắn còn 100 vCPU. Platform phải kiểm tra cả quota logic và physical/provider capacity. Quota là quyền được phép yêu cầu; capacity là khả năng hệ thống thực sự cung cấp tại thời điểm đó.

### Forecast capacity

Capacity forecast có thể dùng trend theo workload, release plan và seasonality. Cần dự báo theo nhiều kịch bản: baseline, expected growth và peak. Nếu dự báo cluster memory đạt 90% trong hai tuần, platform team có thể bổ sung node hoặc chuyển workload sang pool khác trước khi request bị từ chối.

Không nên dùng average usage duy nhất để quyết định capacity. Peak concurrency, failover scenario và resource fragmentation có thể làm capacity thực dụng thấp hơn tổng số còn trống.

## Exception và tăng budget/quota

Nhóm có thể cần tăng hạn mức do launch, migration hoặc sự cố. Quy trình exception nên rõ ràng và có thời hạn.

Một request tăng quota/budget cần có:

- Team, service, environment và owner.
- Limit hiện tại và limit yêu cầu.
- Lý do và thời gian cần.
- Forecast chi phí/capacity sau thay đổi.
- SLO hoặc business impact nếu bị từ chối.
- Dependency và provider constraints.
- Approval theo mức rủi ro.
- Ngày hết hạn hoặc ngày review.
- Kế hoạch giải phóng quota sau nhu cầu.

Temporary quota nên tự hết hạn hoặc quay về mức cũ sau ngày đã duyệt. Không nên cộng dồn ngoại lệ không có review. Với emergency scale để giữ availability, có thể dùng break-glass path có audit, giới hạn thời gian và hậu kiểm.

### Quy tắc approval

Ví dụ:

| Điều kiện | Quyền phê duyệt |
|---|---|
| Tăng quota development trong envelope team | Team owner |
| Tăng budget team trong pool đã cấp | Cost center owner |
| Tăng quota production vượt reserved envelope | Service owner và platform capacity owner |
| Tăng budget organization | Finance/engineering leadership |
| Emergency capacity | Incident commander hoặc on-call theo policy, hậu kiểm sau |

Approval cần gắn với chính xác scope, amount, resource type, environment và expiry. Nếu request thay đổi sau approval, phải đánh giá lại.

## Tích hợp budget và quota vào self-service workflow

Budget/quota chỉ hiệu quả khi được tích hợp vào luồng tạo và thay đổi tài nguyên.

Một workflow:

1. Developer chọn offering, plan, region và environment.
2. IDP resolve team, service owner và cost center từ catalog.
3. Pricing service tính estimate theo catalog version.
4. Quota service tính effective quota và capacity còn lại.
5. Policy engine kiểm tra budget forecast, resource tier và environment rules.
6. Portal hiển thị cost estimate, usage hiện tại, quota còn lại và alert đang mở.
7. Nếu vượt soft threshold, yêu cầu owner xác nhận hoặc approval.
8. Nếu vượt hard quota, từ chối hoặc tạo request exception.
9. Khi được chấp nhận, reserve quota và tạo operation.
10. Adapter provision resource.
11. Khi provider xác nhận thành công, commit usage và cập nhật cost inventory.
12. Billing ingestion cập nhật actual cost; dashboard điều chỉnh forecast và allocation.
13. Khi resource bị xóa, usage/quota được release sau khi xác minh provider cleanup.

~~~mermaid
flowchart TD
    A["Developer requests resource"] --> B["Resolve team, service and cost center"]
    B --> C["Estimate cost"]
    C --> D["Check budget and forecast"]
    D --> E["Check quota and capacity"]
    E --> F{"Within policy?"}
    F -->|No| G["Deny or request approval"]
    F -->|Yes| H["Reserve quota"]
    H --> I["Provision through adapter"]
    I --> J{"Provider success?"}
    J -->|No| K["Release reservation after reconciliation"]
    J -->|Yes| L["Commit usage and resource inventory"]
    L --> M["Ingest billing and update showback"]
~~~

Nếu billing data đến trễ, quota vẫn cần dựa trên usage ledger và resource inventory gần thời gian thực. Không đợi hóa đơn cuối tháng mới quyết định có thể cấp thêm 20 database hay không.

## API và dữ liệu quản lý budget/quota

IDP có thể cung cấp API để xem ngân sách, usage, quota và yêu cầu tăng hạn mức. API chỉ trả dữ liệu trong scope mà caller được phép xem.

Ví dụ endpoint:

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | /v1/teams/{teamId}/budgets/current | Xem budget và forecast của team |
| GET | /v1/teams/{teamId}/costs | Xem cost breakdown |
| GET | /v1/teams/{teamId}/quotas | Xem quota, used, reserved và available |
| POST | /v1/quota-requests | Yêu cầu tăng quota |
| POST | /v1/budget-requests | Yêu cầu tăng budget |
| GET | /v1/alerts | Xem alert caller được phép truy cập |
| GET | /v1/resources/{id}/cost-estimate | Estimate chi phí resource |

Ví dụ quota response:

~~~json
{
  "team": "team-commerce",
  "period": "2026-12",
  "dimensions": [
    {
      "resource": "vCPU",
      "limit": 100,
      "used": 62,
      "reserved": 8,
      "available": 30,
      "unit": "cores"
    },
    {
      "resource": "persistent-storage",
      "limit": 3072,
      "used": 1900,
      "reserved": 200,
      "available": 972,
      "unit": "GiB"
    }
  ]
}
~~~

Ví dụ budget response:

~~~json
{
  "team": "team-commerce",
  "currency": "USD",
  "period": "2026-12",
  "budget": 20000,
  "actual": 12600,
  "forecast": 21800,
  "forecastRatio": 1.09,
  "lastUpdated": "2026-12-01T04:00:00Z",
  "costBasis": "amortized"
}
~~~

Các con số minh họa. API cần định nghĩa đơn vị, precision, cost basis, timezone, freshness và semantics của available. Với quota multi-dimensional, available có thể bị giới hạn bởi nhiều parent scope; response nên giải thích limit nào đang chi phối nếu caller được phép xem.

## Data pipeline, reconciliation và chất lượng dữ liệu

Budget dashboard phụ thuộc vào billing ingestion, resource inventory, tags, pricing catalog và ownership metadata. Dữ liệu sai sẽ dẫn đến cảnh báo sai hoặc chargeback không công bằng.

Pipeline có thể gồm:

1. Thu thập billing export từ provider.
2. Chuẩn hóa currency, SKU, unit và cost category.
3. Ghép provider resource ID với platform resource ID.
4. Resolve team/service/environment/cost center.
5. Phân bổ shared cost theo driver đã công bố.
6. Tính actual, forecast và anomaly signals.
7. Cập nhật dashboard và alert engine.
8. Reconcile resource inventory với quota ledger.
9. Đánh dấu unallocated cost và stale metadata.
10. Gửi correction hoặc yêu cầu owner bổ sung metadata.

Cần theo dõi completeness, freshness và allocation coverage. Ví dụ 95% chi phí đã gắn owner nhưng 5% còn lại chưa phân bổ; dashboard nên hiển thị coverage 95% để người xem hiểu độ đầy đủ.

### Late-arriving cost và điều chỉnh hóa đơn

Provider có thể điều chỉnh usage sau ngày phát sinh, áp dụng discount hoặc gửi invoice muộn. Cost record cần có usage date và ingestion date. Dashboard nên hỗ trợ restatement hoặc ghi nhận adjustment, tránh âm thầm thay số liệu lịch sử mà không có dấu vết.

Forecast cần phản ánh độ trễ và độ không chắc chắn của dữ liệu. Alert threshold không nên nhảy liên tục chỉ vì một batch billing đến muộn; có thể dùng smoothing hoặc chỉ đánh giá khi data completeness đạt điều kiện.

## Observability và chỉ số vận hành FinOps

Platform team cần đo cả kết quả tài chính lẫn chất lượng cơ chế quản lý.

| Chỉ số | Ý nghĩa |
|---|---|
| Budget burn rate | Tốc độ tiêu ngân sách |
| Forecast accuracy | Mức chênh forecast với actual cuối kỳ |
| Budget variance | Chênh lệch actual/forecast so với budget |
| Cost allocation coverage | Tỷ lệ chi phí gắn owner và dimension |
| Unallocated spend | Chi phí chưa phân bổ |
| Quota utilization | Mức sử dụng quota |
| Reservation age | Thời gian reservation chưa commit/release |
| Quota rejection rate | Tỷ lệ request bị từ chối do quota |
| Exception count/age | Số lượng và tuổi của ngoại lệ |
| Alert acknowledgement time | Thời gian owner xác nhận alert |
| Alert action rate | Tỷ lệ alert dẫn đến hành động |
| Idle resource spend | Chi phí tài nguyên nhàn rỗi |
| Shared cost per consumer | Chi phí dùng chung theo consumer |
| Cost per deployment/request | Chi phí trên một đơn vị hoạt động |
| Capacity headroom | Capacity còn lại so với nhu cầu dự báo |

Cần cảnh báo khi quota ledger lệch provider inventory, reservation quá hạn, cost allocation coverage giảm, billing data stale hoặc alert không có owner. Một dashboard chỉ hiển thị số tiền mà không cho biết dữ liệu cập nhật lúc nào sẽ gây hiểu nhầm.

## Ví dụ thực tế: Team Commerce

Team Commerce có ba service và nhiều môi trường. Finance cấp budget 20.000 USD/tháng. Platform policy đặt quota 100 vCPU, 3 TiB persistent storage, 5 database instance và 10 concurrent provisioning operations.

Đầu tháng, dashboard hiển thị:

- Actual spend: 8.000 USD.
- Forecast: 17.500 USD.
- Compute used/reserved: 62/8 vCPU.
- Storage used/reserved: 1.900/200 GiB.
- Database instance: 4/5.
- Provisioning operations: 2/10 đang chạy.

Một developer yêu cầu thêm database production-medium. Cost estimate cho biết request sẽ làm forecast tăng lên 21.800 USD. Quota database vẫn còn một instance nhưng budget forecast vượt 100%. IDP không tự động từ chối chỉ dựa vào quota; policy yêu cầu service owner và cost center owner duyệt vì đây là production resource vượt budget forecast.

Sau khi được duyệt:

1. Quota service reserve database slot và storage.
2. Adapter provision database.
3. Provider xác nhận Ready.
4. Usage ledger commit resource.
5. Billing pipeline gắn chi phí vào team-commerce/orders-api/production.
6. Dashboard cập nhật forecast và ghi lại approval.
7. Khi team xóa một database cũ, quota được release sau khi provider xác nhận xóa hoàn tất.

Nếu forecast vượt 110% và actual đã đạt 100%, alert critical được gửi tới team owner và finance owner. Team xem cost breakdown, phát hiện preview environment cũ và một log ingestion tăng bất thường. Họ xóa preview theo TTL, điều chỉnh log retention và cập nhật forecast. Production database vẫn tiếp tục phục vụ; hành động tối ưu tập trung vào tài nguyên không còn cần thiết.

## Những sai lầm thường gặp

- **Coi budget là quota:** cảnh báo vượt ngân sách không tự ngăn tài nguyên được tạo.
- **Coi quota là budget:** giới hạn vCPU không kiểm soát được mọi thành phần chi phí.
- **Không gắn owner và cost center:** chi phí không thể quy trách nhiệm.
- **Chỉ dựa vào tag do client nhập:** metadata dễ sai hoặc bị giả mạo.
- **Không phân bổ shared cost:** team chỉ thấy direct cost và đánh giá sai tổng chi phí.
- **Chỉ nhìn actual, bỏ qua forecast:** phát hiện vượt ngân sách quá muộn.
- **Cảnh báo 100% mới gửi:** owner không có đủ thời gian hành động.
- **Gửi alert không có owner/runbook:** cảnh báo bị bỏ qua.
- **Không dùng reservation:** request đồng thời có thể vượt quota.
- **Giải phóng quota ngay khi client timeout:** provider có thể đã tạo resource.
- **Không phân biệt stock, rate và concurrency quota:** giới hạn không phản ánh đúng cách tiêu thụ.
- **Tự động dừng production khi vượt budget:** có thể gây outage và vi phạm SLO.
- **Không đặt TTL cho exception:** quota tạm thời trở thành hạn mức vĩnh viễn.
- **Dùng average cho capacity planning:** bỏ qua peak, failover và headroom.
- **Không công bố cost basis và freshness:** số liệu giữa dashboard và invoice gây tranh chấp.
- **Chargeback khi allocation chưa đáng tin:** tạo phân bổ thiếu công bằng.
- **Không theo dõi unallocated spend:** chi phí bị bỏ sót khỏi trách nhiệm của team.

## Checklist thiết lập ngân sách, cảnh báo và quota theo nhóm

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Ownership | Mỗi budget/quota có team owner, cost center và approver không? |
| Cost dimensions | Resource có gắn team, service, environment, region và cost category không? |
| Cost model | Direct/shared cost và allocation driver có được công bố không? |
| Budget | Kỳ, currency, cost basis, baseline và carry-over có rõ không? |
| Forecast | Có actual, forecast, variance và freshness không? |
| Alerts | Có threshold, anomaly, routing, deduplication và escalation không? |
| Quota | Có stock, rate, concurrency và multi-dimensional limits không? |
| Hierarchy | Parent/team/service limits và reserved capacity có được tính đúng không? |
| Enforcement | API/controller có kiểm tra quota trước side effect không? |
| Reservation | Reserve, commit, release, TTL và reconciliation có được định nghĩa không? |
| Capacity | Có kiểm tra physical/provider capacity và headroom không? |
| Exceptions | Có scope, reason, approval, expiry và hậu kiểm không? |
| Showback | Team có drill down tới resource và shared cost không? |
| Chargeback | Allocation có đủ coverage, audit và finance reconciliation không? |
| Data quality | Có đo freshness, completeness, unallocated spend và late adjustment không? |
| Safety | Có tránh tự động dừng workload production chỉ dựa trên budget alert không? |
| Observability | Có metric cho burn rate, forecast accuracy, quota rejection và reservation age không? |

## Kết luận

Thiết lập ngân sách, cảnh báo và quota theo nhóm giúp IDP cân bằng quyền tự phục vụ với trách nhiệm tài chính và capacity. Budget đặt envelope chi tiêu, forecast và alert giúp owner hành động sớm, còn quota thực thi giới hạn tài nguyên ở thời điểm cấp phát. Cả ba cần gắn với owner, service, environment và dữ liệu cost attribution có thể kiểm chứng.

Đội platform engineering nên tích hợp cost estimate, budget/forecast, quota reservation, policy approval và resource inventory vào cùng self-service workflow. Khi shared cost được phân bổ minh bạch, alert có người chịu trách nhiệm, quota được reserve nguyên tử và exception có thời hạn, các nhóm có thể tự chủ sử dụng nền tảng trong giới hạn rõ ràng mà vẫn bảo vệ SLO, capacity và ngân sách chung.

