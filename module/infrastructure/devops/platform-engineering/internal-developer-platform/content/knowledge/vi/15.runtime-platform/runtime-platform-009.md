# Phân định vận hành nền tảng thực thi với trách nhiệm của nhóm phát triển

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần cốt lõi của IDP là nền tảng thực thi (runtime platform): lớp hạ tầng và dịch vụ dùng chung để chạy workload, quản lý tài nguyên, kết nối mạng, danh tính, triển khai và quan sát. Để nền tảng có thể mở rộng mà không biến đội platform thành nơi xử lý mọi yêu cầu ứng dụng, tổ chức cần phân định rõ trách nhiệm vận hành giữa đội nền tảng và nhóm phát triển.

Đội nền tảng chịu trách nhiệm cung cấp và vận hành môi trường thực thi dùng chung, các giao diện self-service, guardrail, độ tin cậy của control plane và những năng lực chuẩn. Nhóm phát triển chịu trách nhiệm về mã nguồn, cấu hình ứng dụng, dữ liệu, dependency, hành vi runtime và chất lượng dịch vụ mà họ sở hữu. Hai bên phối hợp ở các điểm giao nhau như resource requests, health probes, network policy, secret access, rollout, SLO và incident response.

Phân định trách nhiệm không có nghĩa tách rời hai đội. Nền tảng phải cung cấp đủ công cụ và tín hiệu để nhóm phát triển tự vận hành dịch vụ trong phạm vi đã thống nhất; nhóm phát triển phải tuân thủ hợp đồng runtime và cung cấp thông tin cần thiết để nền tảng bảo vệ năng lực dùng chung. Mô hình này cần được thể hiện trong service catalog, Golden Path, tài liệu vận hành, SLO và quy trình hỗ trợ.

## Vì sao cần ranh giới trách nhiệm rõ ràng?

Runtime platform có nhiều lớp: compute, cluster, container runtime, scheduler, network, storage, identity, ingress, service discovery, policy, telemetry và control plane. Một sự cố ứng dụng có thể xuất hiện như lỗi nền tảng, và một sự cố nền tảng có thể làm nhiều ứng dụng cùng suy giảm. Nếu không có ranh giới rõ, hai đội có thể đùn đẩy trách nhiệm, sửa cùng một cấu hình hoặc không ai theo dõi một phần quan trọng.

Một số tình huống điển hình:

- Pod bị OOMKilled vì ứng dụng tăng bộ nhớ nhưng resource limit quá thấp. Nền tảng cung cấp quota và node capacity; nhóm phát triển phải tối ưu memory profile và khai báo request/limit phù hợp.
- Nhiều service không truy cập được nhau do network policy hoặc DNS của cluster lỗi. Đội platform điều tra lớp mạng dùng chung; nhóm ứng dụng xác minh endpoint, port và cấu hình client.
- Deployment không Ready vì health endpoint trả lỗi do database migration. Runtime probe hoạt động đúng; nhóm phát triển chịu trách nhiệm readiness behavior và migration.
- Cluster thiếu capacity vì workload khai báo request quá lớn hoặc autoscaler không mở rộng được. Đội platform vận hành node pool và autoscaler; nhóm phát triển tối ưu resource profile và scale policy của workload.
- Certificate của ingress hết hạn. Nếu certificate được quản lý bởi platform ingress controller, đội platform sở hữu quy trình gia hạn; nếu ứng dụng tự đóng gói certificate trong container, trách nhiệm thuộc nhóm phát triển theo hợp đồng đã công bố.
- Ứng dụng bị tấn công qua dependency lỗi thời. Đội platform cung cấp baseline image, scanning và policy; nhóm phát triển cập nhật dependency và xử lý finding trong mã của mình.

Ranh giới rõ giúp xử lý sự cố nhanh hơn, xác định owner cho từng thay đổi và tạo được mô hình trách nhiệm có thể đo lường.

## Runtime platform cung cấp những gì?

Runtime platform là sản phẩm nội bộ có giao diện, hợp đồng và vòng đời riêng. Nó không chỉ là một cluster Kubernetes. Tùy kiến trúc, nền tảng có thể cung cấp container runtime, VM runtime, serverless execution, managed database, ingress, service mesh, secret integration và các năng lực vận hành dùng chung.

Các nhóm năng lực thường gặp:

