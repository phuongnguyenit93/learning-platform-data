# Đánh giá restart như biện pháp tạm thời và giới hạn mất bằng chứng

Khi một dịch vụ chậm, treo, tăng lỗi hoặc ngừng phản hồi, phản xạ phổ biến là khởi động lại. Restart có thể giải phóng bộ nhớ bị rò rỉ, loại bỏ một process deadlock, nạp lại cấu hình hoặc tạo kết nối mới. Nó cũng có thể xóa trạng thái nằm trong memory, làm mất thread/heap/process evidence, ngắt giao dịch đang chạy, kích hoạt retry hàng loạt, tạo connection storm hoặc khiến một node duy nhất còn giữ bằng chứng biến mất.

**Restart là một thay đổi trạng thái có tác động, không phải một bước chẩn đoán vô hại.** Một lần restart có thể giúp dịch vụ phục hồi nhanh, nhưng cũng có thể làm nguyên nhân khó xác định hơn hoặc mở rộng phạm vi sự cố. Quyết định đúng phải cân bằng tác động người dùng, rủi ro dữ liệu, khả năng thu thập bằng chứng, sức khỏe dependency, năng lực phục vụ còn lại và quyền phê duyệt.

Bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **đánh giá restart như biện pháp tạm thời và giới hạn mất bằng chứng** trong Kubernetes, Linux/systemd, VM, ứng dụng stateful, database, queue consumer và các dịch vụ phân tán. Các mốc thời gian, tên dịch vụ và ngưỡng trong ví dụ là giả định; production phải theo policy, quyền truy cập và quy trình change của tổ chức.

> **Nguyên tắc điều tra:** Trước khi restart, trả lời ba câu: **đang cố khôi phục điều gì, trạng thái/bằng chứng nào sẽ mất, và điều kiện nào khiến ta dừng hoặc không restart?** Nếu có nguy cơ mất dữ liệu, lộ dữ liệu, compromise hoặc ảnh hưởng diện rộng, gọi đúng owner và Incident Commander ngay.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt restart process, container, Pod, Deployment rollout, VM, node, database, worker và dependency.
2. Đánh giá khi nào restart có thể giảm tác động, khi nào chỉ che symptom hoặc làm sự cố lan rộng.
3. Nhận diện bằng chứng volatile và durable: logs, events, metrics, traces, thread/process state, heap/core dump, transaction/queue state và audit.
4. Thực hiện pre-restart evidence capture có giới hạn thời gian, quyền và bảo vệ dữ liệu.
5. Đánh giá blast radius, capacity, in-flight work, state consistency, retry và dependency load trước khi restart.
6. Chọn restart đơn lẻ, canary, rolling restart, failover, reload, rollback hoặc giữ nguyên trạng thái theo điều kiện.
7. Điều phối Incident Command, approval, Operator readback, stop condition và truyền thông.
8. Xác nhận recovery bằng SLO, business outcome, data integrity và khả năng hoạt động sau khi process khởi động lại.
9. Viết postmortem không đổ lỗi và cải thiện runbook để lần sau vừa khôi phục nhanh vừa giữ được bằng chứng cần thiết.

## 1. Restart thực sự làm gì?

Restart thường kết thúc một process hoặc instance rồi khởi chạy lại. Tùy nền tảng, thao tác có thể thay đổi nhiều lớp trạng thái:

| Đối tượng | Restart có thể làm gì? | Trạng thái có thể mất/ảnh hưởng |
| --- | --- | --- |
| **Application process** | Kết thúc process và tạo process mới. | Heap, thread stacks, in-memory queues, local cache, open sockets. |
| **Container** | Runtime dừng rồi tạo lại container theo policy. | Container writable layer, process state, local temp files; volume có thể còn. |
| **Pod** | Xóa Pod để controller tạo Pod mới hoặc thay container tùy hành động. | Pod UID/IP, ephemeral storage, process state, local cache, in-flight requests. |
| **Deployment rollout** | Tạo ReplicaSet/revision mới và thay replicas theo strategy. | Nhiều process cùng thay; capacity và traffic phân phối lại. |
| **StatefulSet member** | Restart/recreate một replica có identity/volume ổn định. | Leader/follower role, attach/detach volume, recovery time. |
| **VM/host** | Reboot hệ điều hành và service. | Process, memory, kernel state, network sessions, local buffers. |
| **Database instance** | Restart engine hoặc failover. | Connections, transactions chưa commit, recovery/replay, leader role. |
| **Queue worker** | Dừng consumer và khởi chạy lại. | In-flight message, lease/visibility timeout, ack state, retry. |
| **Cache node** | Restart node/service. | Entries chưa persist, topology, replica promotion, cold cache. |
| **Gateway/proxy/sidecar** | Restart proxy hoặc reload config. | Active connections, TLS sessions, routing state, buffers. |

### Restart, reload, recycle và failover khác nhau

- **Restart:** kết thúc process/instance và tạo lại.
- **Reload:** nạp lại cấu hình hoặc tài nguyên trong process nếu ứng dụng hỗ trợ; có thể không thay process.
- **Recycle connection pool:** đóng và tạo connection mới, thường không cần restart toàn ứng dụng.
- **Rollout:** thay phiên bản hoặc template của nhiều replicas theo chiến lược triển khai.
- **Failover:** chuyển vai trò phục vụ sang instance khác; không nhất thiết restart instance cũ.
- **Scale:** thay đổi số replicas/instances; scale up không giống restart.
- **Rollback:** chuyển về revision/config trước đó; restart đơn thuần không phải rollback.

Hãy chọn thao tác nhỏ nhất giải quyết được symptom theo thiết kế. Nếu chỉ TLS context hoặc connection pool chưa reload, restart toàn fleet có thể gây gián đoạn không cần thiết. Nếu process deadlock, reload config có thể không đủ.

## 2. Vì sao restart có thể giúp — và vì sao có thể gây hại?

### Trường hợp restart có thể hữu ích

- Process bị deadlock hoặc kẹt ở trạng thái không tự hồi phục.
- Memory leak hoặc resource leak đã làm instance vượt giới hạn.
- Thread pool hoặc connection pool ở trạng thái không thể phục hồi an toàn.
- Credential/config mới chỉ được nạp lúc startup và reload không được hỗ trợ.
- Một instance có local state lỗi, còn các replica khác khỏe và đủ capacity.
- Runtime cần phục hồi sau lỗi nội bộ đã được nhận diện, có runbook đã kiểm chứng.

### Trường hợp restart có thể che symptom hoặc khuếch đại sự cố

- Dependency như DB, identity provider, DNS hoặc API ngoài vẫn down.
- Lỗi nằm ở code/config mới, nên process mới khởi động lại cùng lỗi.
- Nhiều replicas restart cùng lúc, tạo cold-start hoặc connection storm.
- Cache mất nóng, database phải gánh toàn bộ read traffic.
- In-flight transaction/message bị bỏ dở và retry gây duplicate side effect.
- Process là nguồn duy nhất giữ thread dump, heap/core dump hoặc socket evidence.
- Restart làm mất forensic evidence khi có nghi ngờ compromise.
- Node có volume/network issue; restart không sửa hạ tầng gốc.

**Một lần restart thành công chỉ chứng minh process mới khởi động được.** Nó không chứng minh root cause đã được xử lý, dữ liệu đúng hoặc sự cố sẽ không tái diễn.

## 3. Quyết định restart: khôi phục, bằng chứng và an toàn

Trước khi hành động, IC/TL cần làm rõ:

1. **Tác động hiện tại:** người dùng không dùng được, chậm, dữ liệu sai, hay chỉ một instance lỗi?
2. **Mục tiêu:** đưa một replica về phục vụ, giải phóng resource, nạp credential hay containment?
3. **Bằng chứng sẽ mất:** process memory, active connections, local queues, ephemeral files, kernel state, current logs?
4. **Nguồn thay thế:** logs/metrics/traces/audit đã được gửi ra ngoài chưa? Có replica tương đương để so sánh?
5. **Dữ liệu đang xử lý:** request, transaction, message, file upload, batch job hoặc stream offset có thể dở dang?
6. **Dependency:** restart có tạo tải mới lên DB, cache, provider, identity service hoặc downstream?
7. **Capacity:** sau khi loại instance này, hệ thống còn đủ capacity và failure-domain redundancy?
8. **Scope:** một process, một Pod, một node, một region hay cả fleet?
9. **Quyền:** ai đề xuất, ai đánh giá kỹ thuật, ai phê duyệt và ai thực hiện?
10. **Điều kiện dừng:** metric, error, data anomaly hoặc capacity nào khiến Operator dừng rollout/restart?

### Ma trận quyết định

| Tình huống | Hướng ưu tiên | Khi nào restart được cân nhắc |
| --- | --- | --- |
| Một replica lỗi, replicas khác khỏe và đủ capacity | Drain/loại khỏi traffic, thu evidence, kiểm tra health. | Sau khi capture đủ evidence và xác nhận in-flight work. |
| Process deadlock, không phục vụ, không thể lấy dump kịp | Bảo toàn logs/traces/audit và xác định impact. | Restart có kiểm soát nếu tiếp tục giữ process gây hại lớn hơn. |
| Memory leak đang làm cạn node | Thu memory/process metrics, heap evidence nếu an toàn. | Khi capacity gần cạn và có phương án thay thế; canary một instance. |
| Dependency toàn hệ thống đang down | Giảm retry/concurrency, giữ process ổn định. | Chỉ nếu restart là bước bắt buộc sau khi dependency hồi. |
| Crash loop sau deploy | Pause rollout, so revision/config, giữ last known-good. | Restart không sửa binary/config lỗi; cân nhắc rollback/forward fix. |
| DB/queue state không rõ | Dừng thao tác gây side effect, gọi Data/DB Owner. | Sau khi xác định transaction/offset/replication semantics. |
| Nghi compromise hoặc credential misuse | Security containment và bảo toàn audit/evidence. | Theo chỉ đạo Security; restart không thay thế containment/forensics. |
| Chỉ cần nạp config/cert hỗ trợ reload | Thử reload/canary theo runbook. | Nếu ứng dụng không hỗ trợ reload hoặc reload thất bại. |

### Khi nào không nên chờ thu đủ bằng chứng?

Nếu process đang gây mất dữ liệu, tiếp tục ghi sai, làm cạn tài nguyên toàn node hoặc mở rộng security exposure, **containment/khôi phục có thể quan trọng hơn việc giữ nguyên trạng thái process**. IC phối hợp SME/Security/Data Owner, thu evidence khả thi trong khoảng thời gian an toàn rồi hành động theo policy. Không trì hoãn containment nguy cấp chỉ để có một bộ dump hoàn hảo.

## 4. Bằng chứng nào có thể mất khi restart?

Bằng chứng có mức độ volatile khác nhau. Hãy xác định nguồn nào được ghi bền vững, nguồn nào chỉ tồn tại trong process/node và nguồn nào bị rotation/retention xóa theo thời gian.

| Bằng chứng | Có thể mất khi restart? | Cách bảo toàn phù hợp |
| --- | --- | --- |
| Application logs đã ship | Thường không mất tại backend, nhưng buffer chưa ship có thể mất. | Xác minh collector/shipper lag và flush status nếu có. |
| Container stdout/stderr | Có thể mất khi container/pod bị garbage collect hoặc runtime rotate. | Lưu log hiện tại và previous logs trong quyền. |
| Kubernetes Events | Có TTL/retention ngắn, không phải kho audit lâu dài. | Ghi lại event và timestamp liên quan. |
| Metrics/time series | Thường đã lưu ngoài process, nhưng scrape gap có thể xảy ra. | Chụp khoảng thời gian và dashboard/query đã dùng. |
| Distributed traces | Có thể bị sampling hoặc export trễ. | Lưu trace IDs, spans và collector health. |
| Thread stacks | Mất khi process kết thúc. | Thread dump trước restart nếu runtime hỗ trợ và chi phí chấp nhận được. |
| Heap/process memory | Mất khi process kết thúc. | Heap/core dump chỉ khi cần, có quyền, đủ disk và kiểm soát dữ liệu. |
| Open sockets/connections | Mất khi process/host dừng. | Ghi connection counts, states, peer và errors; không nhất thiết lưu payload. |
| In-memory queue/cache | Mất trừ khi persist/replicate. | Xác định durability, drain hoặc snapshot theo thiết kế. |
| Temp files/ephemeral volume | Có thể mất khi Pod/container bị xóa. | Xác định mount/volume lifecycle; copy file cần thiết theo quyền. |
| Kernel/host state | Có thể mất khi reboot. | Thu journal, kernel logs, resource/network metadata trước reboot. |
| Audit/change history | Thường nằm ở hệ thống ngoài. | Ghi event IDs và link có quyền. |
| Database WAL/transaction | Engine có recovery mechanism nhưng restart ảnh hưởng transaction/availability. | DBA đánh giá checkpoint, replication và in-flight transaction. |
| Queue offsets/leases | Có thể timeout/rebalance khi consumer dừng. | Ghi partition/offset/ack state theo công cụ được phép. |
| Security volatile evidence | Tùy loại sự cố có thể cần snapshot, disk image, memory capture hoặc chain of custody theo playbook riêng. | Chuyển Security, bảo toàn audit/host evidence theo playbook. |

### Evidence hierarchy

1. **Durable evidence:** deployment history, audit logs, external logs, metrics, traces, database audit, change tickets.
2. **Short-retention evidence:** container logs, Kubernetes events, local journal buffers, agent buffers.
3. **Process-volatile evidence:** thread state, heap, in-memory queues, connection pool, runtime diagnostics.
4. **Host-volatile evidence:** kernel state, socket tables, process mappings, ephemeral storage.
5. **Security/forensic evidence:** tùy loại sự cố có thể cần snapshot, disk image, memory capture hoặc chain of custody theo playbook riêng.

Không phải mọi incident đều cần heap/core dump hoặc forensic image. Chỉ thu thập khi có câu hỏi điều tra cụ thể, đủ quyền, dung lượng và biện pháp bảo vệ PII/secret. Dump có thể chứa password, token, session cookie, dữ liệu khách hàng và private key trong memory.

## 5. Pre-restart evidence capture: bộ tối thiểu

Một bộ capture gọn thường đủ để trả lời restart có hợp lý và giúp hậu kiểm mà không tạo thêm rủi ro.

### Thông tin ngữ cảnh

- Incident ID, service, environment, region/zone, namespace/host.
- Tên workload, Pod/container/process, version/revision/image digest.
- Thời gian UTC và timezone, thời điểm symptom bắt đầu.
- Người đang điều phối, Operator, owner và approval/change ID.
- Tác động: error rate, latency, traffic, Ready/desired capacity, queue lag.
- Hành động gần đây: deploy, config, secret, scaling, failover, dependency change.

### Trạng thái kỹ thuật

- Process/container state, restart count, exit code/reason.
- Pod conditions, node conditions, events, scheduling, resource pressure.
- Logs hiện tại và logs của lần chạy trước nếu có.
- Metrics/trace IDs và khoảng thời gian liên quan.
- CPU, memory, file descriptors, thread count, connection pool, disk/network.
- Dependency health, auth/TLS result, DB/queue connectivity.
- In-flight requests, transactions, messages, jobs hoặc uploads.
- Các replica khác có cùng symptom không.

### Bằng chứng trước hành động

- Lưu query/dashboard/time range hoặc link restricted.
- Ghi timestamp của evidence, nguồn và owner.
- Ghi rõ evidence nào chưa thu được và lý do.
- Nếu cần thread/heap/core dump, xác định thời gian, disk, privacy, approval và nơi lưu.
- Xác nhận logs/metrics đã được ship; đừng giả định stdout đã bền vững.
- Chụp trạng thái trước change để so sánh sau restart.

