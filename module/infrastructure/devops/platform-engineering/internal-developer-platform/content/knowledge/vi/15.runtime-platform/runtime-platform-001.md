# Cung cấp hợp đồng chạy dịch vụ, tác vụ nền và công việc theo lịch

Internal Developer Platform (IDP) cần cung cấp một cách nhất quán để lập trình viên đưa phần mềm từ repository đến môi trường thực thi. Một nhóm có thể xây dựng API phục vụ request liên tục, một nhóm khác chạy worker xử lý message, còn nhóm thứ ba có các batch job chạy theo lịch. Dù mô hình tải khác nhau, các nhóm đều cần biết cách khai báo workload, cấp tài nguyên, cấu hình danh tính, kết nối mạng, theo dõi trạng thái và xử lý khi có lỗi.

**Runtime platform** là tập hợp năng lực và môi trường được quản lý để chạy các workload đó. **Runtime contract** là hợp đồng mà nền tảng công bố cho developer: loại workload được hỗ trợ, trường cấu hình, mặc định, giới hạn, trạng thái vòng đời, hành vi khi triển khai và trách nhiệm vận hành. Hợp đồng tốt giúp nhóm phát triển tập trung vào logic ứng dụng, trong khi nền tảng đảm nhiệm các cơ chế thực thi dùng chung.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, runtime platform là phần nối giữa self-service interface, project template, service catalog và môi trường chạy ứng dụng. Nền tảng cần hỗ trợ ba hình thức chính: dịch vụ chạy liên tục, tác vụ nền và công việc theo lịch. Các hình thức này có đặc tính khác nhau, vì vậy hợp đồng cần thể hiện rõ những điểm khác biệt mà vẫn giữ được một cách khai báo và vận hành dễ hiểu.

## Runtime platform giải quyết công việc gì?

Sau khi developer tạo repository và pipeline, ứng dụng vẫn cần một nơi để chạy. Nếu mỗi nhóm tự chọn cách tạo máy ảo, cấu hình container, mở cổng mạng, gắn secret, thiết lập giám sát và xử lý restart, tổ chức sẽ có nhiều quy trình không đồng nhất. Điều đó làm tăng công sức vận hành, tạo ra cấu hình khó kiểm soát và khiến việc hỗ trợ trở nên tốn kém.

Runtime platform cung cấp các năng lực chung:

- Nhận khai báo workload và xác thực cấu hình.
- Chọn môi trường thực thi phù hợp với loại workload.
- Cấp compute, memory, network và storage theo policy.
- Cung cấp danh tính workload và cách truy cập secrets.
- Quản lý rollout, restart, scale và vòng đời tài nguyên.
- Kết nối log, metrics, traces, health checks và cảnh báo.
- Công bố trạng thái để portal, API và service catalog hiển thị.
- Áp dụng guardrails về bảo mật, quota, chi phí và vận hành.

Runtime platform không nhất thiết là một sản phẩm đơn lẻ. Nó có thể bao gồm Kubernetes, máy ảo, container service, serverless, scheduler, ingress, service mesh, secret manager và hệ thống quan sát. Developer nên tương tác qua một hợp đồng ổn định của IDP; các adapter và controller chuyển hợp đồng đó thành cấu hình cụ thể cho từng môi trường đích.

## Phân biệt control plane của IDP và runtime plane

Control plane của IDP tiếp nhận ý định và điều phối năng lực nền tảng. Runtime plane cung cấp nơi workload thực sự chạy. Hai phần phối hợp qua API, controller, workflow và tín hiệu quan sát.

| Thành phần | Trách nhiệm chính |
|---|---|
| Developer portal và CLI | Khám phá runtime profile, khai báo workload và xem trạng thái |
| Self-service API | Tiếp nhận yêu cầu, xác thực caller và tạo operation |
| Service catalog | Lưu owner, loại workload, môi trường, repository và liên kết vận hành |
| Policy engine | Kiểm tra quyền, quota, loại tài nguyên và điều kiện triển khai |
| Runtime controller hoặc adapter | Chuyển khai báo của IDP thành tài nguyên trên môi trường đích |
| Scheduler/orchestrator | Chọn nơi chạy và điều phối workload |
| Runtime infrastructure | Chạy process, container, job và cung cấp network/storage |
| Observability platform | Thu thập tín hiệu và trả trạng thái về portal |

Một yêu cầu tạo service có thể được tiếp nhận bởi control plane và xử lý bất đồng bộ. Runtime controller tạo tài nguyên, scheduler đặt workload vào node hoặc môi trường phù hợp, sau đó health checks và telemetry cho biết workload đã sẵn sàng hay chưa.

Không nên để portal trực tiếp gọi từng API hạ tầng với credential quản trị. Quyền và policy cần được thực thi tại ranh giới API và controller. Nhờ đó, portal, CLI và pipeline cùng sử dụng một hợp đồng và cùng chịu các quy tắc.

## Ba loại workload cần được hỗ trợ

### Dịch vụ chạy liên tục