| Năng lực | Phần nền tảng thường sở hữu |
| --- | --- |
| Compute và scheduling | Node/VM pool, scheduler, autoscaler, capacity, runtime version và placement policy |
| Cluster/control plane | Tạo, nâng cấp, cấu hình, backup control plane state và quản lý vòng đời cluster |
| Container/runtime security | Runtime baseline, admission policy, isolation profile, image policy và node hardening |
| Network nền tảng | CNI, DNS, ingress/egress gateway, load balancer integration, service discovery và network baseline |
| Storage integration | CSI, storage class, volume provisioning, snapshot integration và baseline encryption |
| Identity và secret integration | Workload identity integration, secret broker, trust configuration và rotation mechanism |
| Multi-tenancy | Namespace/project provisioning, quota, policy boundary và isolation model |
| Observability substrate | Collector, telemetry pipeline, platform dashboard, log/metric/trace backend và alerting cho nền tảng |
| Delivery integration | Runtime API, deployment controller, GitOps integration và rollout primitive |
| Self-service và catalog | Service catalog, template, API, operation tracking, documentation và lifecycle workflow |
| Reliability và support | Platform SLO, capacity planning, incident response, upgrade calendar và support path |

Đội nền tảng phải công bố rõ năng lực nào được hỗ trợ, giới hạn, vùng triển khai, phiên bản, mức dịch vụ, chi phí tương đối và cách yêu cầu hỗ trợ. Một capability chưa có owner hoặc chưa có quy trình vận hành không nên được đưa vào catalog như một dịch vụ production-ready.

## Nhóm phát triển sở hữu những gì?

Nhóm phát triển sở hữu vòng đời ứng dụng và kết quả mà người dùng nhận được. Họ chịu trách nhiệm về mã, cấu hình, dữ liệu và các quyết định nằm trong phạm vi dịch vụ của mình.

Trách nhiệm thường gồm:

- Thiết kế, phát triển, review và duy trì mã nguồn.
- Quản lý dependency, framework, runtime application và cập nhật bảo mật.
- Khai báo container image, command, port, environment configuration và resource requests/limits.
- Định nghĩa readiness, liveness và startup probes phù hợp với hành vi ứng dụng.
- Quản lý schema, migration, backup requirement và phục hồi dữ liệu thuộc ứng dụng.
- Thiết lập authorization nghiệp vụ, validation và bảo vệ dữ liệu ở tầng ứng dụng.
- Khai báo dependency, timeout, retry, circuit breaker và connection pool.
- Instrument metric, log, trace và correlation context ở tầng ứng dụng.
- Xác định SLI/SLO phù hợp, error budget và ngưỡng cảnh báo dịch vụ.
- Duy trì dashboard, runbook, on-call và quy trình incident cho dịch vụ.
- Kiểm tra rollout, tương thích ngược và rollback ứng dụng.
- Quản lý chi phí do thiết kế ứng dụng, mức scale và mức sử dụng tài nguyên tạo ra.

Đội platform không thể thay nhóm phát triển quyết định một lỗi nghiệp vụ có ảnh hưởng đến khách hàng hay không, hoặc xác định một database migration có thể rollback an toàn không. Nền tảng có thể cung cấp công cụ, guardrail và hướng dẫn; nhóm ứng dụng vẫn sở hữu hành vi và dữ liệu của dịch vụ.

## Ma trận phân định trách nhiệm

Ma trận dưới đây mô tả phân công điển hình. RACI có nghĩa: **R** thực hiện công việc, **A** chịu trách nhiệm cuối cùng, **C** được tham vấn và **I** được thông báo. Một tổ chức có thể điều chỉnh ma trận theo mô hình vận hành, nhưng mỗi hoạt động cần có một bên chịu trách nhiệm cuối cùng rõ ràng.

| Hoạt động | Đội platform | Nhóm phát triển | Ghi chú |
| --- | --- | --- | --- |
| Cung cấp cluster/runtime | A/R | I | Platform sở hữu năng lực dùng chung |
| Nâng cấp control plane và node | A/R | C | Platform lập kế hoạch, thông báo compatibility |
| Chọn framework và dependency ứng dụng | C | A/R | App team quyết định và duy trì |
| Khai báo resource request/limit | C | A/R | Platform cung cấp profile, quota và validation |
| Node capacity và autoscaler | A/R | C | App team cung cấp dự báo tải và khai báo nhu cầu |
| Application autoscaling policy | C | A/R | Platform cung cấp cơ chế; app team chọn metric và ngưỡng |
| CNI, cluster DNS, ingress controller | A/R | C | App team cung cấp hostname, route và port cần thiết |
| Network policy của service | R/C | A | Platform cung cấp baseline/tooling; app team khai báo luồng cần thiết |
| Workload identity integration | A/R | R | Platform vận hành broker; app team dùng identity đúng cách |
| Authorization nghiệp vụ | I/C | A/R | Thuộc logic ứng dụng |
| Secret manager substrate | A/R | R | Platform vận hành hệ thống; app team quản lý secret thuộc service |
| Application health probes | C | A/R | App team bảo đảm probe phản ánh trạng thái ứng dụng |
| Platform metrics và control plane alerts | A/R | I | Platform chịu trách nhiệm tín hiệu nền tảng |
| Application metrics/logs/traces | C | A/R | App team instrument và xử lý tín hiệu dịch vụ |
| Platform incident | A/R | C/I | Platform incident commander điều phối phần nền tảng |
| Application incident | C | A/R | App team chịu trách nhiệm dịch vụ |
| Incident có nguyên nhân hỗn hợp | R | R | Một incident commander điều phối, từng đội xử lý lớp mình sở hữu |
| SLO của runtime platform | A/R | C | App team góp yêu cầu và đánh giá tác động |
| SLO của ứng dụng | C | A/R | App team định nghĩa theo trải nghiệm người dùng |
| Golden Path và runtime template | A/R | C | Platform duy trì sản phẩm; app team phản hồi |
| Data classification và retention nghiệp vụ | C | A/R | App team sở hữu mục đích và yêu cầu dữ liệu |
| Decommission runtime resource | R | A/R | Platform cung cấp workflow; app owner xác nhận dữ liệu/dependency |