## 6. Kubernetes: phân biệt container restart, Pod replacement và rollout

Trong Kubernetes, từ “restart pod” thường được dùng không chính xác. Cần xác định thao tác sẽ thay đổi container, Pod hay toàn bộ Deployment.

| Hành động | Tác động | Lưu ý |
| --- | --- | --- |
| Kubelet tự restart container | Container restart theo restartPolicy/probe/runtime failure. | Pod UID có thể giữ nguyên; container ID thay đổi. |
| Delete Pod do controller quản lý | Controller thường tạo Pod mới. | Pod UID/IP/local ephemeral state đổi; volume tùy loại có thể được mount lại. |
| Rollout restart Deployment | Thay Pod template annotation để kích hoạt rolling update. | Có thể restart nhiều replicas theo rollout strategy. |
| Scale Deployment về 0 rồi lên | Dừng toàn bộ replicas rồi tạo lại. | Có downtime/capacity loss; dễ gây cold-start storm. |
| Drain node | Evict workload phù hợp để bảo trì node. | PDB, topology, storage và capacity phải được xem xét. |
| Restart kubelet/container runtime | Tác động rộng tới node workloads. | Chỉ Platform/Cluster Owner theo runbook. |

### Thu bằng chứng read-only trước restart

~~~bash
# Xác minh context và target trước khi làm bất kỳ thay đổi nào.
kubectl config current-context
kubectl get pod -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
kubectl logs <pod-name> -n <namespace> -c <container-name> --since=30m
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous
kubectl get deployment <deployment-name> -n <namespace> -o yaml
kubectl get endpointslices -n <namespace>
~~~

Lệnh trên là ví dụ đọc trạng thái; output YAML/log có thể chứa environment variables, annotation, internal addresses hoặc dữ liệu nhạy cảm. Làm sạch trước khi chia sẻ. Không cần lấy toàn bộ manifest nếu chỉ cần revision, image và probe metadata.

### Các thao tác làm thay đổi trạng thái — ví dụ, không tự chạy

~~~bash
# Các lệnh dưới đây là MUTATING. Chỉ chạy theo change/approval hợp lệ.
kubectl delete pod <pod-name> -n <namespace>
kubectl rollout restart deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace>
~~~

- Lệnh xóa Pod không phải restart có semantics giống nhau cho mọi workload; controller có thể tạo Pod mới.
- Rollout restart tác động template và có thể thay nhiều replicas theo strategy.
- Rollout status chỉ quan sát rollout; nó không chứng minh business recovery.
- Trước thao tác, kiểm tra context, namespace, workload, replicas, PDB, maxUnavailable, maxSurge, readiness và available capacity.
- Với StatefulSet, kiểm tra ordinal, volume, leader/replica role và disruption policy.

## 7. Kubernetes: thu evidence từ container và Pod

### Phân biệt các trạng thái

- Running không đồng nghĩa process phục vụ đúng.
- Ready=False có thể khiến Pod không nhận traffic dù container còn chạy.
- CrashLoopBackOff là trạng thái backoff sau nhiều lần container exit; cần xem exit reason và previous logs.
- OOMKilled cho biết container bị kill do memory limit, không tự giải thích leak hay workload spike.
- Evicted liên quan node pressure; restart Pod ở node khác có thể tạm giảm symptom nhưng không sửa node pressure.
- ImagePullBackOff/ErrImagePull là lỗi lấy image, restart container không sửa registry/permission.
- CreateContainerConfigError có thể do config/secret reference; restart lặp lại không sửa nguồn lỗi.

### Evidence theo từng lớp

| Lớp | Evidence cần lưu |
| --- | --- |
| Pod | UID, node, phase, conditions, start time, labels/owner refs. |
| Container | ID, image digest, state, lastState, exit code, restart count. |
| Probe | Events, probe type, path/port, timeout, threshold, last transition. |
| Init container | Status, exit reason, logs, dependency/migration wait. |
| Resources | Requests/limits, throttling, OOM, node pressure, ephemeral storage. |
| Network | DNS, policy, endpoint, sidecar/proxy, connection errors. |
| Controller | Deployment revision, ReplicaSet, rollout history, PDB. |
| Service routing | Selector, EndpointSlice, ingress/mesh health. |

### Khi cần giữ Pod để điều tra

Nếu Pod là nguồn evidence duy nhất, có thể tạm loại khỏi traffic hoặc cô lập theo runbook trong khi giữ trạng thái để capture. Nhưng giữ một Pod lỗi chạy lâu có thể tiếp tục làm hỏng dữ liệu hoặc giữ resource. IC/TL cần cân bằng và đặt checkpoint rõ. Không giữ workload gây security exposure chỉ để lấy thêm logs.

## 8. Linux/systemd và VM: restart process hay restart host?

Trên VM, restart một service và reboot host có blast radius rất khác nhau. Process supervisor có thể restart service tự động; reboot host còn ảnh hưởng các service khác, kernel, storage và network.

### Read-only evidence

~~~bash
# Linux/systemd examples for authorized read-only diagnosis.
systemctl status <service-name> --no-pager
systemctl show <service-name> -p ActiveState -p SubState -p ExecMainStatus -p NRestarts
journalctl -u <service-name> --since "30 minutes ago" --no-pager
journalctl -k --since "30 minutes ago" --no-pager
ps -eo pid,ppid,stat,%cpu,%mem,etime,cmd
ss -s
df -h
free -m
~~~

Một số output có command arguments, usernames, hostnames hoặc path nhạy cảm. Không paste toàn bộ nếu không cần; lọc theo process/service và làm sạch.

### Restart và reboot khác nhau

- Restart service chỉ tác động unit và dependencies theo systemd policy.
- Reload có thể áp dụng config nếu service hỗ trợ.
- Restart host ảnh hưởng mọi process, mount, agent, network session và workload trên host.
- Nếu service được quản lý bởi orchestrator/cluster manager, restart trực tiếp trên host có thể xung đột với controller.
- Với VM trong cluster, đánh giá placement, quorum, anti-affinity và capacity vùng.

### Ví dụ lệnh mutating — không tự chạy

~~~bash
# Mutating actions; require approved change and confirmed target.
systemctl reload <service-name>
systemctl restart <service-name>
sudo reboot
~~~

Không dùng reboot như cách thử đầu tiên khi chỉ một service lỗi. Xác định service dependencies, shutdown timeout, restart policy và owner trước.

## 9. Restart loop, crash loop và restart storm

### Restart loop

Một process start rồi exit lặp lại. Restart có thể là hành vi của supervisor/orchestrator; nó không đồng nghĩa có người đang chủ động restart.

Cần kiểm tra:
- exit code/signal/reason;
- startup logs và previous logs;
- config/secret/permission;
- dependency readiness;
- resource limits và OOM;
- startup/liveness probe;
- image/build change;
- backoff và retry schedule.

### Restart storm

Nhiều replicas hoặc services restart đồng thời, thường do:
- liveness probe phụ thuộc DB/API ngoài;
- node/cluster event làm nhiều Pod bị evict;
- secret/cert update kích hoạt rollout fleet-wide;
- crash loop sau config deploy;
- autoscaler và restart controller tương tác;
- retry/health check đồng bộ tạo tải lên dependency.

### Cách giảm rủi ro

- Dùng startup/readiness/liveness đúng semantics.
- Giới hạn concurrency và rollout surge.
- Có jitter/backoff và bounded retries.
- Giữ healthy capacity và failure-domain diversity.
- Không restart toàn fleet để sửa một replica.
- Theo dõi dependency load trước và sau restart.
- Dừng rollout nếu SLO, capacity hoặc downstream vượt guardrail.

### Phân biệt liveness với readiness