Long-running service là workload tồn tại để xử lý request hoặc kết nối trong thời gian dài. Ví dụ gồm HTTP API, frontend backend, gRPC service và các thành phần phục vụ giao tiếp nội bộ.

Đặc điểm thường gặp:

- Có một hoặc nhiều replica chạy liên tục.
- Có cổng hoặc endpoint để nhận traffic.
- Cần readiness và liveness checks phù hợp.
- Có thể scale theo CPU, memory, request rate hoặc concurrency.
- Cần chiến lược rollout để cập nhật phiên bản mà không gây gián đoạn ngoài mục tiêu.
- Cần xử lý graceful shutdown để hoàn tất request đang chạy.
- Thường cần network identity, TLS và service discovery.

Runtime contract nên cho phép developer khai báo image, port, resource profile, replica/scaling, health checks và exposure policy. Nền tảng có thể cung cấp mặc định an toàn cho ingress, TLS, logging và metrics.

### Tác vụ nền

Background worker xử lý công việc không diễn ra trực tiếp trong request của người dùng cuối. Worker thường lấy message từ queue, đọc dữ liệu từ storage hoặc xử lý tác vụ được giao bởi một workflow.

Đặc điểm thường gặp:

- Có thể chạy liên tục để tiêu thụ message hoặc chỉ khởi chạy khi có việc.
- Throughput phụ thuộc số worker, concurrency và tốc độ của dependency.
- Cần xử lý message trùng, redelivery, retry và dead-letter.
- Cần backpressure để không nhận việc nhanh hơn khả năng xử lý.
- Cần shutdown có kiểm soát để không mất message đang xử lý.
- Autoscaling có thể dựa trên queue depth, consumer lag hoặc số tác vụ đang chờ.

Runtime contract cần mô tả queue binding, concurrency, số worker tối thiểu/tối đa, thời gian xử lý tối đa, tín hiệu readiness và hành vi khi dừng. Các thông tin nhạy cảm để kết nối broker nên được cung cấp qua workload identity hoặc secret reference.

### Công việc theo lịch

Scheduled job hoặc cron job chạy tại những thời điểm hoặc chu kỳ được xác định. Ví dụ: tổng hợp báo cáo mỗi đêm, xóa dữ liệu hết hạn, đồng bộ catalog hoặc chạy batch đối soát.

Đặc điểm thường gặp:

- Có lịch chạy, múi giờ và chính sách khi bỏ lỡ một lần chạy.
- Mỗi lần chạy có thể tạo một execution riêng.
- Cần giới hạn concurrency để tránh hai lần chạy cùng tác động dữ liệu.
- Cần timeout, retry và deadline cho từng execution.
- Cần lưu lịch sử, kết quả, log và lý do thất bại.
- Cần idempotency vì một lần chạy có thể được retry hoặc chạy bù.

Runtime contract nên quy định cú pháp lịch, timezone, concurrency policy, starting deadline, retention của execution history và quyền được dùng. Mặc định cần tránh tạo nhiều execution đồng thời ngoài ý muốn.

### So sánh ba hình thức

| Tiêu chí | Service | Background worker | Scheduled job |
|---|---|---|---|
| Mục đích | Phục vụ request liên tục | Xử lý công việc được giao | Chạy tác vụ theo lịch hoặc batch |
| Vòng đời | Dài hạn | Dài hạn hoặc theo nhu cầu | Mỗi lần chạy có vòng đời riêng |
| Điểm vào | HTTP, gRPC, TCP hoặc event | Queue, stream hoặc task source | Scheduler/time trigger |
| Scale | Traffic, CPU, memory, concurrency | Queue lag, throughput, concurrency | Số execution và lịch chạy |
| Health | Readiness, liveness, startup | Khả năng nhận và xử lý công việc | Trạng thái execution và kết quả |
| Shutdown | Ngừng nhận traffic, drain request | Dừng nhận message, hoàn tất hoặc trả lại message | Hoàn tất, timeout hoặc hủy theo policy |
| Trạng thái cần theo dõi | Replica, rollout, endpoint | Consumer lag, retry, DLQ | Schedule, execution, lần chạy bỏ lỡ |
| Rủi ro đặc thù | Gián đoạn traffic, overload | Xử lý trùng hoặc mất message | Chạy chồng, chạy bù gây tải hoặc side effect trùng |

Ba loại workload có thể cùng chạy dưới dạng container, nhưng ngữ nghĩa vận hành khác nhau. Chỉ đổi tên một service thành worker không đủ để nền tảng hiểu cách health check, scale hoặc shutdown đúng.

## Runtime contract cần mô tả điều gì?

Một hợp đồng runtime nên có các phần ổn định, được version hóa và có tài liệu. Hợp đồng không nên phơi bày mọi chi tiết của nhà cung cấp hạ tầng; nó nên mô tả khả năng và hành vi mà developer có thể dựa vào.

