# Chọn ứng dụng thử nghiệm và phạm vi triển khai ban đầu

Di chuyển ứng dụng lên nền tảng điều phối container là thay đổi cách build, triển khai, kết nối, lưu trữ, mở rộng và vận hành ứng dụng. Nếu chuyển nhiều hệ thống cùng lúc, một lỗi ở network, identity, storage hoặc quy trình release có thể ảnh hưởng diện rộng và khó xác định nguyên nhân. Vì vậy, nên bắt đầu bằng một ứng dụng thử nghiệm (pilot) có phạm vi đủ nhỏ để kiểm soát, nhưng đủ đại diện để kiểm chứng các năng lực quan trọng của nền tảng.

Pilot không phải là cuộc trình diễn một Pod đơn giản. Nó cần xác minh một đường đi vận hành thực tế: từ source và image, qua CI/CD hoặc GitOps, đến Deployment/Service, cấu hình, secret, network, observability, rollout, rollback và hỗ trợ on-call. Ứng dụng đầu tiên nên có rủi ro có thể quản lý, owner sẵn sàng tham gia, kết quả đo được và đường quay lại đã thử nghiệm.

## Mục tiêu của pilot

Một pilot tốt phải trả lời được các câu hỏi trước khi mở rộng migration:

- Ứng dụng có chạy ổn định trong container và trên Kubernetes không?
- Các phụ thuộc về DNS, network, database, identity, storage và API ngoài có hoạt động đúng không?
- Quy trình build, phát hành, rollout và rollback có thể lặp lại không?
- Requests/limits, scheduling, readiness, autoscaling và disruption policy có phù hợp không?
- Metrics, logs, traces, alerts và runbook có giúp đội vận hành phát hiện và xử lý sự cố không?
- Security policy, RBAC, Secret handling và image trust có đáp ứng yêu cầu không?
- Chi phí, effort vận hành và thời gian phục hồi có phù hợp với mục tiêu không?

Pilot cũng giúp xác định những phần nền tảng còn thiếu trước khi nhiều ứng dụng phụ thuộc vào chúng. Ví dụ, một ứng dụng có thể deploy thành công nhưng không thể nhận traffic do ingress/DNS; hoặc Pod chạy được nhưng không lấy được credential từ secret manager. Phát hiện những khoảng trống này trong phạm vi nhỏ giúp giảm rủi ro cho các đợt migration sau.

## Chọn ứng dụng có độ phức tạp và mức rủi ro phù hợp

Ứng dụng thử nghiệm nên cân bằng ba yếu tố: dễ kiểm soát, đủ đại diện và có giá trị học hỏi. Chọn ứng dụng quá đơn giản có thể chỉ kiểm tra được image pull và Pod startup; chọn hệ thống critical, nhiều trạng thái và nhiều dependency ngay từ đầu có thể làm pilot biến thành dự án tái kiến trúc lớn.

### Đặc điểm của ứng dụng phù hợp

- Có business owner và technical owner rõ ràng.
- Có thể mô tả luồng request/job, dependency và dữ liệu đang sử dụng.
- Có test suite hoặc cách xác minh hành vi nghiệp vụ.
- Có môi trường non-production gần với production.
- Có thể đóng gói thành image mà không cần thay đổi kiến trúc quá lớn.
- Có cách chuyển traffic theo từng bước và dừng migration khi cần.
- Có thể đo latency, error rate, throughput, resource usage và thời gian phục hồi.
- Có mức ảnh hưởng đủ thấp để thử nghiệm nhưng đủ gần với workload thực tế của module.

Một API stateless nội bộ, một worker bất đồng bộ không giữ dữ liệu cục bộ hoặc một service hỗ trợ có lưu lượng vừa phải thường là ứng viên tốt. Chúng cho phép kiểm tra Deployment, Service discovery, configuration, secrets, probes, resource requests/limits, HPA, observability và release process mà không phải giải quyết ngay bài toán di chuyển database lớn.

### Các ứng viên nên để sau pilot đầu tiên

- Hệ thống thanh toán, định danh, dữ liệu cốt lõi hoặc service có ảnh hưởng trực tiếp đến an toàn/tuân thủ.
- Monolith có nhiều thành phần chạy chung process, phụ thuộc OS hoặc phần cứng đặc thù chưa được hiểu rõ.
- Database lớn hoặc workload stateful chưa có backup/restore và consistency test đáng tin cậy.
- Ứng dụng có session hoặc file local nhưng chưa có phương án chuyển sang external state/shared storage.
- Hệ thống không có owner, không có test, không có log hoặc không có cách xác định đúng/sai sau migration.
- Ứng dụng phụ thuộc endpoint, firewall hoặc credential mà đội dự án chưa thể kiểm soát.
- Hệ thống không có phương án rollback hoặc cutover dữ liệu không thể đảo ngược.

