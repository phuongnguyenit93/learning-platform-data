# Phân chia trách nhiệm giữa đội ứng dụng và nền tảng chạy

Một ứng dụng có thể được phát triển bởi một đội nhưng chạy trên hạ tầng do đội khác xây dựng và vận hành. Đội ứng dụng hiểu nghiệp vụ, mã nguồn và hành vi của dịch vụ; đội nền tảng chịu trách nhiệm cung cấp môi trường thực thi, công cụ triển khai và các năng lực dùng chung. Nếu ranh giới trách nhiệm không rõ, sự cố dễ bị đẩy qua lại giữa các đội: ứng dụng cho rằng cluster có lỗi, nền tảng cho rằng workload cấu hình sai, còn người dùng vẫn không truy cập được dịch vụ.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, phân chia trách nhiệm là một phần của việc quản lý vòng đời triển khai. Artifact, cấu hình, môi trường đích, health check, điều phối lưu lượng và xác minh sau phát hành đều cần có chủ sở hữu rõ ràng. Mục tiêu là để mỗi đội có thể tự chủ trong phạm vi chuyên môn, đồng thời phối hợp qua những hợp đồng và quy trình đã thống nhất.

## 1. Hai nhóm chịu trách nhiệm cho hai lớp khác nhau

**Đội ứng dụng (application team)** xây dựng và vận hành dịch vụ nghiệp vụ. Đội này chịu trách nhiệm về mã nguồn, logic, dependency ở cấp ứng dụng, cấu hình riêng của dịch vụ, khả năng phục vụ request và tác động của release đến người dùng.

**Đội nền tảng (platform team)** xây dựng và vận hành nền tảng mà ứng dụng sử dụng. Nền tảng có thể gồm compute, container orchestration, network, storage, identity, secrets integration, CI/CD, service discovery, observability và các cơ chế bảo vệ dùng chung. Đội nền tảng cung cấp cách thức tiêu chuẩn để đội ứng dụng triển khai và vận hành dịch vụ.

Ranh giới này không nhất thiết trùng với ranh giới giữa “development” và “operations”. Đội ứng dụng vẫn chịu trách nhiệm về chất lượng và độ tin cậy của dịch vụ sau khi phát hành. Đội nền tảng vẫn có trách nhiệm vận hành sản phẩm nền tảng, bảo đảm năng lực dùng chung ổn định và an toàn.

~~~mermaid
flowchart TB
    U[Người dùng và hệ thống gọi dịch vụ]
    subgraph APP[Đội ứng dụng]
      A1[Mã nguồn và logic nghiệp vụ]
      A2[Artifact và cấu hình dịch vụ]
      A3[Health check và telemetry ứng dụng]
      A4[SLO và xử lý sự cố dịch vụ]
    end
    subgraph PLATFORM[Đội nền tảng]
      P1[Compute và orchestration]
      P2[Network, storage và identity]
      P3[CI/CD và developer tooling]
      P4[Observability và guardrails dùng chung]
    end
    U --> APP
    APP --> PLATFORM
    PLATFORM --> APP
~~~

Sơ đồ cho thấy hai lớp phụ thuộc lẫn nhau. Ứng dụng cần nền tảng để chạy; nền tảng cần workload được khai báo đúng để lập lịch, cấp tài nguyên, định tuyến và quan sát. Chất lượng vận hành là kết quả phối hợp của cả hai.

## 2. Đội ứng dụng sở hữu điều gì?

Đội ứng dụng chịu trách nhiệm về hành vi mà người dùng và hệ thống khác nhìn thấy. Đội cần hiểu rõ ứng dụng làm gì, yêu cầu tài nguyên ra sao và điều kiện nào cho thấy dịch vụ đang hoạt động đúng.

Các trách nhiệm điển hình gồm:

- **Mã nguồn và logic nghiệp vụ:** thiết kế, triển khai, review, test và duy trì mã ứng dụng.
- **Artifact:** build, kiểm tra, đóng gói, gắn phiên bản và cung cấp bằng chứng nguồn gốc artifact.
- **Dependency ứng dụng:** quản lý thư viện, runtime dependency, API client và tương thích giao thức.
- **Cấu hình dịch vụ:** khai báo endpoint, timeout, retry, feature flag và các tham số nghiệp vụ theo từng môi trường.
- **Hợp đồng vận hành:** cung cấp cổng, protocol, readiness/liveness endpoint, yêu cầu CPU/bộ nhớ, giới hạn concurrency và đặc tính lưu lượng.
- **Dữ liệu và migration:** thiết kế schema, tương thích dữ liệu giữa các release, backup/restore ở cấp dữ liệu ứng dụng và kiểm tra migration.
- **Quan sát ứng dụng:** tạo log có cấu trúc, metric nghiệp vụ, trace, dashboard và cảnh báo giúp xác định lỗi trong logic dịch vụ.
- **Độ tin cậy dịch vụ:** xác định SLI/SLO phù hợp, theo dõi error budget, xử lý sự cố và cải thiện nguyên nhân gốc.
- **Phát hành:** quyết định nội dung release, xác minh hành vi sau deploy và thực hiện rollback ứng dụng khi cần.
- **Vòng đời dịch vụ:** quản lý client, dependency, deprecation, chuyển đổi và gỡ bỏ dịch vụ.

Ví dụ, đội ứng dụng quản lý việc một API tạo đơn hàng có trả đúng trạng thái, có xử lý idempotency khi client retry và có giữ tương thích với schema hiện tại hay không. Đội nền tảng có thể cung cấp gateway, autoscaling và log pipeline, nhưng không thể thay đội ứng dụng quyết định một đơn hàng có hợp lệ về nghiệp vụ hay không.

## 3. Đội nền tảng sở hữu điều gì?

Đội nền tảng chịu trách nhiệm cung cấp môi trường thực thi có thể sử dụng lặp lại, có bảo vệ và có khả năng quan sát. Nền tảng nên được xem như một sản phẩm nội bộ với người dùng chính là các đội phát triển.

Các trách nhiệm điển hình gồm:

- **Compute và orchestration:** cluster, node pool, scheduler, container runtime, autoscaling nền tảng và nâng cấp control plane.
- **Network dùng chung:** routing, ingress controller, load balancer integration, DNS, network policy và kết nối giữa các môi trường.
- **Storage và dữ liệu nền tảng:** provisioner, volume lifecycle, storage class, backup hạ tầng và khả năng phục hồi của dịch vụ nền.
- **Identity và bảo mật nền tảng:** workload identity, RBAC, policy enforcement, secret manager integration, certificate automation và cập nhật bản vá.
- **Developer tooling:** template repository, pipeline chuẩn, hệ thống build/deploy, môi trường thử nghiệm và self-service portal.
- **Observability dùng chung:** thu thập log, metric, trace, dashboard hạ tầng và cảnh báo về sức khỏe nền tảng.
- **Guardrails:** quota, policy, admission control, image policy, network isolation và các mặc định an toàn.
- **Năng lực và chi phí:** capacity planning, phân bổ tài nguyên, đo lường chi phí, giới hạn và cảnh báo sử dụng.
- **Độ tin cậy nền tảng:** SLO của cluster, registry, pipeline, gateway, secrets service và các thành phần dùng chung.
- **Hỗ trợ và tài liệu:** hướng dẫn sử dụng, tài liệu khắc phục lỗi, thông báo bảo trì và quy trình xử lý yêu cầu ngoại lệ.

Ví dụ, đội nền tảng bảo đảm cluster có đủ node capacity, scheduler hoạt động, ingress controller nhận cấu hình và telemetry được chuyển đến hệ thống tập trung. Khi cluster mất khả năng lập lịch workload, đội nền tảng điều tra lớp cluster; khi ứng dụng trả lỗi nghiệp vụ dù pod vẫn khỏe, đội ứng dụng cần điều tra logic và dependency của dịch vụ.

## 4. Ma trận trách nhiệm theo hoạt động