| Nhóm hợp đồng | Thông tin cần khai báo hoặc cam kết |
|---|---|
| Identity | Tên workload, owner, service ID, môi trường và nhóm chịu trách nhiệm |
| Workload kind | Service, worker hoặc scheduled job |
| Artifact | Image, digest, entrypoint và phiên bản ứng dụng |
| Compute | CPU, memory, ephemeral storage và profile |
| Lifecycle | Replicas, restart policy, rollout và shutdown |
| Network | Port, exposure, service discovery, ingress và egress |
| Configuration | Environment variables, config references và secret references |
| Identity/security | Workload identity, permissions, isolation và policy |
| Health | Startup, readiness, liveness và completion criteria |
| Scaling | Min/max replicas, target metrics và concurrency |
| Scheduling | Lịch, timezone, concurrency policy và deadline cho job |
| Observability | Log, metrics, traces, dashboards và alert ownership |
| Status | Desired state, observed state, conditions và operation reference |
| Cost/quota | Resource limits, budget, retention và giới hạn sử dụng |

Hợp đồng cần phân biệt trường do developer quản lý với trường do platform controller quản lý. Ví dụ, developer có thể chọn resource profile và số replica trong giới hạn, nhưng không nên tự ghi trạng thái Ready hoặc thay đổi trường audit do controller tạo ra.

### Một manifest minh họa

~~~yaml
apiVersion: platform.example/v1
kind: Workload
metadata:
  name: orders-api
  owner: team-commerce
  environment: development
spec:
  type: service
  artifact:
    image: registry.example.internal/team-commerce/orders-api
    digest: sha256:0123456789abcdef
  runtime:
    profile: web-standard
    replicas:
      min: 2
      max: 5
    resources:
      cpu: "500m"
      memory: "512Mi"
  network:
    port: 8080
    exposure: internal
  health:
    startupPath: /health/startup
    readinessPath: /health/ready
    livenessPath: /health/live
  observability:
    logs: enabled
    metrics: enabled
    traces: enabled
~~~

Đây là manifest khái niệm, không phải schema chuẩn của một nền tảng cụ thể. Trong triển khai thực tế, cần định nghĩa schema, default, validation, enum, đơn vị đo và chính sách tương thích. Digest phải được xác minh từ artifact thực tế; ví dụ trên chỉ minh họa trường dữ liệu.

Một workload worker có thể dùng cùng API nhưng khai báo type là worker và queue binding thay cho network exposure. Scheduled job có thể dùng kind hoặc type riêng cùng schedule, timezone và concurrency policy. Không nên ép mọi loại workload vào một tập trường mơ hồ mà mỗi client tự diễn giải khác nhau.

## Runtime profile và mặc định có kiểm soát

Developer không nên phải chọn mọi tham số hạ tầng cho mỗi workload. Runtime profile cung cấp cấu hình đã được platform team kiểm chứng cho một nhóm nhu cầu phổ biến.

Ví dụ:

| Profile | Phù hợp với | Mặc định có thể bao gồm |
|---|---|---|
| web-standard | API nội bộ có tải vừa | Resource request/limit, readiness, ingress nội bộ, log và metrics |
| web-high-availability | Service quan trọng | Nhiều replica, spread policy, disruption budget và autoscaling |
| worker-standard | Worker tiêu thụ queue | Concurrency, graceful shutdown, retry signal và scale theo queue lag |
| batch-standard | Job xử lý dữ liệu theo đợt | Giới hạn runtime, resource profile, retry và execution history |
| scheduled-standard | Công việc định kỳ | Timezone, concurrency policy, deadline và alert khi bỏ lỡ lịch |

Profile cần có owner, phiên bản, phạm vi hỗ trợ và ngày xem xét. Nếu profile thay đổi, phải xác định thay đổi áp dụng cho workload mới hay cả workload đang chạy. Không nên âm thầm đổi cấu hình của một service production chỉ vì template hoặc profile mặc định được cập nhật.

Mặc định tốt cần giảm lựa chọn không cần thiết nhưng vẫn giải thích các quyết định quan trọng. Developer cần biết profile có giới hạn gì, loại tải nào phù hợp và khi nào cần yêu cầu ngoại lệ.

## Vòng đời workload từ khai báo đến vận hành

Runtime platform thường dùng mô hình khai báo: developer mô tả trạng thái mong muốn; control plane và controller tạo hoặc điều chỉnh tài nguyên để đạt trạng thái đó.

Một vòng đời điển hình:

1. **Register:** developer chọn runtime profile và khai báo owner, môi trường, loại workload.
2. **Validate:** API xác thực schema, quyền, quota, artifact và policy.
3. **Resolve:** platform xác định môi trường đích, runtime class, network và capability cần thiết.
4. **Provision:** controller cấp tài nguyên hoặc cấu hình phụ thuộc.
5. **Deploy:** workload được tạo hoặc cập nhật từ artifact bất biến.
6. **Observe:** health checks, scheduler và telemetry cung cấp trạng thái thực tế.
7. **Operate:** nền tảng quản lý restart, scale, rollout, alert và thay đổi cấu hình.
8. **Retire:** workload được dừng, traffic được ngắt, tài nguyên được thu hồi và metadata được lưu theo policy.

Sơ đồ khái niệm:

~~~mermaid
flowchart TD
    Dev["Developer / CI"]
    Portal["Portal / Self-service API"]
    Policy["Identity, validation, quota, policy"]
    Controller["Runtime controller"]
    Scheduler["Scheduler / orchestrator"]
    Runtime["Runtime environment"]
    Workload["Service, worker hoặc scheduled job"]
    Observe["Health, logs, metrics, traces"]
    Catalog["Service catalog và operation status"]

    Dev --> Portal
    Portal --> Policy
    Policy --> Controller
    Controller --> Scheduler
    Scheduler --> Runtime
    Runtime --> Workload
    Workload --> Observe
    Observe --> Catalog
    Controller --> Catalog
~~~

Các thao tác cấp phát hoặc rollout có thể mất thời gian. API nên trả operation ID và cho phép truy vấn trạng thái. Khi resource đã được tạo, controller tiếp tục đối soát desired state với actual state trong suốt vòng đời.

## Compute, resource request và giới hạn

CPU và memory ảnh hưởng đến hiệu năng, chi phí và mức độ cô lập giữa workload. Runtime contract cần giải thích rõ developer đang khai báo nhu cầu tối thiểu, giới hạn tối đa hay một profile trừu tượng.

Với container runtime, resource request thường giúp scheduler quyết định workload có thể đặt ở đâu; resource limit giới hạn mức sử dụng được phép theo cơ chế của runtime. Ý nghĩa chi tiết có thể khác theo nền tảng và loại tài nguyên.

Một số nguyên tắc:

- Dùng profile cho workload phổ biến và cho phép tùy chỉnh trong giới hạn.
- Nêu rõ đơn vị CPU, memory và storage.
- Kiểm tra request/limit trước khi schedule.
- Đặt quota theo team, namespace, môi trường hoặc loại tài nguyên.
- Theo dõi throttling, memory pressure, OOM kill và saturation.
- Tránh đặt limit quá thấp khiến ứng dụng thường xuyên bị throttling hoặc restart.
- Tránh request quá cao làm giảm khả năng schedule và lãng phí capacity.
- Cung cấp hướng dẫn thay đổi profile khi workload tăng tải.

Nền tảng có thể dùng autoscaling nhưng không nên coi autoscaling là cách khắc phục mọi vấn đề. Nếu dependency chậm, queue bị nghẽn hoặc database đã bão hòa, tăng replica có thể làm tải phía sau tăng thêm.

## Networking và service discovery

Runtime platform cần cung cấp cách để workload giao tiếp với nhau và với người dùng cuối. Contract nên mô tả exposure, port, service discovery, TLS, ingress và egress theo cách nhất quán.

Các quyết định thường gặp:

- Service nội bộ hay có thể truy cập từ bên ngoài.
- Port và protocol mà ứng dụng lắng nghe.
- Cách cấp DNS name hoặc service identity.
- TLS được kết thúc ở ingress, proxy hay workload.
- Network policy cho traffic vào và ra.
- Egress đến API bên ngoài, registry hoặc hệ thống dữ liệu.
- Cách giới hạn kết nối giữa các nhóm hoặc môi trường.

Không nên mặc định mọi workload đều được mở public endpoint. Mặc định nên theo nguyên tắc tối thiểu: service chỉ nhận traffic cần thiết, egress được kiểm soát và môi trường production có policy rõ.

Nếu sử dụng service mesh, platform có thể cung cấp mTLS, traffic policy và telemetry ở tầng mạng. Tuy nhiên, ứng dụng vẫn cần xử lý timeout, retry và lỗi dependency ở tầng nghiệp vụ; service mesh không thay thế logic đó.

## Configuration, secrets và workload identity

Ứng dụng thường cần cấu hình môi trường như endpoint database, feature flags hoặc mức log. Secrets như password, token và private key cần được quản lý theo cơ chế riêng.

Runtime contract nên phân biệt:

- **Configuration:** giá trị không bí mật, có thể được version hóa và cập nhật theo policy.
- **Secret reference:** tham chiếu đến secret được lưu trong secret manager.
- **Workload identity:** danh tính của process để truy cập hệ thống khác.
- **Permission:** phạm vi hành động danh tính đó được phép thực hiện.

Không nên yêu cầu developer đưa secret vào manifest hoặc repository. Runtime platform có thể cấp workload identity ngắn hạn, sau đó workload dùng identity đó để lấy đúng secret hoặc gọi dịch vụ được ủy quyền.

Một số kiểm soát cần có:

- Tách danh tính theo workload và môi trường.
- Cấp quyền tối thiểu, tránh credential quản trị dùng chung.
- Không ghi secret vào log, event hoặc output build.
- Hỗ trợ rotation và thu hồi.
- Audit truy cập secret và API nhạy cảm.
- Hạn chế quyền đọc secret production từ workload development.
- Kiểm tra policy trước khi tạo binding hoặc cấp identity.

Khi workload restart hoặc được reschedule sang node khác, danh tính cần tiếp tục hoạt động theo cơ chế được nền tảng hỗ trợ, không phụ thuộc vào một file credential cố định trên máy cũ.

## Health checks và trạng thái sẵn sàng