Những ứng viên này không nhất thiết không phù hợp Kubernetes. Chúng chỉ cần discovery, thiết kế dữ liệu, kiểm thử và kế hoạch vận hành sâu hơn trước khi chuyển.

## Lập danh mục và hồ sơ workload

Trước khi chọn, thu thập thông tin từ manifest hiện tại, pipeline, monitoring, tài liệu kiến trúc và phỏng vấn owner. Không chỉ dựa vào tên ứng dụng hoặc số lượng container.

| Nhóm thông tin | Câu hỏi cần trả lời |
|---|---|
| Business | Ứng dụng phục vụ ai, chức năng nào, criticality và thời gian hoạt động yêu cầu ra sao? |
| Runtime | Ngôn ngữ, runtime, OS, kiến trúc CPU, port, process model và cách shutdown? |
| Traffic | Request rate trung bình/peak, burst, concurrency, latency và pattern theo giờ/ngày? |
| State | Session, file local, cache, database, queue, transaction và dữ liệu cần giữ ở đâu? |
| Dependency | DNS, database, broker, API, identity provider, filesystem, license server và external service? |
| Network | Ingress/egress, port, protocol, TLS, IP allowlist, proxy, NAT và private link? |
| Identity/secrets | User identity, ServiceAccount, credential, certificate, rotation và quyền tối thiểu? |
| Resource | CPU, memory, disk, IOPS, network, GPU, process/thread và giới hạn hiện tại? |
| Delivery | Source repo, build, image registry, deployment method, release cadence và rollback? |
| Reliability | SLI/SLO, error budget, RPO/RTO, retry, timeout, graceful shutdown và failover? |
| Operations | Owner, on-call, runbook, alert, support window, audit và change process? |
| Constraints | Data residency, compliance, licensing, vendor support và maintenance window? |

Hồ sơ nên ghi cả nguồn và độ tin cậy của dữ liệu. Nếu CPU peak chỉ được ước lượng từ một lần quan sát, ghi rõ giả định; không dùng con số đó làm capacity commitment. Với ứng dụng chưa có metrics, cần bổ sung quan sát trước hoặc trong giai đoạn discovery.

### Ví dụ workload profile

```yaml
application: catalog-query-api
owner:
  business: catalog-product
  technical: team-catalog
criticality: medium
workload_type: stateless-api
runtime:
  language: java
  version: "21"
  container_port: 8080
traffic:
  average_rps: 120
  peak_rps: 650
  peak_duration: 15m
  latency_target:
    p95: 300ms
state:
  local_session: false
  persistent_files: false
  database: catalog-db
dependencies:
  - catalog-db
  - internal-auth
  - product-events
resources:
  cpu_request: 500m
  memory_request: 768Mi
availability_slo: 99.9%
rollback:
  method: route-traffic-to-previous-version
  data_change: none
```

Các giá trị chỉ minh họa cấu trúc hồ sơ. Cần thay bằng dữ liệu đo thực tế và xác nhận của owner. Một workload profile tốt mô tả cả điều kiện hoạt động bình thường lẫn tình huống peak, dependency lỗi và thời gian phục hồi.

## Đánh giá mức sẵn sàng trước khi đưa vào pilot

Không nên đưa ứng dụng vào pilot chỉ vì image build thành công. Hãy kiểm tra readiness theo từng nhóm.

### Sẵn sàng về ứng dụng

- Process chạy foreground và nhận tín hiệu `SIGTERM` để shutdown có kiểm soát.
- Không phụ thuộc vào hostname, IP hoặc filesystem local cố định.
- Session và state cần chia sẻ đã được externalize hoặc có thiết kế rõ.
- Timeout, retry và connection pool có giới hạn.
- Có readiness/liveness/startup probe phù hợp với semantics ứng dụng.
- Có test xác nhận chức năng cốt lõi sau khi khởi động và sau khi reconnect dependency.
- Log ra stdout/stderr hoặc được thu thập theo cơ chế đã thống nhất.

### Sẵn sàng về dữ liệu và dependency

- Có inventory endpoint, port, protocol, DNS, TLS và network allowlist.
- Credential có nguồn quản lý và quy trình rotation.
- Database/schema tương thích với phiên bản ứng dụng mới.
- Có backup/restore đã kiểm thử nếu pilot thay đổi dữ liệu.
- Có kế hoạch xử lý message redelivery, duplicate request và idempotency nếu là worker.
- Có phương án fallback khi dependency ngoài cluster chậm hoặc unavailable.

