# Đóng gói mặc định về tài nguyên, mạng, sức khỏe và kết thúc êm

## 1. Tại sao cần đóng gói mặc định cho nền tảng thực thi?

Một **Internal Developer Platform (IDP)** không chỉ cung cấp Kubernetes, máy ảo hoặc dịch vụ chạy ứng dụng được quản lý. Đối với lập trình viên, giá trị lớn hơn là có thể chọn một **lộ trình chuẩn (golden path)**, tạo dịch vụ, xin tài nguyên và triển khai với những cấu hình ban đầu có thể tin cậy, thay vì phải tự biết CPU request, giới hạn bộ nhớ, network policy, readiness probe hoặc tín hiệu dừng tiến trình.

Giả sử `team-checkout` tạo ba workload:

- `orders-api`: phục vụ request HTTP, phải sẵn sàng nhận traffic mới và hoàn tất request đang xử lý khi rollout.
- `payment-events-worker`: tiêu thụ message bất đồng bộ, cần ngừng nhận message mới, xử lý xong hoặc giao lại nhiệm vụ đang chạy khi bị dừng.
- `daily-reconciliation`: chạy đối soát theo lịch, cần giới hạn thời gian chạy, concurrency và đảm bảo không nhân đôi kết quả khi retry.

Nếu template để trống tất cả giá trị vận hành, mỗi đội tự chọn và rất dễ phát sinh cấu hình thiếu giới hạn tài nguyên, mở mạng quá rộng, liveness probe sai hoặc shutdown cắt ngang tác vụ. Nếu nền tảng **hard-code một bộ giá trị cho mọi ứng dụng**, API ngắn và batch job nặng cũng sẽ bị ép dùng cùng giới hạn, gây lỗi hoặc lãng phí.

Giải pháp là **đóng gói các mặc định theo workload profile có phiên bản**, ghép với validation và guardrail thực thi. Developer khai báo ý định; platform quản trị phần lớn chi tiết vận hành; những khác biệt hợp lý được điều chỉnh qua extension point có giới hạn.

**Mặc định tốt không phải một tập số “đúng với mọi hệ thống”.** Đó là một hợp đồng có lý do, phạm vi hỗ trợ, ranh giới an toàn, phương thức đo, cách ghi đè và vòng đời nâng cấp.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Thiết kế **runtime defaults package** cho tài nguyên, mạng, health và graceful shutdown.
2. Phân biệt cấu hình được gợi ý, cấu hình bắt buộc và giới hạn policy không được ghi đè.
3. Áp dụng mặc định phù hợp cho HTTP service, background worker và scheduled job.
4. Hiểu CPU/memory requests/limits, autoscaling, quota, ingress/egress, probes và termination.
5. Xây cấu trúc profile có version, API tự phục vụ, bản preview và bằng chứng vận hành.
6. Kiểm thử, rollout, giám sát và điều chỉnh mặc định mà không phá workload đã chạy.

## 2. “Mặc định” là một hợp đồng, không phải một file YAML mẫu

Có ít nhất bốn lớp cấu hình khác nhau:

| Lớp | Ví dụ | Quyền thay đổi | Cách thực thi |
| --- | --- | --- | --- |
| **Default do platform đề xuất** | `profile=web-small`, CPU request, readiness path | Có thể cho team chọn profile khác | Renderer/controller sinh cấu hình |
| **Yêu cầu từ ứng dụng** | Port, request duration, worker concurrency, health path | Service owner khai báo trong phạm vi hợp lệ | Validate schema/contract tests |
| **Guardrail bắt buộc** | Không chạy privileged, namespace quota, deny public ingress trái chính sách | Không cho caller bỏ qua tùy ý | Self-service API, policy engine, admission/provider |
| **Thực trạng từ hạ tầng** | Replica ready, CPU throttling, OOM, policy effect, request draining | Không thể “ghi” bằng khai báo | Provider readback và telemetry |

Một template có `runAsNonRoot: true` giúp tạo repo đúng hướng, nhưng sau đó developer vẫn có thể sửa manifest. Vì vậy các control bắt buộc không được dựa hoàn toàn vào template; phải được kiểm tra ở **điểm thực thi** như CI, provisioning API, admission hoặc IAM theo kiến trúc đã chọn.

Ngược lại, CPU request và termination grace thường cần điều chỉnh dựa trên loại workload và kết quả đo. Ép tất cả ứng dụng cùng một thời gian grace rồi coi đó là tiêu chuẩn bảo mật sẽ làm giảm độ tin cậy.

### Cấu trúc của một “gói mặc định”

Một gói runtime có thể gồm:

- **Profile metadata:** ID, version, owner, workload kinds, environments và trạng thái hỗ trợ.
- **Resource defaults:** CPU/memory requests, limits theo policy, storage, replicas, autoscale boundaries.
- **Network defaults:** ingress exposure, namespace/identity boundaries, egress policy và DNS/TLS.
- **Health contract:** startup/readiness/liveness hoặc progress/run status phù hợp workload.
- **Lifecycle contract:** startup budget, shutdown signaling, graceful timeout, retry và draining.
- **Policy constraints:** các giá trị tối đa/tối thiểu, quyền, dữ liệu và nơi thực thi.
- **Telemetry:** dashboard, log, alert, SLI cho việc kiểm chứng.
- **Override contract:** trường nào được phép sửa, khoảng giá trị, lý do và đường xin ngoại lệ.
- **Compatibility và tests:** runtime versions, capability provider, acceptance và migration guidance.

**Chỉ có YAML mẫu mà thiếu hợp đồng kiểm thử và hỗ trợ thì chưa phải một platform capability.**

## 3. Phân biệt workload intent, runtime profile và cấu hình được triển khai

Hãy tách ba đối tượng:

1. **Workload intent**: developer nói cần chạy gì, thuộc đội nào, môi trường nào và yêu cầu đặc biệt ra sao.
2. **Runtime profile**: platform mô tả các defaults và phạm vi hợp lệ, ví dụ `http-standard@3` hay `worker-queue@2`.
3. **Resolved deployment plan**: hệ thống hợp nhất input, policy, capability của provider và version để tạo cấu hình cụ thể có thể review.

~~~mermaid
flowchart LR
    D[Developer: workload intent] --> R[Resolver]
    P[Approved runtime profile@version] --> R
    G[Policy: identity, quota, environment] --> R
    C[Provider capability registry] --> R
    R --> V[Validation + diff/preview]
    V --> E[Deployment plan có version]
    E --> A[GitOps / Provisioning / Provider]
    A --> O[Observed state + telemetry]
    O -.->|Feedback và điều chỉnh profile| P
~~~

Điều quan trọng là **cấu hình cuối cùng phải giải thích được**: một giá trị 45 giây termination grace đến từ default, explicit override hay policy? Nếu phát hiện OOM do profile sai, đội nền tảng cần biết bao nhiêu dịch vụ đang dùng profile đó.

### Nguyên tắc hợp nhất cấu hình

Một quy tắc đơn giản là: **giá trị explicit hợp lệ của ứng dụng** ghi đè **default có thể điều chỉnh**; còn **policy bắt buộc** có thể chặn một giá trị, không phải luôn âm thầm thay nó.

Ví dụ developer đề nghị memory 2 GiB trong khi profile `small` chỉ cho phép tới 1 GiB. Hệ thống nên trả lỗi rõ và đề xuất profile `medium` hoặc quy trình phê duyệt. Không nên lặng lẽ cấp 1 GiB rồi báo thành công vì thay đổi đó có thể gây OOM.

## 4. Bắt đầu bằng các profile nhỏ, có ý nghĩa và phiên bản

Một tập profile dễ hiểu thường hiệu quả hơn form với hàng trăm trường về Kubernetes. Chẳng hạn:

