# Giữ bằng chứng trước thao tác restart, rollback hoặc thay thế tài nguyên

Một API đang trả lỗi 5xx hàng loạt. Kỹ sư trực định restart các pod để phục hồi nhanh, một người khác muốn rollback phiên bản vừa phát hành, còn nền tảng tự động thay các node có health check thất bại. Cả ba biện pháp đều có thể giảm tác động, nhưng cũng có thể làm **biến mất trạng thái dùng để chẩn đoán**: bộ nhớ tiến trình, connection pool, thread stack, log trong container bị xóa, Kubernetes event hết hạn lưu, trace chỉ tồn tại ngắn, cấu hình hiệu lực của instance cũ hoặc thông tin về pod đã bị thay thế.

Nếu chỉ bắt đầu thu thập bằng chứng sau khi dịch vụ đã bình thường, đội có thể không còn biết: tại sao request timeout, vì sao node bị thay thế liên tiếp, tiến trình bị OOM hay deadlock, cấu hình nào thực sự hoạt động trước rollback, và liệu sự cố có tạo hậu quả tồn đọng hay không. Ngược lại, cố giữ mọi chứng cứ bằng mọi giá trong lúc khách hàng vẫn chịu thiệt hại có thể kéo dài thời gian gián đoạn. **Bảo toàn bằng chứng phải được tổ chức theo mức độ khẩn cấp và rủi ro, không được trở thành lý do mặc định trì hoãn phục hồi dịch vụ.**

Bài học thuộc chương **Thông tin và bằng chứng** trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun phát triển năng lực quản lý sự cố từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời huấn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào cách **giữ dữ kiện dễ biến mất trước một thay đổi trạng thái có tính phá hủy hoặc khó hoàn tác**, sau đó liên kết những dữ kiện đó với quyết định và kết quả xử lý.

> **Nguyên tắc:** Trước restart, rollback, failover, drain hoặc thay thế tài nguyên, hãy xác định **bằng chứng nào sẽ mất**, **có thể thu thập nhanh và an toàn không**, **ai chịu trách nhiệm**, **lưu tại đâu** và **thời điểm phải dừng thu thập để ưu tiên cứu dịch vụ**. Nếu không thể chờ, ghi rõ quyết định và khoảng trống chứng cứ; không tự khẳng định điều chưa kiểm chứng.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Nhận diện bằng chứng dễ mất (*volatile evidence*) khi tiến trình, container, node, VM, network path hoặc deployment bị thay thế.
2. Phân biệt **snapshot trước thao tác**, **bằng chứng thao tác đã thực hiện** và **phép đo hiệu quả sau thao tác**.
3. Lập danh sách ưu tiên thu thập theo giá trị điều tra, độ dễ biến mất, thời gian, rủi ro vận hành và độ nhạy cảm.
4. Phân công IC, Scribe, Technical Lead, Resource Owner và Verification Owner để thu thập song song mà không làm chậm giảm thiểu ngoài mức được chấp thuận.
5. Ghi log, metric, trace, Kubernetes events/state, trạng thái tiến trình, cấu hình hiệu lực và lịch sử thay đổi bằng **mốc UTC, nguồn, phạm vi và giới hạn**.
6. Thực hiện quy trình lưu bằng chứng phù hợp trước restart, rollback, autoscaling replacement hoặc failover, đồng thời tránh các lệnh thu thập gây gián đoạn.
7. Quản lý quyền truy cập, dữ liệu nhạy cảm, thời hạn lưu và lịch sử đính chính theo chính sách của tổ chức.
8. Dùng gói bằng chứng để xác nhận phục hồi, bàn giao, viết postmortem không đổ lỗi và cải tiến runbook/diễn tập.

## 2. Vì sao thao tác phục hồi có thể phá hủy chứng cứ?

Hệ thống phân tán chứa cả trạng thái **bền vững** và **tạm thời**. Khi thay đổi tài nguyên đang chạy, một số thông tin vẫn nằm trong kho tập trung; phần khác chỉ có trên instance sắp bị xóa.

| Loại trạng thái | Ví dụ | Nguy cơ khi restart/rollback/replace |
| --- | --- | --- |
| **Bộ nhớ tiến trình** | Heap, thread stack, connection pool, cache, hàng đợi trong bộ nhớ | Mất khi tiến trình kết thúc; thread dump/heap snapshot sau đó không phản ánh trạng thái trước |
| **Trạng thái tiến trình/OS** | PID, file descriptors, socket states, process limits, cgroup usage | PID và connection biến mất hoặc thay đổi sau restart |
| **Local/ephemeral files** | Temporary files, container writable layer, local scratch, debug artifacts | Có thể mất khi container/pod/VM bị thay thế, tùy cơ chế lưu |
| **Container logs cục bộ** | stdout/stderr, log ở lớp runtime, previous container log | Có thể bị rotate, garbage-collected hoặc xóa khi pod/node mất |
| **Orchestrator state** | Pod status, restart count, termination reason, events, ReplicaSet state | Pod cũ/Events có thể hết TTL; replacement làm mất đối tượng ban đầu |
| **Telemetry ngắn hạn** | Trace sampled, high-cardinality metrics, metric độ phân giải cao | Backend retention, sampling, downsampling làm mất chi tiết |
| **Config hiệu lực** | Environment/config revision thực tế, dynamic flags, feature evaluation cache | Instance mới có thể nạp config khác, không còn truy vấn được giá trị cũ |
| **Network runtime** | Connection state, DNS cache, route, conntrack, service mesh stats | Connection và route có thể tái tạo sau restart, khác trạng thái khi lỗi |
| **Động tác tự động hóa** | Auto-heal, HPA, autoscaler, scheduler placement, failover routing | Các instance/tuyến bị thay đổi liên tục, khiến trước/sau khó đối chiếu |
| **Lịch sử công cụ** | CI/CD job, audit events, cloud activity, dashboard query | Thường tồn tại lâu hơn, nhưng vẫn có TTL, quyền và khả năng chỉnh sửa |

“Volatile” là khái niệm **theo từng môi trường**, không chỉ theo tên tài nguyên. Ví dụ, log stdout có thể đã được đẩy vào hệ tập trung và tiếp tục tồn tại sau khi pod mất, nhưng một bản ghi vừa phát sinh có thể chưa kịp ingest. Persistent Volume có thể tồn tại sau thay pod, nhưng không được giả định mọi đường dẫn trong container đều bền vững.

### 2.1. Ba câu hỏi trước mọi thao tác

1. **Thao tác sẽ thay đổi cái gì?** Process restart, pod delete, Deployment rollback, node recycle, VM replacement, DNS switch, flag disable hoặc failover?
2. **Thông tin nào chỉ tồn tại ở trạng thái hiện tại?** Chẳng hạn active connections, thread dump, OOM evidence, pod events, config revision đang load, metric theo version hoặc sample trace chưa được xuất.
3. **Giữ thông tin ấy có thể thực hiện song song và an toàn không?** Nếu mất quá lâu, có rủi ro bảo mật hoặc ảnh hưởng SLA, cần đánh giá cùng IC thay vì để việc thu thập vô thời hạn trì hoãn phục hồi.

### 2.2. Bằng chứng trước và sau là hai tập khác nhau

Khi một pod bị restart:

- **Trước restart:** số kết nối active, memory usage, thread contention, các log cuối, request lỗi, runtime config và pod status.
- **Trong thao tác:** ai phê duyệt, lệnh/change ID nào, thời gian bắt đầu, trạng thái graceful termination, số pod bị tác động.
- **Sau restart:** instance mới đang chạy version/config nào, ready và traffic state, metric/trace mới, hiệu quả đối với người dùng, backlog hoặc lỗi phát sinh mới.

Bằng chứng “pod Ready sau restart” **không chứng minh nguyên nhân trước restart**, cũng không đủ khẳng định dịch vụ đã phục hồi. Phải kiểm tra request end-to-end và số liệu nghiệp vụ.

## 3. Quyết định ưu tiên: cứu dịch vụ và giữ chứng cứ

Bảo toàn dữ kiện là một hoạt động phục vụ ứng phó, không phải một thủ tục bắt buộc với chi phí vô hạn. Trong một incident SEV cao, người dùng có thể đang mất khả năng thanh toán hoặc truy cập, nên sự trì hoãn có hậu quả thực tế.

### 3.1. Ma trận lựa chọn thu thập