### Sẵn sàng về vận hành

- Có owner và người trực nhận cảnh báo.
- Có dashboard, log, alert và runbook tối thiểu.
- Có resource request/limit ban đầu và quota namespace.
- Có policy RBAC, Pod Security, image source và network access.
- Có quy trình deploy, rollback, scale và dừng pilot.
- Có capacity và quota đủ cho workload cùng phần dự phòng rollout.

Nếu một điều kiện bắt buộc chưa đạt, hãy đưa nó thành action item của discovery hoặc chọn ứng viên khác. Không đánh dấu ứng dụng “ready” chỉ dựa trên việc Pod ở trạng thái `Running`.

## Chấm điểm và xếp hạng ứng viên

Sau khi xác định các điều kiện bắt buộc, có thể dùng ma trận trọng số để so sánh nhiều ứng dụng. Điểm 1–5 nên được giải thích bằng bằng chứng, không chỉ là cảm nhận.

| Tiêu chí | Trọng số minh họa | Điểm cao khi |
|---|---:|---|
| Rủi ro nghiệp vụ có thể kiểm soát | 20% | Ảnh hưởng giới hạn, có fallback và không nằm trên luồng critical. |
| Mức độ sẵn sàng kỹ thuật | 20% | Có test, image build được, state/dependency rõ và ít thay đổi code. |
| Tính đại diện | 15% | Kiểm tra được các capability nền tảng cần dùng ở các đợt sau. |
| Khả năng đo lường | 15% | Có baseline, SLI/SLO, metrics, logs và tiêu chí pass/fail. |
| Khả năng rollback | 15% | Chuyển traffic lại được, dữ liệu tương thích và rollback đã thử. |
| Mức sẵn sàng của owner | 10% | Team có thời gian, quyền quyết định và on-call hỗ trợ. |
| Giá trị học hỏi | 5% | Kết quả giúp giải quyết rủi ro hoặc chuẩn hóa quy trình cho nhiều workload. |

Điểm tổng:

\[
Score = \sum_{i=1}^{n} Weight_i \times Rating_i
\]

Chuẩn hóa trọng số về tổng bằng 1. Ví dụ, ứng viên đạt 4/5 ở tiêu chí trọng số 20% đóng góp 0,8 điểm trên thang tổng 5. Có thể đặt ngưỡng nội bộ như 3,5/5 để ưu tiên, nhưng ngưỡng không thay thế đánh giá hard constraint.

### Hard constraints phải được kiểm tra trước điểm số

Một ứng viên bị loại hoặc hoãn nếu không đáp ứng yêu cầu bắt buộc, ví dụ:

- Không có quyền di chuyển dữ liệu hoặc không đáp ứng data residency.
- Vendor không hỗ trợ runtime/OS/kiến trúc mới.
- Không có owner hoặc không được phép thực hiện thử nghiệm.
- Không có backup/restore hoặc rollback cho thay đổi dữ liệu không thể đảo ngược.
- Dependency quan trọng không thể truy cập từ môi trường đích.
- Không thể bảo vệ credential hoặc đáp ứng yêu cầu security tối thiểu.

Không để điểm tốt ở các tiêu chí khác bù cho một vi phạm bắt buộc. Ghi rõ ứng viên bị loại vì lý do nào và điều kiện nào cần được giải quyết để đánh giá lại.

## Chọn chiến lược migration phù hợp với ứng viên

Pilot cần có chiến lược chuyển đổi được xác định rõ. Một số hướng thường gặp:

| Chiến lược | Mô tả | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Rehost | Đóng gói và chuyển runtime gần như nguyên trạng sang hạ tầng mới. | Ứng dụng đã tương thích container, thay đổi code ít. | Có thể mang nguyên hạn chế cũ vào môi trường mới. |
| Replatform | Điều chỉnh cấu hình/runtime để dùng capability của nền tảng mới. | Cần probes, external config, managed identity, service discovery hoặc autoscaling. | Thay đổi vận hành và cấu hình có thể ảnh hưởng hành vi. |
| Refactor | Thay đổi kiến trúc hoặc code để khai thác nền tảng, tách service hoặc externalize state. | Có mục tiêu dài hạn rõ và đủ nguồn lực kiểm thử. | Phạm vi lớn, khó tách lỗi migration khỏi lỗi thay đổi ứng dụng. |
| Replace | Thay ứng dụng bằng sản phẩm/dịch vụ khác. | Hệ thống cũ khó duy trì hoặc có giải pháp thay thế tốt hơn. | Chuyển dữ liệu, quy trình và người dùng có thể phức tạp. |