Health checks giúp runtime và load balancer hiểu workload có thể nhận traffic hay cần được khởi động lại. Các loại probe có mục tiêu khác nhau:

- **Startup probe:** cho phép ứng dụng có thời gian khởi động; trước khi startup hoàn tất, các probe khác có thể chưa được áp dụng.
- **Readiness probe:** cho biết instance đã sẵn sàng nhận traffic hay chưa.
- **Liveness probe:** phát hiện process ở trạng thái không thể tự phục hồi và cần restart.

Readiness không nên được dùng như liveness. Nếu dependency tạm thời chậm và readiness thất bại, runtime có thể ngừng gửi traffic đến instance; nhưng nếu liveness cũng thất bại cùng lúc, tất cả replica có thể bị restart liên tục và làm sự cố nặng hơn.

Probe nên phản ánh khả năng phục vụ của workload và có timeout, interval, threshold phù hợp. Một endpoint health không nên thực hiện truy vấn tốn kém hoặc tạo side effect. Với worker, readiness có thể phản ánh khả năng kết nối broker và sẵn sàng nhận việc; liveness nên phát hiện process bị treo, không chỉ việc queue đang trống.

Scheduled job có ngữ nghĩa khác: mỗi execution có trạng thái Pending, Running, Succeeded hoặc Failed. Không nên dùng probe của service dài hạn để biểu diễn kết quả một lần chạy batch.

## Rollout và cập nhật phiên bản

Khi developer phát hành phiên bản mới, runtime platform cần quản lý cách thay đổi workload. Một số chiến lược:

| Chiến lược | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Rolling update | Thay dần instance cũ bằng instance mới | Service hỗ trợ chạy song song nhiều phiên bản |
| Blue-green | Chuẩn bị môi trường mới rồi chuyển traffic | Cần khả năng chuyển đổi nhanh và có capacity dự phòng |
| Canary | Chuyển một phần traffic sang phiên bản mới, quan sát rồi mở rộng | Có telemetry và tiêu chí đánh giá đủ tốt |
| Recreate | Dừng phiên bản cũ rồi tạo phiên bản mới | Workload không thể chạy song song hoặc không yêu cầu liên tục |

Runtime contract cần mô tả availability expectation, readiness gate, rollout timeout, rollback behavior và cách xử lý khi phiên bản mới không khỏe. Với worker, cập nhật có thể cần drain message đang xử lý trước khi thay instance. Với scheduled job, cần xác định phiên bản nào sẽ chạy nếu lịch đến trong lúc rollout.

Artifact nên được tham chiếu bằng digest hoặc định danh bất biến để có thể biết chính xác phiên bản nào đã được triển khai. Tag có thể hữu ích cho con người, nhưng tag có thể thay đổi; hệ thống cần lưu digest thực tế.

## Scaling theo loại workload

Autoscaling phải dựa trên tín hiệu phù hợp với công việc.

### Service scaling

Service có thể scale theo CPU, memory, request rate, concurrency hoặc custom metric. Cần đặt min/max replica, cooldown và hành vi khi metric không có. Min replica giúp giữ năng lực sẵn sàng; max replica bảo vệ quota và dependency.

### Worker scaling

Worker thường scale theo queue depth, consumer lag, age of oldest message hoặc throughput. Nếu chỉ scale theo CPU, worker có thể không tăng dù backlog lớn nhưng process đang chờ I/O.

Cần đặt giới hạn concurrency và tốc độ nhận message. Nếu database phía sau chỉ chịu được 20 request đồng thời, tăng worker lên 200 có thể làm database quá tải. Backpressure và dependency budget cần được tính cùng autoscaling.

### Scheduled job scaling

Scheduled job có thể chạy một hoặc nhiều execution tùy loại batch. Nếu nhiều lịch cùng kích hoạt vào đầu giờ, nền tảng cần quota, concurrency cap và scheduling window để tránh đỉnh tải. Với job có thể chia nhỏ, cần xác định cách phân vùng input và tổng hợp kết quả.

## Scheduled execution: lịch, múi giờ và lần chạy bị bỏ lỡ

Công việc theo lịch có những tình huống riêng mà một cron expression đơn giản không mô tả hết.

Runtime contract nên quy định:

- Cú pháp lịch được hỗ trợ.
- Múi giờ, mặc định và cách xử lý daylight saving time.
- Điều gì xảy ra khi scheduler ngừng hoạt động vào giờ chạy.
- Có chạy bù các lần bị bỏ lỡ hay chỉ chạy lần kế tiếp.
- Có cho phép nhiều execution chồng lấn hay không.
- Starting deadline và execution timeout.
- Retry policy của từng execution.
- Retention của lịch sử và log.
- Cách dừng hoặc vô hiệu hóa schedule.

Concurrency policy thường có ba lựa chọn khái niệm:

- **Allow:** cho phép execution mới bắt đầu dù execution trước chưa kết thúc.
- **Forbid:** bỏ qua hoặc trì hoãn execution mới khi một execution trước vẫn đang chạy, tùy contract.
- **Replace:** dừng execution cũ trước khi bắt đầu execution mới, nếu hành vi đó an toàn.