Readiness cho biết instance có nên nhận traffic; liveness cho biết process cần được khởi động lại để hồi phục. Nếu liveness probe gọi database, DB outage có thể khiến mọi Pod restart. Readiness có thể false trong khi process vẫn khỏe; restart không nhất thiết giải quyết.

## 10. Stateful workloads: database, queue, stream và file processing

Restart stateful component cần hiểu rõ transaction và persistence semantics.

| Workload | Trạng thái có thể bị ảnh hưởng | Owner cần tham gia |
| --- | --- | --- |
| **Database** | In-flight transaction, WAL/recovery, replication, leader election, connection pool. | DBA/Data Owner. |
| **Message broker** | Partition leadership, consumer group, unacked messages, redelivery. | Messaging Owner. |
| **Queue worker** | Visibility timeout, lease, ack/nack, idempotency, retry count. | Application/Business Owner. |
| **Stream processor** | Checkpoint, offset, watermark, state store. | Data Platform Owner. |
| **File/batch worker** | Partial output, temp file, checkpoint, duplicate processing. | Batch/Data Owner. |
| **Cache** | Volatile entries, replication, cold start, stampede. | Cache Owner. |
| **Search/indexer** | Projection lag, consumer failure, backfill. | Search/Data Owner. |
| **Scheduler** | Lease/leader state, duplicate scheduled job. | Platform/Application Owner. |

### Database restart

Trước restart/failover, DBA đánh giá:
- transaction đang chạy và transaction commit status;
- replication lag/quorum/leader role;
- WAL/redo/undo recovery;
- connection count, pool saturation và retry behavior;
- storage/disk pressure;
- backup/recovery state và failover target;
- application behavior khi connection bị drop.

Không kill process database hoặc promote replica theo phản xạ. Restart có thể cần thiết, nhưng quyết định phải thuộc DBA/DB Incident Commander theo runbook.

### Queue consumer restart

Trước khi restart:
- xác định partition/queue và consumer group;
- ghi offset/ack/lease state theo công cụ được phép;
- xác định message đang in-flight và visibility timeout;
- kiểm tra idempotency và duplicate handling;
- kiểm tra poison message/retry loop;
- xác định shutdown grace period và drain semantics.

Một message chưa ack có thể được giao lại. Nếu handler đã tạo side effect nhưng chưa commit ack, retry có thể tạo duplicate. Restart worker không tự bảo đảm xử lý đúng một lần.

### StatefulSet và volume

Pod có thể được tạo lại nhưng volume vẫn tồn tại. Tuy nhiên detach/attach, filesystem recovery, leader election hoặc fencing có thể ảnh hưởng dữ liệu. Kiểm tra storage owner, mount status, volume attachment và consistency trước khi thay Pod/Node.

## 11. Graceful shutdown, drain và in-flight work

Một restart an toàn thường cần cho ứng dụng thời gian dừng nhận việc mới và hoàn tất việc đang xử lý.

### Shutdown sequence điển hình

1. Đánh dấu instance không nhận request mới hoặc loại khỏi routing.
2. Chờ load balancer/service discovery ngừng gửi traffic theo propagation delay.
3. Dừng nhận message/job mới.
4. Hoàn tất hoặc checkpoint in-flight work trong giới hạn thời gian.
5. Flush buffers/telemetry theo cơ chế đã thiết kế.
6. Đóng connection pool, file handles và background threads.
7. Thoát process trong grace period.
8. Khởi chạy process mới và thực hiện startup checks.
9. Chỉ đưa lại vào traffic khi readiness/business checks đạt.

### Những câu hỏi cần kiểm tra

- Load balancer có drain connections không?
- HTTP keep-alive, WebSocket hoặc gRPC streams xử lý thế nào?
- Queue consumer có pause và commit offset đúng không?
- Job có checkpoint/resume và idempotency không?
- Shutdown hook có timeout hữu hạn?
- Process bị SIGKILL sau grace period thì state nào mất?
- Telemetry buffer đã flush hay vẫn còn trong memory?
- Có thể mất event hoặc tạo duplicate side effect không?

Không phải ứng dụng nào cũng hỗ trợ graceful shutdown đúng. Cần test behavior khi nhận termination signal và khi shutdown timeout.

## 12. Thu thread dump, heap dump và core dump có chọn lọc

Dump có thể giữ bằng chứng process-volatile, nhưng cũng có thể:
- làm process dừng hoặc pause lâu;
- tiêu tốn CPU, memory và disk;
- gây thêm latency/outage;
- chứa PII, credentials, tokens, session cookie, encryption keys;
- làm đầy disk hoặc lộ dữ liệu khi upload.

### Khi nào cân nhắc?

| Artifact | Câu hỏi mà nó giúp trả lời | Rủi ro |
| --- | --- | --- |
| **Thread dump** | Deadlock, blocked threads, lock contention? | Có thể chứa tên thread, request context, stack path. |
| **Heap dump** | Memory leak, object retention, heap growth? | Có thể chứa dữ liệu nhạy cảm và rất lớn. |
| **Core dump** | Crash/native memory corruption? | Chứa memory toàn process, cần bảo vệ nghiêm ngặt. |
| **Profile/flight recording** | CPU, allocation, GC, runtime stalls? | Overhead và dữ liệu nội bộ. |
| **Packet capture** | Network handshake/latency/protocol? | Có thể chứa payload/token/PII; chỉ khi được phép và lọc scope. |

### Quy trình capture

- Có câu hỏi kỹ thuật cụ thể và owner phân tích.
- Xác định công cụ/phiên bản và tác động lên production.
- Kiểm tra disk space, storage encryption, access policy và retention.
- Có approval nếu artifact chứa dữ liệu nhạy cảm hoặc tác động hiệu năng.
- Ghi process ID, host/pod, thời gian UTC, build/revision và artifact checksum.
- Lưu vào nơi hạn chế quyền; không gửi file qua chat/email thông thường.
- Sau capture, xác minh artifact đọc được và có owner xử lý.
- Chỉ restart sau khi IC/TL quyết định evidence đã đủ hoặc việc tiếp tục giữ process nguy hiểm hơn.

### Khi không thể capture

Ghi rõ lý do: process đã chết, runtime không hỗ trợ, dung lượng không đủ, privacy approval chưa có hoặc thời gian incident không cho phép. Không giả vờ rằng evidence đã được bảo toàn.

## 13. Blast radius, capacity và failure domains

Restart một instance có thể làm tăng tải lên các instance còn lại. Trước khi loại instance khỏi service, tính:
- available/desired replicas;
- traffic và load hiện tại trên từng replica;
- maxUnavailable/maxSurge hoặc capacity tương đương;
- PDB, anti-affinity, zone/region distribution;
- connection pool và downstream capacity;
- startup duration/warmup cost;
- autoscaling delay;
- retry/reconnect behavior của clients.

### Ví dụ minh họa

Một service có 4 replicas, mỗi replica đang xử lý khoảng 25% traffic. Nếu restart 2 replicas cùng lúc, 2 replicas còn lại phải gánh gấp đôi tải trước khi tính đến retry và cache warmup. Nếu DB connection pool của mỗi replica mở 100 connections khi startup, restart đồng thời có thể tạo thêm 200 connection attempts trong một thời gian ngắn.

**Capacity đủ theo số replicas không nhất thiết đủ theo cold-start load.** Cần xem cả steady-state, warmup và downstream pressure.

### Stop conditions mẫu

- Ready/available capacity dưới ngưỡng policy;
- p95/p99 hoặc error rate vượt guardrail;
- DB connection pool/CPU/replication lag tăng quá mức;
- queue lag hoặc retry rate tăng liên tục;
- startup không hoàn thành trong budget;
- data correctness/synthetic transaction fail;
- restart gây lỗi trên failure domain khác.

Ngưỡng cụ thể phải lấy từ SLO/runbook của dịch vụ; ví dụ không thay thế ngưỡng production.