| Profile minh họa | Dành cho | Mục đích | Cần đo trước khi mở rộng |
| --- | --- | --- | --- |
| `http-standard` | API stateless thông thường | Có readiness, request draining, private-by-default | Latency, traffic, memory, termination |
| `http-burst` | API lưu lượng dao động mạnh | Autoscale rõ giới hạn và startup phù hợp | Scale-up delay, cold start, DB connections |
| `queue-worker` | Consumer queue/stream | Concurrency/backpressure, DLQ, drain | Throughput, redelivery, lag |
| `batch-scheduled` | Job chạy theo lịch | Deadline, bounded retry, per-run status | Duration, missed runs, overlap |
| `vm-legacy` | Ứng dụng cần OS/driver riêng | Image chuẩn, agent, firewall, shutdown hooks | Patch, restart recovery, backup |
| `high-memory-exception` | Nhu cầu bộ nhớ đặc thù | Capacity/quota và review có kiểm soát | OOM history, cost, scheduling |

Các tên không phải profile được chuẩn hóa bởi Kubernetes hoặc cloud provider. Tổ chức tự định nghĩa và chỉ công bố profile thực sự vận hành được.

### Mặc định theo môi trường không phải cứ “prod = lớn gấp đôi”

Một môi trường thử nghiệm có thể chỉ cần một replica, trong khi production cần khả năng chịu lỗi; nhưng số replica, vùng phân tán và tài nguyên phải được xác định bằng SLO, failure domain và lưu lượng. Đừng suy ra mọi service production bắt buộc 3 replicas nếu workload là single-leader, có license giới hạn hoặc không hỗ trợ chạy song song.

**Các số trong bài là dữ liệu minh họa để thảo luận, không phải khuyến nghị chung hoặc cam kết hiệu năng.** Trước khi publish profile thật phải có đo tải, quota và khả năng cấp phát của môi trường.

## 5. Tài nguyên tính toán: CPU request, CPU limit và lập lịch

Trong Kubernetes, **CPU request** là tín hiệu mà scheduler dùng khi xếp pod và thường liên quan đến mức chia sẻ CPU. **CPU limit** đặt giới hạn tiêu thụ CPU theo cơ chế runtime/cgroup và có thể gây throttling. Hai thuộc tính không có cùng tác dụng.

| Trường hợp | Điều có thể xảy ra | Bài học khi đặt default |
| --- | --- | --- |
| Request quá thấp | Scheduler xếp nhiều pod, workload có thể cạnh tranh tài nguyên | Đo CPU sử dụng theo tải thật và overhead |
| Request quá cao | Pod khó được xếp, capacity lãng phí, autoscaling kém hiệu quả | Chọn theo utilization và SLO, không theo “chừa cho chắc” |
| CPU limit quá thấp | Throttling, latency tăng dù node còn CPU khả dụng | Cân nhắc policy có/không có CPU limit theo môi trường |
| Không có quota/giới hạn hợp lý | Một nhóm có thể chiếm capacity chung | Enforce namespace/project quota và profile bounds |
| HPA theo CPU request | Utilization % bị lệch nếu request đặt sai | Đồng bộ tuning profile với autoscaling |

Ví dụ một HTTP service có CPU request `250m` nghĩa là mức yêu cầu 0,25 CPU theo đơn vị Kubernetes; **không** có nghĩa ứng dụng chỉ chạy với 0,25 CPU mọi lúc nếu limit và tài nguyên khả dụng cho phép.

### Không hard-code CPU limit như một “best practice” phổ quát

Một số nền tảng ưu tiên CPU limit để giới hạn tenant; một số giảm rủi ro throttling bằng cơ chế quota/request và không áp CPU limit cứng cho những workload phù hợp. Lựa chọn phụ thuộc contention, scheduler, cgroup, multi-tenancy và policy hiện hành. Runtime package nên công bố rõ quyết định và chỉ số theo dõi như CPU saturation và throttling.

### Thiết kế một bài thử

Tăng dần traffic `orders-api`, ghi request latency, CPU usage, CPU throttling và error rate ở các mức request/limit. Nếu p99 tăng đúng lúc throttling mạnh, thử điều chỉnh profile trong sandbox. Không kết luận thiếu CPU chỉ từ một lần thấy CPU “80%” nếu bottleneck thật là database hoặc thread pool.

## 6. Bộ nhớ: request, limit, OOM và đặc tính ngôn ngữ chạy

Memory request giúp scheduler tính placement. Memory limit giới hạn lượng memory pod/container được phép dùng theo cơ chế runtime; vượt mức có thể dẫn tới **OOM kill**. Khác CPU throttling, OOM có thể làm tiến trình dừng đột ngột và mất in-flight work.

### Những yếu tố khi chọn memory default

- **Working set và peak**: phân biệt mức nền, đỉnh lúc startup, lúc chạy batch và khi tăng concurrency.
- **Heap và native memory**: JVM/Node.js/Go/Python có cách sử dụng heap, stack và native buffer khác nhau.
- **Sidecar/agent**: telemetry collector, proxy hoặc agent có overhead; tổng tài nguyên của pod không chỉ thuộc container app.
- **Cache**: memory cache tăng theo thời gian có thể làm peak khác lúc vừa khởi động.
- **Restart behavior**: liên tục OOM khiến API sẵn sàng kém, worker xử lý lặp và job thất bại.
- **Memory pressure của node**: các tín hiệu eviction, scheduling và pod QoS phải được theo dõi phù hợp.

Một memory default tốt có **dải điều chỉnh và quy trình review**, không chỉ giá trị duy nhất.

### Ví dụ cấu hình resource mang tính thử nghiệm

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    memory: 768Mi
~~~

Đây là **ví dụ cấu trúc** cho một container, không phải kích thước được bảo đảm cho `orders-api`. CPU limit vắng mặt có thể là quyết định có chủ đích **nếu policy cho phép**; với môi trường yêu cầu CPU limit bắt buộc, profile resolver phải áp dụng rule tương ứng. Memory limit được thử nghiệm với peak và tolerance thực tế.

### Đọc đúng tín hiệu lỗi

- `OOMKilled`: kiểm tra memory metrics, heap, concurrency và giới hạn đã đặt.
- `Pending/Unschedulable`: xem requests, node capacity, quotas, affinity và storage.
- `CrashLoopBackOff`: đây là trạng thái hậu quả cần điều tra logs, probe, startup, app crash hoặc OOM; không mặc định cứ tăng CPU/memory.

## 7. Lưu trữ tạm, filesystem và giới hạn tài nguyên ngoài CPU/RAM

Mặc định tài nguyên không nên chỉ bao gồm CPU và memory. Một ứng dụng có thể đầy disk vì log vào filesystem, tải tệp lớn hoặc không dọn file tạm. Một batch job có thể tạo output vượt dung lượng được cấp.

| Nguồn tài nguyên | Default cần cân nhắc | Vì sao |
| --- | --- | --- |
| Ephemeral storage | Request/limit hoặc quota theo runtime hỗ trợ | Ngăn disk pressure và eviction |
| Persistent volume | Chỉ khai báo khi có yêu cầu dữ liệu | Không gắn volume bền vững vô điều kiện cho API stateless |
| File descriptors/processes | Giới hạn và cấu hình phù hợp provider | Tránh mở quá nhiều kết nối/tiến trình |
| Network connections | Connection pool, timeout, concurrency | Bảo vệ downstream |
| Registry pulls | Image size, pull policy, digest pin | Startup latency và reproducibility |
| Log output | Ghi stdout/stderr hoặc logging agent chuẩn | Tránh dùng disk cục bộ làm kho log lâu dài |

**Ephemeral filesystem không phải nơi lưu dữ liệu cần sống qua restart.** Nếu workload có dữ liệu trạng thái, cần hợp đồng riêng cho database, object storage hoặc persistent volume: ownership, encryption, backup, RPO/RTO, retention và decommission.

### Storage profile phải phân biệt kiểu workload

HTTP API thường nên giữ state bên ngoài process. Worker có thể cần thư mục tạm xử lý message, nhưng trạng thái chính và idempotency marker phải bền vững. Batch job có thể cần scratch storage lớn, rồi xuất kết quả sang kho dữ liệu được quản lý. VM có disk hệ điều hành và data disk với vòng đời/backup khác nhau; không xem image VM là backup dữ liệu ứng dụng.

## 8. Replicas, scaling, quota và khả năng chịu lỗi

Đặt resources mới là phần đầu. **Replicas, autoscaling, disruption và quotas** phải cùng thiết kế để mặc định không tạo rủi ro khi tải tăng hoặc node được bảo trì.

### Các câu hỏi quan trọng