Với pilot đầu tiên, thường nên chọn rehost hoặc replatform giới hạn để kiểm tra quy trình điều phối. Nếu cần refactor sâu, hãy tách thành chương trình riêng hoặc chia nhỏ theo capability để tránh thay đổi runtime, kiến trúc và dữ liệu cùng một lúc.

## Khoanh phạm vi triển khai ban đầu

Phạm vi pilot phải được viết thành ranh giới rõ ràng, tránh câu mô tả mơ hồ như “đưa ứng dụng catalog lên Kubernetes”. Cần xác định chính xác thành phần nào được chuyển, môi trường nào, người dùng nào, traffic nào và dữ liệu nào được phép tác động.

### Các chiều phạm vi

| Chiều | Cần xác định |
|---|---|
| Application boundary | Một service, một worker hay toàn bộ nhóm service? Những thành phần nào giữ nguyên? |
| Environment | Development, staging, pre-production hay một phần production? |
| Cluster/namespace | Cluster đích, namespace, node pool và quota nào? |
| User/traffic | Nhóm nội bộ, tenant thử nghiệm, phần trăm traffic hoặc route cụ thể? |
| Data | Dùng dữ liệu giả lập, read-only, bản sao hay dữ liệu thật? Có schema change không? |
| Dependencies | Dependency nào chuyển cùng, dependency nào tiếp tục chạy ở hệ thống cũ? |
| Duration | Thời gian pilot, cửa sổ quan sát và điều kiện kết thúc? |
| Exclusions | Những chức năng, region, dữ liệu hoặc service nào chưa thuộc phạm vi? |
| Ownership | Ai phê duyệt, triển khai, theo dõi, rollback và đóng pilot? |

Một phạm vi ban đầu hợp lý có thể là một API stateless trong namespace riêng, chạy ở staging, sử dụng database và broker hiện tại qua kết nối đã kiểm soát, chỉ nhận traffic test và không thay đổi schema. Cách này kiểm tra được deployment, network, identity, observability và rollout mà chưa làm tăng rủi ro di chuyển dữ liệu.

### Phân tách phạm vi pilot và phạm vi nền tảng

Pilot ứng dụng không nên âm thầm trở thành dự án hoàn thiện toàn bộ platform. Hãy xác định capability nền tảng nào đã có, capability nào cần bổ sung để chạy pilot và capability nào nằm ngoài phạm vi.

Ví dụ:

- **Cần có trước pilot:** cluster/node pool, CNI/DNS, registry, ingress hoặc test access, RBAC, Secret, metrics/logs và quy trình hỗ trợ.
- **Có thể kiểm chứng trong pilot:** HPA, rollout, NetworkPolicy, alert routing, workload identity và resource quota.
- **Có thể để giai đoạn sau:** multi-region active-active, service mesh toàn tổ chức, migration database diện rộng hoặc policy automation nâng cao nếu không phải yêu cầu bắt buộc.

Nếu pilot phát hiện thiếu một capability nền tảng thiết yếu, ghi thành dependency/blocker và xác định owner. Không che lấp khoảng trống bằng cấu hình thủ công khó lặp lại.

## Thiết kế phạm vi Kubernetes cho ứng dụng pilot

Với ứng dụng stateless đơn giản, phạm vi tài nguyên ban đầu có thể gồm:

- Namespace và quota riêng cho team/môi trường.
- Deployment với số replica ban đầu và rollout strategy rõ.
- Service nội bộ để discovery.
- Ingress/Gateway hoặc test route để kiểm soát traffic.
- ConfigMap cho cấu hình không nhạy cảm và Secret/external secret manager cho credential.
- Requests/limits, readiness/liveness/startup probes.
- ServiceAccount và RBAC tối thiểu.
- NetworkPolicy cho luồng ingress/egress cần thiết.
- PodDisruptionBudget nếu workload và số replica phù hợp với mục tiêu availability.
- HPA nếu có metric, request và capacity đủ tin cậy.
- Dashboard, alert, log và trace.

Không cần bật mọi capability ngay ngày đầu. Chọn các thành phần cần thiết để kiểm chứng mục tiêu pilot và bổ sung phần còn thiếu theo giai đoạn.

### Ví dụ Deployment ban đầu

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-query-api
  namespace: pilot-catalog
  labels:
    app: catalog-query-api
    owner: team-catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-query-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: catalog-query-api
    spec:
      serviceAccountName: catalog-query-api
      containers:
        - name: api
          image: registry.example.net/catalog/query-api@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