Ranh giới thực tế cần được ghi thành hợp đồng trách nhiệm. Bảng dưới đây là mô hình tham khảo; mỗi tổ chức cần điều chỉnh theo kiến trúc, quy mô và quyền hạn thực tế.

| Hoạt động | Đội ứng dụng | Đội nền tảng | Phối hợp |
|---|---|---|---|
| Phát triển logic nghiệp vụ | Chịu trách nhiệm chính | Hỗ trợ công cụ | Không |
| Build và kiểm thử mã ứng dụng | Chịu trách nhiệm chính | Cung cấp runner/tooling | Khi pipeline lỗi nền tảng |
| Registry và lưu artifact | Đảm bảo artifact hợp lệ, có provenance | Vận hành registry, quyền và retention | Định nghĩa policy |
| Cluster/runtime | Khai báo yêu cầu workload | Vận hành cluster và runtime | Kiểm tra tương thích |
| Manifest/deployment config | Sở hữu cấu hình hành vi ứng dụng | Cung cấp schema/template và policy | Review thay đổi rủi ro cao |
| Network exposure | Xác định luồng và nhu cầu truy cập | Cung cấp ingress, DNS, policy và gateway | Xác nhận route và bảo mật |
| Secret | Xác định secret cần dùng và cách ứng dụng đọc | Cung cấp secret manager và tích hợp | Luân chuyển, xử lý sự cố |
| Health check | Viết và duy trì endpoint/logic kiểm tra | Cung cấp probe mechanism và điều phối | Thống nhất timeout/ngưỡng |
| Autoscaling | Khai báo metric và đặc tính tải | Cung cấp autoscaler và capacity | Kiểm tra hành vi dưới tải |
| Telemetry | Tạo log, metric, trace nghiệp vụ | Cung cấp collector và backend | Chuẩn hóa nhãn, retention |
| SLO | Sở hữu SLO dịch vụ | Sở hữu SLO nền tảng | Xác định dependency và ngân sách lỗi |
| Incident | Điều tra lỗi ứng dụng và tác động nghiệp vụ | Điều tra lỗi hạ tầng/nền tảng | Incident commander điều phối |
| Rollback | Quyết định và thực hiện rollback ứng dụng | Hỗ trợ khôi phục nền tảng/traffic | Khi lỗi nằm ở ranh giới |
| Nâng cấp cluster | Kiểm thử ứng dụng tương thích | Lập kế hoạch và nâng cấp | Phối hợp cửa sổ thay đổi |
| Decommission | Xác nhận client, dữ liệu và nghiệp vụ | Thu hồi tài nguyên nền tảng | Kiểm kê và xác minh |

Một nguyên tắc hữu ích là: đội sở hữu thành phần cần chịu trách nhiệm về hành vi và vòng đời của thành phần đó; đội cung cấp nền tảng chịu trách nhiệm về khả năng và độ tin cậy của dịch vụ nền. Nếu một hoạt động có nhiều bên, phải chỉ định một người hoặc đội chịu trách nhiệm điều phối quyết định cuối cùng.

## 5. Hợp đồng giữa ứng dụng và nền tảng

Đội ứng dụng không nên cần hiểu mọi chi tiết nội bộ của cluster để triển khai dịch vụ. Đội nền tảng cũng không thể tự suy đoán ứng dụng cần tài nguyên, quyền hoặc hành vi nào. Hai bên cần một **workload contract**: tập thông tin mà ứng dụng khai báo và nền tảng cam kết hỗ trợ.

### Thông tin ứng dụng cần khai báo

| Nhóm | Thông tin ví dụ | Mục đích |
|---|---|---|
| Định danh | service name, owner, environment, release | Theo dõi và phân quyền |
| Artifact | image/package, digest, version | Xác định chính xác mã chạy |
| Runtime | port, protocol, command, runtime version | Khởi động workload |
| Tài nguyên | CPU, memory, ephemeral storage | Lập lịch và quota |
| Health | startup, readiness, liveness | Điều phối vòng đời instance |
| Scaling | min/max replica, concurrency, metric | Đáp ứng tải |
| Traffic | internal/external, path, hostname, timeout | Định tuyến và bảo vệ |
| Identity | service account, quyền dependency | Cấp quyền tối thiểu |
| Secret | secret reference và cách mount/inject | Kết nối an toàn |
| Observability | log format, metric, trace, labels | Điều tra và theo dõi |
| Availability | disruption tolerance, zone, SLO | Đáp ứng yêu cầu sẵn sàng |