1. Nếu một instance lỗi, có yêu cầu tiếp tục phục vụ không?
2. Nếu scale thêm 10 replicas, database hoặc broker có chịu nổi số connection/consumer mới không?
3. Nếu tất cả pod mới đều có startup chậm, autoscaler có tạo vòng lặp quá tải không?
4. Workload có yêu cầu leader election, sticky session hoặc concurrency chỉ 1 không?
5. Những workload nào được scale-to-zero và với đánh đổi cold start nào?
6. Quota theo owner/environment có đủ để không một dịch vụ làm cạn tài nguyên chung?
7. Số replica tối thiểu có phù hợp failure domain, topology và SLO thực tế không?

### Phân biệt ba loại rào chắn

| Rào chắn | Ví dụ | Cấp thực thi |
| --- | --- | --- |
| **Per workload** | Max replicas, max concurrency, deadline | Runtime controller hoặc scaler |
| **Per team/environment** | CPU/memory quota, số resource, ngân sách | Namespace/project/cloud account policy |
| **Shared dependency** | DB max connections, API rate limit, broker quota | Application behavior, gateway và provider |

Autoscaling tăng capacity ở tầng worker/API **không tự tăng capacity downstream**. Cần giới hạn concurrency, backpressure và cảnh báo saturation.

### Không thay PDB thành đảm bảo availability

Trong Kubernetes, **PodDisruptionBudget (PDB)** giúp giới hạn một số tình huống *voluntary eviction* phù hợp cơ chế controller. PDB không ngăn node crash, OOM, application bug hoặc mọi dạng disruption. Có thể dùng cùng rolling update strategy, readiness, topology constraints, capacity reserve và runbooks; không xem một object PDB là bằng chứng đạt SLO.

## 9. Mặc định mạng: private-by-default và ngữ nghĩa exposure

Mạng là một trong những bề mặt có rủi ro nhất khi template “tạo sẵn mọi thứ”. Một API nội bộ không nên xuất hiện trên Internet chỉ vì có khai báo port 8080. Worker và scheduled job thường **không cần inbound traffic** từ bên ngoài.

### Phân biệt các hướng lưu lượng

- **Ingress vào workload:** request được phép tới service, từ namespace/team, ingress controller, gateway hoặc mạng bên ngoài.
- **Egress từ workload:** kết nối tới database, queue, API đối tác, object storage, DNS hoặc observability collector.
- **East-west:** giao tiếp giữa các dịch vụ nội bộ cùng hoặc khác namespace.
- **North-south:** lưu lượng từ/đến bên ngoài cụm hoặc vùng tin cậy.

Một runtime package nên yêu cầu developer chọn **exposure intent**: `none`, `internal` hoặc `public-approved` (tên minh họa). Nền tảng map sang Service/Gateway/LoadBalancer/firewall tương ứng, kiểm tra policy dữ liệu và quyền.

### Bảng mặc định theo loại

| Workload | Inbound mặc định | Outbound mặc định | Các điều kiện đặc biệt |
| --- | --- | --- | --- |
| HTTP API nội bộ | Private route; chỉ caller được ủy quyền | Identity-scoped access đến dependencies | TLS/mTLS, gateway/auth nếu cần |
| Worker queue | Không mở public endpoint | Broker, data store, telemetry | Kết nối dài và policy broker |
| Scheduled job | Không mở public endpoint | Data/queue/report destination được duyệt | Backfill và output data classification |
| Public API có phê duyệt | Ingress qua gateway/WAF/TLS/rate limit | Egress theo dependency | Authn/authz, abuse protection, logging |
| VM legacy | Private network/management plane chuẩn | Allowlist theo nhu cầu | Không cho public SSH mặc định |

**NetworkPolicy ở Kubernetes phụ thuộc vào CNI và cách cấu hình provider.** Không phải mọi môi trường đều thực thi policy hoàn toàn giống nhau; cần kiểm tra test thực tế và lưu ý node traffic, DNS, ingress/gateway implementation.

## 10. Egress, DNS, TLS và kết nối phụ thuộc phải được thiết kế cùng nhau

Chỉ chặn public ingress **chưa đủ**. Một workload có thể bị chiếm quyền và gửi dữ liệu ra một địa chỉ ngoài ý muốn nếu egress hoàn toàn mở.

### Xây mô hình outbound có kiểm soát

1. Inventory các dependencies ứng dụng cần: queue, DB, internal API, third-party endpoint.
2. Kiểm tra owner có quyền truy cập từng binding/secret.
3. Cấp egress scope theo service identity, namespace, network policy hoặc gateway phù hợp.
4. Cho phép DNS resolution theo kiến trúc DNS của cụm; không tùy tiện chặn UDP/TCP 53 rồi kết luận app bị lỗi.
5. Xác định TLS và xác thực upstream: trust anchors, certificate rotation, timeouts và connection pooling.
6. Theo dõi denied connections, DNS errors, network latency và quota.
7. Cung cấp đường xin ngoại lệ có audit cho dependency mới.

**Đừng coi hostname allowlist là cơ chế đủ mạnh ở mọi tầng mạng.** Một số NetworkPolicy dùng IP/CIDR, trong khi tên DNS có IP thay đổi; khi cần chính sách theo FQDN nên chọn cơ chế/egress gateway hỗ trợ và kiểm thử giới hạn thật. Không cho developer giải quyết bằng cách mở egress `0.0.0.0/0` cho toàn namespace.

### Vì sao DNS và telemetry nên là “platform dependencies”

Mặc định deny-all egress mà quên DNS hoặc telemetry endpoint khiến cả API/worker/job đều mất kết nối và khó chẩn đoán. Tập platform dependencies phải được công bố rõ với owner, network path, credential, SLO và rule phiên bản; tránh nhồi từng địa chỉ IP vào mỗi template project.

## 11. Ví dụ đóng gói NetworkPolicy cho một HTTP service

Kubernetes NetworkPolicy có thể giới hạn kết nối **theo pod selector, namespace selector, cổng và hướng lưu lượng**. Đây là một ví dụ **chỉ minh họa ingress isolation** cho `orders-api`, chưa phải cấu hình mạng production hoàn chỉnh:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: checkout-dev
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/network-zone: internal-gateway
          podSelector:
            matchLabels:
              app.kubernetes.io/component: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Điều kiện để ví dụ có ý nghĩa:** namespace gateway thực sự có label theo hợp đồng, gateway pod được gắn đúng label, và CNI hỗ trợ NetworkPolicy. Ngoài ra còn cần Service/Gateway/Route, TLS và xác thực ở lớp thích hợp. Rule này không tự bảo vệ endpoint nếu traffic đi qua đường khác không thuộc phạm vi NetworkPolicy hoặc nền tảng không enforce policy như dự kiến.

### Một điểm dễ sai: selector có nghĩa AND khi nằm cùng phần tử

Trong `from`, một phần tử chứa cả `namespaceSelector` và `podSelector` biểu thị chọn những pod phù hợp **trong namespace phù hợp**. Nếu viết hai phần tử riêng trong danh sách `from`, điều đó thường là **OR**, có thể mở quyền rộng hơn dự kiến. Đây là lý do cần policy tests trên output đã sinh, không chỉ nhìn YAML trông “hợp lý”.

### Egress nên là gói policy riêng

Không trộn một rule ingress minh họa với câu khẳng định “đã deny egress”. Nếu `policyTypes` chỉ có `Ingress`, policy này **không cô lập egress**. Nền tảng phải áp bộ default-deny/allow rules khác theo mô hình đã chọn, có test DNS, metrics, identity/provider enforcement và ngoại lệ.

## 12. Mặc định sức khỏe: đừng coi “process còn sống” là “dịch vụ khỏe”

**Health contract** phải phản ánh hành vi của workload và quyết định của hệ thống vận hành. Với HTTP service trên Kubernetes, thường có ba probe phục vụ mục đích khác nhau:

| Probe | Câu hỏi thực sự | Hậu quả khi thất bại |
| --- | --- | --- |
| **Startup** | Ứng dụng đã khởi động xong để bắt đầu kiểm tra thông thường chưa? | Có thể restart container khi vượt ngưỡng startup |
| **Readiness** | Instance có thể nhận request mới lúc này không? | Thông thường bị loại khỏi endpoint sẵn sàng/routing |
| **Liveness** | Tiến trình đang ở trạng thái cần restart để phục hồi? | Có thể bị restart nếu liên tục fail |

