# Cung cấp lựa chọn mở rộng và giới hạn năng lực theo môi trường

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng thực thi (runtime platform) cung cấp nơi ứng dụng chạy cùng các năng lực như compute, network, storage, identity, autoscaling và observability. Các nhóm phát triển cần có lựa chọn đủ linh hoạt cho loại workload của mình, trong khi tổ chức vẫn phải kiểm soát năng lực, chi phí, độ an toàn và mức ảnh hưởng giữa các môi trường.

Một runtime platform tốt không cung cấp mọi quyền ở mọi môi trường. Nó công bố những profile và extension được hỗ trợ, đặt giới hạn tài nguyên phù hợp với mục đích của development, test, staging và production, đồng thời cho biết điều kiện để yêu cầu thêm năng lực. Người dùng có thể chọn cấu hình phù hợp trong phạm vi đã được kiểm chứng; các nhu cầu đặc biệt đi qua quy trình mở rộng hoặc exception có owner và audit.

## 1. Năng lực runtime và lựa chọn mở rộng

Năng lực runtime (runtime capability) là khả năng mà nền tảng có thể cung cấp cho workload. Tùy kiến trúc, các năng lực có thể gồm:

- **Compute:** CPU, memory, GPU, accelerator, kiến trúc CPU và loại node.
- **Scheduling:** placement, affinity/anti-affinity, priority, topology spread và workload isolation.
- **Scaling:** số replica, autoscaling theo CPU/memory hoặc tín hiệu ứng dụng, scale-to-zero và giới hạn concurrency.
- **Network:** ingress, egress, private endpoint, service discovery, DNS, service mesh và network policy.
- **Storage:** ephemeral disk, persistent volume, storage class, snapshot và backup integration.
- **Identity:** service account, workload identity, role binding và quyền truy cập secret.
- **Runtime security:** non-root, seccomp, capabilities, sandboxing, admission policy và image verification.
- **Observability:** log, metrics, tracing, profiling và runtime diagnostics.
- **Delivery:** rolling update, canary, blue/green, job execution và rollback.
- **Specialized workload:** batch, event consumer, stateful service, GPU inference hoặc tác vụ có yêu cầu phần cứng riêng.

Không phải mọi môi trường hoặc cluster đều có tất cả các năng lực này. IDP cần mô tả capability theo ngữ cảnh, bao gồm môi trường, vùng, cluster, profile, loại workload và policy áp dụng. Việc một nền tảng có GPU ở một cluster không có nghĩa mọi team đều được dùng GPU trong production.

### Profile là lựa chọn được hỗ trợ

Thay vì yêu cầu người dùng tự ghép hàng chục tham số hạ tầng, IDP có thể cung cấp profile có ý nghĩa rõ ràng, ví dụ:

- `small-web`: API hoặc web service tải thấp.
- `standard-service`: service thông thường với mức tài nguyên và quan sát mặc định.
- `memory-intensive`: workload cần nhiều memory hơn mức chuẩn.
- `cpu-intensive`: xử lý tính toán cần nhiều CPU.
- `gpu-inference`: workload inference có yêu cầu GPU và runtime tương thích.
- `batch-worker`: tác vụ chạy theo lô, có thể dùng quota và lịch chạy riêng.
- `stateful-service`: workload cần persistent storage và chính sách backup phù hợp.

Tên profile chỉ là nhãn dễ hiểu. Mỗi profile cần có cấu hình cụ thể, giới hạn, môi trường được phép dùng, owner, version và điều kiện hỗ trợ. Không nên để tên `large` hoặc `high-performance` mà không giải thích tài nguyên và hành vi đi kèm.

## 2. Giới hạn năng lực theo môi trường

Môi trường khác nhau có mục đích và mức rủi ro khác nhau. Vì vậy, cùng một workload có thể được cấp các profile và giới hạn khác nhau ở development, test, staging và production.