| Tình huống | Quyết định thực dụng | Cách ghi |
| --- | --- | --- |
| Bằng chứng chỉ cần truy vấn dashboard/log tập trung, thao tác không ảnh hưởng đáng kể | Thu thập song song ngay với chuẩn bị giảm thiểu | Evidence ID, query, time range, owner |
| Một lệnh đọc nhanh, an toàn có thể lấy pod status/events trước khi xóa | Chụp trước nếu không cản trở hành động cấp bách | Snapshot ID, captured_at, command scope |
| Heap dump lớn có thể làm tăng áp lực I/O hoặc lộ dữ liệu người dùng | **Không mặc định thực hiện**; cần cân nhắc kỹ thuật, quyền, dung lượng và tác động | Quyết định có điều kiện, approval, lý do làm/không làm |
| Người dùng đang chịu thiệt hại nghiêm trọng, thao tác giảm thiểu đã được duyệt và không thể trì hoãn | Ưu tiên giảm thiểu; dùng log/telemetry tập trung hoặc thu thập hồi cứu nếu còn | Ghi khoảng trống chứng cứ và lý do |
| Nghi có tấn công, gian lận hoặc vi phạm dữ liệu, cần bảo toàn theo quy trình riêng | Kích hoạt luồng security/forensics/đơn vị có thẩm quyền; không tự ý thu thập/xóa chứng cứ | Incident link riêng, owner, giới hạn chia sẻ |
| Bằng chứng chỉ còn ở node chuẩn bị bị autoscaler xóa | Nếu an toàn, snapshot metadata trước; nếu không, ghi node/pod UID và event thời điểm | Snapshot hoặc “không giữ được” có căn cứ |

**Không đặt ra thời gian cố định phổ quát** như “phải chụp 5 phút rồi mới rollback”. Mỗi tổ chức có SLO, ngưỡng severity, retention, yêu cầu bảo mật và mức độ rủi ro thao tác khác nhau. Runbook nên xác định các bước an toàn, độ ưu tiên và điểm quyết định cho từng loại dịch vụ.

### 3.2. Checklist quyết định nhanh của IC

Khi Technical Lead đề xuất restart hoặc rollback, IC cần làm rõ:

- Tác động người dùng hiện tại và mức độ khẩn cấp?
- Nếu chờ thêm để thu thập, có thể tăng tác động bao nhiêu; có thể làm song song không?
- Bằng chứng **không thể tái tạo sau thao tác** là gì? Giá trị đối với điều tra cao hay thấp?
- Bước thu thập có an toàn và trong quyền đã cấp hay không?
- Ai thu thập, ai thực hiện thao tác, ai xác nhận hồi phục? Có phải cùng một người đang quá tải không?
- Khi nào chấm dứt thu thập để tiếp tục giảm thiểu?
- Nếu bỏ qua chụp trạng thái, có thể lưu lý do và phục hồi dữ kiện từ backend tập trung không?

Một quyết định có thể là:

> “D12, 14:12:00 UTC — IC phê duyệt restart hai pod checkout lỗi. SRE thu thập pod status/events và permalink metric trong lúc Gateway Lead chuẩn bị thao tác; không thực hiện heap dump vì có nguy cơ tăng áp lực bộ nhớ và kéo dài ảnh hưởng. Mốc chốt thu thập và triển khai restart theo lệnh IC. Nếu không lấy được container log cũ, ghi mục E09 = MISSING, lý do và phạm vi.”

Đây là **ví dụ cấu trúc quyết định**, không thay thế quy định thực tế về phê duyệt. Nội dung cần có người chốt, bằng chứng, rủi ro và điều kiện dừng.

## 4. Tạo gói bằng chứng “trước thao tác” tối thiểu

Trước bất kỳ biện pháp thay đổi instance hoặc trạng thái đang chạy, nên có một gói **pre-action evidence** gọn, mang cùng Incident ID và Action ID. Gói không nhất thiết có đủ mọi hiện vật; lựa chọn theo triệu chứng.

| Nhóm dữ kiện | Cần lưu gì | Vì sao |
| --- | --- | --- |
| **Tác động** | Error rate, latency, RPS, availability, business success, backlog; scope và query | Định lượng sự cố trước thao tác |
| **Danh tính tài nguyên** | Service, region, namespace, pod UID, instance/node ID, container ID, image digest, version | Biết chính xác tài nguyên bị tác động |
| **Runtime state** | Ready status, restart count, termination reason, process/memory/CPU/connection info theo quyền | Những dấu hiệu có thể mất khi restart/replace |
| **Log và trace** | Truy vấn với absolute range, log lỗi cuối, trace ID/span, sampling/correlation, ingestion lag | Giữ mối nối giữa triệu chứng và hành vi |
| **Config hiện hành** | Config revision, feature flag rule/version, safe effective values, secret reference ID không chứa bí mật | So sánh với trạng thái sau rollback |
| **Recent changes** | Commit/build/artifact/deploy ID, flag audit, IaC/cloud changes | Có bối cảnh để điều tra các giả thuyết |
| **Action context** | Lý do đề xuất, phương án khác, rủi ro, approval, owner, thời gian | Nối chứng cứ với quyết định |
| **Storage/provenance** | Nơi lưu, captured_at UTC, người thu thập, phân quyền, retention | Người tiếp ca có thể truy cập và kiểm tra |

Không nhất thiết sao chép mọi dòng log vào tài liệu sự cố. Dùng **mã E01/E02… và link tới nguồn** có thời gian tuyệt đối; khi sắp hết retention thì snapshot/export phần được phép lưu. Nếu không có khả năng xác định một nguồn chính xác, để `UNKNOWN` hoặc `NOT_CAPTURED` cùng lý do, không tự tạo nguồn hoặc giá trị số.

### 4.1. Mẫu ghi nhận nhanh trên một trang

~~~markdown
## Pre-action evidence — INC-20261014-073

- **Action ID:** A04
- **Proposed action:** Restart checkout-api pod có lỗi ở prod/sg
- **Decision maker / decided at UTC:** <IC, timestamp>
- **Target resources:** <pod UID(s), node/instance ID, image digest>
- **Current impact:** <scope, error rate, request count, business check>
- **Evidence captured:** E01 metric, E02 log, E03 trace, E04 pod status/events
- **Runtime/config state:** <revision/feature flag/known discrepancy>
- **Potentially lost evidence:** <thread state, container-local log, conn state>
- **Skipped collection and reason:** <bước không làm, nguy cơ, người chốt>
- **Collection owner / captured at UTC:** <name, timestamp>
- **Where stored / access:** <permalink + restricted snapshot location>
- **Action owner / planned start:** <name, time>
- **Verification checks:** <SLI, synthetic, backlog, stable window>
- **Post-action evidence:** <E05/E06, pending>
~~~

Trong mẫu, ô “planned start” khác thời gian thực tế bắt đầu. Khi thao tác xảy ra, cập nhật `started_at_utc`, `completed_at_utc` cùng job/run ID. Nếu phải sửa bản ghi, giữ dấu vết chỉnh sửa; đừng tự chèn giả thuyết vào phần “đã quan sát”.

### 4.2. Quy tắc thời gian và nguồn

- Mọi mốc có ngày và timezone rõ, ưu tiên ISO 8601 UTC: `2026-10-14T14:12:00Z`.
- Phân biệt `event_time`, `captured_at`, `recorded_at` và `action_completed_at`.
- Lưu dấu thời gian nguyên gốc khi nguồn hiển thị theo local timezone.
- Giữ query, nhãn, time range, step, unit và denominator; ảnh chụp không có trục/legend chưa đủ.
- Với log/trace đến muộn, không dùng ingestion time thay cho event time.
- Nếu đồng hồ nguồn có clock skew, ghi độ bất định và bằng chứng kiểm tra offset.
- Biểu đồ metric theo bucket phút chỉ cho biết cửa sổ, không tự làm tròn thành một mốc mili giây “chính xác”.

## 5. Các loại bằng chứng cần ưu tiên theo tài nguyên