Điều quan trọng là **readiness fail không tự restart container**, còn **liveness fail không chỉ ngừng traffic**. Nếu probe được cấu hình nhầm mục đích, một dependency outage ngắn có thể dẫn đến restart storm hoặc đưa traffic tới instance chưa sẵn sàng.

Trong Kubernetes, khi cấu hình startup probe, liveness và readiness probe được trì hoãn cho tới khi startup probe thành công. Khi chọn ngưỡng cần hiểu `periodSeconds`, `failureThreshold`, `timeoutSeconds` và hành vi controller, thay vì sao chép máy móc từ manifest mẫu.

### Một thiết kế health endpoint hữu ích

- `/healthz` (liveness): trả lời nhanh, kiểm tra tiến trình còn có khả năng hoạt động; tránh gọi chain dependencies từ endpoint này.
- `/readyz` (readiness): trả lời nhanh, thể hiện app đã nạp config, initialized và còn khả năng phục vụ; có thể phụ thuộc vào một số điều kiện **thật sự ngăn nhận request**.
- `/startupz` hoặc startup probe tương đương: cho phép startup kéo dài có kiểm soát mà không bị liveness đánh chết sớm.
- SLI nghiệp vụ riêng: request success/latency, worker completion/lag, batch deadline; không bắt health endpoint xác nhận mọi nghiệp vụ.

Các đường dẫn trên là convention ví dụ, không phải bắt buộc của tất cả frameworks. Không đưa stack trace, credential hoặc dữ liệu nhạy cảm vào body health endpoint. Health thường nằm ở cổng app nhưng vẫn cần kiểm soát exposure theo runtime.

## 13. Vì sao readiness và liveness không nên dùng chung mọi dependency?

Giả sử `orders-api` cần database cho phần lớn request. Khi database mất kết nối:

- Nếu readiness phản ánh “không thể phục vụ request thiết yếu”, nó có thể chuyển sang not-ready để giảm traffic; nhưng nếu **mọi replica** cùng not-ready, người dùng vẫn không có nơi nhận request. Cần quan sát root cause, fallback và SLO.
- Nếu liveness phụ thuộc trực tiếp database, cả fleet có thể liên tục restart khi DB outage, làm tăng load khi DB phục hồi.
- Nếu app vẫn phục vụ các endpoint không cần DB, một readiness boolean toàn cục có thể quá thô. Cân nhắc routing/segmentation, degraded mode hoặc SLI theo route.

Nên định nghĩa **những điều kiện app tự kiểm soát** (event loop bị kẹt, deadlock, memory corruption, startup state) và **những dependency bên ngoài** (DB, broker, provider API). Liveness thường ưu tiên trường hợp restart thực sự có khả năng sửa lỗi, không phải mọi dependency unreachable.

### Các trạng thái nên phân biệt

| Trạng thái | Runtime có thể làm gì? | Đội ứng dụng cần làm gì? |
| --- | --- | --- |
| Not started | Chờ trong startup budget, restart nếu quá lâu | Chẩn đoán init/config/migration |
| Alive but not ready | Giữ process, ngừng route request mới | Điều tra dependency, config hoặc drain |
| Ready but degraded | Tiếp tục nhận một số request theo contract | Báo error budget và ứng xử fallback |
| Not alive | Restart theo policy có giới hạn | Phân tích crash loop/root cause |
| Business SLO violated | Cảnh báo theo SLI, không đồng nghĩa probe fail | Điều tra latency/error và user impact |

Đây là các **ngữ nghĩa vận hành**, không phải enum tự động của Kubernetes. Cần ánh xạ đúng vào provider và dashboard.

## 14. Implement health endpoints có chủ đích

Ví dụ pseudocode TypeScript cho một HTTP server:

~~~typescript
// Pseudocode: minh họa chuyển trạng thái, không phải thư viện production hoàn chỉnh.
let started = false;
let draining = false;

async function initialize() {
  await loadRequiredConfiguration();
  await initializeCriticalResources();
  started = true;
}

function getLiveness() {
  // Không ping toàn bộ dependency bên ngoài mỗi lần probe.
  return { statusCode: 200, body: "alive" };
}

function getReadiness() {
  if (!started || draining) {
    return { statusCode: 503, body: "not ready" };
  }
  if (!localCapacityAvailable()) {
    return { statusCode: 503, body: "temporarily unavailable" };
  }
  return { statusCode: 200, body: "ready" };
}
~~~

Trong ứng dụng thật phải đảm bảo handler health trả về nhanh, không bị middleware xác thực/logic nặng làm trễ trừ khi kiến trúc chủ đích yêu cầu. Việc kiểm tra `localCapacityAvailable()` cũng cần ngưỡng chống dao động (hysteresis) hoặc quan sát thích hợp để tránh liên tục bật/tắt readiness vì biến động nhỏ.

### Một quy tắc thiết kế hữu ích

**Probe phục vụ quyết định của runtime; telemetry phục vụ chẩn đoán và quản lý SLO.** Đừng dùng probe như cách thay toàn bộ monitoring. Một service readiness 200 nhưng xử lý sai dữ liệu vẫn là sự cố ứng dụng.

## 15. Kết thúc êm (graceful termination) là một phần của hợp đồng chạy

Graceful termination không có nghĩa “chờ vài giây rồi kill”. Đó là một **trình tự hợp tác** giữa controller, routing layer, ứng dụng và các hệ thống downstream để giảm lỗi khi deploy, scale down hoặc bảo trì.

### Vòng đời cho HTTP service

1. **Bắt đầu drain:** ứng dụng/controller ngừng nhận công việc mới; readiness chuyển thành không sẵn sàng.
2. **Tính đến propagation:** router, load balancer, endpoints và kết nối đã mở có thể chưa cập nhật đồng thời.
3. **Ngừng accept request mới:** listener hoặc server ở trạng thái shutdown đúng cách; cần xét keep-alive và long-lived connections.
4. **Hoàn tất in-flight:** trong deadline đã công bố, tiếp tục những request có thể hoàn tất an toàn.
5. **Đóng tài nguyên:** flush log/trace theo mức có thể, đóng DB pool, message producer và kết nối.
6. **Thoát có kiểm soát:** process trả exit status phù hợp; khi hết grace runtime có thể buộc kill.

~~~mermaid
sequenceDiagram
    participant C as Controller/Runtime
    participant R as Router/Endpoints
    participant A as HTTP Application
    participant Q as Downstream/Telemetry
    C->>A: Termination signal / drain request
    A->>A: draining=true
    A-->>R: Readiness becomes false
    Note over R,A: Propagation và request đến muộn có thể xảy ra
    A->>A: Stop accepting new requests
    A->>Q: Finish in-flight within deadline
    Q-->>A: Completion / timeout
    A->>Q: Flush telemetry & close connections
    A-->>C: Exit
~~~

**Một tính chất quan trọng:** nhận `SIGTERM` trên Kubernetes không đảm bảo ingress ngừng gửi request ngay lập tức. Controller/endpoints và network có độ trễ cập nhật; ứng dụng cần xử lý request đến trong giai đoạn chuyển tiếp (route/drain/connection policy) theo cách đã thử nghiệm.

### Thời gian grace là một ngân sách

Ví dụ chọn `terminationGracePeriodSeconds: 45` nghĩa là Kubernetes đặt một khoảng grace để các hành động termination diễn ra trước khi force kill. Nếu có `preStop` hook, thời gian hook **cũng tiêu thụ ngân sách grace**; không được nghĩ ứng dụng có 45 giây sau khi hook ngủ 15 giây.

## 16. Thiết kế ngân sách thời gian cho shutdown

Một cách tính khái niệm là:

~~~text
termination budget >= propagation allowance
                   + longest permitted in-flight completion
                   + resource/telemetry closing allowance
                   + safety margin
~~~

Đây không phải công thức tự động tạo đúng timeout. Nó giúp thảo luận các yếu tố cần thử nghiệm:

| Thành phần | Ví dụ câu hỏi |
| --- | --- |
| Routing propagation | Gateway/người gọi còn gửi request mới bao lâu? |
| Request deadline | Request dài nhất được hỗ trợ là bao nhiêu? |
| Dependency timeout | Khi DB/HTTP downstream bị chậm, handler có timeout hữu hạn không? |
| WebSocket/stream | Có cách drain hoặc yêu cầu reconnect không? |
| Worker message | Một task xử lý tối đa bao lâu, broker lease có thể gia hạn không? |
| Telemetry flush | Collector/log client cần bao lâu để flush? |
| Runtime force-stop | Cơ chế nào kill tiến trình khi quá grace? |

Không nên đặt grace rất dài chỉ để che những request không có timeout, vì deployment có thể mắc kẹt và dùng nhiều capacity. Ngược lại, grace quá ngắn có thể cắt một thao tác ghi và làm tăng retry. **Đặt từ contract request/task và kiểm tra bằng fault injection**.

### Pseudocode shutdown HTTP

~~~typescript
// Pseudocode: mỗi framework/runtime có API close và xử lý signal khác nhau.
let draining = false;
let shutdownStarted = false;

async function gracefulShutdown(signal: string) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  draining = true;                 // readiness chuyển thành 503

  try {
    await stopAcceptingConnections();
    await awaitInFlightRequests({ deadlineMs: 30000 });
    await closeDependencies({ deadlineMs: 8000 });
    await flushTelemetry({ deadlineMs: 3000 });
    markShutdownComplete(signal);
  } catch (error) {
    recordShutdownFailure(error);
    // Để process supervisor áp dụng chính sách thoát và deadline thực.
  } finally {
    exitProcessWithExplicitResult();
  }
}

registerSignalHandler("SIGTERM", () => gracefulShutdown("SIGTERM"));
registerSignalHandler("SIGINT", () => gracefulShutdown("SIGINT"));
~~~

Các hàm chỉ là **interface minh họa**, không có sẵn trong Node.js. Một triển khai thật phải hỗ trợ giới hạn thời gian tổng, không chờ promise vô hạn, và đảm bảo exit code phản ánh kết quả. Nếu process là PID 1 trong container, entrypoint/supervisor phải truyền signal tới ứng dụng; một shell wrapper không `exec` đúng cách có thể làm tín hiệu không đến chương trình.

## 17. Kết thúc êm cho worker: stop polling, drain và redelivery

Worker thường không có readiness HTTP gắn với gateway. Hợp đồng của nó cần diễn đạt **ngừng nhận nhiệm vụ mới, xử lý hoặc giao lại nhiệm vụ đang chạy và bảo toàn ngữ nghĩa của broker**.

### Một quy trình drain tham khảo

1. Khi nhận yêu cầu shutdown, đánh dấu instance `DRAINING` và ngừng poll/subscribe thêm message.
2. Xác định các message đang in-flight và deadline còn lại.
3. Cho message ngắn hoàn tất và **ack sau khi side effect được commit** theo nghiệp vụ.
4. Với nhiệm vụ không thể hoàn tất trong grace, dùng checkpoint hoặc nack/requeue/visibility expiry đúng semantics broker.
5. Đóng consumer, giải phóng partition/lease và flush telemetry.
6. Exit để orchestrator scale down hoặc thay version.

**Broker có thể redeliver sau crash hoặc sau khi lease hết hạn.** Vì vậy idempotency nghiệp vụ vẫn là yêu cầu, ngay cả khi worker dừng êm đúng cách.

### Những khác biệt phải đưa vào profile

| Kiểu worker | Hành vi shutdown cần chú ý |
| --- | --- |
| Queue với message ngắn | Bounded in-flight count, ack/nack và visibility timeout |
| Stream có partition/consumer group | Rebalance, commit offsets, xử lý một partition theo đúng thứ tự |
| Task dài có checkpoint | Lưu progress bền vững, resume/retry và lease renewal |
| Worker có side effect ngoài DB | Outbox, idempotency key, reconciliation khi kết quả không chắc chắn |
| Worker dùng external API rate limit | Giảm concurrency trước khi shutdown và không burst retry |

Không dùng một default `terminationGracePeriodSeconds: 15` cho worker xử lý giao dịch tối đa 2 phút mà chưa thiết kế checkpoint/requeue. Cũng không yêu cầu mọi worker đợi vô hạn chỉ vì một message bị kẹt.

## 18. Scheduled job: giới hạn thực thi và hủy một run an toàn

Scheduled job không cần liveness/readiness như API luôn chạy. Nó cần **run identity, timeout, retry, kết quả thành công/thất bại, lịch và deadline nghiệp vụ**.

### Defaults đáng công bố

- Run có **active deadline** hoặc timeout hữu hạn theo profile.
- Retry có số lần giới hạn và backoff, không khởi động lại vô hạn.
- Concurrency có chính sách rõ: allow, forbid hoặc replace nếu scheduler hỗ trợ.
- Lịch có timezone, quy tắc missed runs, deadline và business period key.
- Việc chạy lại cùng một kỳ phải không tạo kết quả nghiệp vụ trùng.
- Run cũ có logs/results được giữ trong thời gian phù hợp, còn tài nguyên tạm được dọn.
- Hủy run đang thực thi phải theo chính sách dữ liệu/side effect, không chỉ kill container.

Ví dụ, một job `daily-reconciliation` đã ghi một nửa kết quả rồi bị terminate. Nếu job restart từ đầu mà không có checkpoint hoặc cơ chế ghi kết quả idempotent, có thể xuất dữ liệu đối soát trùng. Việc runtime tự restart chỉ giải quyết **tiến trình**; correctness vẫn thuộc ứng dụng.

### Không tạo “healthy” giả cho cron

Khi chưa đến giờ chạy, không có pod active có thể hoàn toàn bình thường. Thay vì liveness probe, catalog/monitoring nên hiển thị `lastSuccessfulBusinessPeriod`, `nextScheduledTime`, `lastRunStatus`, `deadlineMissed` và `runDuration`. Một cron schedule được đăng ký **không chứng minh** run đầu đã thành công.

## 19. Mẫu đóng gói Kubernetes Deployment với tài nguyên, health và lifecycle

Ví dụ dưới đây dành cho một HTTP service có image digest được phê duyệt. Giá trị số và endpoint **chỉ để minh họa cấu trúc**, không phải lựa chọn phù hợp mọi workload.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: checkout-dev
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

### Đọc đúng tác dụng của manifest

- `replicas: 2` và `maxUnavailable: 0` chỉ là ý định rollout; controller vẫn cần capacity, image khả dụng, readiness đúng và giới hạn của provider. Không bảo đảm “zero downtime” tuyệt đối.
- `startupProbe` giả định app có endpoint `/startupz`, không nên thêm vào template nếu app không cung cấp.
- `readinessProbe` ảnh hưởng quyết định đưa pod vào endpoint sẵn sàng, không thay auth/network policy.
- `livenessProbe` restart khi app liên tục fail, có thể làm xấu sự cố nếu probe sai.
- `terminationGracePeriodSeconds` cần khớp shutdown handler thật.
- CPU limit được bỏ trong ví dụ; phải đối chiếu policy tổ chức trước khi áp dụng.
- Không có `Service`, Gateway, secret, service account, NetworkPolicy, PodDisruptionBudget hoặc autoscaler ở đoạn này. Chúng phải được cung cấp ở những manifest/lớp policy phù hợp.

**Không sao chép trực tiếp vào production.** Cần image digest thật, runtime identity, quota, security context tương thích image, health handlers, network và tests theo golden path.

## 20. HPA, rollout và disruption phải đồng bộ với resource defaults

Một profile API có thể cung cấp autoscaling và rolling update, nhưng phải tránh xung đột giữa các controller hoặc giả định sai về tài nguyên.

### Ví dụ HPA tham khảo

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: checkout-dev
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

Trong cơ chế HPA sử dụng **CPU utilization**, mức sử dụng được đối chiếu với **CPU request** của container/pod theo semantics controller. Đặt request sai có thể làm HPA scale sai; metric server phải có dữ liệu. Vì vậy không thể chọn CPU request và ngưỡng HPA độc lập mà không đo hiệu năng thật.