Một bảng RACI không thay thế hợp đồng vận hành. Cần ghi rõ owner thực tế trong catalog, nhóm trực on-call, mức hỗ trợ, escalation path và các ngoại lệ. Nếu một hoạt động có nhiều bên cùng ghi A, quyết định có thể bị trì hoãn; nếu không có A, hoạt động dễ bị bỏ sót.

## Ranh giới theo lớp kiến trúc

Một cách hữu ích để phân định trách nhiệm là xem xét từng lớp từ dưới lên.

~~~mermaid
flowchart TB
    subgraph APP["Nhóm phát triển: sở hữu dịch vụ"]
        A1[Business logic và API]
        A2[Dependency, config và data model]
        A3[Resource profile và health probes]
        A4[Application telemetry, SLO và runbook]
    end
    subgraph PLATFORM["Đội platform: sở hữu runtime capability"]
        P1[Golden Path, catalog và self-service API]
        P2[Deployment controller và runtime policy]
        P3[Cluster, compute, network và storage substrate]
        P4[Identity integration và observability pipeline]
    end
    APP --> P1
    P1 --> P2
    P2 --> P3
    APP --> P4
~~~

Sơ đồ thể hiện trách nhiệm chính, không có nghĩa app team không cần hiểu runtime hoặc platform team không cần hiểu workload. Hai bên cần phối hợp để cấu hình và vận hành đúng hợp đồng.

### Compute và scheduling

Đội platform vận hành node pool, VM host, scheduler, capacity, autoscaler, runtime patching và placement constraints dùng chung. Họ phải theo dõi mức sử dụng, khả năng mở rộng, quota, node health và failure domain.

Nhóm phát triển khai báo CPU/memory requests và limits, số replica, concurrency, startup behavior và nhu cầu phần cứng đặc biệt nếu có. Họ cần kiểm tra ứng dụng khi bị throttling, OOM, restart hoặc scale. Không nên đặt request quá thấp để tiết kiệm quota nếu điều đó làm workload không ổn định; cũng không nên yêu cầu quá cao mà không có bằng chứng.

### Network và service connectivity

Đội platform sở hữu CNI, cluster DNS, ingress/egress gateway, load balancer integration, service mesh substrate và baseline policy. Họ cung cấp cách tạo endpoint, TLS integration, service discovery và cơ chế network isolation.

Nhóm phát triển xác định port, protocol, hostname, dependency, timeout, retry và luồng traffic cần thiết. Họ chịu trách nhiệm cấu hình client, xử lý lỗi mạng ở tầng ứng dụng và không mở endpoint rộng hơn yêu cầu. Network policy cụ thể có thể do app team khai báo qua API, trong khi platform kiểm tra và thực thi guardrail.

### Storage và dữ liệu

Đội platform cung cấp storage class, CSI, volume lifecycle, snapshot integration, encryption baseline và khả năng quan sát dung lượng. Nhóm phát triển sở hữu schema, data model, migration, backup requirement, retention nghiệp vụ và kiểm thử restore.

Một volume được tạo thành công không có nghĩa dữ liệu ứng dụng đã được backup đúng cách. Platform có thể cung cấp snapshot primitive, nhưng app team phải xác định consistency requirement và xác minh dữ liệu phục hồi được. Với database managed, ranh giới backup/restore cần được ghi rõ trong hợp đồng dịch vụ.

### Identity và secret

Đội platform vận hành tích hợp workload identity, token broker, secret manager integration và cơ chế rotation. Nhóm phát triển gắn identity vào workload, chỉ yêu cầu quyền cần thiết, không ghi secret vào image/log và xử lý credential trong ứng dụng an toàn.

Platform chịu trách nhiệm tính sẵn sàng và bảo vệ của broker; app team chịu trách nhiệm không lạm dụng quyền được cấp và cập nhật code khi credential contract thay đổi. Nếu secret bị lộ qua log ứng dụng, việc vận hành secret manager tốt không thay thế trách nhiệm xử lý ở ứng dụng.