| Tài nguyên sắp thay đổi | Dữ kiện dễ mất | Nguồn ít gây tác động hơn cần ưu tiên |
| --- | --- | --- |
| **Ứng dụng/tiến trình** | Thread state, active connection, memory heap, in-memory queue, file descriptor | Central logs, metrics, traces; process stats và diagnostic nhẹ nếu đã chuẩn bị trước |
| **Container/pod** | Container stdout chưa ingest, termination reason, pod UID/events, ephemeral overlay | Log backend, pod status/describe, metrics, orchestrator events |
| **Node/VM** | Local journals/diagnostics, conntrack, workload placement, temporary disks | Cloud events, centralized logs, monitoring, instance metadata |
| **Deployment rollback** | Version/traffic mix, canary telemetry, runtime config hiện tại | CD audit, image digest, per-version metrics, release manifest |
| **Config/feature flag** | Value/rule hiệu lực trên instance, cache, evaluated variant | Config/flag audit, metrics/log version/variant, safe runtime state |
| **Database/cache** | Active queries, lock waits, transient connection pressure, cache keys, pending transactions | DB monitoring views an toàn, metrics, slow query logs, audit/change history |
| **Queue/stream processor** | In-flight messages, offsets/lag, retry/dead-letter state, consumer group assignment | Broker metrics/administrative read APIs, trace correlation, safe counters |
| **Network/load balancer** | Active connections, health state, backends, routing/weights, DNS cache | LB access log, flow logs, health dashboard, config/audit revision |
| **Managed resources/autoscaling** | Instance/target identity và trạng thái trước recycle | Cloud activity, group scaling events, node/pod UID, instance metrics |

Không chạy một lệnh chuyên sâu chỉ vì nó có trong bảng. Ví dụ, chụp heap dump có thể làm tiến trình ngưng hoặc tăng tiêu thụ tài nguyên và tạo file chứa thông tin nhạy cảm. Với database, snapshot/diagnostic một số loại có thể gây I/O cao hoặc tranh chấp lock. **Cần xem runbook, đặc tính hệ thống, quyền truy cập và chấp thuận tương ứng trước khi làm.**

### 5.1. Nhận biết “không có dữ liệu” so với “không có lỗi”

Sau restart, query log trả rỗng có thể do container ID đã đổi, pod cũ bị xóa, collector chưa kịp ingest, timezone sai, log rotate hoặc retention. Không kết luận “không có lỗi trước restart” nếu chưa kiểm tra nguồn đang bao phủ tài nguyên cũ và cửa sổ đúng.

Với tracing, sampling có thể ưu tiên request lỗi hoặc bỏ qua một số request. Trước khi nói “mọi lỗi đều timeout ở dependency X”, cần lưu kích thước và phương pháp lấy mẫu, so sánh với metric và một số trace thành công.

## 6. Kịch bản Kubernetes: trước khi restart hoặc thay pod

Kubernetes thường tái tạo container/pod, nên **đối tượng đã thay thế không nhất thiết còn tra cứu được**. Để điều tra một pod đang CrashLoopBackOff, OOMKilled hoặc trả lỗi, cần nhận diện pod UID, container ID, image digest, status và events trước khi các đối tượng bị garbage-collect.

### 6.1. Câu hỏi cần trả lời

- Pod cụ thể nào đang lỗi? Có những replica nào khác cùng version không?
- Container đã restart bao nhiêu lần, và `lastState.terminated.reason` hay exit code hiện là gì?
- Tài nguyên bị OOM/cgroup limit hay process tự thoát? Có dấu hiệu lỗi hệ điều hành không?
- Log của container hiện tại và **lần chạy trước** có còn truy xuất được không?
- Pod đang dùng imageID, ConfigMap/Secret reference, flag/config revision nào?
- Có node pressure, taint/eviction, readiness failure hoặc rollout diễn ra cùng lúc?
- Sau khi thay pod, request đã được route tới instance mới chưa và triệu chứng có giảm thật không?

### 6.2. Các lệnh đọc trạng thái minh họa

Ví dụ này giả định quyền truy cập đã được cấp vào cluster đúng, dùng namespace và pod **được xác nhận từ incident**, không tự mở rộng sang toàn cluster.

~~~bash
# Chỉ đọc metadata, trạng thái, container ID và phân bổ.
kubectl -n <NAMESPACE> get pod <POD_NAME> -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o json

# Xem container logs hiện tại và lần chạy trước nếu backend còn giữ.
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --timestamps --tail=200
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous --timestamps --tail=200

# Xem events và rollout, lưu ý events có thể có TTL ngắn.
kubectl -n <NAMESPACE> get events --sort-by=.metadata.creationTimestamp
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT> -o wide
kubectl -n <NAMESPACE> rollout history deployment/<DEPLOYMENT>
~~~

Đây là **ví dụ cú pháp đọc dữ liệu**, không phải hướng dẫn thực thi tự động trên production. Output `-o json`/`describe` có thể chứa tham chiếu cấu hình và thông tin nhạy cảm: chọn trường cần thiết, lưu ở kho phân quyền và không đính nguyên văn vào kênh công khai. Truy vấn events trên namespace lớn có thể trả rất nhiều dòng; lọc theo UID/tên tài nguyên và thời gian trong công cụ hỗ trợ khi có thể.

**Điểm cần nhớ:** `kubectl logs --previous` thường trỏ tới **container instance đã kết thúc ngay trước trong cùng pod**, không phải lịch sử vô hạn của mọi container/pod đã bị thay thế. Nếu pod bị xóa hoặc tiếp tục restart nhiều lần, log cũ có thể không còn. Đừng trông chờ một lệnh sau khi restart sẽ khôi phục toàn bộ thông tin.

### 6.3. Bản snapshot nào cần liên kết?

Một mục E-K8S có thể gồm:

| Trường | Nội dung |
| --- | --- |
| `pod_uid`, `namespace`, `cluster`, `node_name` | Định danh tài nguyên cụ thể |
| `image_tag/digest` | Biết bản thực tế của container |
| `restart_count/last_terminated_reason` | Số lần restart và lý do gần nhất được báo cáo |
| `resource_limits/usage` | Đối chiếu memory/CPU, OOM hoặc throttling |
| `readiness/liveness_state` | Có lỗi probe hay trạng thái pending không |
| `events_ref` | Event list tại thời điểm chụp |
| `logs_ref/trace_ref` | Link truy vấn có cửa sổ tuyệt đối, sampling |
| `captured_at_utc` | Thời điểm lưu trước thao tác |
| `collection_limitations` | Pod bị thay một lần, logs previous không còn… |

Khi nghi OOM, kết luận chính xác nên là “Kubernetes status ghi `OOMKilled` cho lần kết thúc container”, không mặc định “memory leak do commit mới”. Cần metric memory, request profile, limit, workload và các giả thuyết cạnh tranh để phân tích sau.

### 6.4. Những thao tác điều tra có thể gây hại

Một số công cụ như `jstack`, `jmap`, heap dump, debugger attach, packet capture, sampling profiler hoặc kích hoạt verbose logging có thể tăng CPU/memory/I/O, tác động latency, đụng quyền dữ liệu hoặc tạo file rất lớn. Không sử dụng trên production khi chưa có quy trình, owner và cân nhắc hiệu năng/bảo mật. Các lệnh đọc nhẹ cũng có rủi ro nếu truy vấn quá rộng trong hệ thống đang quá tải.

Nếu runbook đã có phương án chụp an toàn cho từng runtime, dùng đúng phiên bản, giới hạn và mục tiêu trong runbook; nếu chưa có, ghi `NOT_CAPTURED` và nâng yêu cầu để cải tiến về sau thay vì tự thử các lệnh chưa được đánh giá trong sự cố.

## 7. Kịch bản rollback: giữ “trước”, “trong” và “sau”

Rollback làm thay đổi bản code đang chạy, nhưng không phải lúc nào cũng khôi phục **cấu hình, dữ liệu hoặc hạ tầng** về trạng thái cũ. Nếu không giữ bằng chứng của cả ba giai đoạn, đội có thể kết luận sai về hiệu lực của rollback.

### 7.1. Trước rollback

- Ghi release/deployment ID, source SHA, artifact/image digest, phiên bản ở từng nhóm instance, cohort và traffic split.
- Ghi **effective config revision**, feature flag rules và dependency endpoint liên quan; không dump secrets.
- Chụp cùng truy vấn metric/trace/log theo version/cohort để biết bản nào có triệu chứng.
- Kiểm tra database migration, schema và trạng thái dữ liệu có tương thích ngược không.
- Ghi decision ID, người phê duyệt, owner, rủi ro, điều kiện dừng và phương án nếu rollback không hiệu quả.

### 7.2. Trong rollback

| Mốc | Ý nghĩa |
| --- | --- |
| `decision_at_utc` | IC hoặc người có thẩm quyền chốt rollback |
| `action_started_at_utc` | Job/thao tác thực tế bắt đầu |
| `rollout_transition_at_utc` | Traffic bắt đầu chuyển giữa version, nếu quan sát được |
| `action_completed_at_utc` | Deployment tool báo hoàn tất |
| `runtime_verified_at_utc` | Container/version/traffic thực tế được xác minh |
| `service_verified_at_utc` | SLI, synthetic, backlog và điều kiện ổn định đạt |