### Tác động khi nhiều lớp cùng điều chỉnh replicas

Nếu GitOps liên tục ghi `replicas: 2` trong khi HPA đang quản lý scale, có thể phát sinh xung đột desired state tùy cách GitOps/controller được cấu hình. Golden path phải xác định **ai sở hữu field replicas** khi autoscaling bật, và quản lý drift đúng cách.

### PDB, capacity và rollout

Một PDB có thể hỗ trợ giới hạn voluntary evictions nhưng không bảo đảm capacity sẵn sàng để rollout. Profile nên có topology/capacity policy phù hợp, đặc biệt khi `maxSurge: 1` yêu cầu khả năng tạo thêm pod. Nếu một cluster không đủ quota, rollout có thể kẹt dù manifests hợp lệ.

## 21. Đóng gói trong VM và managed runtime: giữ ý nghĩa, không ép cú pháp

Những nguyên tắc resource, network, health và shutdown áp dụng cả khi không dùng Kubernetes, nhưng **cơ chế cụ thể khác nhau**.

| Khía cạnh | Container orchestrator | VM | Managed container/application runtime |
| --- | --- | --- | --- |
| Resource | Requests/limits, replicas, quota | VM size, CPU/RAM/disk, process limits, scale group | Instance size/concurrency/scale/quota của provider |
| Network | Service, Gateway, NetworkPolicy/CNI | Firewall/security group, host firewall, proxy/LB | Private ingress/egress connector, provider IAM |
| Health | Startup/readiness/liveness + SLI | Process supervisor, LB health, agent, synthetic tests | Provider health/readiness/route theo capability |
| Shutdown | Signals, grace, lifecycle hooks | Service manager, stop scripts, reboot/drain | Provider termination events, timeouts và retry |
| State | PV/data service, workload identity | Local/data disks, guest OS patches | Ephemeral storage/managed data contracts |
| Observability | Collector/sidecar/metrics | VM agent + application metrics | Native logs/metrics + app telemetry |

### VM cụ thể cần gì?

Trên VM, process supervisor (ví dụ systemd trong Linux phù hợp) cần restart policy và stop timeout; load balancer phải biết khi nào instance rời rotation; OS patching/reboot cần drain và backup. Một cấu hình VM “SSH được” không chứng minh runtime contract đã đạt.

### Managed runtime cụ thể cần gì?

Cần xác minh provider có hỗ trợ health endpoint, graceful termination signal, request timeout, concurrency limits, private egress, workload identity, scaling và deadline cần thiết hay không. Không giả định mọi managed runtime truyền `SIGTERM` giống Kubernetes hoặc luôn cho 45 giây grace.

**Một profile trung lập provider nên lưu yêu cầu semantic, sau đó adapter từng provider thực thi hoặc từ chối nếu không đáp ứng.** Không nên âm thầm bỏ qua một trường không hỗ trợ trong production.

## 22. Thiết kế schema profile và precedence trong self-service API

Ví dụ schema do tổ chức tự định nghĩa:

~~~yaml
# runtime-profile.yaml - ví dụ nội bộ, không phải Kubernetes CRD có sẵn
apiVersion: idp.example/v1
kind: RuntimeProfile
metadata:
  id: http-standard
  version: 3.1.0
  ownerRef: group:default/platform-team
spec:
  workloadKinds: [onlineService]
  supportedEnvironments: [dev, staging, production]
  resources:
    cpuRequestDefault: 250m
    memoryRequestDefault: 256Mi
    memoryLimitDefault: 768Mi
    overrides:
      cpuRequest:
        min: 100m
        max: 2000m
      memoryLimit:
        min: 256Mi
        max: 4Gi
  networking:
    exposureDefault: internal
    allowedExposure: [none, internal]
    egressPolicyRef: standard-approved-dependencies
  health:
    startupPathDefault: /startupz
    readinessPathDefault: /readyz
    livenessPathDefault: /healthz
  lifecycle:
    terminationGraceSecondsDefault: 45
    terminationGraceSecondsRange: [15, 180]
  observability:
    telemetryProfile: standard-http
~~~

Các con số, profile ID và trường YAML chỉ là **ví dụ thiết kế**. Một schema thật phải định nghĩa cách parse đơn vị resource, validation đối với runtime/provider, precedence cho từng môi trường và tương thích phiên bản.

### Input từ developer

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  kind: onlineService
  environment: dev
  profileRef: http-standard@3.1.0
  artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
  app:
    port: 8080
    readinessPath: /readyz
  overrides:
    resources:
      memoryLimit: 1Gi
    lifecycle:
      terminationGraceSeconds: 60
~~~

API phải xác thực caller có quyền deploy cho owner, profile hỗ trợ workload và environment, override đúng range, image provenance hợp lệ và policy cho phép. Nếu team đòi public exposure nhưng profile chỉ cho `internal`, backend phải trả quyết định **deny kèm cách xin quyền** hoặc yêu cầu profile khác, không tự sửa field sau lưng người dùng.

### Kế thừa và thứ tự áp dụng

Nên công bố rõ thứ tự: **profile defaults → workload intent được phép → environment adjustments đã duyệt → policy constraints**. Policy có thể bác bỏ request, còn resolver phải xuất danh sách giá trị cuối và nguồn gốc của chúng. Cần tránh nhiều template cùng ghi cùng field mà không có ownership contract.

## 23. Preview và output contract: làm mặc định trở nên dễ hiểu

Một developer không nên phải đọc 500 dòng manifest để biết API sẽ có quyền gì, dùng CPU bao nhiêu hoặc lúc shutdown có cắt request đang xử lý không.

### Preview nên trả về

| Nhóm | Ví dụ | Điều cần giải thích |
| --- | --- | --- |
| Resource | CPU request, memory limit, replicas/HPA | Giá trị default hay override, quota/cost |
| Network | Exposure internal, ingress source, egress bindings | Ai có thể gọi service và service gọi được ai |
| Health | Startup/readiness/liveness contract | Endpoint, ngưỡng, tác động khi fail |
| Lifecycle | Grace period, drain strategy, request deadline | Điều gì xảy ra khi deploy/scale down |
| Identity | Workload identity và secret references | Quyền nào được cấp, không hiển thị secret value |
| Deployment | Artifact digest, rollout strategy | Có canary/rollback hoặc approval không |
| Verification | Smoke test, SLI, provider readback | Khi nào được công bố READY |

Một JSON phản hồi minh họa:

~~~json
{
  "operationId": "op-runtime-320",
  "workloadRef": "component:default/orders-api",
  "profile": {"id": "http-standard", "version": "3.1.0"},
  "resolved": {
    "cpuRequest": {"value": "250m", "origin": "profile-default"},
    "memoryLimit": {"value": "1Gi", "origin": "validated-override"},
    "exposure": {"value": "internal", "origin": "policy-approved"},
    "terminationGraceSeconds": {"value": 60, "origin": "validated-override"}
  },
  "status": "VALIDATED"
}
~~~

Đây không phải response thực của một API đã xây. `VALIDATED` **không có nghĩa** pod đã chạy. Phải có trạng thái operation sau đó như `PROVISIONING`, `CONFIGURED`, `RUNTIME_VERIFIED`, `READY` hoặc `PARTIAL_FAILURE` theo output contract.

### Phân biệt source, desired và observed

Khi Git có memory limit mới 1 GiB nhưng cluster vẫn chạy bản cấu hình 768 MiB, portal phải hiển thị sự khác biệt. Một runtime package được version hóa phải gắn **source revision, profile version, generated plan version và observed deployment revision** để điều tra drift.

## 24. Kiểm thử defaults ở bốn tầng

Kiểm tra YAML hợp lệ không đủ chứng minh service sẽ phục vụ an toàn. Runtime defaults cần kiểm thử ở **schema, render, provider và hành vi ứng dụng**.

| Tầng | Kiểm thử | Bằng chứng |
| --- | --- | --- |
| **Schema/profile** | Kiểu dữ liệu, unit, range, kind/environment, override | Input sai bị từ chối rõ |
| **Template/render** | Sinh manifest từ fixtures, giữ đúng owner/identity, secret refs | Manifest parse được, không còn placeholder bất hợp lệ |
| **Policy/provider** | Quota, admission, NetworkPolicy, auth, desired/observed revision | Resource thực được tạo hoặc bị deny đúng |
| **Behavior/chaos** | Request draining, OOM/CPU pressure, queue requeue, cron deadline | Log/metric/trace và kết quả nghiệp vụ có kiểm chứng |