### Observability

Đội platform vận hành collector, agent, telemetry pipeline, backend lưu trữ, quyền truy cập và dashboard sức khỏe của nền tảng. Nhóm phát triển instrument ứng dụng, đặt tên metric có ý nghĩa, phát trace context, log có cấu trúc và xây dashboard dịch vụ.

Platform cần bảo đảm telemetry có thể được thu thập và truy vấn theo hợp đồng. App team cần bảo đảm tín hiệu phản ánh đúng trải nghiệm người dùng. Không có alert không chứng minh dịch vụ khỏe nếu instrumentation chưa hoạt động.

## SLO của nền tảng và SLO của ứng dụng

Nền tảng và ứng dụng có thể cùng ảnh hưởng đến trải nghiệm, nhưng không nên gộp mọi cam kết thành một SLO duy nhất.

**Platform SLO** đo chất lượng năng lực dùng chung. Ví dụ:

- Availability của runtime API hoặc provisioning API.
- Tỷ lệ cluster control plane request thành công.
- Thời gian tạo namespace hoặc environment theo profile.
- Tỷ lệ deployment controller reconcile thành công.
- Tỷ lệ node capacity đáp ứng request hợp lệ.
- Availability của cluster DNS, ingress hoặc telemetry pipeline.

**Application SLO** đo trải nghiệm dịch vụ. Ví dụ:

- Tỷ lệ request nghiệp vụ thành công.
- Latency ở P95/P99.
- Tỷ lệ lỗi theo endpoint hoặc transaction.
- Thời gian xử lý job hoặc message.
- Tính đúng đắn của dữ liệu và kết quả nghiệp vụ.

Ví dụ minh họa:

| SLO | Owner | Phép đo |
| --- | --- | --- |
| Runtime API availability 99,9% trong 30 ngày | Platform | Tỷ lệ request API runtime thành công |
| Cluster DNS success 99,95% | Platform | Tỷ lệ truy vấn DNS nội bộ thành công |
| Provisioning P90 dưới 10 phút cho profile chuẩn | Platform | Thời gian từ accepted đến resource Ready |
| Order API availability 99,9% | Team Commerce | Tỷ lệ request hợp lệ thành công |
| Order API P95 latency dưới 300 ms | Team Commerce | Latency ở edge/service theo định nghĩa |
| Order processing completion 99,95% trong cửa sổ quy định | Team Commerce | Tỷ lệ đơn hàng xử lý thành công |

Các con số là ví dụ, không phải cam kết thực tế. Platform SLO nên đo từ góc nhìn consumer của platform API và runtime capability. App SLO nên đo từ góc nhìn người dùng hoặc consumer của ứng dụng. Một cluster có thể khỏe nhưng API vẫn lỗi do code; một ứng dụng có thể báo lỗi dù runtime substrate đang hoạt động bình thường.

Khi platform SLO bị vi phạm, platform team cần thông báo tác động và tiến độ khắc phục. Khi application SLO bị vi phạm, app team điều tra code, dependency, dữ liệu và cấu hình; nếu có bằng chứng nguyên nhân nằm ở runtime, họ mở incident hoặc escalation với platform team.

## Hợp đồng runtime giữa platform và application

Để trách nhiệm có thể thực thi, platform cần công bố một runtime contract. Hợp đồng mô tả đầu vào, mặc định, giới hạn, trạng thái và nghĩa vụ của cả hai bên.

Một runtime contract có thể bao gồm:

| Nhóm | Platform cam kết | Nhóm phát triển cần cung cấp |
| --- | --- | --- |
| Runtime version | Phiên bản được hỗ trợ và lịch deprecation | Kiểm thử tương thích và nâng cấp workload |
| Resource | Profile, quota, giới hạn và cách scale | Request/limit, replica, concurrency và capacity estimate |
| Network | Ingress/egress primitive, DNS, TLS và policy baseline | Port, dependency, hostname và traffic requirement |
| Identity | Workload identity và secret integration | Service account binding, scope và secret usage đúng cách |
| Deployment | Controller, rollout mechanism, operation status | Artifact, manifest, readiness/liveness và rollback behavior |
| Observability | Collector, backend và convention | Metric, log, trace, SLI, dashboard và runbook |
| Security | Admission policy, image policy, node hardening | Dependency update, secure coding, image/config compliance |
| Support | Platform support hours, incident channel và escalation | Service owner, on-call và thông tin tái hiện sự cố |
| Lifecycle | Provisioning, upgrade, quota và decommission workflow | Owner, expiry, dependency, data retention và xác nhận thu hồi |