Cần giải thích rõ cách xử lý missed schedule. Nếu hệ thống tự chạy bù hàng trăm lần sau một đợt gián đoạn, batch job có thể tạo tải lớn hoặc lặp side effect. Với một số công việc, chỉ chạy lần gần nhất là phù hợp; với công việc khác, mọi khoảng thời gian đều phải được xử lý. Quyết định này thuộc nghiệp vụ và cần được khai báo.

Múi giờ cũng quan trọng. Lịch “02:30 mỗi ngày” có thể rơi vào khoảng giờ không tồn tại hoặc xuất hiện hai lần khi daylight saving time thay đổi. Nền tảng cần công bố cách diễn giải và lưu timezone cùng lịch để tránh hiểu nhầm giữa các môi trường.

## Reliability, shutdown và xử lý lỗi

Runtime platform cần bảo đảm workload có thể được khởi động lại, reschedule và cập nhật mà không tạo ra tác động không mong muốn.

Với service:

- Dừng nhận traffic mới trước khi shutdown.
- Cho request đang chạy thời gian hoàn tất trong giới hạn.
- Đóng connection và flush telemetry.
- Dùng termination grace period phù hợp.
- Có nhiều replica và phân bố failure domain khi yêu cầu availability cao.
- Dùng disruption budget hoặc cơ chế tương đương để hạn chế việc dừng quá nhiều instance cùng lúc.

Với worker:

- Ngừng nhận message mới khi bắt đầu shutdown.
- Hoàn tất công việc đang xử lý hoặc trả message về queue theo contract.
- Chỉ ACK sau khi side effect đã được ghi nhận bền vững.
- Có idempotency để xử lý redelivery.
- Giới hạn thời gian xử lý và retry để tránh worker giữ message vô hạn.

Với scheduled job:

- Ghi nhận execution ID và checkpoint nếu job dài.
- Có thể resume hoặc chạy lại an toàn khi phù hợp.
- Xác định rõ partial completion và cleanup.
- Không chạy song song cùng một partition dữ liệu nếu chưa có concurrency control.
- Ghi trạng thái và kết quả cuối của từng execution.

Không nên coi restart là cách xử lý mọi lỗi. Restart liên tục có thể che giấu memory leak, cấu hình sai hoặc dependency failure. Runtime cần hiển thị restart count, exit reason, probe failure và lịch sử rollout để nhóm sở hữu điều tra.

## Observability và runtime status

Developer cần biết workload đang ở trạng thái nào và có thể làm gì tiếp theo. Runtime contract nên công bố trạng thái mong muốn, trạng thái quan sát được và các điều kiện giải thích.

Ví dụ trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Accepted | Yêu cầu đã được tiếp nhận |
| Provisioning | Đang cấp môi trường hoặc tài nguyên |
| Deploying | Artifact đang được triển khai |
| Progressing | Workload đang khởi động hoặc hội tụ |
| Ready | Đạt điều kiện phục vụ hoặc điều kiện sẵn sàng đã định nghĩa |
| Degraded | Vẫn hoạt động nhưng một số điều kiện không đạt |
| Failed | Thao tác hoặc workload thất bại theo tiêu chí |
| Terminating | Đang dừng và thu hồi tài nguyên |
| Terminated | Đã dừng theo vòng đời |

Trạng thái Ready cần có ý nghĩa riêng cho từng loại workload. Với service, Ready thường có nghĩa instance đủ điều kiện nhận traffic. Với worker, Ready có thể nghĩa consumer kết nối và sẵn sàng nhận message. Với scheduled job, trạng thái của schedule và trạng thái của từng execution phải được tách biệt.

Các tín hiệu cần có:

- **Logs:** sự kiện và thông tin chi tiết phục vụ điều tra.
- **Metrics:** request rate, latency, error rate, resource usage, queue lag và execution duration.
- **Traces:** liên kết request qua các service và dependency.
- **Events/conditions:** lý do workload chưa Ready, rollout bị chặn hoặc job thất bại.
- **Ownership:** nhóm chịu trách nhiệm và liên kết đến runbook.

Nên gắn service ID, environment ID, deployment ID, workload kind và owner vào telemetry. Tránh đưa secret hoặc dữ liệu nhạy cảm vào log và label có cardinality cao.

## Bảo mật và cô lập workload

Runtime platform thường chạy nhiều workload từ nhiều nhóm trên hạ tầng dùng chung. Cần kiểm soát ranh giới giữa tenant, môi trường và workload.

Các biện pháp thường có:

- Workload identity riêng và quyền tối thiểu.
- Namespace, project hoặc execution boundary theo nhóm và môi trường.
- Network policy và egress allowlist.
- Image provenance, vulnerability scanning và artifact digest.
- Pod/container security context hoặc sandbox phù hợp.
- Giới hạn CPU, memory, process và ephemeral storage.
- Không mount host path hoặc socket quản trị nếu không có lý do.
- Secret manager và rotation.
- Audit thay đổi cấu hình, quyền và rollout.
- Policy riêng cho production và dữ liệu nhạy cảm.