| Môi trường | Mục tiêu | Lựa chọn thường cung cấp | Giới hạn thường áp dụng |
|---|---|---|---|
| Development | Phản hồi nhanh, thử nghiệm và debug | Shared namespace, profile nhỏ/vừa, local hoặc sandbox dependency, preview environment | Quota theo team, TTL cho tài nguyên tạm, giới hạn ingress/egress và chi phí |
| Test / QA | Kiểm thử lặp lại và tích hợp | Profile ổn định, dữ liệu test, service dependency có thể reset | Giới hạn concurrency, quota dataset, thời gian chạy test và tài nguyên theo suite |
| Staging | Kiểm chứng gần production | Runtime, network và delivery profile tương đồng production; khả năng scale kiểm thử | Quy trình thay đổi, quota staging, giới hạn dữ liệu và quyền truy cập |
| Pre-production | Rehearsal, migration hoặc performance test cuối | Profile chuyên biệt, capacity gần production khi cần | Booking capacity, cửa sổ sử dụng, approval và cleanup sau kiểm thử |
| Production | Phục vụ workload thật | Profile đã được chứng nhận, HA, autoscaling, storage/backup và observability | Quota được quản trị, admission policy, change control và giới hạn chi phí/rủi ro |

Không phải tổ chức nào cũng cần pre-production riêng. Nếu staging đã đáp ứng các mục tiêu rehearsal và kiểm thử hiệu năng, thêm một môi trường có thể làm tăng chi phí mà không cải thiện chất lượng. Ngược lại, performance test có thể cần capacity riêng để không ảnh hưởng workload staging đang được nhiều team sử dụng.

### Giới hạn không chỉ là số CPU và memory

Năng lực của một môi trường còn bị giới hạn bởi:

- Số pod, namespace, job và replica.
- Persistent volume, dung lượng storage và IOPS.
- IP address, load balancer và ingress rule.
- Network bandwidth, egress và connection count.
- Số lượng database, queue, topic và service account.
- API rate limit, concurrency và giới hạn provider.
- Số lượng GPU, loại accelerator và thời gian chiếm dụng.
- Thời gian sống của tài nguyên và số môi trường tạm đang tồn tại.

Một quota chỉ giới hạn CPU có thể không ngăn được việc tạo quá nhiều load balancer hoặc database. IDP nên có quota theo từng loại tài nguyên và tổng mức tiêu thụ, phù hợp với cách tính chi phí và giới hạn thực tế của provider.

## 3. Phân biệt request, limit, quota và capacity

Các khái niệm này liên quan nhưng không thay thế cho nhau:

- **Resource request:** lượng tài nguyên workload khai báo cần để scheduler placement, ví dụ CPU và memory tối thiểu.
- **Resource limit:** ngưỡng sử dụng tối đa được runtime enforce cho container hoặc workload.
- **Quota:** ngân sách hoặc giới hạn tổng thể cho một phạm vi như namespace, team, project hoặc account.
- **Capacity:** năng lực thực tế hiện có của cluster, node pool, region hoặc provider tại thời điểm yêu cầu.
- **Budget:** giới hạn chi phí được tổ chức hoặc team đặt ra trong một chu kỳ.

Ví dụ, một namespace có quota tổng 20 CPU nhưng cluster hiện chỉ còn 3 CPU khả dụng. Yêu cầu mới có request 4 CPU có thể nằm chờ dù quota của namespace chưa hết. Ngược lại, cluster còn nhiều CPU nhưng team đã dùng hết quota thì yêu cầu vẫn phải bị từ chối hoặc chờ điều chỉnh quota.

### Resource request và limit trong Kubernetes

Với container, request thường được scheduler dùng để quyết định placement; limit giới hạn mức sử dụng được phép. Cách xử lý CPU và memory khác nhau: CPU có thể bị throttling khi vượt limit, trong khi memory vượt limit có thể khiến container bị terminate do OOM. Cấu hình cần dựa trên profile workload và được quan sát để tránh request quá cao gây lãng phí hoặc limit quá thấp gây lỗi.