Contract nên có version và changelog. Nếu platform thay đổi CNI, runtime version, storage class hoặc API, cần đánh giá tác động đến workload và đưa ra thời gian chuyển đổi. Nếu app team dùng một tính năng ngoài phạm vi được hỗ trợ, cần ghi nhận như một ngoại lệ có owner và kế hoạch vận hành riêng.

## Multi-tenancy và giới hạn blast radius

Nền tảng dùng chung nhiều team cần xác định isolation boundary. Namespace hoặc project là một lớp tổ chức, nhưng không tự bảo đảm mọi ranh giới bảo mật. Platform phải kiểm soát quyền cluster-wide, privileged workload, hostPath, network, secret, quota và resource contention.

Các trách nhiệm của platform gồm:

- Thiết kế tenancy model: namespace, cluster, account/project hoặc dedicated runtime theo mức rủi ro.
- Áp dụng admission policy và workload security baseline.
- Giới hạn quyền truy cập control plane và node.
- Phân vùng network và storage.
- Đặt quota, limit range và priority policy.
- Theo dõi noisy neighbor và capacity contention.
- Định nghĩa cách cô lập tenant khi có incident.

Nhóm phát triển cần:

- Dùng namespace/service account được cấp.
- Không yêu cầu privileged mode hoặc host access nếu không có lý do được duyệt.
- Đặt resource request/limit hợp lý.
- Không đọc secret hoặc dữ liệu của tenant khác.
- Không tạo resource ngoài quota hoặc bypass platform API.
- Báo cáo dependency và traffic pattern để platform thiết kế boundary đúng.

Với workload có yêu cầu cách ly mạnh, dữ liệu nhạy cảm hoặc mức criticality cao, dedicated cluster/account hoặc VM boundary có thể phù hợp hơn shared namespace. Quyết định này cần cân bằng rủi ro, chi phí và năng lực vận hành.

## Quy trình thay đổi và nâng cấp runtime

Đội platform chịu trách nhiệm lập kế hoạch nâng cấp cluster, node image, runtime, CNI, ingress controller, storage driver và policy. Một thay đổi runtime có thể ảnh hưởng nhiều dịch vụ, vì vậy cần có quy trình:

1. Xác định phiên bản hiện tại, phiên bản đích và lý do thay đổi.
2. Kiểm tra compatibility matrix và các API đã deprecated.
3. Thử nghiệm trên môi trường canary hoặc cluster không critical.
4. Đánh giá workload đại diện, security, performance và rollback.
5. Thông báo owner dịch vụ, lịch bảo trì và hành động cần thiết.
6. Cung cấp dashboard theo dõi trong quá trình nâng cấp.
7. Thực hiện theo batch và failure domain, tránh nâng cấp đồng loạt nếu rủi ro cao.
8. Xác minh platform SLO và application signals sau mỗi batch.
9. Hoàn tất, cập nhật catalog và đóng phiên bản cũ theo thời hạn.

Nhóm phát triển chịu trách nhiệm kiểm thử ứng dụng trên phiên bản runtime mới, xử lý API deprecation và sửa manifest hoặc dependency không tương thích. Platform team phải cung cấp thông tin đủ sớm và môi trường thử nghiệm để nhóm có thể chuẩn bị.

Không nên nâng cấp node hoặc cluster mà không có kế hoạch xử lý workload disruption. Cũng không nên để nhóm ứng dụng tự nâng cấp control plane hoặc thay CNI trong cluster dùng chung. Các thay đổi ở lớp nền tảng cần owner platform và quy trình change management tương ứng.

## Vận hành ngày thường và xử lý sự cố

Một mô hình support hiệu quả cần phân loại sự cố theo lớp và duy trì một đầu mối điều phối.

### Khi sự cố thuộc nền tảng

Ví dụ: control plane không truy cập được, node pool mất capacity, cluster DNS lỗi diện rộng, ingress controller không hoạt động hoặc provisioning API bị lỗi. Platform team:

- Nhận incident và đánh giá phạm vi ảnh hưởng.
- Kiểm tra platform telemetry, dependency và recent change.
- Thực hiện mitigation/rollback ở lớp runtime.
- Cập nhật trạng thái và tác động đến service owner.
- Phối hợp nhóm ứng dụng xác minh phục hồi.
- Ghi post-incident review và action item.

### Khi sự cố thuộc ứng dụng

Ví dụ: exception trong business logic, memory leak, database query chậm do thiếu index, readiness endpoint sai hoặc retry storm do client config. Nhóm phát triển:

- Nhận incident và đánh giá user impact.
- Kiểm tra application logs, traces, metrics và release history.
- Mitigate bằng rollback, feature flag hoặc giảm traffic.
- Kiểm tra dependency và dữ liệu.
- Phối hợp platform nếu cần thay đổi capacity, network hoặc runtime.
- Cập nhật runbook và sửa nguyên nhân gốc.

### Khi chưa rõ nguyên nhân