Các mốc này **không được gộp** thành “rollback lúc 14:18”. Nếu CD job thành công nhưng một vùng chưa hội tụ, ghi đúng phạm vi đã được xác nhận thay vì nói toàn bộ production đã chạy bản cũ.

### 7.3. Sau rollback

So sánh **cùng phạm vi và phương pháp đo**:

- Tỷ lệ HTTP 5xx hoặc lỗi nghiệp vụ, có tử số/mẫu số và lưu lượng thực.
- p95/p99 latency khi phù hợp, không chỉ request success.
- Synthetic end-to-end và một số transaction kiểm chứng hợp lệ.
- Hàng đợi/consumer lag, retry, dead-letter và giao dịch cần đối soát.
- Phân đoạn theo region/route/version, đặc biệt khi traffic bị chuyển vùng.
- Thời gian ổn định theo SLO/runbook, không dùng một con số chung tự đặt.

**Rollback xong nhưng 5xx không giảm** là bằng chứng quan trọng làm yếu giả thuyết “chỉ bản mới gây lỗi”. **Rollback xong và 5xx giảm** là quan sát tương quan đáng điều tra; vẫn có thể có thay đổi đồng thời như autoscaling, dependency hồi phục hoặc traffic giảm.

### 7.4. Rollback code không phải rollback toàn hệ thống

Với schema migration không tương thích ngược, quay về binary cũ có thể làm service hỏng nặng hơn. Với config/flag được lưu riêng, binary cũ vẫn có thể đọc config mới. Với tác vụ đã ghi dữ liệu, triển khai lại version cũ **không đảo ngược các giao dịch đã xử lý**. Vì vậy, Technical Lead cần xác nhận biện pháp theo trạng thái hệ thống hiện tại trước khi IC phê duyệt.

## 8. Kịch bản thay VM, node hoặc tài nguyên quản lý

Thao tác thay instance, tạo lại node pool, chuyển vùng, failover hoặc autoscaling replacement có thể xóa cả hệ thống file tạm, sự kiện cục bộ và thông tin định danh runtime. Khi platform tự động chữa lỗi, cửa sổ thu thập có thể ngắn.

### 8.1. Ưu tiên những định danh tồn tại lâu hơn instance

| Nhóm | Trước thay thế cần ghi |
| --- | --- |
| Cloud resource | Instance/resource ID, region/zone, image/template version, launch time, group ID |
| Orchestrator | Node name/UID, pod UIDs, workloads, container IDs, placement |
| Replacement trigger | Health check, scaling event, termination reason, automation run/audit event |
| Local symptoms | CPU/memory/disk/network pressure, errors, connection metrics, local log ref |
| Configuration | Effective instance/user-data revision, network/security policy refs an toàn |
| Routing | LB target health, connection/drain state, ingress/service mesh traffic |
| Dependencies | Node/VM liên kết storage, queue, database hoặc cache thế nào |
| Ownership | Người/automation tạo thay đổi, người phê duyệt nếu có và owner kiểm chứng |

Ví dụ, một autoscaling group tạo node mới vì node cũ không đáp ứng health check. Sau khi node cũ biến mất, việc “hiện mọi node đều khỏe” không cho biết **vì sao node trước thất bại**. Cần giữ health-check history, scaling activity, instance metrics, các sự kiện pressure/eviction và version của node image nếu có.

### 8.2. Khi tài nguyên tự biến mất trước khi thu thập

Không thể buộc mọi nền tảng giữ tài nguyên lỗi. Hãy:

1. Ghi các định danh và event time có được từ control plane.
2. Truy vấn log/metric/trace tập trung bằng ID và cửa sổ tuyệt đối.
3. Kiểm tra cloud audit, autoscaling activity và lịch sử health check.
4. Ghi `MISSING_VOLATILE_STATE` cho dữ liệu local không còn, lý do và khả năng ảnh hưởng kết luận.
5. Tạo cải tiến hậu kiểm: forwarding log trước termination, lifecycle hook hợp lệ, retention phù hợp hoặc telemetry về thay thế tài nguyên.

Không tự thay đổi cơ chế autoscaling, tắt auto-healing hoặc giữ node lỗi vô thời hạn để cứu bằng chứng nếu điều đó làm tăng rủi ro availability hoặc trái runbook. Bất kỳ can thiệp nào vào self-healing phải được đánh giá và phê duyệt riêng.


## 9. Trạng thái database, cache, queue và giao dịch đang chạy

Restart service hoặc thay node không chỉ ảnh hưởng chính service đó. Nó còn có thể làm thay đổi trạng thái **giao dịch đang xử lý, kết nối tới database, offset của consumer, retry và dữ liệu chờ**. Trong các hệ thống có yêu cầu nhất quán cao như thanh toán hoặc đặt hàng, việc ghi bằng chứng về trạng thái nghiệp vụ quan trọng không kém chụp metric.

### 9.1. Cơ sở dữ liệu và connection pool

Các câu hỏi cần xác minh trước khi reset kết nối hoặc restart thành phần liên quan:

- Có bao nhiêu connection active/idle/waiting theo metric đáng tin?
- Thời gian chờ, số timeout và lỗi từ pool có tăng hay không?
- Có transaction dài, lock wait hoặc deadlock được hệ thống ghi nhận?
- Schema migration/config change nào vừa có hiệu lực?
- Restart ứng dụng có làm các request đang giao dịch thất bại hoặc retry không?
- Nguồn theo dõi có time range/bucket và scope đúng instance không?

Những thông tin này nên lấy qua **monitoring views, dashboard hoặc cơ chế chẩn đoán đọc đã được phê duyệt**. Không chạy dump toàn bộ bảng, query khóa rộng, truy vấn không giới hạn hoặc thao tác reset DB chỉ để thu thập bằng chứng. Một số hệ quản trị cho phép xem active sessions nhẹ nhàng; chi phí và độ nhạy cảm phải được đánh giá theo hệ thống thực tế.

### 9.2. Cache và trạng thái trong bộ nhớ

Nếu một thao tác restart làm cache rỗng, các lỗi do **cache stampede, TTL bất thường, key distribution hoặc memory eviction** có thể biến mất tạm thời, khiến nhóm nghĩ vấn đề đã được giải quyết hoàn toàn. Nên lưu:

| Bằng chứng | Cần biết |
| --- | --- |
| Cache hit/miss ratio | Trước/sau restart, có traffic và phạm vi theo namespace/route |
| Eviction/expiration | Số lượt, loại key hoặc namespace khi có telemetry an toàn |
| Memory/connection state | Usage, connection pool, errors; không xuất raw key/value nhạy cảm |
| Request fallback | Có tăng truy vấn DB/dependency khi miss không? |
| Config | TTL, max memory, eviction policy, client timeout revision |
| Thời điểm warm-up | Cache được làm nóng trở lại khi nào, latency có trở lại mức bình thường không? |

Không dump toàn bộ cache vào tài liệu vì dữ liệu có thể chứa PII, token, session hoặc thông tin nghiệp vụ nhạy cảm. Khi cần kiểm tra mẫu, dùng quy trình hạn chế, masking và phê duyệt.

### 9.3. Queue và stream processor

Một consumer restart có thể thay đổi **consumer group assignment**, làm mất trạng thái in-flight trong memory, kích hoạt retry hoặc khiến các bản ghi được xử lý lại tùy ngữ nghĩa hệ thống.

Trước thao tác, nếu nguồn có sẵn và an toàn, ghi:

- Queue depth/backlog, consumer lag, throughput, error/retry/dead-letter count.
- Consumer group ID, partition assignment, last committed offset và trạng thái commit khi được phép xem.
- Số message in-flight đã ghi nhận qua metric; không mặc định đo được chính xác.
- Thời điểm heartbeat/rebalance, version và config của consumer.
- Quy tắc retry, idempotency, transaction semantics và điều kiện dừng thao tác.

Một offset được commit không nhất thiết chứng minh side effect nghiệp vụ đã thành công, vì semantics phụ thuộc hệ thống và cách ứng dụng tổ chức transaction. **Không tuyên bố “không mất dữ liệu” chỉ từ consumer lag = 0**. Cần kiểm tra nghiệp vụ và đối soát sau phục hồi.

## 10. Quy trình vận hành trước và sau thao tác