Ví dụ minh họa:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "2Gi"
```

Đây là cấu hình ví dụ, không phải giá trị phù hợp cho mọi service. Profile cần dựa trên dữ liệu sử dụng, SLO và giới hạn môi trường. Một workload cần memory ổn định hoặc latency thấp có thể cần cách đặt request/limit khác một worker xử lý theo lô.

### Quota theo phạm vi

Quota có thể được áp dụng ở nhiều lớp:

| Phạm vi | Ví dụ giới hạn |
|---|---|
| Người dùng | Số workspace hoặc preview environment đang hoạt động |
| Team | Tổng CPU/memory, số database hoặc ngân sách tháng |
| Namespace | Pod count, requests/limits, PVC và storage |
| Cluster / node pool | Tổng workload, GPU, node và capacity dự phòng |
| Cloud account / project | VM, IP, load balancer, database và API rate limit |
| Môi trường | Giới hạn riêng cho dev, test, staging hoặc production |

Khi nhiều lớp quota cùng áp dụng, thông báo lỗi cần chỉ rõ giới hạn nào đã bị chạm tới. Chỉ trả “quota exceeded” khiến người dùng khó biết cần giảm tài nguyên, giải phóng tài nguyên cũ hay yêu cầu tăng quota ở phạm vi nào.

## 4. Capability matrix và công bố lựa chọn

Capability matrix giúp người dùng biết profile hoặc tính năng nào có sẵn ở từng môi trường. Ma trận cần phản ánh trạng thái thực tế và được cập nhật khi cluster, provider hoặc policy thay đổi.

Ví dụ minh họa:

| Capability | Development | Test | Staging | Production |
|---|---|---|---|---|
| Shared CPU/memory profile | Có | Có | Có, giới hạn | Theo profile được chứng nhận |
| GPU | Sandbox theo quota | Theo lịch kiểm thử | Chỉ khi cần rehearsal | Theo workload được duyệt |
| Public ingress | Không mặc định | Không mặc định | Theo policy | Theo review và change policy |
| Persistent storage | Profile nhỏ | Dataset/test volume | Theo cấu hình gần production | Storage class và backup được quản trị |
| Scale-to-zero | Có thể | Có thể theo suite | Tùy mục tiêu kiểm thử | Chỉ với workload tương thích |
| Privileged container | Bị chặn mặc định | Bị chặn mặc định | Ngoại lệ rất hạn chế | Bị chặn trừ trường hợp chuyên biệt |
| Service mesh | Profile tùy chọn | Profile tùy chọn | Theo parity mục tiêu | Theo kiến trúc được hỗ trợ |
| Autoscaling | Giới hạn nhỏ | Theo test profile | Theo test plan | Theo SLO và capacity policy |

Các giá trị trong bảng chỉ mô tả cách công bố. Capability thực tế cần được lấy từ cấu hình và kiểm thử của từng môi trường. Nếu một tính năng đang thử nghiệm hoặc chưa được xác minh, cần hiển thị đúng trạng thái thay vì xem như đã hỗ trợ.

### Capability có điều kiện

Một tính năng có thể chỉ khả dụng khi:

- Chọn đúng region hoặc cluster.
- Workload dùng runtime/base image tương thích.
- Team có quyền và quota phù hợp.
- Dữ liệu có phân loại được phép ở môi trường đó.
- Có node pool, storage class hoặc network path cần thiết.
- Có approval hoặc booking capacity.

Vì vậy, capability query nên nhận context như `environment`, `workloadType`, `profile`, `region`, `ownerTeam` và `dataClassification`. Giao diện có thể ẩn lựa chọn không phù hợp, nhưng backend vẫn phải kiểm tra lại điều kiện khi tạo request.

## 5. Các cơ chế mở rộng runtime

Nhu cầu mở rộng có thể được giải quyết bằng profile, add-on, extension hoặc một loại workload mới. Nên chọn cơ chế phù hợp với phạm vi thay đổi.

### Profile mở rộng

Profile thay đổi một tập cấu hình đã được kiểm chứng, ví dụ `standard-service` sang `memory-intensive`. Profile nên công bố:

- CPU/memory request và limit.
- Autoscaling min/max và metric sử dụng.
- Storage/network profile nếu có.
- Môi trường được phép dùng.
- Chi phí tương đối hoặc cách ước tính.
- Quota cần thiết và điều kiện approval.

Profile phù hợp khi phần lớn nhu cầu có thể mô tả bằng một bộ tham số chuẩn. Nó giúp người dùng chọn theo mục đích thay vì phải hiểu chi tiết từng node hoặc cloud instance.

### Add-on và platform capability

Add-on bổ sung một năng lực có vòng đời riêng, chẳng hạn service mesh, ingress controller, log collector, secret integration hoặc policy agent. Một add-on cần có version, compatibility matrix, owner, quyền yêu cầu, tài nguyên phụ trợ và quy trình cập nhật.

Không nên bật add-on chỉ bằng cách thêm một boolean nếu nó kéo theo tài nguyên, network permission hoặc chi phí đáng kể. Preview cần giải thích thành phần nào được cài, phạm vi ảnh hưởng và cách gỡ bỏ.

### Extension theo workload

Một số workload cần khả năng chuyên biệt như GPU, huge pages, host device hoặc persistent local storage. Những yêu cầu này có thể được biểu diễn qua extension có schema rõ ràng và chỉ bật ở môi trường, node pool hoặc cluster đã được chứng nhận.

Extension không nên trở thành cổng để truyền cấu hình tùy ý xuống runtime. Mỗi field cần được validate, giới hạn giá trị và gắn với capability cụ thể. Các thuộc tính có ảnh hưởng đến bảo mật như privileged mode, host network hoặc hostPath cần guardrail nghiêm ngặt.

### Custom workload profile

Nếu một team có nhu cầu khác biệt lâu dài, có thể đề xuất custom profile. Quy trình cần xác định owner, workload pattern, dữ liệu sử dụng, SLO, chi phí, rủi ro và khả năng hỗ trợ. Nếu nhu cầu tương tự xuất hiện ở nhiều team, nhóm nền tảng nên cân nhắc đưa profile vào danh mục chuẩn thay vì duy trì nhiều cấu hình riêng lẻ.

## 6. Autoscaling và quản lý capacity

Autoscaling điều chỉnh tài nguyên theo tải hoặc tín hiệu vận hành. Nó giúp tối ưu chi phí và duy trì khả năng đáp ứng, nhưng không tạo ra capacity vô hạn. Mọi autoscaling cần giới hạn min/max, quota, budget và khả năng cấp tài nguyên thực tế.

### Các lớp scaling

- **Horizontal scaling:** tăng hoặc giảm số replica.
- **Vertical scaling:** thay đổi CPU/memory của instance hoặc pod.
- **Node scaling:** thêm hoặc bớt node trong node pool.
- **Application-level concurrency:** điều chỉnh số request hoặc job xử lý đồng thời.
- **Scale-to-zero:** giảm workload về không khi không có nhu cầu, nếu loại ứng dụng hỗ trợ.

Một chuỗi autoscaling có thể gồm HPA điều chỉnh replica, scheduler đặt pod lên node và cluster autoscaler bổ sung node khi thiếu capacity. Nếu quota hoặc cloud capacity đã chạm giới hạn, pod vẫn có thể ở trạng thái pending. Người dùng cần biết giới hạn nào đang cản trở scale.

### Min/max và bảo vệ capacity

Mỗi profile nên xác định:

- Minimum replicas để duy trì mức sẵn sàng cần thiết.
- Maximum replicas để bảo vệ quota và chi phí.
- CPU/memory threshold hoặc custom metric dùng để scale.
- Scale-up/down behavior và stabilization window.
- Node pool hoặc accelerator phù hợp.
- Capacity buffer dành cho rollout, failover hoặc burst.

Production thường cần capacity headroom cho rolling update và sự cố node. Development có thể chấp nhận scale-to-zero hoặc chờ cấp tài nguyên lâu hơn. Staging có thể dùng capacity booking cho performance test để tránh ảnh hưởng team khác.

### Dự báo và lập kế hoạch capacity

Nhóm nền tảng nên theo dõi:

- Utilization và allocation theo cluster/node pool.
- Request so với usage thực tế.
- Pending workload và lý do không schedule được.
- Tốc độ tăng trưởng theo team và môi trường.
- Quota đã cấp so với quota được sử dụng.
- Chi phí theo profile, workload và thời gian.
- Năng lực dự phòng cho upgrade, failover và peak traffic.

Quota không nên chỉ dựa vào mức sử dụng hiện tại. Cần xét mục tiêu tăng trưởng, burst, criticality và khả năng provider bổ sung capacity. Ngược lại, quota cấp quá rộng nhưng không được dùng có thể làm sai lệch kế hoạch và gây khó phân bổ công bằng.

## 7. Giới hạn bảo mật và isolation theo môi trường

Mở rộng năng lực có thể làm tăng bề mặt tấn công. Một workload yêu cầu GPU, host device hoặc privileged access có thể cần quyền rộng hơn workload thông thường. Vì vậy, capability phải gắn với policy và isolation.

### Guardrails phổ biến

- Chạy container bằng user không phải root khi có thể.
- Tắt privilege escalation và loại bỏ Linux capabilities không cần thiết.
- Chặn privileged container, host PID/network và hostPath mặc định.
- Giới hạn image registry, image signature và vulnerability policy.
- Dùng workload identity và quyền tối thiểu.
- Áp dụng network policy, egress control và private endpoint.
- Giới hạn storage class, encryption và quyền mount volume.
- Không cho workload dev truy cập secret hoặc data production.
- Enforce resource requests/limits và quota.
- Ghi audit với thay đổi profile hoặc exception.

Các guardrail cần được thực thi ở API, admission control hoặc control plane phù hợp. Việc ẩn một lựa chọn trên portal không bảo vệ được runtime nếu người dùng có thể gọi API khác hoặc sửa manifest trực tiếp.

### Mức isolation

Isolation có thể được áp dụng ở namespace, node pool, cluster, cloud account hoặc network boundary. Shared namespace có thể phù hợp với workload development có rủi ro thấp khi RBAC, quota và network policy được cấu hình đúng. Workload cần GPU, dữ liệu nhạy cảm hoặc mức cách ly cao có thể cần node pool/cluster riêng.

Việc chọn mức isolation cần xét:

- Mức tin cậy giữa các team.
- Loại workload và khả năng chạy mã không tin cậy.
- Dữ liệu và secret có thể truy cập.
- Yêu cầu network và compliance.
- Tác động của noisy neighbor.
- Chi phí và khả năng vận hành cluster riêng.

Không nên mặc định một namespace đồng nghĩa với cách ly bảo mật tuyệt đối. Cần đánh giá các đường truy cập tới node, kernel, network, storage và control plane.

## 8. Quy trình yêu cầu thêm năng lực

Một yêu cầu mở rộng nên được xử lý như một request có thể kiểm tra và theo dõi, thay vì trao quyền trực tiếp ngoài nền tảng.

Luồng điển hình:

1. Người dùng chọn service, môi trường và capability cần thêm.
2. IDP kiểm tra profile, workload type, quota, capacity và policy.
3. Hệ thống tạo preview về thay đổi tài nguyên, chi phí, quyền và phạm vi tác động.
4. Nếu cần, request chuyển sang approval với owner và hạn xử lý.
5. Workflow cập nhật effective state hoặc cấu hình profile.
6. Controller reconcile runtime về cấu hình mục tiêu.
7. IDP xác minh observed state và readiness.
8. Catalog và audit lưu capability đã cấp, phiên bản và thời hạn nếu có.

### Ví dụ request mở rộng memory

Một service staging đang dùng profile `standard-service` và cần tăng memory vì workload test có peak cao. Người dùng yêu cầu profile `memory-intensive`.

Backend cần kiểm tra:

- Team có quyền chọn profile đó trong staging không?
- Node pool staging còn capacity không?
- Quota memory của team còn đủ không?
- Profile có tương thích runtime và workload không?
- Chi phí tăng thêm có vượt budget hoặc cần approval không?
- Việc thay đổi có yêu cầu restart hoặc rollout không?

Nếu hợp lệ, IDP cập nhật effective profile, tạo workflow và theo dõi controller. Khi observed state xác nhận pod đã được schedule với request/limit mới và đạt readiness, request mới được đánh dấu hoàn tất. Nếu không còn capacity, hệ thống trả trạng thái chờ hoặc lỗi có lý do; không nên báo thành công chỉ vì cấu hình đã được lưu.

## 9. Exception và giới hạn có thời hạn

Một số trường hợp cần vượt default, ví dụ performance test cần nhiều CPU trong thời gian ngắn hoặc workload legacy cần một capability chưa có trong profile chuẩn. Exception cần có:

- Team và service owner chịu trách nhiệm.
- Môi trường, resource và capability cụ thể.
- Giá trị hiện tại và giá trị yêu cầu.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Tác động đến bảo mật, chi phí, capacity và workload khác.
- Người phê duyệt theo policy.
- Thời hạn, ngày review và cách thu hồi.
- Audit record và điều kiện hoàn tất.

Exception nên có phạm vi nhỏ nhất và thời hạn ngắn nhất phù hợp. Ví dụ, cấp thêm GPU cho một job staging trong cửa sổ performance test khác với cấp GPU liên tục cho một service production. IDP cần hỗ trợ quota tạm thời hoặc booking có expiry để tài nguyên được giải phóng sau khi công việc kết thúc.

Nếu một exception được yêu cầu lặp lại, nhóm nền tảng nên xem xét nhu cầu đó có trở thành profile hoặc capability chuẩn hay không. Điều này giúp giảm số ngoại lệ và làm rõ trách nhiệm hỗ trợ.

## 10. Mô hình dữ liệu profile và giới hạn

Một runtime profile có thể được biểu diễn bằng cấu hình có version:

```yaml
apiVersion: platform.example/v1
kind: RuntimeProfile
metadata:
  name: memory-intensive
  version: "2.0.0"
  owner: platform-engineering