Không nên buộc người báo sự cố tự phân loại chính xác trước khi được hỗ trợ. Một incident commander hoặc service desk có thể điều phối ban đầu. Hai đội cùng kiểm tra các tín hiệu ở ranh giới: node pressure, pod events, DNS, network flow, runtime restart, application error, dependency latency và recent deployment.

Mỗi đội vẫn chịu trách nhiệm hành động ở lớp mình sở hữu. Nếu nguyên nhân hỗn hợp, ví dụ platform autoscaler không mở node đúng lúc trong khi app team khai báo request vượt profile, hai bên cùng có action item và một incident commander duy nhất giữ liên lạc.

## Ví dụ: xử lý dịch vụ bị OOMKilled

Một dịch vụ order-api tăng traffic và bắt đầu bị restart vì OOMKilled. Developer mở trang service trong catalog, xem deployment, resource profile, dashboard và event liên quan.

Nhóm phát triển kiểm tra memory usage, heap profile, request concurrency, cache và thay đổi code gần nhất. Họ xác nhận memory tăng theo số request và điều chỉnh ứng dụng. Đồng thời, họ kiểm tra memory request/limit có phù hợp profile hay không.

Đội platform kiểm tra node capacity, kubelet/runtime events, eviction, memory pressure và quota của namespace. Nếu node có lỗi hoặc scheduler không thể đặt pod dù quota hợp lệ, platform xử lý ở lớp compute. Nếu limit được khai báo thấp hơn profile hoặc quota đang bị dùng sai, platform cung cấp dữ liệu và đề xuất điều chỉnh.

Hai đội thống nhất mitigation tạm thời, ví dụ tăng limit trong phạm vi quota, giảm concurrency hoặc rollback phiên bản. Sau sự cố, app team tối ưu memory behavior và cập nhật SLO; platform team cải thiện cảnh báo về saturation và tài liệu resource profile. Không bên nào chỉ dựa vào thông báo OOMKilled để kết luận lỗi thuộc bên kia.

## Ví dụ: service không truy cập được database

Khi order-api không kết nối được database, nhóm phát triển kiểm tra connection string reference, DNS name, TLS, credential scope, connection pool và timeout. Họ xác minh ứng dụng đang dùng đúng endpoint và không log secret.

Đội platform kiểm tra database service health nếu database là capability do platform quản lý, network policy, route, DNS, firewall, secret broker availability và workload identity integration. Nếu database do một nhóm data platform sở hữu, IDP cần định tuyến incident đến owner đó thay vì giả định runtime team sở hữu toàn bộ dependency.

Catalog nên hiển thị quan hệ order-api → database, owner của từng resource, environment, endpoint reference và trạng thái. Nhờ đó, hai đội có thể xác định điểm kiểm tra và escalation path nhanh hơn.

## Service catalog và ownership metadata

Ranh giới trách nhiệm phải xuất hiện trong metadata, không chỉ trong tài liệu nội bộ. Một service record có thể liên kết:

- Application owner team và on-call.
- Platform capability/runtime profile đang sử dụng.
- Environment, namespace hoặc runtime target.
- Resource request/limit và quota.
- Database, network, queue và dependency.
- Dashboard, SLO, alert và runbook.
- Platform support tier và escalation path.
- Runtime version, template version và policy profile.

Ví dụ metadata:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: order-api
  serviceId: svc-7f31
  owner:
    team: team-commerce
    onCall: commerce-oncall
spec:
  runtime:
    platform: kubernetes
    profile: standard-container
    environment: production
  operations:
    applicationSlo: order-api-availability
    dashboard: observability.example/services/order-api
    runbook: docs/runbook.md
    supportTier: standard
  platform:
    capabilityOwner: team-platform-runtime
    runtimeVersion: 1.30
    policyProfile: baseline-production
~~~

Đây là schema minh họa. Các trường owner và capabilityOwner phải được xác thực với team registry. Metadata cần có nguồn có thẩm quyền và lịch sử thay đổi; không nên để một trường owner được ghi đồng thời bởi repository sync và portal mà không có quy tắc giải quyết.

Catalog nên hiển thị rõ:

- Nhóm sở hữu ứng dụng và nhóm sở hữu capability nền tảng.
- Trách nhiệm nào thuộc application, trách nhiệm nào thuộc platform.
- Mức hỗ trợ và giờ trực.
- Runtime profile và phiên bản đang dùng.
- Tài liệu tương thích, nâng cấp và deprecation.
- Kênh báo sự cố và thông tin cần đính kèm.

## Golden Path chuyển trách nhiệm vào quy trình

Golden Path giúp nhóm phát triển nhận được cấu hình đúng ngay từ lúc tạo dịch vụ. Một template runtime tốt có thể tạo:

- Resource requests/limits theo profile và hướng dẫn điều chỉnh.
- Readiness/liveness/startup probes phù hợp.
- Service account và workload identity binding.
- Network policy mặc định theo loại workload.
- Logging, metric và trace instrumentation.
- Dashboard và alert template.
- Runbook, CODEOWNERS và service metadata.
- Deployment strategy, rollback và lifecycle settings.

Platform chịu trách nhiệm duy trì template, profile, policy và compatibility. Nhóm phát triển chịu trách nhiệm điền cấu hình ứng dụng, kiểm thử hành vi và giữ metadata/runbook chính xác. Nếu template thay đổi, IDP cần cung cấp upgrade path và thông báo ảnh hưởng.

## Ngoại lệ và workload đặc thù

Không phải mọi workload đều phù hợp với profile chuẩn. Có thể có nhu cầu GPU, low-latency networking, host device, kernel capability, long-running batch hoặc dữ liệu có yêu cầu cách ly riêng. Ngoại lệ cần có:

- Lý do kỹ thuật và kết quả cần đạt.
- Owner ứng dụng và owner platform chấp thuận.
- Phân tích security, availability, cost và blast radius.
- Phạm vi tài nguyên, môi trường và thời hạn ngoại lệ.
- Cách quan sát và hỗ trợ riêng.
- Kế hoạch quay lại profile chuẩn hoặc duy trì capability đặc thù.

Không nên biến ngoại lệ thành cách bỏ qua mọi guardrail. Nếu nhiều nhóm liên tục cần cùng một ngoại lệ, đó có thể là dấu hiệu cần phát triển capability hoặc Golden Path mới.

## Quản lý chi phí và capacity

Platform team chịu trách nhiệm về hiệu quả và capacity của hạ tầng dùng chung: node utilization, reserved capacity, autoscaler, cluster density, storage pool, network egress và chi phí control plane. Nhóm phát triển chịu trách nhiệm về lựa chọn kiến trúc ứng dụng, request/limit, replica, concurrency, cache và workload schedule.

Một mô hình showback hữu ích cần kết hợp:

- Chi phí nền tảng dùng chung.
- Chi phí resource gắn trực tiếp với service.
- Mức sử dụng thực tế theo thời gian.
- Quota và reservation.
- Chi phí dư thừa do request quá cao hoặc môi trường không được cleanup.
- Chi phí của mức độ sẵn sàng và redundancy được yêu cầu.

Platform không nên chỉ tối ưu utilization bằng cách giảm request của mọi workload. Điều đó có thể tăng contention và vi phạm SLO. App team cũng không nên yêu cầu capacity vô hạn để tránh phải tối ưu. Hai bên cần dùng dữ liệu utilization, saturation, latency và error budget để quyết định.

## Đo chất lượng mô hình trách nhiệm

Đội nền tảng và nhóm phát triển có thể cùng theo dõi:

| Chỉ số | Owner chính | Ý nghĩa |
| --- | --- | --- |
| Platform API availability | Platform | Độ tin cậy của self-service và control plane |
| Runtime provisioning P50/P90 | Platform | Thời gian nhận được môi trường dùng được |
| Node capacity headroom | Platform | Khả năng đáp ứng workload hợp lệ |
| Platform incident frequency/MTTR | Platform | Chất lượng vận hành runtime |
| Runtime upgrade adoption | Shared | Mức độ cập nhật phiên bản được hỗ trợ |
| Resource request accuracy | Application | Mức phù hợp giữa request/limit và sử dụng |
| Application SLO attainment | Application | Chất lượng dịch vụ với người dùng |
| Change failure rate | Shared | Tác động của thay đổi ứng dụng và nền tảng |
| Ownership metadata coverage | Shared | Tỷ lệ service/resource có owner hợp lệ |
| Runbook and telemetry coverage | Application, platform substrate | Khả năng chẩn đoán sự cố |
| Support handoff time | Shared | Thời gian định tuyến sự cố đến đúng owner |
| Policy exception rate | Shared | Mức phù hợp của profile chuẩn và nhu cầu thực tế |
| Cost per service/transaction | Shared | Hiệu quả tài nguyên gắn với kết quả |

Nên đo thời gian từ lúc báo incident đến khi xác định đúng owner và bắt đầu hành động. Nếu nhiều ticket bị chuyển qua lại giữa platform và application team, đó là tín hiệu contract hoặc catalog chưa đủ rõ. Cần phân tích nguyên nhân và cập nhật trách nhiệm, không chỉ yêu cầu các nhóm “phối hợp tốt hơn”.

## Các lỗi thiết kế thường gặp