Để tránh tình trạng cả phòng chờ một người chạy lệnh thu thập, việc bảo toàn nên được **phân vai và gắn thời hạn ra quyết định**.

### 10.1. RACI thực dụng trong Incident Command

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Incident Commander (IC)** | Ưu tiên phục hồi, chốt có/không dành thời gian thu thập, phê duyệt theo thẩm quyền, xác định điểm dừng |
| **Scribe** | Ghi các mã E/D/A, captured_at UTC, người thu thập, nguồn, mục chưa có và lịch sử đính chính |
| **Technical Lead** | Xác định dữ kiện có giá trị phân biệt giả thuyết; cảnh báo rủi ro thu thập và điều kiện rollback |
| **Resource/Service Owner** | Kiểm chứng đúng instance/namespace/version, chỉ đạo chụp trạng thái an toàn và phối hợp thao tác |
| **Action Owner** | Thực hiện restart/rollback/replace đúng phạm vi được duyệt; ghi job/time/result, không âm thầm thay thêm thứ khác |
| **Verification Owner** | Đo dịch vụ sau thao tác, kiểm tra synthetic/business flow, backlog và thời gian ổn định |
| **Communications Lead** | Dùng thông tin đã được IC xác nhận cho cập nhật; không trình bày giả thuyết là root cause |
| **Security/Privacy/Forensics Owner khi cần** | Xác định mức bảo toàn đặc biệt, phân quyền, redaction, retention và quy trình ứng phó riêng |

Một người có thể kiêm vai trò trong sự cố nhỏ, nhưng mỗi nhiệm vụ cần **một owner chịu trách nhiệm đầu mối**. Phân việc rõ ràng thường hữu ích hơn một danh sách dump dài không ai nhận làm.

### 10.2. Quy trình sáu bước

~~~mermaid
flowchart TD
    A["IC nắm tác động và phương án giảm thiểu"] --> B["TL xác định bằng chứng dễ mất và mức an toàn"]
    B --> C{"Thu thập nhanh, hợp lệ, không cản trở cứu dịch vụ?"}
    C -- "Có" --> D["Owner thu thập/snapshot có scope, UTC, evidence ID"]
    C -- "Không" --> E["IC quyết định bỏ qua hoặc dùng nguồn tập trung"]
    D --> F["IC chốt/duy trì quyết định thực hiện thao tác"]
    E --> F
    F --> G["Action Owner thao tác, ghi start/complete và change ID"]
    G --> H["Verification Owner đo SLI, synthetic, business, backlog"]
    H --> I{"Tác động đã giảm và ổn định?"}
    I -- "Chưa" --> J["Ghi kết quả, đánh giá quyết định khác"]
    J --> B
    I -- "Rồi" --> K["IC xác nhận trạng thái, Scribe bàn giao evidence"]
~~~

**Bước 1 — Nêu vấn đề và biện pháp.** “Checkout 5xx tăng ở region sg; đề xuất restart pod đang bị lock”; không viết “restart sẽ chữa” như sự thật.

**Bước 2 — Chọn dữ liệu dễ mất.** Ví dụ pod status/events, container previous log, memory/connection metrics, runtime config; xác định trường nào đã nằm trong backend tập trung.

**Bước 3 — Ra quyết định thu thập.** Owner ghi bước được làm và bước bỏ qua vì nguy cơ. IC chốt khi nào phải chuyển sang giảm thiểu. Với tình huống cấp bách, có thể làm song song hoặc ghi “không thu được” thay vì trì hoãn.

**Bước 4 — Thực hiện theo phạm vi.** Chỉ Action Owner được giao thực hiện; ghi đúng resource ID/UID, phiên bản, vùng và job ID. Không nhầm restart pod với rollout toàn service.

**Bước 5 — Đo kết quả.** Cùng truy vấn và scope trước/sau, có request count, synthetic end-to-end, queue/backlog, độ trễ, trạng thái của vùng khác khi traffic bị thay đổi.

**Bước 6 — Bàn giao.** Scribe xác nhận link có quyền xem, timestamps, nguồn có khả năng hết retention, gaps, các quyết định và follow-up phục vụ postmortem.

### 10.3. Một bảng hành động ngắn để giao ca

| Action | Trước khi làm | Owner thu thập | Owner thực hiện | Điểm kiểm tra |
| --- | --- | --- | --- | --- |
| A01 restart pod lỗi | E01 metric, E02 pod status/events, E03 recent logs | SRE | Service Owner | Runtime config, 5xx, synthetic sau restart |
| A02 rollback image | E04 digest/traffic split, E05 logs/traces theo version | Technical Lead | Deployment Owner | ImageID trên pod thực, SLI và backlog |
| A03 thay node lỗi | E06 node/pod IDs, pressure metrics, health events | Infra SRE | Platform Owner/automation | Ready capacity, routing, lỗi người dùng |
| A04 khôi phục flag | E07 rule revision, actual variant, traffic cohorts | Feature Owner | Feature Owner | Variant đã về giá trị mục tiêu, SLI theo cohort |

Bảng là **mẫu**, không phải lệnh đã được phê duyệt. Người thực hiện chỉ thao tác sau khi decision log xác nhận thẩm quyền, phạm vi và điều kiện.

## 11. Lưu bằng chứng với provenance, quyền truy cập và thời hạn

Bằng chứng có ích khi người được phép có thể **xem lại đúng nội dung và biết nó được lấy thế nào**. Một tệp log copy không thời gian hoặc screenshot thiếu bộ lọc không tự tạo thành chứng cứ đáng tin.

### 11.1. Evidence manifest cho một snapshot

~~~yaml
incident_id: INC-20261014-073
evidence_id: E04
type: PRE_RESTART_POD_STATE
source:
  system: "Kubernetes control plane va monitoring backend"
  cluster: prod-sg
  namespace: checkout
  pod_name: checkout-api-abc123
  pod_uid: "uid-example-not-real"
event_window_utc:
  from: "2026-10-14T14:02:00Z"
  to: "2026-10-14T14:13:00Z"
captured_at_utc: "2026-10-14T14:13:20Z"
recorded_at_utc: "2026-10-14T14:13:40Z"
observation:
  reason: "Container last termination reason OOMKilled"
  restart_count: 3
  runtime_image_digest: "sha256:illustrative-not-valid"
  related_metric_ref: E01
  related_log_ref: E02
  raw_snapshot_ref: "RESTRICTED_EVIDENCE_LOCATION"
status: CONFIRMED_IN_SOURCE
limitations:
  - "Pod status khong tu chung minh memory leak"
  - "Previous container logs co the thieu vi rotate/GC"
collection_owner_role: On-call SRE
related:
  decision_id: D12
  action_id: A04
data_sensitivity: INTERNAL_RESTRICTED
~~~

Các trường và ID là **minh họa**; không sử dụng digest hoặc UID giả để đại diện cho hệ thống thật. Trong môi trường thực, ghi nguyên giá trị đã đối chiếu từ nguồn.

### 11.2. Đảm bảo tính tái kiểm chứng

Một mục bằng chứng nên có:

- ID và mô tả: E01 là “5xx trước restart” hay E02 là “pod events”.
- Nguồn cụ thể, query/command, filter, resource UID, khung UTC.
- Bản xuất/snapshot và captured_at, owner, phương pháp chọn mẫu.
- Độ phân giải, event vs ingestion time, giới hạn nguồn.
- Người nào xác minh, lúc nào, với bằng chứng gì.
- Liên kết với decision, action, hypothesis và post-action evidence.

Nếu vì retention mà chỉ còn snapshot, không được nói có thể tái chạy query nguyên trạng. Nên ghi “bằng chứng chụp tại thời điểm X, nguồn gốc có thể đã hết TTL”. Nếu snapshot bị redact, nêu rõ quá trình biến đổi và bản raw (nếu được phép giữ) nằm ở kho nào.

### 11.3. Độ nhạy cảm của crash dump và log

Heap dump, core dump, thread snapshot, environment dump, packet capture, database diagnostics và trace attributes **có thể chứa PII, credential, session token hoặc thông tin nghiệp vụ nhạy cảm**. Quy tắc:

1. Không chia sẻ raw dump qua kênh chat rộng quyền.
2. Kiểm tra danh sách trường cần thu thập; ưu tiên metric và metadata ít nhạy cảm khi đủ phục vụ điều tra.
3. Lưu trong kho có quyền hạn phù hợp và audit trail nếu tổ chức yêu cầu.
4. Theo quy trình retention và xóa an toàn; không kéo dài thời hạn giữ dữ liệu cá nhân tùy tiện.
5. Nếu cần chuyển cho nhóm security/forensics, dùng kênh và quy trình riêng, không tự tuyên bố đã đảm bảo “chain of custody” đầy đủ chỉ vì tệp có checksum.