## 14. Khi restart là containment hay recovery?

Restart có thể đóng vai trò khác nhau:

- **Containment:** dừng process có hành vi gây hại hoặc cô lập instance.
- **Mitigation:** tạm đưa một replica khỏi trạng thái lỗi để giảm tác động.
- **Recovery:** đưa service về trạng thái phục vụ ổn định sau khi nguyên nhân đã được kiểm soát.
- **Diagnostic experiment:** thử nghiệm để kiểm tra giả thuyết, cần scope và điều kiện riêng.

Không gọi restart là “fix” nếu nó chỉ làm symptom biến mất tạm thời. Nếu process khởi động lại và tiếp tục dùng config/credential sai, incident có thể tái phát. Nếu restart giúp memory leak tạm hết, cần owner xử lý leak và giới hạn thời gian theo dõi.

## 15. Runbook quyết định restart theo từng bước

1. **Xác nhận incident:** symptom, impact, SEV, service và scope.
2. **Chọn mục tiêu:** containment, mitigation, recovery hay diagnostic.
3. **Xác định target:** process/container/Pod/VM/database/worker và failure domain.
4. **Kiểm tra healthy alternatives:** replica, region, failover, read-only mode hoặc traffic drain.
5. **Thu evidence tối thiểu:** logs, events, metrics, traces, process state, recent changes.
6. **Đánh giá volatility:** evidence nào sẽ mất và có cách capture an toàn?
7. **Đánh giá state:** in-flight requests, transactions, queue offsets, file writes, sessions.
8. **Đánh giá dependencies/capacity:** DB, cache, identity, provider, network và cold-start load.
9. **Chọn action nhỏ nhất:** reload, recycle connection, drain, restart một instance, rolling restart, rollback hoặc failover.
10. **Đặt guardrails:** target, scope, success criteria, stop condition, fallback.
11. **Xin approval/readback:** đúng approver, Operator xác nhận target/action.
12. **Thực hiện và quan sát:** một bước mỗi lần; ghi timestamp, kết quả và thay đổi.
13. **Verify recovery:** process, routing, SLO, business/data correctness và downstream.
14. **Theo dõi tái phát:** restart count, crash loop, resource trend, queue/backlog.
15. **Handoff/postmortem:** evidence links, unknowns, follow-ups, owner và deadline.

### Decision brief mẫu

~~~text
INC-309 | 09:42 ICT
Tác động: một replica checkout-api treo; 3 replicas còn lại đang phục vụ.
Mục tiêu: giảm tác động bằng cách loại replica lỗi và restart có kiểm soát.
Target: cluster-prod-a / namespace checkout / pod checkout-7d8f.
Evidence đã lưu: Pod events, current/previous logs, traces, CPU/memory,
thread count, request errors và deployment revision.
Evidence chưa thu: thread dump; process không phản hồi diagnostic endpoint.
State: không có queue consumer; request đang xử lý có timeout 30 giây.
Dependency: DB latency bình thường; healthy capacity còn đủ theo SLO.
Rủi ro: mất in-memory thread state và active connections trên pod.
Action đề xuất: drain một pod, chờ request timeout/drain, restart đúng pod.
Approver: theo service emergency change policy.
Operator: readback target, cluster, namespace và stop conditions.
Checkpoint: 09:50 ICT; nếu error/capacity vượt guardrail thì dừng.
~~~

## 16. Approval, Operator readback và audit

Restart production có thể là thao tác đơn giản về kỹ thuật nhưng tác động lớn. Cần xác định quyền theo policy:
- TL/SME đánh giá kỹ thuật và evidence;
- IC điều phối mục tiêu, scope và ưu tiên;
- approver có thẩm quyền phê duyệt change;
- Operator thực hiện và báo kết quả;
- Scribe ghi lại timeline/decision;
- Business Owner xác nhận outcome khi liên quan dữ liệu/nghiệp vụ.

### Readback mẫu

~~~text
Operator: Tôi xác nhận thao tác chỉ áp dụng cho pod checkout-7d8f,
cluster prod-a, namespace checkout, container api.
Tôi đã kiểm tra context, owner controller, replicas còn lại và PDB.
Evidence đã được lưu theo incident record.
Tôi sẽ drain/restart một instance theo CH-309, không restart Deployment
hoặc node. Sau hành động, tôi kiểm tra Ready, endpoints, SLO và synthetic
checkout. Nếu capacity hoặc error vượt guardrail, tôi dừng và báo IC.
~~~

Im lặng không phải approval. Nếu approver chính không phản hồi, dùng roster dự phòng hoặc pre-approved runbook đúng phạm vi. Nếu target/scope đổi, đánh giá và duyệt lại theo policy.

## 17. Thực hiện restart an toàn: canary và từng bước

Một mẫu triển khai có kiểm soát:

1. Ghi nhận baseline metrics và trạng thái healthy capacity.
2. Xác minh target và owner; tránh nhầm cluster/namespace/service.
3. Drain hoặc stop nhận việc mới nếu ứng dụng hỗ trợ.
4. Chờ in-flight requests/jobs hoàn tất trong grace period đã định.
5. Thực hiện đúng thao tác restart được duyệt trên một instance.
6. Theo dõi startup, readiness, dependency connections và error rate.
7. Chạy synthetic/business check an toàn.
8. So sánh với baseline và replicas đối chứng.
9. Chỉ tiếp tục instance kế tiếp khi guardrails đạt.
10. Dừng nếu xuất hiện crash loop, capacity loss, downstream saturation hoặc data anomaly.

### Vì sao canary quan trọng?

Một restart đơn lẻ có thể bộc lộ startup failure, secret mount lỗi, migration incompatibility hoặc cold-cache load. Nếu restart cả fleet ngay, mọi replica có thể cùng lỗi và không còn healthy capacity. Canary giữ lại khả năng phục vụ và cho phép dừng trước khi blast radius mở rộng.

## 18. Restart sau deploy: pause, rollback hay restart?

Nếu symptom bắt đầu sau release, restart cùng revision thường không giải quyết regression.

| Bằng chứng | Hướng cần đánh giá |
| --- | --- |
| Crash sau khi process load config mới | Config validation, revert config hoặc rollback theo compatibility. |
| New binary có exception tái hiện | Pause rollout, giữ revision khỏe, forward fix/rollback. |
| Pod không nạp Secret/ConfigMap mới | Kiểm tra source, mount, reload semantics; restart chỉ sau xác minh. |
| Image pull hoặc permission lỗi | Sửa registry/identity/config, restart không giúp. |
| Startup migration kẹt | Data/DB Owner kiểm tra migration và lock; không kill process bừa bãi. |
| Lỗi chỉ trên một node | Điều tra node/runtime/storage/network; restart Pod có thể che symptom. |
| Lỗi dependency toàn fleet | Giảm retry và phục hồi dependency; tránh restart đồng loạt. |

Rollback cũng là change có rủi ro. Kiểm tra database schema, event formats, secrets, feature flags và data written by new version trước khi quay lại revision cũ.
## 19. Security và forensic considerations

Nếu nghi process bị compromise, restart có thể xóa memory evidence, ephemeral malware artifacts hoặc network state. Tuy nhiên giữ process sống cũng có thể tiếp tục rò dữ liệu hoặc cho attacker duy trì truy cập.

### Khi có dấu hiệu security

- Chuyển cấp Security Incident Lead ngay.
- Làm theo containment/forensic playbook: isolate, preserve logs, snapshots hoặc memory evidence theo quyền.
- Không tự kill process, reboot host hoặc xóa file nếu Security chưa quyết định, trừ khi cần containment khẩn theo policy.
- Không kết nối từ máy điều tra tùy tiện hoặc chạy tool chưa được phê duyệt.
- Giữ chain of custody, timestamp, checksum và access log cho artifact.
- Không đưa secrets/PII vào bridge rộng.
- Sau containment, rotate/revoke credentials theo Security Owner; restart chỉ là một phần của remediation.