### Cam kết nền tảng cần công bố

Nền tảng cần mô tả rõ:

- Runtime và phiên bản được hỗ trợ.
- Cách deploy, cập nhật và rollback.
- Giới hạn tài nguyên, quota và cách yêu cầu tăng.
- Chính sách network, identity và secret.
- Cách cấu hình health check và autoscaling.
- Log, metric, trace được thu thập như thế nào và lưu bao lâu.
- SLO, lịch bảo trì, kênh hỗ trợ và cách báo sự cố.
- Thay đổi tương thích, thời gian thông báo deprecation và quy trình nâng cấp.

Hợp đồng này có thể được thể hiện qua schema YAML, API, template, service catalog hoặc tài liệu. Quan trọng là các trường và cam kết có thể kiểm tra được, có owner và có phiên bản.

## 6. Platform as a Product: cung cấp con đường triển khai tiêu chuẩn

Một nền tảng tốt không chỉ là tập hợp máy chủ và công cụ. Nó cần giúp đội ứng dụng hoàn thành công việc với ít thao tác thủ công và ít hiểu biết chuyên sâu về hạ tầng hơn.

### Golden path và self-service

**Golden path** là con đường đã được chuẩn hóa cho một loại workload. Ví dụ, đội ứng dụng tạo service từ template, khai báo image, resource, health check và dependency; pipeline tự động build, scan, deploy lên staging, chạy smoke test và mở yêu cầu promote production.

Self-service cho phép đội ứng dụng tự tạo namespace, database schema, queue hoặc endpoint theo policy được phê duyệt trước. Nền tảng cung cấp API và guardrails để thao tác được lặp lại và kiểm toán.

Golden path nên có:

- Template cập nhật được và có phiên bản.
- Mặc định an toàn cho network, identity, resource và telemetry.
- Pipeline build/deploy chuẩn.
- Hướng dẫn debug và ví dụ hoàn chỉnh.
- Quy trình nâng cấp template và thông báo thay đổi.
- Cách xin ngoại lệ khi nhu cầu không phù hợp với mặc định.

Golden path không nên khóa mọi ứng dụng vào cùng một cấu hình. Nền tảng cần cho phép tùy chỉnh trong giới hạn có lý do, ví dụ tăng memory, dùng kết nối private hoặc yêu cầu vùng triển khai đặc biệt.

### Nền tảng phải đo trải nghiệm người dùng nội bộ

Đội nền tảng nên theo dõi thời gian từ khi đội ứng dụng tạo service đến lần deploy thành công đầu tiên, tỷ lệ pipeline thành công, thời gian chờ cấp môi trường, số bước thủ công, số yêu cầu hỗ trợ và mức độ sử dụng golden path. Các chỉ số này cho biết nền tảng có giúp đội phát triển giao hàng nhanh hơn và ổn định hơn hay không.

Nếu một quy trình self-service thường xuyên thất bại, nền tảng cần cải thiện giao diện, validation hoặc thông báo lỗi thay vì yêu cầu mọi đội tự học cách sửa bên trong hệ thống.

## 7. Phân chia trách nhiệm trong quy trình triển khai

Một quy trình triển khai có thể được chia thành các điểm bàn giao rõ ràng.