Hash/checksum hoặc versioning có thể giúp kiểm tra file có thay đổi sau khi xuất hay không; chúng **không tự chứng minh** thời gian hoặc phương pháp thu thập đúng, cũng không thay thế quyền truy cập và quy trình kiểm soát chứng cứ.

### 11.4. Khi phải sửa một bản ghi cũ

Giả sử ban đầu E04 ghi pod thoát vì OOM, nhưng sau đó xác minh `lastState` chỉ thuộc lần restart gần nhất còn giai đoạn lỗi đầu tiên là eviction do node pressure. Hãy bổ sung `CORRECTION` có thời gian, người xác minh và bằng chứng mới. Không xóa im lặng nhận định cũ, vì IC có thể đã quyết định dựa trên thông tin đó.

## 12. Tình huống xuyên suốt: checkout lỗi, pod bị thay và rollback

Tình huống sau là **giả định dùng cho học tập**, không phải một sự cố có thật. Ngày 14/10/2026, `checkout-api` tại vùng Singapore bắt đầu tăng lỗi sau khi image mới `v4.8.2` được triển khai. Ba pod có dấu hiệu memory pressure; autoscaler đang chuẩn bị thay một node thiếu khỏe. IC phải chọn giữa **thu thập chẩn đoán dài**, **restart pod lỗi ngay** và **rollback version**.

### 12.1. Diễn biến ban đầu

| Event time UTC | Sự kiện | Bằng chứng | Điều chưa được kết luận |
| --- | --- | --- | --- |
| 14:00 | CD ghi nhận image v4.8.2 được phát hành tới prod/sg | E01: deploy ID, artifact digest, runtime rollout | Chưa chứng minh image gây lỗi |
| 14:03–14:04 | Metric 5xx checkout tăng, memory usage của vài pod tiến gần limit | E02: metric/query theo pod, request volume, time range | Memory pressure có phải nguyên nhân duy nhất? |
| 14:04 | Alert 5xx kích hoạt | E03: alert rule/trigger time | Thời điểm ảnh hưởng bắt đầu chính xác |
| 14:07 | On-call xác nhận lỗi và báo IC | T01: acknowledgement | Chưa biết toàn bộ phạm vi người dùng |
| 14:08 | IC khai báo SEV-2 tạm thời, chỉ định Scribe/TL | D01 | Severity dựa trên tác động, không phải nguyên nhân |
| 14:10 | Platform báo node N7 có health check thất bại, chuẩn bị recycle | E04: node ID, cloud/scaling event | Node N7 có phải nguyên nhân hay hậu quả? |
| 14:11 | Technical Lead đề xuất chụp pod state/events/log tập trung và rollback; không đề xuất heap dump ngay | Proposal P01 | Chưa có quyết định được duyệt |

IC đánh giá có thể bảo toàn phần lớn dữ kiện **qua log/metric tập trung và các lệnh đọc nhanh**. Không nên chạy heap dump trên các pod đang memory pressure nếu chưa đánh giá nguy cơ làm crash hoặc gây I/O cao. Việc rollback và thay node có thể làm mất trạng thái hiện tại, nên Scribe tạo bảng “pre-action evidence”.

### 12.2. Quyết định thu thập có giới hạn

**D02, 14:12 UTC — ví dụ:** IC duyệt rollback về v4.8.1, đồng thời cho phép On-call SRE thu thập nhanh status/events của các pod đang lỗi trong lúc Deployment Owner chuẩn bị thao tác. Không trì hoãn rollback để chạy heap dump hay packet capture. Nếu node N7 bị platform thay trước khi lưu đủ dữ kiện, giữ cloud audit/scaling events và đánh dấu mục local state bị mất.

Các owner:

| Nhiệm vụ | Owner | Thành quả cần lưu |
| --- | --- | --- |
| Đo tác động ban đầu | On-call SRE | E02: 5xx, p95, RPS, memory theo pod với UTC tuyệt đối |
| Giữ pod trạng thái trước thay | Platform SME | E05: pod UID, container ID, imageID, restart count, termination reason/events |
| Giữ log/trace đại diện | Technical Lead | E06: query log, 3 trace lỗi và 2 trace thành công kèm sampling |
| Kiểm tra config và release | Deployment Owner | E07: image digest, rollout scope, effective config version |
| Thực hiện rollback | Deployment Owner | A01: job ID, started/completed, runtime digest |
| Kiểm tra kết quả | Verification Owner | E08/E09: SLI, synthetic checkout, backlog |
| Ghi và điều phối | Scribe/IC | D02, Txx, khoảng trống evidence, trạng thái cập nhật |

**Lưu ý:** Số trace trong ví dụ chỉ để minh họa cách lấy mẫu đa dạng; thực tế cần chọn theo đặc tính sự cố. Không khẳng định từ 5 trace rằng đã đại diện toàn bộ yêu cầu.

### 12.3. Trước và trong rollback

| Thời gian UTC | Mốc | Trạng thái bằng chứng |
| --- | --- | --- |
| 14:12:00 | IC phê duyệt phương án có điều kiện | D02 |
| 14:12:45 | SRE lưu permalink E02 và snapshot metric | Có query, time range và denominator |
| 14:13:20 | Platform SME chụp pod status/events cho hai pod còn tồn tại | E05; pod thứ ba đã bị thay |
| 14:13:50 | Technical Lead ghi link E06 tới log/trace tập trung | Có sampling note |
| 14:14:00 | Deployment Owner bắt đầu rollback | A01 |
| 14:16:30 | CD job báo hoàn tất | E07; chưa tự xác nhận runtime hội tụ |
| 14:18:00 | Kiểm tra workload thực tế theo image digest và traffic | E08; trạng thái phiên bản đã được xác nhận trong phạm vi |
| 14:19:00 | Metric 5xx chưa về baseline hoàn toàn | E09; chưa tuyên bố khôi phục |

Dữ kiện từ pod thứ ba bị thay trước 14:13:20 cần ghi là **không thu được local state**, không được tự suy từ hai pod còn lại. Cloud audit và metrics theo pod có thể cung cấp ngữ cảnh, nhưng không đảm bảo tái tạo đầy đủ thread/connection state đã mất.

### 12.4. Sau rollback và xác nhận khôi phục

Giả sử trong mô phỏng, tỷ lệ 5xx bắt đầu giảm lúc 14:23, nhưng queue retry còn tăng do backlog. Technical Lead ghi rằng tác động có thể đang được giảm thiểu, **chưa hết hậu quả nghiệp vụ**. Đến 14:35, các chỉ số lỗi/độ trễ đạt ngưỡng runbook, synthetic checkout thành công, backlog ổn định và Payments SME đã kiểm tra giao dịch đang xử lý. IC chuyển sang `MONITORING`; sau cửa sổ ổn định theo quy định nội bộ mới xác nhận `RESOLVED`. Không tự áp dụng một độ dài cửa sổ chung cho mọi dịch vụ.

### 12.5. Có thể kết luận điều gì từ bằng chứng?

Trong ví dụ:

- E02 xác nhận memory pressure và 5xx tăng cùng khoảng thời gian trong một số pod.
- E05 có thể cho thấy một số container đã `OOMKilled` hoặc có restart count tăng, nhưng **không tự chứng minh root cause**.
- E07/E08 xác nhận rollback và runtime version, không tự chứng minh phiên bản cũ làm mọi triệu chứng biến mất.
- E09 và synthetic cho biết hiệu lực giảm thiểu trong phạm vi theo dõi.
- Dữ kiện local state đã mất của pod thứ ba làm giảm khả năng khẳng định cơ chế cụ thể của toàn cụm.

Hậu kiểm có thể tiếp tục so memory profile trong môi trường thử, kiểm tra mức tải, object lifecycle, dependency, memory limit, kernel/node pressure hoặc thay đổi cấu hình. Một quyết định thu thập giới hạn trong lúc khẩn cấp **vẫn có thể là lựa chọn hợp lý**, dù không giữ được tất cả chứng cứ.

## 13. Truyền thông và postmortem khi có khoảng trống chứng cứ

### 13.1. Truyền thông tiến độ không phụ thuộc vào root cause

Bản cập nhật nội bộ minh họa:

> “14:19 UTC — Checkout tại vùng Singapore đang chịu ảnh hưởng do tỷ lệ lỗi tăng. Đội đã hoàn tất rollback được phê duyệt; runtime version mục tiêu đã được kiểm tra nhưng tỷ lệ lỗi chưa đạt tiêu chí phục hồi, các giao dịch tồn đọng đang được đánh giá. Một số pod/node đã được nền tảng thay trong quá trình ứng phó, nên dữ liệu trạng thái cục bộ của chúng không còn đầy đủ; log/metric tập trung vẫn được lưu để điều tra. Nguyên nhân gốc chưa xác nhận; cập nhật tiếp theo theo lịch của IC.”

Thông báo cho khách hàng thường chỉ cần ảnh hưởng, trạng thái xử lý, khung cập nhật và xác nhận khôi phục đã có cơ sở. Không công bố chi tiết về heap dump, topology hoặc thông tin nhạy cảm nếu không cần thiết và chưa được duyệt.

### 13.2. Postmortem không đổ lỗi từ dữ liệu bị mất

Một postmortem tốt không hỏi “vì sao người trực không chụp được mọi thứ?” như một cách quy trách nhiệm. Nó cần hỏi:

- Việc bảo toàn có khả thi an toàn trong điều kiện severity và thời gian ấy không?
- Vì sao log/trace tập trung không giữ được mốc quan trọng?
- Có thiếu pre-approved lightweight diagnostics trong runbook không?
- Có cơ chế container rotation/termination làm mất `--previous` logs trước khi collector ingest?
- Vì sao không có alert về node replacement hoặc event retention quá ngắn?
- Gói bằng chứng có được gắn Incident ID và quyền phù hợp để ca sau dùng?
- Nếu việc chụp ảnh hưởng tài nguyên, hệ thống có thể dùng sampling/diagnostic rẻ hơn không?
- Quyết định restart/rollback có được đánh giá theo **thông tin sẵn có khi quyết định**, thay vì kết quả hậu kiểm?

Những phát hiện nên chuyển thành action items cụ thể, có owner, ưu tiên và tiêu chí nghiệm thu, chẳng hạn: thêm correlation ID/version labels vào log/trace, bảo toàn sự kiện termination có giới hạn retention thích hợp, tạo dashboard pre/post, đào tạo snapshot an toàn, diễn tập trước một rollout có rủi ro và bổ sung quyết định “skip expensive diagnostics”.

### 13.3. Khi yêu cầu bảo toàn chuyên biệt hơn incident thông thường

Nếu sự cố có dấu hiệu xâm nhập, gian lận, rò rỉ dữ liệu hoặc yêu cầu điều tra pháp lý, tiêu chí thu thập có thể khác ứng phó availability. **Không tự áp dụng quy tắc “cứ restart cho nhanh”** khi đang có hướng dẫn từ Security Incident Commander hoặc đội forensics. Cần escalation đúng vai trò, tuân thủ phân quyền và quy trình bảo toàn riêng. Bài này không thay thế các thủ tục pháp lý hoặc điều tra số chuyên trách.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Restart ngay rồi mới tìm log cũ | Mất dữ liệu process, pod logs, events | Chuẩn bị nguồn tập trung và snapshot nhanh theo runbook |
| Giữ node lỗi quá lâu chỉ để chụp heap | Kéo dài ảnh hưởng, gây rủi ro dữ liệu | IC cân đối tác động, dừng thu thập khi cần |
| Coi `kubectl logs --previous` là lịch sử vô hạn | Không lấy được log từ pod đã xóa hoặc nhiều vòng restart | Forward log tập trung và ghi retention/giới hạn |
| Chỉ chụp `kubectl get pods` sau replacement | Không biết UID, node, imageID hoặc restart reason cũ | Lưu ID và status trước khi thay nếu khả thi |
| Dump raw environment/heap lên chat | Lộ secrets, PII hoặc thông tin giao dịch | Snapshot an toàn, redaction, kho phân quyền |
| Chụp dashboard “Last 15 minutes” | Link trôi theo thời điểm mở | Cố định time range, query, scope và captured_at |
| Không ghi sample count | Tỷ lệ lỗi gần 0 do không còn traffic bị hiểu là tốt | Ghi numerator, denominator, RPS và business success |
| Gọi job rollback thành công là đã khôi phục | Đóng incident quá sớm | Xác nhận phiên bản thực, SLI, synthetic và backlog |
| Gộp decided/started/completed vào một timestamp | Timeline sai, quyết định khó truy vết | Mỗi mốc một trường UTC riêng |
| Chỉ giữ trace lỗi nặng nhất | Suy cơ chế một request ra toàn hệ thống | Chọn mẫu lỗi/thành công, lưu sampling |
| Bỏ qua restart do autoscaling tự động | Không biết node/pod đã bị thay trước khi điều tra | Liên kết autoscaler/health event và ID |
| Không lưu trạng thái config/flag | Rollback code không giúp tái hiện lỗi | Ghi effective revision và actual flag variant |
| Xóa bằng chứng làm yếu giả thuyết | Postmortem chỉ còn một câu chuyện thuận chiều | Giữ cả observation phản bác và correction |
| Để các snapshot ở thư mục cá nhân thiếu quyền | Người nhận ca không thể dùng | Kho được phê duyệt, access check và ownership |
| “Không có log” được hiểu là “không có lỗi” | Bỏ qua ingestion lag hoặc instrumentation thiếu | Kiểm tra collector, timestamp và nguồn khác |
| Tự chốt nguyên nhân OOM do developer | Quy lỗi cá nhân, bỏ qua giới hạn hệ thống | Điều tra memory, limit, traffic và điều kiện góp phần |

## 15. Bài tập thực hành: lựa chọn chứng cứ trước khi restart

### 15.1. Đề bài

Trong một sự cố `auth-api` ngày 14/10/2026, các nguồn cung cấp thông tin giả định:

~~~text
09:00 UTC | Release job: auth-api v3.4.1 rolled out to prod/sg.
09:03 UTC | Monitoring: 5xx /login tăng, p95 latency tăng.
09:05 UTC | Alert: auth failure rule triggered.
09:07 UTC | Platform: pod auth-abc container restart_count=4,
          last termination reason=OOMKilled; đang CrashLoopBackOff.
09:08 UTC | SRE: Kubernetes events cho thấy một node đang MemoryPressure.
09:09 UTC | IC: khai báo SEV-2, giao TL điều tra và Scribe ghi.
09:11 UTC | Auth Owner: đề xuất xóa pod lỗi để tạo lại.
09:12 UTC | Platform: autoscaler dự kiến thay node đang lỗi.
09:13 UTC | SRE: lưu được metric dashboard nhưng link đang để Last 15m.
09:14 UTC | Technical Lead: chưa biết lỗi do image, node hay config.
~~~

Giả định chính sách nội bộ cho phép một số lệnh đọc nhưng chưa phê duyệt heap dump, node freeze hoặc can thiệp autoscaler. Hãy xử lý bài tập theo các bước dưới đây.

### 15.2. Nhiệm vụ

1. **Phân loại chứng cứ:** Chọn ít nhất sáu hiện vật có giá trị cao và có thể mất, bao gồm log, pod status/events, runtime version, node identity, metrics và traces.
2. **Quyết định về thời gian:** Nếu khách hàng tiếp tục lỗi và node sắp bị thay, đề xuất cách thu thập song song hoặc lý do bỏ qua; không được trì hoãn vô hạn.
3. **Viết decision log:** Soạn D01 (chưa được duyệt trong đề), gồm IC approval cần có, phạm vi xóa/tạo lại pod, người thực hiện, rủi ro và verification checks.
4. **Sửa bằng chứng:** Chuyển link “Last 15m” thành bản ghi có absolute UTC range, query/filter, captured_at, numerator/denominator, và nêu trường nào còn thiếu.
5. **Kiểm tra giả thuyết:** Nêu hai phép kiểm tra để phân biệt memory leak ở image v3.4.1 và node memory pressure.
6. **Bàn giao:** Ghi điều gì không lấy được nếu autoscaler đã thay node; ai phụ trách cải tiến sau sự cố.

### 15.3. Đáp án gợi ý

**Bảng ưu tiên evidence:**