Không phải mọi workload đều cần cùng mức cô lập. Một batch job xử lý dữ liệu nhạy cảm có thể cần môi trường hoặc identity khác service nội bộ thông thường. Runtime profile nên mô tả mức cô lập và policy đi kèm để developer hiểu phạm vi hỗ trợ.

## Phân chia trách nhiệm vận hành

Runtime platform là sản phẩm dùng chung, nhưng không có nghĩa đội nền tảng chịu trách nhiệm cho mọi lỗi ứng dụng.

| Công việc | Đội platform | Nhóm sở hữu workload |
|---|---|---|
| Cung cấp runtime và scheduler | Thiết kế, duy trì, cập nhật và giám sát | Sử dụng theo contract |
| Runtime profile | Định nghĩa mặc định, quota và giới hạn | Chọn profile phù hợp, đề xuất thay đổi khi cần |
| Mã nguồn và artifact | Cung cấp pipeline và registry tích hợp | Xây dựng, kiểm thử và phát hành artifact |
| Cấu hình ứng dụng | Cung cấp cơ chế config/secret an toàn | Khai báo giá trị và sử dụng đúng cách |
| Health checks | Cung cấp contract và cơ chế thực thi | Xây dựng endpoint hoặc tín hiệu đúng |
| Scaling | Cung cấp autoscaler và guardrails | Chọn mục tiêu, theo dõi dependency và tải |
| Sự cố hạ tầng | Xử lý scheduler, node, network và runtime | Phối hợp và cung cấp thông tin workload |
| Sự cố logic ứng dụng | Cung cấp telemetry và môi trường hỗ trợ | Điều tra mã, dữ liệu và dependency nghiệp vụ |
| Lịch job | Cung cấp scheduler và lịch sử execution | Chọn lịch, timezone và bảo đảm job idempotent |

Ranh giới có thể khác theo mô hình tổ chức. Điều quan trọng là service catalog phải ghi rõ owner và runbook; alert cần đến đúng nhóm; hợp đồng cần nêu nền tảng cam kết điều gì và developer chịu trách nhiệm phần nào.

## Chỉ số đánh giá runtime platform

Nên đo cả chất lượng nền tảng và kết quả của workload.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Provisioning | Time to Ready, provisioning success rate | Tốc độ và độ tin cậy cấp runtime |
| Availability | Runtime control-plane availability, workload availability | Khả năng quản lý và phục vụ |
| Performance | Scheduling latency, startup time, request latency | Thời gian chờ và hiệu năng |
| Capacity | CPU/memory utilization, saturation, pending workloads | Khả năng sử dụng tài nguyên |
| Reliability | Restart rate, failed deployment, crash loop, job failure | Độ ổn định |
| Worker | Queue lag, oldest message age, processing duration | Khả năng xử lý backlog |
| Scheduled job | Schedule miss rate, execution duration, overlap count | Độ tin cậy của lịch |
| Developer experience | Time to first deploy, manual intervention, support requests | Mức dễ sử dụng của runtime |
| Cost | Cost per workload, idle capacity, resource waste | Hiệu quả sử dụng tài nguyên |

Không nên dùng một chỉ số tổng hợp để thay thế mọi góc nhìn. Runtime có thể cấp workload rất nhanh nhưng tỷ lệ crash cao; CPU utilization thấp có thể là lãng phí hoặc là capacity dự phòng cần thiết cho availability. Cần đọc metrics theo loại workload, môi trường, mức quan trọng và owner.

## Ví dụ: một sản phẩm có API, worker và scheduled job

Giả sử nhóm commerce xây dựng hệ thống xử lý đơn hàng. Hệ thống có ba workload:

1. orders-api nhận request tạo đơn hàng.
2. orders-worker tiêu thụ sự kiện đơn hàng để xử lý nghiệp vụ nền.
3. orders-reconciliation chạy mỗi đêm để đối soát dữ liệu.

Runtime platform cung cấp hợp đồng chung về artifact, owner, environment, resource profile, identity, telemetry và lifecycle. Mỗi workload khai báo những thuộc tính riêng.

~~~yaml
apiVersion: platform.example/v1
kind: Workload
metadata:
  name: orders-api
  owner: team-commerce
spec:
  type: service
  artifact:
    image: registry.example.internal/commerce/orders-api
    digest: sha256:api-digest
  profile: web-standard
  network:
    exposure: internal
    port: 8080
  scaling:
    minReplicas: 2
    maxReplicas: 5
  health:
    readiness: /health/ready
    liveness: /health/live
---
apiVersion: platform.example/v1
kind: Workload
metadata:
  name: orders-worker
  owner: team-commerce
spec:
  type: worker
  artifact:
    image: registry.example.internal/commerce/orders-worker
    digest: sha256:worker-digest
  profile: worker-standard
  queue:
    binding: orders-events
    concurrency: 8
  scaling:
    minReplicas: 1
    maxReplicas: 10
    metric: consumer-lag
  shutdown:
    drainTimeout: 45s