- **Platform team sở hữu toàn bộ ứng dụng:** mọi thay đổi code, query và business logic đều phải qua platform, tạo bottleneck.
- **Application team tự quản lý cả control plane:** nhóm ứng dụng thay đổi cluster-wide policy hoặc runtime dùng chung, gây rủi ro cho tenant khác.
- **Không có runtime contract:** mỗi team hiểu khác nhau về quota, support, upgrade và security baseline.
- **Đồng nhất platform SLO với application SLO:** cluster khỏe bị dùng làm bằng chứng rằng dịch vụ đang khỏe.
- **Không có service owner:** incident và quyết định decommission không có người chịu trách nhiệm.
- **Không có platform owner cho capability:** một năng lực trong catalog không có người trực hoặc kế hoạch nâng cấp.
- **Health probe sai:** ứng dụng dùng liveness để kiểm tra dependency ngoài, khiến sự cố dependency tạo restart storm.
- **Resource request không thực tế:** workload gây noisy neighbor hoặc bị OOM/throttling liên tục.
- **Shared resource không có consumer map:** thu hồi một service gây ảnh hưởng dịch vụ khác.
- **Nâng cấp runtime thiếu compatibility plan:** thay đổi platform làm nhiều ứng dụng gián đoạn cùng lúc.
- **Escalation không có một incident commander:** hai đội điều tra song song nhưng không thống nhất thông tin và ưu tiên.
- **Ngoại lệ không hết hạn:** profile đặc thù trở thành đường bypass lâu dài.

## Lộ trình thiết lập mô hình trách nhiệm

Một tổ chức có thể triển khai theo các bước:

1. **Liệt kê runtime capabilities:** compute, cluster, network, storage, identity, delivery, telemetry và support.
2. **Gán owner cho từng capability:** nhóm trực, SLO, escalation và lifecycle.
3. **Xác định application responsibilities:** code, data, dependency, resource profile, probes, telemetry và SLO.
4. **Viết runtime contract:** input, output, limits, default, support tier, compatibility và deprecation.
5. **Tạo RACI và incident matrix:** ai quyết định, ai thực hiện, ai được tham vấn và ai cần thông báo.
6. **Đưa metadata vào catalog:** application owner, platform capability owner, runtime profile, dashboard và runbook.
7. **Đóng gói Golden Path:** template và policy thực thi hợp đồng ngay khi tạo service.
8. **Thử nghiệm với một số nhóm:** đo handoff, time to first deploy, incident routing và mức độ tự phục vụ.
9. **Rà soát định kỳ:** cập nhật trách nhiệm khi runtime hoặc tổ chức thay đổi.

Nên bắt đầu bằng các điểm gây tranh cãi thường xuyên như resource sizing, network policy, secret ownership, probes, upgrade và incident triage. Khi những điểm này có owner và hợp đồng rõ, phần còn lại của mô hình dễ mở rộng hơn.

## Checklist đánh giá ranh giới trách nhiệm

1. Mỗi runtime capability có owner, on-call và SLO không?
2. Mỗi service có application owner team và contact vận hành không?
3. Runtime contract có định nghĩa input, output, limit, version và support boundary không?
4. Platform và application SLO có được đo riêng không?
5. Resource requests/limits và autoscaling responsibilities có rõ không?
6. Network, storage, identity và secret ownership có được phân định không?
7. Ai chịu trách nhiệm cho probes, application telemetry, dashboard và runbook?
8. Catalog có hiển thị cả application owner và platform capability owner không?
9. Có quy trình compatibility, deprecation và runtime upgrade không?
10. Incident có một đầu mối điều phối và escalation path rõ không?
11. Shared resource có consumer map và owner có thẩm quyền không?
12. Ngoại lệ có approval, scope, expiry và kế hoạch review không?
13. Golden Path có thực thi guardrail và cung cấp các thành phần vận hành mặc định không?
14. Có đo thời gian handoff, policy exception, SLO attainment và cost per service không?

## Kết luận

Đội nền tảng vận hành runtime capability dùng chung, control plane, compute, network, storage, identity integration, policy, telemetry substrate và các lộ trình self-service. Nhóm phát triển sở hữu mã nguồn, cấu hình ứng dụng, dữ liệu, dependency, resource profile, health behavior, application telemetry, SLO và vận hành dịch vụ của mình. Hai bên cùng chịu trách nhiệm tại các ranh giới như network policy, secret access, rollout, capacity và incident có nguyên nhân hỗn hợp.

Ranh giới chỉ có hiệu lực khi được thể hiện trong runtime contract, RACI, service catalog, Golden Path, SLO và quy trình hỗ trợ. Platform phải cung cấp năng lực ổn định, dễ sử dụng và có guardrail; nhóm phát triển phải khai báo workload chính xác, giữ dịch vụ quan sát được và xử lý hành vi ứng dụng. Khi owner và đường escalation rõ ràng, tổ chức có thể vận hành nhiều dịch vụ trên một runtime dùng chung mà không tạo nút thắt ở đội nền tảng hoặc bỏ trống trách nhiệm của nhóm ứng dụng.