spec:
  workloadTypes:
    - api-service
    - worker
  environments:
    development:
      enabled: true
      limits:
        cpuRequestMax: "4"
        memoryRequestMax: 8Gi
        replicasMax: 2
        ttlHoursMax: 72
    staging:
      enabled: true
      limits:
        cpuRequestMax: "8"
        memoryRequestMax: 32Gi
        replicasMax: 4
        ttlHoursMax: 168
    production:
      enabled: false
  capabilities:
    persistentStorage: false
    autoscaling: true
    publicIngress: false
  approval:
    requiredFor:
      - quota-increase
      - production-use
```

Đây là ví dụ minh họa schema, không phải giá trị khuyến nghị cho mọi tổ chức. Cấu hình thực tế cần xác định đơn vị, semantics của request/limit, cách kết hợp với quota cấp team và nguồn capacity. Trường `production.enabled: false` có nghĩa profile chưa được chứng nhận cho production; người dùng không nên tự ghi đè bằng cách sửa manifest.

### Tách profile khỏi quota thực tế

Profile mô tả cấu hình và giới hạn tối đa mà một loại workload được phép yêu cầu. Quota được cấp cho team hoặc môi trường mô tả ngân sách tài nguyên mà team có thể tiêu thụ. Capacity phản ánh khả năng thực tế của cluster/provider. Ba lớp này cần được kiểm tra cùng nhau:

`request hợp lệ theo profile` AND `quota còn đủ` AND `capacity có thể cấp`.

Nếu một điều kiện không đạt, IDP cần trả đúng nguyên nhân và gợi ý hành động. Ví dụ, profile cho phép 8 CPU nhưng quota team chỉ còn 2 CPU; người dùng cần giảm request hoặc xin tăng quota. Nếu quota còn nhưng node pool không có capacity, cần chờ hoặc chọn môi trường/profile khác nếu policy cho phép.

## 11. Quản lý version và tương thích profile

Profile có thể thay đổi khi runtime, cluster, node image, policy hoặc provider capability được cập nhật. Mỗi version cần ghi:

- Profile ID và version bất biến.
- Runtime và base image tương thích.
- Capability được cung cấp và môi trường hỗ trợ.
- Resource limits, quota assumptions và chi phí tương đối.
- Guardrails và approval requirement.
- Owner, support status và thời hạn deprecation.
- Migration guide và cách xử lý workload đang dùng version cũ.

Không nên âm thầm thay đổi profile đang được workload production sử dụng nếu thay đổi có thể làm giảm capacity, restart workload hoặc đổi security posture. Có thể phát hành version mới, cảnh báo owner, kiểm tra compatibility và cung cấp migration theo từng service.

### Deprecation và retirement

Khi profile không còn được hỗ trợ:

1. Đánh dấu deprecation và công bố thời điểm ngừng hỗ trợ.
2. Liệt kê service/workload còn sử dụng.
3. Đưa ra profile thay thế và khác biệt về capability/limit.
4. Cho team owner kiểm tra chi phí và tác động migration.
5. Theo dõi adoption và xử lý exception có thời hạn.
6. Chỉ retire khi đã xử lý workload còn phụ thuộc hoặc có kế hoạch được duyệt.

## 12. Quan sát và quản trị năng lực

Runtime platform cần cung cấp dữ liệu để người dùng hiểu vì sao workload được hoặc không được schedule, còn nhóm nền tảng biết capacity đang được sử dụng như thế nào.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Requested vs used CPU/memory | Mức khai báo so với sử dụng thực tế |
| Quota utilization | Tỷ lệ quota đã dùng theo team/môi trường |
| Scheduling failure / pending time | Workload không schedule được và thời gian chờ |
| Node pool utilization | Mức sử dụng và capacity dự phòng theo pool |
| Autoscaling events | Số lần scale và kết quả scale |
| GPU/accelerator utilization | Mức sử dụng tài nguyên chuyên dụng |
| Storage and network consumption | Mức tiêu thụ storage, I/O và network |
| Cost by profile/environment | Chi phí theo profile và môi trường |
| Exception count and expiry | Số ngoại lệ đang hiệu lực và quá hạn |
| Profile adoption and override rate | Mức sử dụng profile và số lần tùy chỉnh ngoài default |

Metric cần có phân loại theo team, service, môi trường và profile. Không nên chỉ tối ưu utilization cao: cluster chạy gần 100% có thể thiếu headroom cho rollout và failover. Ngược lại, utilization thấp kéo dài có thể cho thấy quota hoặc profile đang cấp quá rộng. Cần cân bằng hiệu quả sử dụng, latency, độ tin cậy và khả năng phục hồi.

### Thông báo lỗi có thể hành động

Khi yêu cầu không được cấp, IDP nên chỉ rõ nguyên nhân:

- `PROFILE_LIMIT_EXCEEDED`: request vượt giới hạn profile.
- `TEAM_QUOTA_EXCEEDED`: quota của team đã hết.
- `ENVIRONMENT_CAPABILITY_UNAVAILABLE`: môi trường không cung cấp capability.
- `PROVIDER_CAPACITY_UNAVAILABLE`: provider/node pool hiện không có capacity.
- `APPROVAL_REQUIRED`: cần phê duyệt để tiếp tục.
- `POLICY_DENIED`: yêu cầu vi phạm guardrail.

Mã lỗi chỉ là ví dụ. Thông báo cần nêu giá trị yêu cầu, giới hạn liên quan, môi trường, thời điểm dữ liệu và hành động tiếp theo. Tránh gộp mọi trường hợp thành “insufficient resources”.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Cung cấp mọi capability ở mọi môi trường | Tăng rủi ro và chi phí, khó quản trị | Capability matrix và policy theo môi trường |
| Chỉ giới hạn CPU/memory | Các tài nguyên khác có thể bị tiêu thụ không kiểm soát | Quota theo resource type và provider limit |
| Nhầm quota với capacity | Request hợp lệ vẫn pending hoặc bị từ chối khó hiểu | Kiểm tra riêng profile, quota và capacity |
| Profile chỉ có tên mà không có semantics | Người dùng không hiểu lựa chọn và chi phí | Công bố resource envelope, capability và giới hạn |
| Extension nhận cấu hình tùy ý | Bỏ qua validation và guardrail | Schema extension có version và allowlist |
| Autoscaling không có max/budget | Chi phí hoặc tiêu thụ capacity tăng ngoài dự kiến | Min/max, quota, budget và alert |
| Cấp exception vô thời hạn | Quyền và tài nguyên đặc biệt tồn tại lâu hơn nhu cầu | Owner, approval, expiry và review |
| Thay profile production không có migration | Workload bị gián đoạn hoặc đổi hành vi | Versioning, compatibility test và rollout |
| Chỉ hiển thị lỗi chung | Người dùng không biết giảm request hay xin quota | Error code và remediation theo nguyên nhân |
| Chạy cluster gần hết capacity liên tục | Không còn headroom cho rollout hoặc failover | Capacity buffer và dự báo nhu cầu |

## Câu hỏi tự kiểm tra

1. Runtime capability khác gì runtime profile và vì sao người dùng nên chọn profile có ý nghĩa?
2. Những giới hạn nào cần khác nhau giữa development, test, staging và production?
3. Resource request, limit, quota, capacity và budget khác nhau như thế nào?
4. Làm thế nào để capability matrix phản ánh đúng điều kiện theo region, cluster, workload và policy?
5. Khi nào nên dùng profile mở rộng, add-on, workload extension hoặc custom profile?
6. Autoscaling cần những giới hạn nào để không tiêu thụ capacity và chi phí ngoài dự kiến?
7. Khi nào workload cần node pool hoặc cluster riêng thay vì shared namespace?
8. Quy trình yêu cầu thêm năng lực cần preview, approval và reconciliation ra sao?
9. Exception cần owner, phạm vi, thời hạn và điều kiện thu hồi nào?
10. Làm thế nào để version hóa profile và migration workload đang sử dụng version cũ?
11. Metric nào giúp phân biệt quota exhaustion, capacity shortage và cấu hình profile không phù hợp?

Runtime platform có thể cung cấp nhiều lựa chọn mà vẫn giữ được kiểm soát khi capability, profile, quota và capacity được mô hình hóa rõ theo môi trường. Khi IDP công bố giới hạn thực tế, xác minh điều kiện trước khi cấp phát và quản lý ngoại lệ có thời hạn, lập trình viên có thể chọn đúng năng lực cho workload trong khi nhóm nền tảng bảo vệ được độ tin cậy, chi phí và an toàn của toàn hệ thống.