~~~mermaid
sequenceDiagram
    participant App as Đội ứng dụng
    participant CI as CI/CD
    participant Plat as Đội nền tảng
    participant Run as Runtime platform
    participant Obs as Observability

    App->>CI: Commit mã và cấu hình dịch vụ
    CI->>CI: Build, test, scan, tạo artifact
    CI->>Plat: Yêu cầu triển khai theo workload contract
    Plat->>Plat: Kiểm tra policy, quota và quyền
    Plat->>Run: Provision/update workload
    Run-->>Plat: Trạng thái scheduling và runtime
    Plat-->>App: Kết quả deploy và endpoint
    Run->>Obs: Runtime logs/metrics
    App->>Obs: Application logs/metrics/traces
    App->>App: Smoke test và kiểm tra nghiệp vụ
    App->>Plat: Yêu cầu promote/traffic shift
    Plat->>Run: Cập nhật routing theo policy
    Run->>Obs: Telemetry theo release
    App->>App: Xác minh SLO và quyết định release
~~~

Luồng này không bắt buộc phải có một bước bàn giao thủ công ở mọi giai đoạn. Trong một nền tảng tự động hóa tốt, yêu cầu của đội ứng dụng được thực hiện qua API hoặc pipeline; đội nền tảng chỉ cần can thiệp khi policy, capacity hoặc sự cố nền tảng cần xử lý.

### Trước khi triển khai

- Đội ứng dụng xác nhận artifact, test, migration, cấu hình, resource request và health endpoint.
- Đội nền tảng duy trì runtime, registry, runner, policy và các dependency dùng chung.
- Hai bên thống nhất cửa sổ thay đổi nếu release có ảnh hưởng đến cluster, network hoặc dịch vụ nền tảng.

### Trong khi triển khai

- Pipeline xác minh artifact và policy trước khi deploy.
- Nền tảng tạo hoặc cập nhật workload, theo dõi scheduling, readiness và routing.
- Đội ứng dụng kiểm tra log, metric, trace và luồng nghiệp vụ.
- Nếu lỗi xuất hiện, hai bên xác định lớp lỗi dựa trên telemetry và ownership đã định.

### Sau khi triển khai

- Đội ứng dụng xác minh chức năng, SLI/SLO và chỉ số nghiệp vụ.
- Đội nền tảng xác minh trạng thái runtime, capacity, network và các thành phần dùng chung.
- Kết quả release, artifact digest, cấu hình và thay đổi routing được lưu để truy vết.

## 8. Trách nhiệm với bảo mật và tuân thủ

Bảo mật không thể được giao trọn cho một đội. Đội ứng dụng hiểu dữ liệu và luồng nghiệp vụ; đội nền tảng hiểu môi trường thực thi, danh tính workload và các cơ chế bảo vệ dùng chung.

**Đội ứng dụng** chịu trách nhiệm kiểm tra input, phân quyền nghiệp vụ, bảo vệ dữ liệu trong logic ứng dụng, quản lý dependency, xử lý lỗ hổng trong mã và không ghi secret hoặc dữ liệu nhạy cảm vào log.

**Đội nền tảng** chịu trách nhiệm bảo vệ cluster, node, image registry, network boundary, control plane, workload identity, policy enforcement, secret integration và cập nhật bản vá nền tảng.

**Hai bên phối hợp** trong threat modeling, phân loại dữ liệu, quản lý certificate, xử lý lỗ hổng xuyên lớp, điều tra sự cố bảo mật và cung cấp bằng chứng kiểm toán.

Ví dụ, nền tảng có thể cấp service account chỉ được truy cập một queue cụ thể. Đội ứng dụng phải sử dụng danh tính đó đúng cách, xác minh quyền ở cấp nghiệp vụ và không đưa thông tin nhạy cảm vào message hoặc log. Cấp quyền đúng ở hạ tầng không thay thế việc kiểm tra authorization trong ứng dụng.

## 9. Quan sát, SLO và xử lý sự cố xuyên lớp

Một dịch vụ có thể lỗi dù cluster vẫn khỏe; ngược lại, ứng dụng có thể không có lỗi mã nguồn nhưng không phục vụ được do node, DNS, storage hoặc gateway gặp sự cố. Vì vậy, telemetry cần phân biệt được tín hiệu ở lớp ứng dụng và lớp nền tảng.