### Ma trận test bắt buộc

| Tình huống | Kỳ vọng |
| --- | --- |
| Default profile API được render | CPU/memory, private ingress, probes, grace đúng output contract |
| Override memory trong giới hạn | Chấp nhận và ghi nguồn gốc giá trị |
| Override vượt policy | Từ chối, không âm thầm cắt giảm |
| Deployment thiếu image digest đã duyệt | Chặn theo artifact policy |
| Ingress public không được duyệt | Chặn ở API/provider, không chỉ cảnh báo CI |
| NetworkPolicy ingress đúng selector | Request từ nguồn cho phép chạy, nguồn khác bị chặn trong môi trường test |
| Egress default deny | DNS và platform dependencies còn hoạt động nhờ allow rules đúng |
| Readiness fail | Pod không nhận traffic mới theo cơ chế route đang dùng |
| Liveness fail liên tục | Restart theo policy; không gây crash loop vì dependency outage tạm |
| Startup chậm nhưng hợp lệ | Không bị liveness restart trước startup budget |
| Terminate giữa HTTP request | Drain, request đang xử lý được bảo vệ trong deadline |
| Terminate worker sau side effect, trước ack | Redelivery không tạo business effect trùng |
| Job quá deadline | Đánh dấu run fail/timeout và hỗ trợ retry có kiểm soát |
| CPU throttling mạnh | Metric/cảnh báo giúp đánh giá profile, không bỏ lọt SLO |
| OOMKilled | Phát hiện nguyên nhân, rollback/tune không chấp nhận retry vô hạn |
| Multi-tenant quota đầy | Từ chối hoặc chờ có trạng thái, không phá tenant khác |
| Profile version bị thu hồi | Không nhận deployment mới theo policy, consumers được inventory |
| Provider không hỗ trợ field | Từ chối hoặc yêu cầu assessment, không giả vờ đã áp dụng |

Các bài kiểm tra mạng/quota cần chạy trong **sandbox tenant** hoặc environment thử nghiệm có policy thật. Không nên làm fault injection phá hủy trên production chỉ để chứng minh template đúng.

## 25. BDD: health, graceful shutdown và bảo vệ tài nguyên

### Tình huống HTTP termination

~~~text
Given: orders-api đang phục vụ request HTTP dài trong phạm vi deadline
And:   service có readiness/liveness cùng graceful handler
When:  controller bắt đầu terminate instance trong rolling update
Then:  instance ngừng nhận công việc mới sau thời gian propagation phù hợp
And:   những request đã nhận được hoàn tất hoặc kết thúc an toàn theo contract
And:   process thoát trước khi runtime force-kill trong điều kiện thử nghiệm
And:   metrics ghi drain duration, interrupted requests và revision mới
~~~

### Tình huống worker bị dừng

~~~text
Given: payment-events-worker xử lý message E, business key K
When:  worker nhận yêu cầu shutdown sau khi side effect commit
And:   connection bị đóng trước khi ack được xác nhận
Then:  broker có thể giao lại E theo semantics thực tế
And:   handler xử lý E idempotent, không tạo side effect trùng với K
And:   thông tin retry/lag được quan sát và worker không poll message mới
~~~

### Tình huống resource quota

~~~text
Given: workload intent chọn http-standard và owner team-checkout
And:   team còn một phần quota trong môi trường dev
When:  request muốn 10Gi memory vượt phạm vi profile
Then:  self-service API từ chối hoặc đề xuất profile/approval khác
And:   không cấp tài nguyên ngoài quyền
And:   phản hồi giải thích range, policy và cách xử lý hợp lệ
~~~

**Các tình huống này có giá trị khi gắn vào hệ thống test tự động và provider integration**, không chỉ tồn tại ở dạng tài liệu.

## 26. Vận hành profile theo vòng đời sản phẩm nền tảng

Runtime defaults sẽ cần thay đổi: security policy mới, CNI mới, dependency health thay đổi, một loại workload tăng peak memory hoặc developer báo startup budget quá ngắn. Nên quản lý profile như sản phẩm có phiên bản.

### Một vòng phát hành profile

1. **Thu thập tín hiệu:** OOM, startup failures, CPU throttling, networking denials, drain errors và feedback từ developer.
2. **Thiết kế thay đổi:** nêu vấn đề, nhóm workload, phạm vi mặc định bị ảnh hưởng và guardrails.
3. **Version release:** xác định thay đổi tương thích hoặc breaking, support window và migration.
4. **Kiểm tra fixtures:** API/worker/job, environment, overrides trong/ngoài range, provider capabilities.
5. **Sandbox load/failure test:** kiểm tra cả false positives và tác động chi phí.
6. **Canary:** triển khai profile ở một nhóm có owner đồng ý, theo dõi restart/latency/lag và rollback.
7. **Publish:** changelog, contract, hướng dẫn migration, owner và support route.
8. **Inventory consumers:** phân biệt workload mới chọn profile mới với workload hiện tại đang dùng bản cũ.
9. **Measure & refine:** so lỗi, time-to-ready, incident, support tickets và SLO trước/sau.

**Nâng template nguồn không tự cập nhật mọi workload đang chạy.** Repository đã sinh, manifest đã được merge, image digest và runtime deployment có các vòng đời riêng. Nếu profile cũ chứa sai lầm nghiêm trọng, cần chiến dịch migration/backport có owner và bằng chứng runtime đã áp bản sửa.

### Không thay đổi default âm thầm

Nếu một profile `http-standard@3.1.0` được gắn với workoad hiện hành, đổi memory limit ngay dưới cùng version có thể làm lịch sử audit mất ý nghĩa. Nên dùng version bất biến hoặc revision rõ và chính sách tự nâng đã được phê duyệt; cho developer biết khi có bản mới và cần PR/reconcile theo đường phù hợp.

## 27. Trách nhiệm platform và application team

| Hạng mục | Platform Team | Service Owner | Security/Policy | SRE/vận hành (nếu có) |
| --- | --- | --- | --- | --- |
| Thiết kế defaults/profile | Chủ trì, vận hành và đo lường | Góp yêu cầu và test workload | Review các guardrail | Tư vấn SLO/incident |
| Quota/resource enforcement | Thiết lập cơ chế và limit chính sách | Chọn profile, tối ưu app | Phê duyệt ngoại lệ | Capacity planning |
| Ingress/egress controls | Cung cấp network policy/gateway | Khai báo dependencies hợp lệ | Quy định data/security exposure | Vận hành network |
| Health handlers | Công bố contract/test | Implement và bảo trì endpoint/logic | Tư vấn data exposure | Monitor và runbook |
| Graceful shutdown | Runtime grace, routing/drain capability | Implement signal/drain/ack/idempotency | Review nếu có dữ liệu nhạy cảm | Triển khai an toàn |
| Profile upgrade | Release, migration tool, inventory | Review/merge/deploy workload | Quyết định policy bắt buộc | Theo dõi canary/rollback |
| Sự cố thiếu capacity | Điều tra quota/node/provider | Điều tra usage, concurrency, memory leak | Tham vấn | Incident coordination |
| Sự cố request bị cắt | Xem LB, controller, grace mechanism | Xem handler/request deadline | I | Điều phối phục hồi |

Bảng là **mô hình phân công tham khảo**. Trong tổ chức nhỏ, nhiều vai trò có thể thuộc cùng nhóm, nhưng mỗi sự cố cần có owner quyết định cuối và đường escalation. Không thể quy mọi lỗi runtime cho platform nếu ứng dụng không bắt `SIGTERM` hoặc ack message trước khi commit.

## 28. Đo hiệu quả defaults và trải nghiệm lập trình viên

Một IDP nên đo hiệu quả ở hai góc: **an toàn/vận hành** và **developer experience**.