```

Digest và endpoint probe là placeholder theo ứng dụng thực tế. Ví dụ không khai báo CPU limit để tránh mặc định throttling không cần thiết; quyết định này cần dựa trên policy cluster và kiểm thử tải. `maxUnavailable: 0` cùng `maxSurge: 1` yêu cầu capacity đủ cho Pod bổ sung; nếu quota hoặc node capacity không đáp ứng, rollout có thể bị kẹt. Hai replica cũng chưa tự bảo đảm HA nếu cả hai cùng nằm trên một node/zone; cần topology spread hoặc anti-affinity theo yêu cầu.

### Service và phạm vi truy cập

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-query-api
  namespace: pilot-catalog
spec:
  selector:
    app: catalog-query-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Service `ClusterIP` chỉ cung cấp endpoint nội bộ cluster. Để nhận traffic từ bên ngoài, cần Ingress/Gateway hoặc cơ chế truy cập thử nghiệm phù hợp. Hãy giới hạn route theo nhóm người dùng/test tenant và xác minh TLS/authentication trước khi chuyển traffic thật.

## Giữ dependency và dữ liệu trong phạm vi có thể kiểm soát

Pilot đầu tiên thường nên chuyển runtime của một service trong khi giữ database hoặc hệ thống dữ liệu hiện có ở vị trí cũ, nếu network, latency, security và licensing cho phép. Điều này giảm số biến thay đổi cùng lúc và giúp xác định vấn đề nằm ở platform hay ở data migration.

Tuy nhiên, giữ database ngoài cluster không có nghĩa dependency đó không thuộc phạm vi test. Cần đo latency qua network path mới, kiểm tra TLS/identity, connection pool, firewall, DNS, retry và quota. Nếu đường kết nối từ cluster đến database thay đổi, đó là một phần của pilot.

Với worker bất đồng bộ, kiểm tra queue consumer group, visibility timeout, redelivery, duplicate delivery và idempotency. Khi chuyển worker, tránh để cả worker cũ và mới cùng xử lý một message nếu hệ thống không được thiết kế cho concurrency đó. Có thể dùng consumer group hoặc routing key riêng trong giai đoạn test.

### Tránh dual-write không có kiểm soát

Nếu pilot thay đổi cả nơi lưu dữ liệu, việc ghi đồng thời vào hệ thống cũ và mới có thể tạo dữ liệu lệch khi một bên thành công và bên kia thất bại. Chỉ dùng dual-write khi có thiết kế retry, idempotency, reconciliation và nguồn sự thật rõ ràng.

Với database schema migration, ưu tiên thay đổi tương thích ngược theo mô hình expand-and-contract:

1. Mở rộng schema để phiên bản cũ và mới cùng hoạt động.
2. Triển khai ứng dụng mới có thể đọc/ghi theo schema tương thích.
3. Chuyển traffic và xác minh dữ liệu.
4. Chỉ loại bỏ field/schema cũ sau khi mọi consumer cũ đã dừng và rollback không còn cần chúng.

Nếu không cần thay schema cho pilot, hãy giữ nguyên để giảm rủi ro. Ghi rõ data boundary và thao tác nào có thể làm thay đổi dữ liệu thật.

## Thiết kế rollout theo mức traffic và blast radius

Không cần chuyển toàn bộ traffic ngay khi Pod mới Ready. Có thể mở rộng theo các nấc:

1. **No production traffic:** deploy và test qua route nội bộ.
2. **Synthetic traffic:** chạy test tự động hoặc request giả lập có kiểm soát.
3. **Shadow traffic:** gửi bản sao request đến workload mới nhưng không dùng response để trả cho người dùng; chỉ dùng khi side effect được vô hiệu hóa hoặc cô lập.
4. **Canary:** chuyển một tỷ lệ nhỏ traffic thật đến phiên bản mới.
5. **Progressive rollout:** tăng tỷ lệ theo các mốc quan sát và điều kiện pass.
6. **Full cutover:** chuyển toàn bộ traffic sau khi các gate đã đạt.

```mermaid
flowchart LR
    A[Deploy trong staging] --> B[Smoke và integration tests]
    B --> C[Synthetic traffic]
    C --> D{SLO và chức năng đạt?}
    D -->|Không| R[Rollback / sửa lỗi]
    D -->|Có| E[Canary traffic nhỏ]
    E --> F[Theo dõi error, latency, saturation]
    F --> G{Đạt gate?}
    G -->|Không| R
    G -->|Có| H[Tăng traffic theo từng đợt]
    H --> I{Đạt mục tiêu toàn tải?}
    I -->|Không| R
    I -->|Có| J[Full cutover và theo dõi]