| Tín hiệu | Đội ứng dụng theo dõi | Đội nền tảng theo dõi |
|---|---|---|
| Error rate | Lỗi nghiệp vụ, HTTP/gRPC status, lỗi dependency | Lỗi ingress, network, runtime và control plane |
| Latency | Thời gian xử lý nghiệp vụ, dependency call | Scheduling delay, gateway, storage/network latency |
| Availability | Tỷ lệ request nghiệp vụ thành công | Khả năng cung cấp runtime và dịch vụ nền |
| Saturation | Worker pool, connection pool, queue trong app | CPU/memory node, disk, network và capacity |
| Logs/traces | Stack trace, request context, business identifiers | Event cluster, runtime, controller và platform services |

### Phân biệt SLO của ứng dụng và nền tảng

SLO của ứng dụng đo trải nghiệm người dùng, ví dụ tỷ lệ request tạo đơn thành công hoặc độ trễ p95 của API. SLO của nền tảng đo khả năng cung cấp năng lực nền, ví dụ tỷ lệ deploy thành công hoặc tính sẵn sàng của ingress.

Hai loại SLO liên quan nhưng không thay thế nhau. Nền tảng đạt SLO không đảm bảo ứng dụng đạt SLO; ứng dụng có thể lỗi do logic, dữ liệu hoặc dependency bên ngoài. Ứng dụng đạt SLO trong một giai đoạn cũng không chứng minh nền tảng đã đáp ứng mọi yêu cầu capacity hoặc phục hồi.

### Quy trình xử lý sự cố

Khi có sự cố:

1. Xác định phạm vi ảnh hưởng và dịch vụ/tenant/vùng bị tác động.
2. Kiểm tra tín hiệu end-to-end từ client đến ứng dụng và dependency.
3. Đối chiếu thời điểm lỗi với release, cấu hình và thay đổi hạ tầng gần nhất.
4. Xác định lớp sở hữu thành phần nghi ngờ; chỉ định incident commander nếu ảnh hưởng nhiều đội.
5. Khôi phục dịch vụ bằng rollback, traffic shift, scale hoặc failover phù hợp.
6. Xác minh chỉ số phục hồi từ góc nhìn người dùng.
7. Thực hiện post-incident review, ghi nguyên nhân gốc và giao việc cải thiện cho đúng owner.

Đội ứng dụng không nên đóng sự cố chỉ vì pod đã Ready; đội nền tảng cũng không nên đóng sự cố chỉ vì cluster ở trạng thái xanh. Tiêu chí khôi phục cuối cùng phải gắn với trải nghiệm dịch vụ và tác động nghiệp vụ.

## 10. Quản lý thay đổi, ngoại lệ và nâng cấp nền tảng

Nền tảng dùng chung thường phải nâng cấp runtime, cluster, ingress, policy hoặc agent. Những thay đổi này có thể ảnh hưởng đồng thời nhiều dịch vụ, nên đội nền tảng cần công bố kế hoạch và mức độ tương thích.

Một quy trình thay đổi tốt gồm:

- Xác định thành phần, phiên bản và workload chịu ảnh hưởng.
- Công bố thời gian, lý do, hành vi thay đổi và hướng dẫn chuyển đổi.
- Kiểm tra tương thích trên môi trường thử nghiệm hoặc nhóm workload đại diện.
- Cho đội ứng dụng thời gian xử lý thay đổi cần thiết.
- Triển khai theo đợt, quan sát lỗi và có kế hoạch dừng/khôi phục.
- Ngừng hỗ trợ phiên bản cũ theo lịch đã công bố.

Nếu ứng dụng cần một cấu hình ngoài golden path, yêu cầu ngoại lệ cần nêu lý do, phạm vi, owner, rủi ro và thời hạn xem xét lại. Đội nền tảng đánh giá ảnh hưởng đến bảo mật, capacity và khả năng hỗ trợ. Ngoại lệ nên có thời hạn hoặc điều kiện kết thúc để tránh trở thành cấu hình riêng vĩnh viễn mà không ai quản lý.

## 11. Ví dụ: triển khai dịch vụ checkout trên Kubernetes