## 20. Tình huống 1 — Memory leak trên một replica

Một replica tăng memory liên tục và sắp bị OOM. Ba replicas khác khỏe. Process có thread/heap state hữu ích để xác định leak.

### Cân nhắc

- Nếu còn thời gian và dung lượng, capture heap/profile phù hợp có thể giúp xác định retained objects.
- Dump có thể rất lớn, làm process pause và chứa dữ liệu nhạy cảm.
- Nếu node sắp cạn và ảnh hưởng workloads khác, containment/loại replica khỏi traffic có thể ưu tiên.
- Đánh giá capacity sau khi drain một replica.
- Restart chỉ một replica sau khi evidence tối thiểu được lưu và owner chấp thuận.

### Sau restart

Theo dõi memory slope, GC, allocation rate, traffic và time-to-threshold. Nếu memory tăng lại theo cùng pattern, restart chỉ giảm symptom; cần fix leak hoặc giảm exposure.

## 21. Tình huống 2 — Deadlock và process không phản hồi

Một API replica không trả request. Health endpoint cũng timeout. Các replica khác còn phục vụ. TL nghi thread deadlock.

### Điều tra

- Lưu request/error timeline, process CPU/thread count và logs.
- Nếu runtime hỗ trợ, cân nhắc thread dump theo quyền và đánh giá pause/overhead.
- Kiểm tra lock contention, downstream calls và dependency latency.
- Drain khỏi traffic nếu có thể.
- Nếu capture không khả thi và process tiếp tục giữ tài nguyên/ảnh hưởng user, restart có kiểm soát.

### Bài học

Một lần restart có thể phục hồi request nhưng không giải thích lock cycle. Cần regression test, thread dump analysis và instrumentation. Nếu deadlock xuất phát từ dependency lock hoặc thread pool exhaustion, restart có thể tái phát ngay dưới tải.

## 22. Tình huống 3 — Dependency database đang down

Toàn bộ app replicas chờ database. Một người đề nghị restart tất cả Pod để “kết nối lại”.

### Phân tích

- DB health, connection errors, DNS/network, auth và failover status;
- số connection/retry đang mở;
- liveness probe có phụ thuộc DB không;
- retry policy có backoff/jitter không;
- app có healthy capacity khi DB hồi không;
- transaction nào đang pending hoặc client retry.

### Hướng xử lý

Giảm retry/concurrency, giữ process nếu còn ổn định, phối hợp DBA phục hồi DB. Khi DB healthy, chỉ restart/recycle connection pool nếu cần theo runbook và canary. Restart đồng loạt khi DB còn down có thể tạo connection storm ngay lúc DB hồi.

## 23. Tình huống 4 — CrashLoop sau thay đổi config

Một deployment vừa nhận config mới; process thoát ngay sau startup. Kubelet tự restart nhiều lần và events cho thấy lặp lại cùng exit code.

### Điều tra

- previous logs, exit code, config revision và source change;
- secret/config reference, schema validation và permission;
- Pod template/revision và healthy previous ReplicaSet;
- có migration hoặc dependency change cùng thời điểm không.

### Hướng xử lý

Pause rollout và giữ healthy revision. Restart cùng config lỗi sẽ lặp lại. Nếu rollback config an toàn, dùng change đúng quyền; nếu cần forward fix, canary trước. Kiểm tra dữ liệu hoặc schema đã thay đổi trong giai đoạn rollout.

## 24. Tình huống 5 — Queue worker restart có thể tạo duplicate

Worker xử lý payment event, đã gọi provider nhưng chưa ack message thì process bị treo. Restart làm message được giao lại.

### Điều tra

- partition/offset hoặc queue message ID;
- provider transaction status và idempotency key;
- ack/commit state, visibility timeout và retry count;
- side effect đã hoàn tất ở downstream chưa;
- DLQ và duplicate detection.

### Hướng xử lý

Business/Data Owner xác định transaction state trước replay. Restart consumer theo runbook và đảm bảo idempotency. Không purge queue hoặc reset offset để làm backlog biến mất; hành động đó có thể mất message hoặc tạo duplicate.

## 25. Tình huống 6 — Database restart trong khi transaction đang chạy

Database instance chậm, một số transaction dài. Restart có thể giải phóng trạng thái lỗi nhưng cũng kích hoạt crash recovery, failover và connection retries.

### Điều tra và phối hợp

- DBA xem transaction state, locks, replication, storage, WAL và backup;
- Application Owner xem retry/idempotency và connection pool;
- IC đánh giá availability, data integrity và failover capacity;
- Operator không tự kill DB process hoặc promote replica;
- Business Owner xác định giao dịch pending và đối soát sau recovery.

### Recovery

Xác minh DB recovery hoàn tất, replication/quorum ổn, connection pool được tạo lại có giới hạn, application errors giảm và transaction outcome được xác nhận. Một database port mở không chứng minh dữ liệu đã nhất quán hoặc ứng dụng đã phục vụ bình thường.

## 26. Tình huống 7 — Security incident trên host

Một host có dấu hiệu process lạ truy cập secret và mở outbound connections bất thường. Restart có thể xóa memory state, nhưng giữ host online có thể tiếp tục exfiltration.

### Ứng phó

- Gọi Security Incident Lead và theo containment playbook.
- Đánh giá isolate network, preserve snapshot/memory/disk evidence theo policy.
- Ghi host identity, process metadata, network destinations và audit timestamps.
- Không xóa process/file hoặc reboot host tùy tiện nếu có thể bảo toàn evidence an toàn.
- Nếu đang có exfiltration/active harm, containment có thể ưu tiên theo Security decision.
- Sau containment, rotate/revoke credential và đánh giá access logs.
- Chỉ đưa host/service trở lại sau integrity validation và remediation.

Restart không chứng minh host sạch. Cần xác minh root cause, persistence mechanisms, credential exposure và trust restoration.

## 27. Tình huống 8 — Restart toàn fleet tạo cold-start storm

Một team chạy rollout restart tất cả replicas sau khi cập nhật secret. Tất cả process cùng nạp config, warm cache và mở connection tới DB/identity provider. Downstream quá tải; startup probe fail và orchestrator tiếp tục restart.

### Điều tra

- rollout concurrency, maxUnavailable/maxSurge;
- startup duration, cache miss, connection rate và DB headroom;
- retry/backoff, probe semantics và dependency health;
- secret distribution/loaded version;
- available capacity theo zone.

### Khôi phục

Dừng rollout theo quyền, giữ healthy instances còn lại, giảm warmup/connection concurrency, phối hợp downstream và resume từng cohort sau khi guardrails đạt. Không tiếp tục restart fleet để “đồng bộ” khi dependency đang quá tải.

## 28. Truyền thông khi restart là mitigation

### Thông báo ban đầu

~~~text
[INC-309] 09:45 ICT — Đang điều tra
Một instance của dịch vụ checkout đang xử lý yêu cầu chậm và đã được
đưa ra khỏi luồng phục vụ để giảm tác động. Các instance còn lại tiếp tục
phục vụ trong khi đội ứng cứu thu thập bằng chứng và đánh giá phương án
khôi phục có kiểm soát. Cập nhật tiếp theo: 10:00 ICT.
~~~

### Sau restart canary

~~~text
[INC-309] 10:05 ICT — Đang theo dõi
Một instance đã được khởi động lại có kiểm soát và đang vượt qua các
kiểm tra kỹ thuật ban đầu. Đội tiếp tục theo dõi độ ổn định, tải hệ thống
phụ thuộc và kết quả giao dịch trước khi xác nhận phục hồi hoàn toàn.
Cập nhật tiếp theo: 10:20 ICT.
~~~

### Nội bộ kỹ thuật