---
apiVersion: platform.example/v1
kind: ScheduledWorkload
metadata:
  name: orders-reconciliation
  owner: team-commerce
spec:
  artifact:
    image: registry.example.internal/commerce/orders-reconciliation
    digest: sha256:job-digest
  schedule:
    expression: "0 2 * * *"
    timeZone: Asia/Ho_Chi_Minh
    concurrencyPolicy: Forbid
    startingDeadline: 15m
  execution:
    timeout: 40m
    retries: 2
~~~

Các trường trong ví dụ chỉ minh họa một contract thống nhất. Một nền tảng thực tế cần xác định schema và cách ánh xạ sang runtime đích.

orders-api cần endpoint nội bộ và readiness để load balancer chỉ gửi traffic đến instance sẵn sàng. orders-worker cần queue binding, concurrency và shutdown drain để không mất message đang xử lý. orders-reconciliation cần timezone, concurrency policy, timeout và retry để tránh hai lần đối soát cùng chạy trên cùng dữ liệu.

Cả ba workload có thể được hiển thị trong service catalog dưới cùng một service hoặc system. Developer nhìn thấy owner, môi trường, trạng thái, phiên bản artifact, dashboard và runbook. Đội nền tảng có thể áp dụng policy và theo dõi năng lực dùng chung theo một cách nhất quán.

## Những sai lầm cần tránh

- **Chỉ cung cấp một loại runtime:** ép service, worker và scheduled job dùng cùng health, scaling và lifecycle semantics.
- **Đưa quá nhiều chi tiết hạ tầng vào contract:** client phụ thuộc vào implementation cụ thể và khó chuyển môi trường.
- **Ẩn mọi mặc định:** developer không hiểu workload được cấp bao nhiêu tài nguyên hoặc vì sao bị giới hạn.
- **Không version hóa contract:** thay đổi schema có thể làm hỏng manifest hoặc template cũ.
- **Không phân biệt desired và observed state:** portal báo Ready dựa trên cấu hình mong muốn thay vì trạng thái thực tế.
- **Dùng liveness để kiểm tra mọi dependency:** sự cố dependency có thể khiến toàn bộ replica restart liên tục.
- **Autoscale không có guardrail:** tăng worker hoặc replica có thể làm database và API phụ thuộc quá tải.
- **Không định nghĩa missed schedule:** job bị bỏ lỡ có thể chạy bù hàng loạt ngoài ý muốn.
- **Không hỗ trợ graceful shutdown:** request hoặc message đang xử lý bị mất khi rollout.
- **Đưa secrets vào manifest:** credential có thể xuất hiện trong repository, log hoặc lịch sử API.
- **Không có owner và runbook:** alert không đến đúng nhóm và sự cố kéo dài.
- **Đồng nhất runtime availability với application availability:** control plane hoạt động không có nghĩa mọi workload đang khỏe mạnh.

## Checklist thiết kế runtime contract

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Workload kind | Service, worker và scheduled job có semantics riêng rõ ràng không? |
| Contract | Schema, default, version và trạng thái có được công bố không? |
| Artifact | Image/digest và nguồn phát hành có thể xác minh không? |
| Compute | Request, limit, profile và quota có rõ đơn vị không? |
| Network | Exposure, port, TLS, discovery và egress có được kiểm soát không? |
| Identity | Workload identity và quyền tối thiểu đã được xác định chưa? |
| Configuration | Config và secret reference có tách biệt không? |
| Health | Startup, readiness, liveness và completion criteria có phù hợp loại workload không? |
| Lifecycle | Rollout, restart, shutdown, drain và deletion có quy định không? |
| Scaling | Metric, min/max, concurrency và dependency capacity có được tính đến không? |
| Scheduling | Timezone, missed run, overlap, deadline và retry có rõ không? |
| Observability | Logs, metrics, traces, events, owner và runbook có liên kết không? |
| Security | Isolation, network policy, image policy, secrets và audit có đầy đủ không? |
| Ownership | Trách nhiệm giữa platform team và application team có được công bố không? |
| Experience | Developer có thể khai báo, theo dõi và xử lý lỗi mà không cần thao tác thủ công không? |

## Kết luận

Runtime platform cung cấp môi trường và hợp đồng thống nhất để chạy dịch vụ liên tục, tác vụ nền và công việc theo lịch. Một runtime contract tốt mô tả loại workload, artifact, tài nguyên, mạng, danh tính, cấu hình, health, scaling, rollout, scheduling, trạng thái và trách nhiệm vận hành.

Đối với IDP, hợp đồng này giúp portal, CLI, template và pipeline cùng tạo workload theo những quy tắc nhất quán. Runtime controller chuyển khai báo thành tài nguyên thực thi; telemetry phản ánh trạng thái thật; policy bảo vệ tài nguyên và dữ liệu; service catalog kết nối workload với owner và quy trình hỗ trợ. Khi ba loại workload được hỗ trợ theo đúng semantics riêng, developer có thể tự phục vụ và vận hành ứng dụng với ít ma sát hơn, còn đội nền tảng duy trì được tính an toàn, độ tin cậy và khả năng mở rộng.