Giả sử đội Commerce xây dựng dịch vụ checkout chạy trên Kubernetes do đội Platform vận hành.

**Đội Platform chuẩn bị nền tảng:** duy trì cluster và node pool, cấu hình CNI, ingress controller, CSI, workload identity, registry access, policy, quota, logging và metrics. Platform công bố template Deployment/Service, quy tắc resource request, cách khai báo probe và quy trình yêu cầu hostname.

**Đội Commerce chuẩn bị ứng dụng:** build image checkout với digest, chạy test, khai báo port, readiness endpoint, resource request/limit, số replica tối thiểu, biến cấu hình và secret reference. Đội cũng chuẩn bị migration tương thích và dashboard theo dõi tỷ lệ thanh toán thành công.

**Khi deploy:** pipeline kiểm tra image và manifest. Nền tảng xác minh policy, quota và quyền, sau đó scheduler đặt pod lên node phù hợp. Ingress đưa request đến Service chỉ khi pod Ready. Đội Commerce chạy smoke test qua hostname thật và kiểm tra luồng checkout bằng giao dịch thử.

**Khi có lỗi:** nếu pod không được schedule vì thiếu capacity, Platform điều tra node pool và quota. Nếu pod Ready nhưng endpoint trả lỗi do logic tính phí, Commerce điều tra mã, dữ liệu và dependency nghiệp vụ. Nếu ingress trả 502 do cấu hình backend hoặc network, hai đội cùng kiểm tra route, service endpoint và telemetry.

**Khi nâng cấp cluster:** Platform công bố phiên bản Kubernetes mới, kiểm tra API deprecated và node image. Commerce kiểm tra manifest, client library và behavior của workload trên môi trường thử nghiệm, sau đó xác nhận readiness trong đợt nâng cấp. Platform thực hiện nâng cấp theo từng nhóm node và theo dõi sức khỏe cluster.

Ví dụ này cho thấy mỗi đội có quyền sở hữu rõ ràng nhưng cần cùng hiểu các giao diện nối giữa ứng dụng và nền tảng.

## 12. Các mô hình tổ chức và lựa chọn phù hợp

Không có một cách tổ chức duy nhất cho mọi doanh nghiệp. Một số mô hình thường gặp:

| Mô hình | Cách tổ chức | Ưu điểm | Thách thức |
|---|---|---|---|
| Đội vận hành tập trung | Một nhóm vận hành hạ tầng và nhận yêu cầu từ nhiều đội ứng dụng | Tập trung chuyên môn, kiểm soát thống nhất | Dễ tạo hàng đợi ticket và chậm tự phục vụ |
| Platform engineering | Đội nền tảng xây sản phẩm self-service cho developer | Tăng tính tự chủ, chuẩn hóa và tái sử dụng | Cần đầu tư UX, API, tài liệu và hỗ trợ |
| Đội ứng dụng tự vận hành | Mỗi đội sở hữu phần lớn stack từ code đến runtime | Ownership gần sản phẩm, phản hồi nhanh | Dễ trùng lặp công cụ và thiếu chuẩn chung |
| Mô hình liên kết/federated | Nền tảng cung cấp chuẩn chung, đội sản phẩm có quyền mở rộng trong giới hạn | Cân bằng tự chủ và kiểm soát | Cần governance và ranh giới trách nhiệm rõ |

Với tổ chức có nhiều đội và nhiều dịch vụ, platform engineering thường tạo lợi ích khi các năng lực dùng chung được đóng gói thành sản phẩm có giao diện và cam kết rõ. Với hệ thống nhỏ, một đội có thể kiêm nhiệm cả ứng dụng và nền tảng; khi đó vẫn cần ghi rõ ownership theo thành phần và theo sự cố.

## 13. Những anti-pattern cần tránh