~~~text
10:08 ICT | checkout-api pod checkout-7d8f
Evidence trước restart: events, current/previous logs, resource metrics,
trace IDs, thread count và deployment revision đã được lưu.
Action: một pod được drain/restart theo CH-309; không rollout fleet.
Đã xác minh: Pod Ready và Service có endpoint.
Chưa xác minh: p99 dưới tải peak và giao dịch timeout trước đó.
Owner: App TL + Business Owner. Stop condition: capacity/SLO guardrail.
IC A | Operator B | Scribe C | next checkpoint 10:20 ICT.
~~~

Không tuyên bố root cause đã sửa nếu restart chỉ làm process hoạt động lại. Nói rõ đâu là recovery tạm thời, đâu là điều đang điều tra và khi nào cập nhật.

## 29. Incident record và decision log mẫu

~~~yaml
# Ví dụ giả định; không chứa dữ liệu khách hàng hoặc secret.
incident_id: "INC-2026-309"
service: "checkout-api"
chapter: "Sự cố ứng dụng"
severity: "SEV-2 tạm thời theo policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T09:42:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
platform_owner: "D"
data_owner: "E"
operator: "F"
business_owner: "G"
impact:
  - "Một replica checkout-api không phản hồi"
  - "Ba replicas còn lại đang phục vụ, capacity cần theo dõi"
target:
  cluster: "prod-a"
  namespace: "checkout"
  workload: "checkout-api"
  pod: "checkout-7d8f"
  revision: "r42"
evidence:
  - "Pod events and conditions [restricted link]"
  - "Current and previous logs [restricted link]"
  - "Resource metrics and traces [restricted link]"
  - "Deployment history [restricted link]"
unknowns:
  - "Root cause của thread stall chưa xác nhận"
  - "Một số request timeout cần đối soát"
decision:
  id: "DEC-309"
  proposal: "Drain và restart một replica sau evidence capture"
  approval_state: "PENDING"
  guardrails:
    - "Không restart thêm replica khi capacity dưới policy"
    - "Dừng nếu DB latency hoặc error rate vượt guardrail"
    - "Xác minh transaction idempotency trước replay"
next_checkpoint: "2026-12-01T09:50:00+07:00"
~~~

approval_state: PENDING nghĩa là change cần duyệt chưa được thực thi. Sau approval, ghi event riêng gồm approver, timestamp, exact target, action và kết quả. Không sửa lịch sử để tạo cảm giác approval đã có trước.

### Timeline fact / hypothesis / decision

| Giờ ICT | Loại | Nội dung | Nguồn |
| --- | --- | --- | --- |
| 09:35 | Quan sát | Một replica tăng latency và không trả health check. | Metrics/health. |
| 09:38 | Bằng chứng | Pod events, logs và thread count được lưu. | Platform/App. |
| 09:40 | Giả thuyết | Process có thể deadlock. | App TL. |
| 09:42 | Quyết định | Drain một replica; giữ ba replicas khỏe. | IC/Approver. |
| 09:48 | Hành động | Restart đúng target sau readback. | Operator audit. |
| 09:50 | Kết quả tạm | Pod Ready, endpoint xuất hiện. | Platform. |
| 10:05 | Kiểm chứng | Synthetic pass; peak load và pending transactions còn theo dõi. | Business/SRE. |

## 30. Recovery criteria: process lên lại chưa đủ

| Lớp | Điều kiện đạt | Bằng chứng |
| --- | --- | --- |
| **Process/runtime** | Process/container start ổn, không crash loop/OOM bất thường. | State, exit code, restart count, startup logs. |
| **Orchestration/routing** | Pod/instance Ready, capacity đủ, traffic route đúng. | Conditions, endpoints, LB/mesh. |
| **Dependency** | DB/cache/identity/provider khỏe, retry/connection pool ổn. | Dependency metrics, handshake, pool health. |
| **SLO** | Error rate, latency, throughput và saturation đạt policy. | Dashboard và window đại diện. |
| **Business/data** | Giao dịch, queue, batch, dữ liệu và quyền đúng. | Synthetic/real journey, reconciliation, owner. |

### Các dấu hiệu chưa đủ để đóng incident

- Process active hoặc Pod Running;
- health endpoint trả 200;
- restart count không tăng trong vài phút;
- deployment rollout complete;
- cache hit rate phục hồi;
- một synthetic request thành công;
- người báo lỗi không còn online;
- queue backlog giảm do message bị bỏ hoặc load shedding.

### Theo dõi sau restart

- restart count và crash loop;
- startup duration, readiness flapping;
- CPU/memory/file descriptors/thread count;
- DB/cache/provider connections và retry;
- error/p95/p99 dưới tải đại diện;
- queue lag, duplicate, DLQ và pending transactions;
- các worker/cron/replica khác có cùng symptom;
- thời gian tới khi lỗi tái diễn nếu là leak hoặc credential issue.

## 31. Checklist trước, trong và sau restart

### Trước restart

- [ ] Có incident/owner, mục tiêu và lý do restart rõ.
- [ ] Đã xác định đúng target, cluster/host, namespace/service và revision.
- [ ] Đã đánh giá tác động, capacity và failure-domain redundancy.
- [ ] Đã lưu logs/events/metrics/traces/change history có liên quan.
- [ ] Đã cân nhắc thread/heap/core dump nếu có câu hỏi cụ thể và đủ quyền.
- [ ] Đã xác định in-flight requests, transactions, messages, jobs và data state.
- [ ] Đã kiểm tra dependency và nguy cơ restart/connection storm.
- [ ] Đã có approval, readback, fallback, guardrail và stop condition.
- [ ] Security/Data/DB Owner được gọi nếu cần.

### Trong restart

- [ ] Drain/stop nhận việc mới theo semantics của ứng dụng.
- [ ] Chỉ thực hiện đúng scope được duyệt.
- [ ] Ghi timestamp, action, Operator và kết quả.
- [ ] Theo dõi startup, Ready, endpoints và dependency load.
- [ ] Dừng nếu capacity/SLO/data guardrail bị vi phạm.
- [ ] Không mở rộng sang node/replica khác khi chưa đánh giá lại.

### Sau restart

- [ ] Process/runtime ổn định, không restart loop/OOM.
- [ ] Service routing/capacity đúng.
- [ ] Dependency connections và auth hoạt động.
- [ ] SLO đạt qua cửa sổ đại diện.
- [ ] Business transaction/queue/data được xác minh.
- [ ] Evidence trước/sau và audit được lưu.
- [ ] Tồn đọng có owner, deadline và reconciliation plan.
- [ ] Root cause/follow-up được ghi rõ; restart không bị gọi nhầm là permanent fix.

## 32. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Restart ngay khi thấy latency tăng. | Mất process evidence, không biết dependency hay app gây lỗi. | Triage, capture evidence tối thiểu, đánh giá scope. |
| Restart tất cả replicas cùng lúc. | Mất capacity và tạo cold-start/connection storm. | Canary, từng instance, guardrails. |
| Restart để sửa dependency đang down. | Retry storm và lặp lỗi. | Phục hồi dependency, giới hạn retry, restart khi cần. |
| Xóa Pod mà không hiểu controller/volume. | Mất ephemeral state hoặc gây disruption. | Xác định owner, storage, PDB và semantics. |
| Không lưu previous logs/events. | Mất bằng chứng ngắn hạn. | Capture trước khi Pod/container bị thay. |
| Heap dump tùy tiện. | Pause process, đầy disk, lộ dữ liệu. | Chỉ capture khi có câu hỏi, quyền và storage an toàn. |
| Restart queue worker rồi replay mù. | Duplicate side effects hoặc mất message. | Check offset/ack/idempotency và transaction state. |
| Restart database không có DBA. | Recovery/failover phức tạp, nguy cơ dữ liệu. | DBA/Data Owner dẫn dắt. |
| Bỏ qua graceful shutdown. | In-flight requests/jobs bị bỏ dở. | Drain, checkpoint, bounded shutdown. |
| Tin Pod Ready là recovered. | Business flow/dependency vẫn lỗi. | Recovery criteria nhiều lớp. |
| Coi restart là root cause fix. | Incident tái phát, không có corrective action. | Theo dõi recurrence và postmortem. |
| Không ghi Operator/approval. | Audit và timeline không đáng tin. | Readback, decision log, change ID. |
| Giữ process lỗi vì muốn lấy đủ dump. | Tác động người dùng/security tiếp tục tăng. | Cân bằng evidence với containment và safety. |