```

Shadow traffic có thể gây ghi trùng, gửi email/payment hai lần hoặc làm tăng tải database. Chỉ dùng khi request được xử lý ở chế độ read-only, side effect bị chặn hoặc dữ liệu đích được cô lập. Canary cũng cần kiểm soát session affinity, cache warm-up, connection pool và traffic distribution để phép so sánh công bằng.

### Giới hạn blast radius

Blast radius là phạm vi người dùng, dữ liệu và dịch vụ có thể bị ảnh hưởng khi pilot lỗi. Có thể giới hạn bằng:

- Namespace, quota và network policy riêng.
- Node pool riêng nếu workload có yêu cầu tài nguyên hoặc trust khác biệt.
- Test tenant, user group hoặc route riêng.
- Traffic percentage có giới hạn và feature flag.
- Dữ liệu giả lập hoặc bản sao khi có thể.
- Giới hạn replica, concurrency, connection pool và rate limit.
- Không cho pilot thay đổi resource shared hoặc policy cluster-wide nếu không cần.
- Runbook dừng traffic và quay lại phiên bản cũ.

Namespace giúp tổ chức và áp dụng policy nhưng không cô lập tuyệt đối CPU, network, kernel hoặc control plane. Nếu ứng dụng thử nghiệm không đáng tin cậy hoặc có quyền host, cần ranh giới node/cluster phù hợp.

## Định nghĩa tiêu chí thành công trước khi triển khai

Tiêu chí phải được thống nhất trước khi pilot bắt đầu. Tránh tiêu chí chung chung như “ứng dụng chạy tốt” hoặc “không có lỗi lớn”.

| Nhóm | Ví dụ tiêu chí pass |
|---|---|
| Functional | Smoke/integration tests đạt; response và dữ liệu đúng với baseline. |
| Availability | Không có outage vượt ngưỡng; tỷ lệ request thành công đáp ứng SLO. |
| Latency | p95/p99 không vượt budget đã thống nhất ở tải tương đương. |
| Capacity | Đáp ứng peak dự kiến; không có OOM/CPU throttling hoặc Pod Pending kéo dài ngoài ngưỡng. |
| Scaling | HPA/node scaling phản ứng trong thời gian mục tiêu và không làm quá tải downstream. |
| Rollout | Deploy/rollback hoàn tất trong thời gian quy định; không có lỗi readiness kéo dài. |
| Security | Image, identity, Secret, RBAC, network và admission policy đạt baseline. |
| Observability | Dashboard, log, trace, alert và runbook đủ để điều tra sự cố thử nghiệm. |
| Recovery | Pod/node failure và dependency degradation được xử lý theo RTO/RPO đã chọn. |
| Operations | Owner/on-call có thể triển khai, dừng, rollback và xử lý tình huống theo runbook. |
| Cost | Compute, storage, network, telemetry và effort nằm trong ngân sách pilot. |

Baseline nên lấy từ ứng dụng hiện tại ở cùng tải, cùng loại request và cùng cửa sổ thời gian. Nếu không thể so sánh trực tiếp, ghi rõ khác biệt về môi trường và giới hạn của kết luận.

### Gate để tăng traffic

Ví dụ gate canary:

- Smoke tests và business checks đạt 100%.
- Error ratio không vượt ngưỡng đã thống nhất so với baseline.
- p95 latency không tăng quá budget cho phép.
- Không có OOMKilled, crash loop hoặc replica thiếu kéo dài.
- Database connection, queue lag và downstream quota còn trong giới hạn.
- Không có security policy violation hoặc Secret exposure.
- On-call xác nhận dashboard và rollback hoạt động.

Các ngưỡng phải được owner và SRE xác nhận trước khi chạy. Không tăng traffic chỉ vì thời gian canary đã hết nếu một gate vẫn thất bại.

## Lập kế hoạch rollback và điểm dừng

Rollback cần được thiết kế trước khi cutover. Với ứng dụng stateless, có thể route traffic về phiên bản cũ hoặc khôi phục image digest/manifest đã phát hành trước. Với stateful workload, rollback phức tạp hơn vì dữ liệu có thể đã thay đổi theo schema hoặc format mới.

Một kế hoạch rollback cần xác định:

- Trigger: error ratio, latency, availability, data integrity hoặc security threshold nào khiến dừng pilot.
- Decision owner: ai có quyền quyết định dừng hoặc rollback?
- Traffic control: chuyển route, giảm canary về 0 hay tắt feature flag bằng cách nào?
- Runtime: image digest, manifest và cấu hình phiên bản trước nằm ở đâu?
- Data: có schema/data change không, có thể đọc dữ liệu mới bằng phiên bản cũ không?
- Dependency: credential, queue consumer, cache, DNS và connection pool có cần khôi phục không?
- Verification: kiểm tra chức năng, dữ liệu, traffic và alert sau rollback ra sao?
- Communication: ai cần được thông báo và ghi nhận incident/change như thế nào?

`kubectl rollout undo` có thể khôi phục revision Deployment trước đó nếu revision còn được lưu, nhưng không tự rollback database schema, message format, external side effect hoặc dữ liệu đã ghi. Không xem lệnh này là toàn bộ rollback plan.

### Điểm dừng (abort criteria)

Dừng thử nghiệm hoặc không tăng traffic khi:

- Có dấu hiệu sai lệch, mất hoặc hỏng dữ liệu.
- Error/latency vượt ngưỡng ảnh hưởng người dùng.
- Credential hoặc dữ liệu nhạy cảm bị lộ.
- Dependency dùng chung bị quá tải do pilot.
- Không thể xác minh workload mới đang nhận traffic hoặc ghi dữ liệu ở đâu.
- Rollback không còn khả thi hoặc chưa được thử ở điều kiện tương đương.
- Không có owner/on-call theo dõi trong cửa sổ thử nghiệm.

Điểm dừng cần được tự động hóa nếu có thể, nhưng quyền dừng thủ công và đường liên hệ phải rõ ràng.

## Ví dụ kế hoạch pilot cho một API stateless

Giả sử chọn `catalog-query-api`, một API đọc dữ liệu danh mục. Ứng dụng đã có test, không giữ session local, database hiện tại tiếp tục chạy ngoài cluster và pilot chỉ nhận traffic nội bộ trước khi canary production.

| Giai đoạn | Phạm vi | Kiểm tra/điều kiện hoàn tất |
|---|---|---|
| Discovery | Một service, một owner, một môi trường. | Workload profile, dependency map, baseline và risk review được duyệt. |
| Containerize | Build image và push registry. | Image chạy local/CI; digest, vulnerability scan và provenance được lưu. |
| Deploy staging | Namespace pilot, Deployment 2 replica, Service nội bộ. | Pod Ready, config/Secret đúng, DNS và database connectivity hoạt động. |
| Operational test | Synthetic traffic, restart Pod, rollout và rollback. | Functional tests đạt; metrics/logs/traces và runbook hoạt động. |
| Canary | Route một phần traffic được kiểm soát. | Error, latency, saturation và downstream metrics đạt gate. |
| Expand | Tăng traffic theo các mốc đã duyệt. | Mỗi mốc giữ SLO và không vượt quota/dependency limits. |
| Handover | Owner ứng dụng và platform nhận vận hành. | Runbook, alert, access, capacity và chi phí được bàn giao. |

Ví dụ không có nghĩa mọi pilot phải dùng đúng hai replica hoặc cùng tỷ lệ canary. Điều chỉnh theo traffic, criticality và khả năng route. Nếu không có traffic routing layer hỗ trợ tỷ lệ, có thể dùng test tenant hoặc route riêng thay vì giả định Kubernetes Service tự chia tỷ lệ chính xác theo phần trăm.

## Quản trị pilot và phân công trách nhiệm

Pilot cần một nhóm nhỏ nhưng đủ vai trò để ra quyết định và xử lý vấn đề:

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác nhận chức năng, phạm vi người dùng, mức chấp nhận rủi ro và điều kiện thành công. |
| Application owner | Chuẩn bị code/image, config, tests, dependency và rollback ứng dụng. |
| Platform/SRE | Cung cấp namespace, cluster capability, network/storage, policy, observability và hỗ trợ incident. |
| Security | Review identity, Secret, image trust, network exposure và ngoại lệ. |
| Data/service owner | Xác nhận database/broker, backup, quota, consistency và cutover nếu có. |
| Release coordinator | Quản lý lịch, gate, traffic steps, quyết định go/no-go và ghi nhận kết quả. |

Một người có thể đảm nhiệm nhiều vai trò ở pilot nhỏ, nhưng trách nhiệm phải được nêu tên. Không để quyết định rollback hoặc data cutover phụ thuộc vào việc tìm người chịu trách nhiệm trong lúc incident.

## Kế hoạch thực hiện theo từng bước

1. **Lập danh sách ứng viên:** thu thập owner, loại workload, criticality, traffic, data và dependency.
2. **Loại theo hard constraints:** xác định yêu cầu pháp lý, bảo mật, vendor, dữ liệu và rollback không thể đáp ứng.
3. **Chấm điểm ứng viên:** dùng ma trận trọng số và ghi bằng chứng cho từng điểm.
4. **Chọn pilot:** thống nhất một workload và mục tiêu học hỏi cụ thể.
5. **Viết scope:** chốt environment, namespace, traffic, data, dependency, thời gian và exclusions.
6. **Đo baseline:** lấy latency, errors, throughput, resource usage, cost và recovery behavior hiện tại.
7. **Hoàn thiện readiness:** image, probes, config, identity, network, storage, observability và tests.
8. **Kiểm thử non-production:** deploy, integration, load, failure và rollback.
9. **Chạy canary có kiểm soát:** tăng traffic theo gate và theo dõi cả application lẫn dependency.
10. **Đánh giá và quyết định:** tiếp tục, điều chỉnh, dừng hoặc mở rộng sang wave tiếp theo.

Không bắt đầu pilot production khi baseline, owner, rollback và abort criteria còn mơ hồ. Nếu pilot chỉ chạy staging, vẫn cần kiểm tra các yếu tố production-like như identity, network policy, resource quota, image registry và quy trình release.

## Tài liệu đầu ra của pilot

Sau khi hoàn tất, cần có bộ tài liệu đủ để đội khác lặp lại quy trình:

- Workload profile và dependency map.
- Quyết định chọn ứng viên, hard constraints và scoring evidence.
- Scope statement: in-scope, out-of-scope, environment, traffic và data boundary.
- Kiến trúc triển khai và manifest/IaC được version hóa.
- Baseline và kết quả đo sau migration.
- Test plan, test evidence và các failure scenario đã chạy.
- Security review, policy exception và owner nếu có.
- Runbook deploy, rollback, scaling, troubleshooting và on-call.
- TCO sơ bộ, capacity assumptions và các giới hạn đã phát hiện.
- Danh sách vấn đề, quyết định và action item cho migration wave tiếp theo.

Kết quả pilot nên chỉ rõ capability nào đã được xác minh, capability nào mới chỉ giả định và capability nào chưa nằm trong scope. Điều này giúp tránh khái quát quá mức từ một ứng dụng sang toàn bộ danh mục workload.

## Những sai lầm thường gặp

- Chọn ứng dụng đầu tiên chỉ vì nó nhỏ nhất, khiến pilot không kiểm tra được năng lực nền tảng quan trọng.
- Chọn ngay hệ thống critical hoặc database lớn, làm blast radius và số biến thay đổi quá cao.
- Không có owner, baseline, test hoặc tiêu chí pass/fail.
- Chuyển ứng dụng nhưng bỏ qua DNS, egress, identity, secret và dependency bên ngoài.
- Thay runtime, schema, network và kiến trúc cùng một lần, khiến khó tìm nguyên nhân lỗi.
- Chuyển toàn bộ traffic ngay sau khi Pod Ready.
- Dùng shadow traffic cho request có side effect mà không cô lập dữ liệu.
- Chạy worker cũ và mới đồng thời nhưng không kiểm soát duplicate message.
- Không tính capacity cho rollout surge, HPA và downstream connection limit.
- Xem `kubectl rollout undo` là rollback đầy đủ dù dữ liệu/schema đã thay đổi.
- Không có abort criteria hoặc không có người trực trong cửa sổ canary.
- Dùng kết quả một pilot để kết luận mọi workload đều sẵn sàng chuyển đổi.

## Ghi nhớ

Chọn ứng dụng pilot dựa trên workload profile, mức rủi ro, độ sẵn sàng kỹ thuật, tính đại diện, khả năng đo lường và rollback. Ứng viên tốt có owner rõ, dependency hiểu được, test có thể lặp lại và phạm vi ảnh hưởng giới hạn. Kiểm tra hard constraints trước khi chấm điểm; không để điểm số bù cho rủi ro dữ liệu, bảo mật hoặc tuân thủ không thể chấp nhận.

Phạm vi ban đầu phải nêu rõ service, environment, namespace/cluster, traffic, dữ liệu, dependency, thời gian và phần loại trừ. Bắt đầu bằng deploy không có production traffic, sau đó synthetic/shadow nếu an toàn, canary và tăng traffic theo gate. Đo SLO, latency, errors, capacity, security, cost và recovery; chuẩn bị rollback cùng abort criteria trước khi cutover. Một pilot thành công tạo ra bằng chứng, runbook và quyết định đủ rõ để các migration wave tiếp theo có thể lặp lại.