- **“Ném ứng dụng qua tường” sau deploy:** đội ứng dụng ngừng chịu trách nhiệm ngay khi pipeline báo xanh, khiến vận hành không có owner hiểu logic.
- **Platform trở thành đội ticket:** mọi thay đổi nhỏ đều cần yêu cầu thủ công, làm giảm tốc độ và khuyến khích bypass quy trình.
- **Ứng dụng tự quản mọi hạ tầng:** mỗi đội tạo pipeline, policy và monitoring khác nhau, làm tăng chi phí bảo trì và rủi ro.
- **Không có workload contract:** nền tảng phải đoán port, tài nguyên, health check và quyền mà ứng dụng cần.
- **Chỉ đo cluster health:** node và pod xanh nhưng trải nghiệm người dùng vẫn lỗi.
- **Chia sẻ quyền quản trị không kiểm soát:** nhiều đội có thể thay đổi tài nguyên dùng chung mà không có audit hoặc ownership.
- **Ngoại lệ không có thời hạn:** cấu hình riêng tồn tại lâu dài, khó nâng cấp và không có người chịu trách nhiệm.
- **Không thông báo deprecation:** nền tảng loại API hoặc runtime cũ trước khi workload chuyển đổi.
- **Không có incident commander:** nhiều đội cùng điều tra nhưng không ai điều phối ưu tiên và quyết định khôi phục.

Để tránh các vấn đề này, cần công bố service catalog, ownership, workload contract, SLO, quy trình thay đổi và kênh hỗ trợ. Các chỉ số vận hành nên được phân tích theo dịch vụ và theo lớp, giúp xác định đúng owner khi có lỗi.

## 14. Checklist xác lập trách nhiệm trước khi đưa dịch vụ vào production

### Đội ứng dụng

- [ ] Có owner kỹ thuật và owner nghiệp vụ.
- [ ] Artifact có version/digest, test và provenance.
- [ ] Cấu hình, secret reference, resource request và dependency được khai báo.
- [ ] Readiness/liveness và smoke test phản ánh khả năng phục vụ thực tế.
- [ ] Log, metric, trace và dashboard có tín hiệu nghiệp vụ.
- [ ] SLO, cảnh báo, runbook và phương án rollback được xác định.
- [ ] Migration và tương thích dữ liệu giữa các phiên bản được kiểm tra.

### Đội nền tảng

- [ ] Runtime, cluster và node capacity đáp ứng yêu cầu.
- [ ] Network, DNS, ingress, storage và identity được cấp theo policy.
- [ ] CI/CD, registry, secret integration và telemetry hoạt động.
- [ ] Quota, guardrails và cơ chế self-service được công bố.
- [ ] SLO nền tảng, lịch bảo trì và kênh hỗ trợ có sẵn.
- [ ] Tài liệu nâng cấp, deprecation và xử lý sự cố được cập nhật.

### Hai đội cùng xác nhận

- [ ] Workload contract và ranh giới ownership đã được thống nhất.
- [ ] Dependency, luồng dữ liệu và ranh giới bảo mật đã được rà soát.
- [ ] Có cách phân biệt lỗi ứng dụng với lỗi nền tảng.
- [ ] Quy trình incident, rollback, traffic shift và escalation đã rõ.
- [ ] Release có kế hoạch xác minh sau phát hành và lưu bằng chứng.
- [ ] Các ngoại lệ có owner, lý do và thời hạn xem xét.

## Kết luận

Đội ứng dụng chịu trách nhiệm về mã nguồn, artifact, cấu hình riêng, dữ liệu, hành vi nghiệp vụ và độ tin cậy của dịch vụ. Đội nền tảng chịu trách nhiệm về runtime dùng chung, hạ tầng, công cụ triển khai, guardrails, năng lực và độ tin cậy của chính nền tảng. Hai bên phối hợp qua workload contract, telemetry, SLO và quy trình thay đổi, phát hành, xử lý sự cố.

Khi ownership được xác định rõ và nền tảng cung cấp con đường self-service có kiểm soát, đội ứng dụng có thể tập trung cải thiện sản phẩm trong khi đội nền tảng duy trì môi trường thực thi ổn định. Mỗi lần deploy khi đó có người chịu trách nhiệm, có trạng thái cần đạt và có bằng chứng để xác minh kết quả.