| Evidence ID | Nguồn | Lý do lưu trước thao tác | Owner |
| --- | --- | --- | --- |
| E01 | Metric 5xx/p95/RPS, memory theo pod/node | Có baseline và mức ảnh hưởng trước restart | SRE |
| E02 | Pod UID/status, imageID, restart count, OOMKilled | Pod sẽ thay; trạng thái termination có thể biến mất | Platform SME |
| E03 | Pod/node events trong namespace | TTL ngắn, hỗ trợ kiểm tra memory pressure/eviction | Platform SME |
| E04 | Central logs hiện tại và previous container nếu còn | Giữ lỗi/exception theo mốc và ID tài nguyên cũ | Auth SME |
| E05 | Trace lỗi/thành công theo route/version | Đối chiếu timeout/error path, sampling | Technical Lead |
| E06 | Deploy release/commit/digest và config revision | Phân biệt thay code, config, node | Auth Owner |
| E07 | Node ID/health/auto-replace event | Dấu vết node cũ, thời điểm auto-heal | Infra SRE |
| E08 | Synthetic login và hàng đợi/session state | Kiểm tra hiệu quả với người dùng sau thao tác | Verification Owner |

Nếu thời gian quá ít, Scribe lưu ít nhất E01/E02/E03/E06 từ nguồn sẵn có, phân công các owner thu thập song song. Nếu platform thay node trước, ghi E07 từ cloud audit, E03 từ event store nếu còn, và đánh dấu `NOT_CAPTURED_LOCAL_NODE_STATE` cho dữ liệu không lấy được. **Không tự ghi rằng đã thu toàn bộ bằng chứng**.

**Quyết định D01 đề xuất:**

> “IC xem xét cho Auth Owner tạo lại pod `auth-abc` tại prod/sg sau khi Platform SME ghi pod UID/status và SRE giữ metric/link nguồn. Technical Lead cảnh báo khả năng trạng thái memory bị mất; chưa cho phép heap dump. Mục tiêu: giảm 5xx của `/login` mà không gây sự cố session. Verification Owner kiểm tra phiên bản/config pod mới, 5xx/latency/RPS, synthetic login và lỗi/session bất thường. Nếu lỗi tiếp tục hoặc vùng khác tăng lỗi, báo IC đánh giá hướng khác. Trạng thái: PROPOSED, **chưa phê duyệt trong dữ kiện đề**.”

**Sửa link dashboard:** Vì đề chỉ nói ảnh được chụp lúc 09:13, không có URL, query hay khoảng “Last 15m” thực tế tính theo backend, cần tạo entry tạm:

~~~yaml
evidence_id: E01
status: PROVISIONAL
source_type: METRIC_DASHBOARD
service: auth-api
route: /login
region: sg
captured_at_utc: "2026-10-14T09:13:00Z"
event_window_utc: UNKNOWN_UNTIL_ABSOLUTE_RANGE_VERIFIED
query: REQUIRED_FROM_DASHBOARD
numerator: UNKNOWN
denominator: UNKNOWN
unit: UNKNOWN_UNTIL_QUERY_VERIFIED
source_link: REQUIRED_ABSOLUTE_RANGE_PERMALINK
owner_role: On-call SRE
limitations:
  - "Link Last 15m khong tai lap duoc sau thoi gian"
  - "Chua co so request va metric formula"
~~~

Không điền “09: - 09:13” bằng suy đoán khi công cụ có thể lấy thời gian theo lúc nhận ảnh, clock backend hoặc timezone khác; xác minh bộ lọc và khoảng tuyệt đối trước khi chuyển trạng thái evidence thành confirmed.

**Phân biệt nguyên nhân:** Nếu image có lỗi tiêu thụ memory, pod chạy cùng image ở node khác (với điều kiện tải gần nhau) có thể lặp lại memory growth; ngược lại, nếu node chịu memory pressure, nhiều workload khác trên node có thể bị ảnh hưởng. So sánh memory theo pod, node, version, resource limit, active traffic và OOM events; các phép đo chỉ tăng độ tin cậy, chưa tự chứng minh root cause từ một biểu đồ.

### 15.4. Tiêu chí tự chấm

Bài làm đạt khi:

- Nêu được trạng thái **dễ mất** của pod/node và thứ tự ưu tiên theo ảnh hưởng.
- Biết những lệnh đọc nhẹ cần dùng và những kỹ thuật cần approval.
- Không đánh đồng quyết định, thao tác và phục hồi.
- Giữ timestamp UTC, source, captured_at, owner, scope và khoảng thiếu dữ liệu.
- Không tự kết luận OOM = memory leak do release mới.
- Có bằng chứng khôi phục theo metric **và** hành trình người dùng.
- Có kế hoạch cải tiến cho bằng chứng đã mất mà không đổ lỗi cá nhân.

## 16. Runbook mẫu và checklist cuối bài

### 16.1. Mẫu runbook “Preserve before mutate”

~~~markdown
## Preserve-before-mutate — <Incident ID>

### A. Quyết định giảm tác động
- Symptom/scope/severity: ...
- Proposed action: restart / rollback / replace / failover
- Decision maker & timestamp UTC: ...
- Action owner: ...
- Tác động nếu chờ; stop time/trigger cho việc thu thập: ...

### B. Volatile evidence được ưu tiên
- E01 Metrics: permalink, absolute UTC range, query, units, RPS
- E02 Resource identity/status: pod UID / instance ID / image digest
- E03 Events/logs/traces: source, timestamp, sampling, retention
- E04 Runtime config/flag/changes: effective revision, audit refs
- Bằng chứng không thể lấy hoặc bỏ qua: ... / lý do: ...

### C. An toàn và phân quyền
- Lệnh/diagnostic nào đã được chuẩn bị, được phép? ...
- Có secrets/PII hoặc core/heap dump không? Kho phân quyền nào? ...
- Phương án nếu thu thập gây tăng lỗi hoặc kéo dài gián đoạn: ...

### D. Thực thi
- Action ID/job ID: ...
- Started at UTC / completed at UTC: ...
- Target scope và instance IDs: ...
- Trạng thái runtime được xác nhận khi nào? ...

### E. Kiểm chứng
- SLI/error/latency/RPS trước-sau cùng query: ...
- Synthetic/business flow: ...
- Retry/queue/backlog/data integrity: ...
- Cửa sổ ổn định và owner xác nhận: ...
- Next decision hoặc incident status: ...

### F. Bàn giao
- Manifest + link evidence được phân quyền: ...
- Khoảng trống bằng chứng và giới hạn kết luận: ...
- Người nhận ca, thời điểm và next update: ...
- Action item hậu kiểm cho telemetry/runbook: ...
~~~

Mẫu trên chỉ định **những gì phải xem xét**, không mặc định mọi thao tác đều cần heap dump, forensic snapshot hay lệnh can thiệp platform. Runbook thật phải được thử trong diễn tập với tooling và quyền hạn của tổ chức.

### 16.2. Checklist kiểm tra trước thao tác

- **Phạm vi:** Đã xác định đúng service, region, namespace, pod UID, instance ID và version?
- **Tác động:** Có metric, baseline, error/latency, RPS và tín hiệu nghiệp vụ hiện tại?
- **Dữ kiện dễ mất:** Có pod status/events, log/trace, runtime state/config, connection/queue/DB state phù hợp?
- **Tính khả thi:** Chứng cứ có thể lấy nhanh, an toàn, song song? Nếu không, có ghi lý do bỏ qua?
- **Quyền hạn:** IC/service owner và các vai trò chuyên trách đã cho phép thao tác/diagnostic đúng phạm vi?
- **Bảo mật:** Có tránh dump secrets/PII, giới hạn truy cập và retention?
- **Timestamp:** Event, captured, recorded, decision, start/complete có UTC và được tách?
- **Liên kết:** Evidence ID, Action ID, Decision ID và change/deploy job có thống nhất?
- **Phục hồi:** Có người kiểm chứng SLI, synthetic, backlog và cửa sổ ổn định, không chỉ job success?
- **Hậu kiểm:** Có giữ cả dữ kiện phản bác, chỗ thiếu và cải tiến telemetry/runbook cho lần sau?

**Ghi nhớ:** giữ chứng cứ trước restart, rollback hoặc thay thế tài nguyên **không phải thu thập mọi thứ bằng mọi giá**. Đó là quá trình chọn nhanh những dữ kiện có nguy cơ biến mất và có giá trị chẩn đoán, làm trong phạm vi an toàn được phê duyệt, đồng thời ưu tiên giảm thiểu tác động tới người dùng. Bản ghi có nguồn, UTC, owner, giới hạn và kết quả trước/sau giúp Incident Command phối hợp rõ ràng, xác nhận khôi phục có bằng chứng, truyền thông chính xác và học hỏi không đổ lỗi qua postmortem, cải tiến runbook và diễn tập ứng phó.