| Chỉ số | Phạm vi | Diễn giải |
| --- | --- | --- |
| First deployment success rate | Template/profile version | Mặc định tạo ra workload chạy được ngay không? |
| Time to first ready/service run | Theo workload kind | Thời gian đến kết quả có nghĩa cho developer |
| Startup probe failures | Theo runtime/profile | Startup budget hoặc app initialization có sai? |
| OOM/restart rate | Theo profile và environment | Memory default hoặc app behavior cần chỉnh? |
| CPU throttling + latency | Theo workload | Limit/request có phù hợp tải không? |
| Network deny/error rate | Theo policy rule | Default egress/ingress có ngăn dependency hợp lệ? |
| Graceful termination success | Deploy/scale-down | Có request/task bị gián đoạn ngoài contract? |
| Worker redelivery/DLQ | Worker workloads | Draining, idempotency và broker semantics có đạt? |
| Job deadline miss rate | Scheduled jobs | Timeout/concurrency/resource profile có đủ? |
| Override adoption/denial | Theo field và team | Defaults có thực tế hay buộc user xin ngoại lệ? |
| Cost per successful workload | Theo profile, môi trường | Mặc định có sử dụng tài nguyên hiệu quả? |
| Support tickets per deployment | DX | Developer có hiểu và tự khắc phục được vấn đề? |

Đừng gắn request ID, user email, resource ID ngẫu nhiên hoặc secret vào **metric labels**. Dùng ID có cardinality kiểm soát (profile ID/version, workload kind, environment, reason code) và liên kết chi tiết qua logs/traces có phân quyền.

### Dùng metric để quyết định thay đổi, không chỉ lập dashboard

Nếu 70% workload dùng `http-standard` đều override memory cao hơn, có thể default hiện tại không phù hợp hoặc profile cần phân tầng. Nhưng trước khi tăng đồng loạt, hãy xem có memory leak, sidecar overhead hoặc những ứng dụng không thuộc đối tượng ban đầu.

Nếu tỉ lệ termination failures tăng sau rollout nhưng không có OOM, hãy kiểm tra shutdown handler, grace budget, gateway propagation và connection draining. Tăng grace vô hạn không phải lời giải.

## 29. Tình huống tổng hợp: đóng gói defaults cho Checkout

**Bối cảnh:** đội Checkout triển khai `orders-api` và `payment-events-worker`, đồng thời đội Finance dùng `daily-reconciliation`. Đội platform muốn developer chỉ cần chọn loại workload và một profile, nhưng vẫn giữ mạng an toàn và hành vi dừng đúng.

### A. `orders-api` – HTTP service

**Ý định:** API nội bộ, image digest đã duyệt, port 8080, hỗ trợ request có deadline hữu hạn.

**Mặc định trong profile (minh họa):** private exposure, CPU/memory request theo profile, 2 replicas khi môi trường yêu cầu, readiness/liveness/startup probes, termination grace có thể điều chỉnh, observability và identity least privilege.

**Chứng cứ bàn giao:** image digest đúng observed revision; request smoke xanh; route từ nguồn cho phép hoạt động, nguồn ngoài scope bị chặn; startup và drain test đạt; dashboard có latency/error và termination signals.

**Đường ngoại lệ:** nếu một endpoint streaming giữ kết nối dài, developer có thể yêu cầu grace/traffic policy khác kèm load test và review.

### B. `payment-events-worker` – queue consumer

**Ý định:** đọc `checkout-payment-events` từ binding được duyệt, xử lý tối đa số message concurrent đã thống nhất; at-least-once delivery, idempotency theo business event.

**Mặc định:** không public ingress, network egress chỉ tới broker/downstream/telemetry, retry hữu hạn và DLQ, worker scaling có max concurrency, shutdown ngừng polling trước khi drain, metrics lag/oldest age/retries.

**Chứng cứ bàn giao:** quyền queue chính xác; test commit-then-crash cho redelivery không nhân đôi business result; scale down không tiếp tục poll; alert DLQ có owner.

**Đường ngoại lệ:** task dài hơn grace cần checkpoint/lease renewal hoặc cơ chế worker orchestration phù hợp, không chỉ tăng timeouts.

### C. `daily-reconciliation` – scheduled job

**Ý định:** xử lý business period mỗi ngày theo UTC, không chạy chồng kỳ theo policy và có deadline.

**Mặc định:** run timeout hữu hạn, bounded retry, job identity riêng, không inbound traffic, egress được duyệt, ephemeral scratch space và durable output storage, telemetry cho last success và missed runs.

**Chứng cứ bàn giao:** schedule được đăng ký đúng timezone; test run qua dữ liệu sandbox, logical period key được giữ khi retry; job quá hạn được báo, không có duplicate result.

### D. Mô hình self-service gắn với catalog

Portal hiển thị **profile version, resolved resource values, exposure, các dependency được phép, health/shutdown contract và chi phí sơ bộ**. Sau khi deploy, catalog liên kết owner, artifact digest, desired/observed revision, logs/metrics, runbook và support route.

**Nếu một bước provisioning thất bại**, API giữ operation/resource IDs, cho retry/reconciliation đúng scope. Không xóa workload/dữ liệu đã được tiếp quản chỉ vì catalog đăng ký lỗi; phân biệt cleanup trước handoff với decommission sau handoff.

## 30. Checklist nghiệm thu một gói runtime defaults

### Thiết kế profile

- [ ] Profile có ID, owner, version, workload kind, môi trường hỗ trợ và changelog.
- [ ] Default, override và guardrail được phân biệt; schema/range và precedence rõ.
- [ ] CPU/memory được quyết định bằng giả định đo tải, không chép một số cho mọi workload.
- [ ] Quota, replicas, scaling, placement và disruption được xét cùng nhau.
- [ ] Storage tạm và persistent data có vòng đời/ownership khác nhau.

### Mạng và bảo mật

- [ ] Exposure mặc định private hoặc none phù hợp workload; public yêu cầu policy.
- [ ] Ingress/egress được khai báo theo dependency và scope, có test thực sự.
- [ ] DNS, TLS, telemetry và provider dependencies được đưa vào mô hình egress.
- [ ] Workload identity, secrets, image provenance và permission limits được enforce tại điểm thực thi.
- [ ] NetworkPolicy/managed network features được kiểm chứng theo provider/CNI, không chỉ validate YAML.

### Sức khỏe và kết thúc êm

- [ ] Startup, readiness, liveness có vai trò riêng; không dùng liveness để thay business SLO.
- [ ] Health handlers có timeout, phản hồi nhanh và không tiết lộ dữ liệu nhạy cảm.
- [ ] HTTP service có drain, stop-accept, in-flight deadline và telemetry flush hợp lý.
- [ ] Worker có stop polling, ack/requeue đúng broker semantics, idempotency và bounded retries.
- [ ] Scheduled job có timeout, concurrency policy, business period key và báo missed deadline.
- [ ] Termination grace phù hợp thời gian thực tế, kể cả preStop/propagation; đã thử fault injection.

### Tích hợp và vận hành

- [ ] Self-service API trả preview dễ giải thích và từ chối override không hợp lệ.
- [ ] Deployment có artifact digest, profile version, policy decision và provider readback.
- [ ] Catalog phân biệt desired/observed, có owner và support route.
- [ ] CI, integration/sandbox và rollout canary đã kiểm tra hành vi chứ không chỉ cú pháp.
- [ ] Có metrics OOM, throttling, network denial, readiness, drain, lag/DLQ và job deadlines.
- [ ] Nâng profile có support window, inventory consumers và migration plan.
- [ ] Ngoại lệ có người duyệt, reason, scope, hạn review và compensating control.

**Kết luận:** đóng gói mặc định về tài nguyên, mạng, sức khỏe và kết thúc êm là cách biến runtime infrastructure thành **một năng lực tự phục vụ có hợp đồng**. Các default giúp lập trình viên bắt đầu nhanh; guardrail bảo vệ môi trường dùng chung; health và shutdown đảm bảo ứng dụng phối hợp được với runtime; telemetry và kiểm thử cho phép điều chỉnh từ bằng chứng. Khi được quản lý theo version và gắn với project templates, self-service API cùng service catalog, gói mặc định giúp IDP mở rộng các golden paths mà không đánh mất quyền chủ động hoặc độ tin cậy của từng đội ứng dụng.