## 33. Bài tập thực hành

### Bài tập A — Một Pod lỗi, ba Pod khỏe

Một Pod tăng memory và latency; ba Pod khác khỏe, capacity còn 20%. Bạn sẽ thu evidence gì và có restart ngay không?

*Gợi ý:* Xem Pod conditions, logs, resource trend, thread/heap evidence nếu cần, in-flight work, capacity sau drain và dependency. Restart một instance có kiểm soát sau approval/guardrails nếu rủi ro giữ process cao hơn.

### Bài tập B — Database outage

Tất cả app replicas timeout DB. Một kỹ sư đề xuất restart fleet để làm mới connection pool. Bạn phản hồi thế nào?

*Gợi ý:* Xác minh DB/network/auth trước, giảm retry và giữ capacity; restart đồng loạt có thể tạo connection storm. Chỉ recycle/restart theo canary sau khi DB khỏe và có bằng chứng pool cần làm mới.

### Bài tập C — CrashLoop sau config change

Pod mới crash sau config deploy. Previous logs có lỗi parse config. Có nên delete Pod liên tục?

*Gợi ý:* Không. Pause rollout, giữ revision khỏe, sửa/rollback config theo compatibility và approval; restart cùng config sẽ tái diễn.

### Bài tập D — Queue worker chưa ack

Worker đã gọi payment provider nhưng chưa ack message. Restart có thể giao message lại. Cần xác minh điều gì trước khi retry?

*Gợi ý:* Transaction status, idempotency key, provider result, offset/ack/visibility timeout, duplicate handling và Business/Data Owner.

### Bài tập E — Security evidence

Host có process lạ và outbound connections bất thường. Restart host sẽ khôi phục service nhanh. Ai quyết định và evidence nào cần giữ?

*Gợi ý:* Security Incident Lead/IC theo forensic playbook; đánh giá isolate, memory/disk snapshot, logs/audit, network metadata và chain of custody. Cân bằng containment với evidence preservation.

### Bài tập F — Game Day 30 phút

Phân vai IC, TL, App Owner, Platform, DBA, Operator, Security, Business và Scribe. Người hướng dẫn đưa inject:

1. **Phút 0:** Một replica API không phản hồi, ba replica còn phục vụ.
2. **Phút 4:** Memory tăng liên tục; node còn ít headroom.
3. **Phút 8:** Thread dump có thể giúp điều tra nhưng cần thời gian và dung lượng.
4. **Phút 12:** DB latency bắt đầu tăng do retry từ app.
5. **Phút 16:** Có đề nghị restart toàn Deployment.
6. **Phút 20:** IC yêu cầu decision brief, capacity và stop conditions.
7. **Phút 24:** Approver duyệt drain/restart một Pod sau evidence capture tối thiểu.
8. **Phút 27:** Pod Ready nhưng p99 và DB pool vẫn cao.
9. **Phút 30:** IC quyết định tiếp tục monitoring, không restart thêm; giao owner xử lý memory trend và giao dịch tồn.

Đánh giá: nhóm có giữ evidence, chọn đúng scope, bảo vệ capacity, đọc dependency load, readback và xác nhận business recovery không?

## 34. Phòng ngừa và postmortem không đổ lỗi

### Thiết kế restart an toàn

- Application hỗ trợ graceful shutdown, bounded drain và checkpoint.
- Readiness/liveness/startup probes đúng semantics.
- Retry/backoff/jitter và connection pool có giới hạn.
- Rolling strategy/PDB/failure-domain capacity được kiểm thử.
- Worker idempotency và message acknowledgement rõ.
- Startup dependency checks không tạo connection storm.
- Local state có thể tái tạo hoặc được persist đúng semantics.

### Observability và evidence readiness

- Logs được ship bền vững và có retention phù hợp.
- Events, metrics, traces có timestamp đồng bộ.
- Process/runtime diagnostics có runbook và giới hạn overhead.
- Dashboard ghi restart count, exit reason, startup duration và resource trends.
- Có evidence checklist theo service/workload type.
- Dump/snapshot storage có encryption, access control và retention.
- Incident record lưu link evidence, không copy secrets/PII.

### Câu hỏi postmortem

1. Restart được đề xuất để đạt mục tiêu nào: containment, mitigation hay recovery?
2. Vì sao process/instance rơi vào trạng thái cần restart?
3. Evidence nào mất, evidence nào được giữ và tại sao?
4. Có thể reload/drain/recycle một phần thay vì restart rộng không?
5. Restart có gây retry storm, connection storm hoặc mất capacity?
6. In-flight transactions/messages/jobs được xử lý đúng?
7. Dependency có phải nguyên nhân gốc khiến restart không giúp?
8. Approval, Operator readback và stop conditions có rõ?
9. Recovery đã xác minh business/data/SLO hay chỉ process health?
10. Runbook có ghi rõ thao tác mutating và hậu quả?
11. Có cần cải thiện dump tooling, log shipping hoặc evidence retention?
12. Ai sở hữu corrective action và phép thử lại?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Restart xóa previous logs trước khi thu. | Evidence capture checklist và log retention. | Game Day Pod replacement. |
| Liveness phụ thuộc DB. | Tách readiness/liveness và dependency checks. | Chaos test DB outage không restart fleet. |
| Restart fleet tạo connection storm. | Rollout concurrency, jitter và bounded pool warmup. | Test cold-start burst. |
| Worker restart gây duplicate. | Idempotency/checkpoint/ack design. | Kill worker giữa side effect và ack. |
| Không có graceful shutdown. | Drain hooks, bounded shutdown và checkpoint. | Termination test dưới tải. |
| Không có capacity guardrail. | Restart decision matrix và stop conditions. | Tabletop mất một zone/replica. |
| Dump chứa secret không được kiểm soát. | Secure artifact storage, access/retention policy. | Security review và access audit. |
| Restart bị coi là fix cuối cùng. | Recurrence tracking và root-cause action owner. | Kiểm tra symptom tái diễn sau restart. |

Mỗi action cần **owner, deadline, điều kiện hoàn thành và phép thử lại**. Không đổ lỗi cho người trực đã restart dưới áp lực; hãy cải thiện telemetry, quyền quyết định, runbook, graceful shutdown và khả năng giữ bằng chứng.

## Ghi nhớ

**Restart là một biện pháp thay đổi trạng thái có thể giúp giảm tác động, nhưng cũng có thể làm mất bằng chứng, bỏ dở giao dịch và khuếch đại tải.** Trước khi restart, xác định mục tiêu, target, blast radius, evidence volatility, in-flight work, dependency capacity, approval và stop conditions. Thu logs/events/metrics/traces và process evidence cần thiết trong giới hạn an toàn; dump có thể chứa secrets/PII và gây overhead. Phân biệt restart process/container/Pod/Deployment/VM/database/worker; ưu tiên thao tác nhỏ, canary, drain và graceful shutdown khi phù hợp. Không restart fleet để xử lý dependency outage, crash loop do config hoặc stateful workload chưa rõ transaction semantics. **Recovery chỉ đủ khi runtime ổn, routing/capacity đúng, dependency và SLO đạt, business/data integrity được xác nhận và phần tồn có owner.** Postmortem không đổ lỗi chuyển bài học thành evidence checklist, restart guardrails, graceful shutdown, idempotency và runbook tốt hơn.
