# Quản lý cập nhật bản vá và thay thế tài nguyên có kiểm chứng

Máy chủ, container image, thư viện, firmware, chứng thư và tài nguyên hạ tầng đều có vòng đời. Lỗ hổng bảo mật mới được công bố, phiên bản nền tảng hết hỗ trợ, phần cứng suy giảm hoặc một tài nguyên không còn đáp ứng capacity. Nếu nhóm vận hành cập nhật tùy tiện, dịch vụ có thể ngừng hoạt động, dữ liệu bị mất hoặc phiên bản mới tạo ra lỗi tương thích. Nếu trì hoãn mọi thay đổi vì sợ rủi ro, hệ thống tiếp tục phơi nhiễm với lỗ hổng và lỗi đã biết.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, cần quản lý cập nhật bản vá và thay thế tài nguyên như các quy trình vận hành có kiểm soát. Mỗi thay đổi phải có inventory và owner, lý do, mức độ ưu tiên, target cụ thể, điều kiện đầu vào, kế hoạch triển khai theo giai đoạn, giới hạn tác động, cách xác minh và phương án phục hồi. Thành công không chỉ là lệnh cập nhật chạy xong; nhóm phải chứng minh tài nguyên đã ở trạng thái mong muốn, dịch vụ và dữ liệu vẫn đúng, các rủi ro còn lại được xử lý và bằng chứng được lưu.

## Phân biệt patching, upgrade và resource replacement

Các hoạt động này thường nằm trong cùng lịch bảo trì nhưng có phạm vi khác nhau:

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| Patching | Áp dụng bản sửa lỗi hoặc cập nhật bảo mật trong cùng nhánh/phiên bản được hỗ trợ | OS security update, package fix, firmware security patch |
| Minor/maintenance upgrade | Cập nhật phiên bản nhỏ hoặc maintenance release, có thể thay đổi hành vi | Database minor version, runtime patch release |
| Major upgrade | Chuyển sang phiên bản chính mới, có thể thay đổi API, schema hoặc compatibility | Java runtime major version, database major version |
| Configuration change | Thay đổi cấu hình để bật/tắt hành vi hoặc kiểm soát | TLS policy, kernel parameter, feature flag |
| Resource replacement | Thay một tài nguyên bằng tài nguyên mới hoặc tương đương | Thay VM, node, disk, load balancer, certificate hoặc cloud instance |
| Rebuild/reimage | Tạo lại tài nguyên từ image hoặc cấu hình chuẩn | Rebuild node từ golden image, recreate container host |

Patch thường có phạm vi hẹp hơn major upgrade nhưng vẫn có thể yêu cầu restart, thay đổi kernel, cập nhật dependency hoặc làm mất kết nối tạm thời. Resource replacement có thể kéo theo chuyển dữ liệu, identity, network, routing, capacity và ownership. Runbook cần nêu đúng loại thay đổi để chọn cách kiểm thử và phục hồi phù hợp.

## Thiết lập inventory và ownership cho tài nguyên

Không thể quản lý patch hoặc thay thế đáng tin cậy nếu không biết tài nguyên nào tồn tại, đang chạy phiên bản nào và thuộc trách nhiệm của ai.

Inventory nên bao gồm:

- Asset/resource ID và loại tài nguyên.
- Service, component, environment, account/project và region.
- Owner kỹ thuật, service owner và business contact.
- OS, firmware, runtime, package, image digest hoặc software version.
- Vendor/product, support status và end-of-life date.
- Network zone, exposure, data classification và dependency.
- Criticality, SLO, maintenance window và recovery tier.
- Patch baseline, trạng thái cập nhật và lần scan gần nhất.
- Backup/snapshot, replication và cách khôi phục.
- Configuration source, image/template và automation quản lý.
- Exception, compensating control và ngày hết hạn.

Nguồn inventory có thể là CMDB, cloud asset inventory, container registry, endpoint management, vulnerability scanner, package manager hoặc Infrastructure as Code. Các nguồn cần được đối chiếu vì một máy có thể tồn tại trong cloud inventory nhưng không còn được service catalog quản lý; một container image có thể được deploy dù tag trùng tên đã trỏ sang digest khác.

### Xác định nguồn dữ liệu chuẩn

Với từng thuộc tính, nêu rõ nguồn authoritative:

| Thuộc tính | Nguồn có thể dùng |
|---|---|
| Owner và criticality | Service catalog/CMDB đã được owner xác nhận |
| Runtime version thực tế | Agent inventory, package manager hoặc host inspection |
| Container image đang chạy | Workload spec và immutable image digest |
| Desired configuration | Git/IaC/configuration management repository |
| Vulnerability finding | Scanner, vendor advisory và security bulletin |
| Support/end-of-life | Vendor lifecycle policy |
| Maintenance approval | Change management system |
| Kết quả triển khai | Deployment tool, host state và validation evidence |

Không coi trạng thái trong ticket là bằng chứng duy nhất rằng tài nguyên đã được cập nhật. Ticket có thể đã đóng trong khi một node bị bỏ sót hoặc workload vẫn chạy image cũ.

## Ưu tiên bản vá theo rủi ro

Không phải mọi bản vá đều cần triển khai ngay lập tức. Thứ tự ưu tiên phải phản ánh khả năng khai thác, mức phơi nhiễm và tác động kinh doanh nếu bị xâm nhập hoặc nếu bản vá gây lỗi.

Các yếu tố cần đánh giá:

- Mức độ nghiêm trọng của lỗ hổng và vendor advisory.
- Có exploit công khai hoặc dấu hiệu khai thác thực tế không.
- Tài nguyên có public exposure, trust boundary hoặc dữ liệu nhạy cảm không.
- Lỗ hổng có thể bị khai thác từ xa, không cần xác thực hoặc qua dependency phổ biến không.
- Có mitigations như network restriction, WAF rule, feature disable hoặc isolation không.
- Tài nguyên thuộc service critical, shared platform hay control plane không.
- Bản vá có yêu cầu restart, migration hoặc thay đổi compatibility không.
- Khả năng triển khai an toàn và phương án phục hồi.
- Yêu cầu pháp lý, hợp đồng và thời hạn vendor support.

CVSS là một tín hiệu kỹ thuật hữu ích nhưng không tự quyết định lịch triển khai. Một finding có điểm cao trên package không được sử dụng trong runtime có thể có mức ưu tiên khác với lỗ hổng điểm thấp hơn nhưng đang bị khai thác trên dịch vụ public. Ngược lại, không được tự kết luận một lỗ hổng không ảnh hưởng chỉ vì scanner không phát hiện exploit.

### Ma trận ưu tiên tham khảo

| Mức | Tình huống | Hành động |
|---|---|---|
| Emergency | Đang bị khai thác, ảnh hưởng tài nguyên exposed/critical hoặc có advisory yêu cầu xử lý khẩn | Kích hoạt emergency change, áp dụng mitigation ngay và vá theo cửa sổ khẩn cấp |
| Critical | Rủi ro cao, có exploit khả thi hoặc ảnh hưởng nhiều tài nguyên quan trọng | Ưu tiên rollout sớm, có deadline và escalation nếu không đạt |
| High | Lỗ hổng đáng kể, exposure hoặc business impact có thể kiểm soát | Đưa vào maintenance window gần nhất, theo dõi SLA remediation |
| Normal | Rủi ro thấp hơn, có điều kiện khai thác hạn chế hoặc tài nguyên ít critical | Gom theo batch/chu kỳ patch định kỳ |
| Deferred by exception | Chưa thể vá do compatibility hoặc dependency | Ghi risk owner, compensating control, expiry và ngày review |

Các mốc thời gian cụ thể phải do tổ chức xác định theo policy và nghĩa vụ của mình. Nếu vendor advisory chỉ rõ phiên bản bị ảnh hưởng hoặc yêu cầu một thứ tự nâng cấp, tuân theo hướng dẫn đó sau khi đánh giá tương thích.

### Quản lý exception

Một bản vá có thể bị trì hoãn vì chưa có phiên bản tương thích, vendor chưa hỗ trợ, cần migration hoặc rủi ro downtime lớn. Exception phải có:

- Finding/advisory và tài nguyên bị ảnh hưởng.
- Lý do chưa thể vá và bằng chứng kỹ thuật.
- Business/security impact và mức rủi ro còn lại.
- Compensating controls, ví dụ isolation, access restriction hoặc disable feature.
- Người có thẩm quyền chấp nhận rủi ro.
- Owner triển khai phương án xử lý.
- Deadline, ngày hết hạn và lịch review.
- Điều kiện thu hồi exception hoặc escalation khi rủi ro tăng.

Không dùng exception vô thời hạn. Khi có exploit mới, tài nguyên đổi exposure hoặc mitigation không còn hiệu quả, phải đánh giá lại ngay.

## Lập kế hoạch patch theo vòng đời

Quy trình patch nên đi qua các bước thống nhất để tránh bỏ sót tài nguyên và giữ được khả năng truy vết.

~~~mermaid
flowchart TD
    A[Inventory và phát hiện advisory] --> B[Đánh giá ảnh hưởng và ưu tiên]
    B --> C[Chọn patch/version và kiểm tra compatibility]
    C --> D[Chuẩn bị change, backup và rollback]
    D --> E[Kiểm thử lab/staging]
    E --> F{Test và readiness đạt?}
    F -- Không --> G[Điều tra, điều chỉnh hoặc exception]
    G --> C
    F -- Có --> H[Canary hoặc pilot]
    H --> I[Quan sát health, SLI và error]
    I --> J{Guardrails đạt?}
    J -- Không --> K[Stop rollout và recovery]
    J -- Có --> L[Rollout theo batch]
    L --> M[Verify toàn bộ target]
    M --> N[Đóng change, cập nhật inventory và evidence]
~~~

### Bước 1: Phát hiện và lập danh sách target

Tạo danh sách tài nguyên bị ảnh hưởng từ advisory và inventory. Xác định phiên bản hiện tại, phiên bản đích, service owner và dependency. Dùng immutable ID hoặc digest để tránh nhầm tài nguyên có tên giống nhau.

Trước khi triển khai, xác nhận số lượng target và tổng số target dự kiến. Ví dụ nếu inventory cho thấy 24 node nhưng change chỉ liệt kê 22 node, phải hiểu rõ hai node bị loại trừ trước khi bắt đầu.

### Bước 2: Đánh giá compatibility và prerequisite

Kiểm tra:

- Supported upgrade path và version compatibility matrix.
- OS/kernel/runtime dependency.
- Agent, driver, extension và monitoring compatibility.
- API, protocol, TLS và cipher compatibility.
- Database schema, replication và client compatibility.
- Dung lượng trống, reboot requirement và thời gian downtime.
- License, quota và vendor support entitlement.
- Thứ tự patch nếu có dependency hoặc version constraint.

Không giả định bản vá mới nhất luôn tương thích với mọi workload. Đọc release notes, known issues và vendor instructions; kiểm thử trên môi trường đại diện trước khi triển khai production.

### Bước 3: Xác định maintenance window và thông báo

Change record cần ghi:

- Mục tiêu, lý do và phạm vi.
- Target resource IDs và version hiện tại/đích.
- Thời gian bắt đầu/kết thúc, timezone.
- Người thực hiện, approver, reviewer và service owner.
- Impact dự kiến, degraded mode và nhóm người dùng bị ảnh hưởng.
- Dependency, maintenance chồng lấn và blackout period.
- Precondition, stop condition, rollback/recovery.
- Kênh cập nhật trạng thái và người nhận thông báo.

Thông báo phải nêu ảnh hưởng thực tế, không chỉ thông báo “bảo trì hệ thống”. Với thay đổi có thể làm giảm redundancy, cần thông báo nhóm chịu trách nhiệm về SLO và capacity.

### Bước 4: Chuẩn bị trạng thái trước thay đổi

Lưu baseline:

- Health/readiness và số replica/node healthy.
- Error rate, latency, throughput và business completion.
- Capacity headroom, CPU/memory/disk/network.
- Queue backlog, connection count và replication lag.
- Current version, config revision, image digest và resource ID.
- Backup/snapshot hoặc recovery point nếu phù hợp.
- Active incident, deployment và maintenance khác.

Baseline giúp phân biệt lỗi đã tồn tại trước patch với regression do patch. Nếu dịch vụ đang có incident hoặc không đủ capacity dự phòng, hoãn thay đổi thường xuyên hoặc xin quyết định emergency rõ ràng.

## Kiểm thử trước khi patch production

Mục tiêu kiểm thử là phát hiện lỗi tương thích và xác minh phương án triển khai/phục hồi trước khi mở rộng phạm vi.

Các cấp kiểm thử có thể gồm:

- **Artifact validation:** checksum/signature, source, package version, image digest và provenance.
- **Lab test:** cài đặt trên môi trường cô lập, kiểm tra reboot, service start và dependency.
- **Staging test:** chạy smoke test, integration test và workload gần thực tế.
- **Compatibility test:** xác minh client, agent, driver, API, schema và protocol.
- **Performance test:** so sánh latency, throughput, resource usage và startup time.
- **Security test:** xác minh vulnerability đã được xử lý và không xuất hiện cấu hình yếu hơn.
- **Recovery test:** kiểm tra rollback, rebuild hoặc restore trong điều kiện có thể.

Kiểm thử cần tập trung vào chức năng chịu ảnh hưởng. Patch kernel có thể yêu cầu kiểm tra network driver, storage, boot và observability agent. Patch database có thể cần kiểm tra query plan, replication, extension và backup. Patch thư viện TLS có thể ảnh hưởng kết nối đến vendor hoặc client cũ.

### Xác định tiêu chí đạt

Trước khi chạy test, ghi rõ:

- Service và chức năng cần kiểm tra.
- Version/artifact đang được thử.
- Kết quả mong đợi và ngưỡng chấp nhận.
- SLI hoặc business metric cần quan sát.
- Thời lượng quan sát.
- Lỗi nào buộc phải dừng.
- Người phê duyệt kết quả.

Không chỉ xác nhận package manager báo “installed”. Phải xác minh tiến trình thực sự đang chạy phiên bản mong muốn và chức năng nghiệp vụ vẫn hoạt động.

## Triển khai theo giai đoạn và giới hạn blast radius

Rollout theo giai đoạn giúp phát hiện regression sớm và hạn chế số tài nguyên cùng bị ảnh hưởng.

Một chiến lược điển hình:

1. Lab hoặc staging.
2. Pilot trên một tài nguyên không critical hoặc nhóm nội bộ.
3. Canary trên một tỷ lệ nhỏ của production.
4. Batch theo zone, cluster, service hoặc nhóm tài nguyên.
5. Mở rộng sau mỗi lần đánh giá health và SLI.
6. Hoàn tất và xác minh toàn bộ inventory.

Không triển khai đồng thời trên tất cả node nếu hệ thống cần quorum hoặc redundancy để hoạt động. Với database cluster, control plane, identity service hoặc storage, thứ tự patch phải bảo đảm đủ thành viên khỏe và khả năng failover.

### Rolling update

Rolling update thay thế từng nhóm instance trong khi các instance khác tiếp tục phục vụ. Cần kiểm tra:

- `maxUnavailable` và `maxSurge` hoặc cơ chế tương đương.
- Readiness/liveness probe và startup time.
- Pod disruption budget hoặc maintenance policy.
- Capacity để reschedule workload.
- Connection draining và graceful shutdown.
- Version skew được hỗ trợ giữa node cũ/mới.
- Quorum, leader election và replication health.

Không xem pod Ready là bằng chứng duy nhất. Kiểm tra business request, error rate, queue processing và data correctness.

### Canary và progressive rollout

Canary đưa phiên bản mới đến một phần nhỏ traffic hoặc một nhóm workload trước. Chỉ mở rộng nếu các metric và hành trình nghiệp vụ đạt guardrails.

Ví dụ:

- 5% traffic trong 10 phút.
- 25% traffic sau khi canary ổn định.
- 50% traffic sau lần đánh giá tiếp theo.
- 100% khi error rate, latency và business completion nằm trong ngưỡng.

Các tỷ lệ và thời gian là ví dụ. Chọn theo traffic, khả năng phát hiện lỗi và blast radius. Với batch patch host, canary có thể là một node pool nhỏ thay vì phần trăm traffic.

### Guardrails và stop conditions

Dừng rollout khi:

- Error rate hoặc SLO burn rate vượt ngưỡng.
- p95/p99 latency hoặc business completion suy giảm đáng kể.
- Node/instance mới không healthy sau timeout.
- Quorum, replication hoặc failover readiness không đạt.
- Queue age, replication lag hoặc resource saturation tăng vượt giới hạn.
- Reboot loop, crash, kernel panic hoặc agent failure xuất hiện.
- Artifact/version/target không khớp change record.
- Capacity sau khi drain thấp hơn ngưỡng an toàn.
- Có incident mới hoặc change khác làm thay đổi trạng thái rủi ro.

Khi dừng, giữ nguyên trạng thái để điều tra, ngừng batch tiếp theo và gọi owner theo escalation. Không tự động retry liên tục một bản vá đã gây lỗi.

## Thay thế tài nguyên có kiểm chứng

Resource replacement thường có nhiều bước hơn patch vì cần tạo tài nguyên mới, chuyển workload hoặc dữ liệu, xác minh rồi mới loại bỏ tài nguyên cũ.

Các trường hợp thường gặp:

- Thay VM hoặc bare-metal host lỗi.
- Thay node trong Kubernetes node pool.
- Thay disk, volume hoặc storage device có dấu hiệu hỏng.
- Thay load balancer, network appliance hoặc gateway.
- Thay certificate, key hoặc service identity.
- Thay database replica hoặc chuyển sang instance mới.
- Rebuild một host từ golden image sau khi nghi ngờ compromise.

### Thiết kế replacement plan

Trước khi thay thế, xác định:

- Resource cũ và resource mới bằng immutable ID.
- Lý do thay và trạng thái sức khỏe của resource cũ.
- Service/workload đang phụ thuộc.
- Dữ liệu, volume, local state hoặc identity cần chuyển.
- Network, DNS, route, firewall và security group.
- Certificate, key, secret và service account.
- Capacity, quota, placement và failure domain.
- Thứ tự drain, detach, attach, sync, cutover và retire.
- Kế hoạch phục hồi nếu resource mới không hoạt động.

Không giả định resource mới có cùng hành vi chỉ vì cùng loại instance hoặc cùng kích thước. Image, firmware, disk performance, NIC, zone, storage class và security policy có thể khác.

### Drain trước khi thay

Với tài nguyên đang phục vụ traffic hoặc xử lý job:

1. Xác nhận capacity còn lại có thể nhận tải.
2. Ngừng nhận công việc mới hoặc đưa resource vào trạng thái không nhận traffic.
3. Chờ request, connection hoặc job đang chạy hoàn tất.
4. Xác nhận message đã được ack/checkpoint hoặc có cơ chế retry an toàn.
5. Di chuyển workload/dữ liệu theo quy trình.
6. Kiểm tra resource không còn giữ state duy nhất cần thiết.
7. Chỉ sau đó mới detach, terminate hoặc retire tài nguyên cũ.

Không force drain khi chưa hiểu tác động đến transaction, queue, session hoặc dữ liệu local. Nếu workload không hỗ trợ graceful shutdown, phải có phương án riêng.

### Chuyển dữ liệu và identity

Khi thay disk hoặc database node, xác minh:

- Snapshot/backup phù hợp và có thể khôi phục.
- Replication/synchronization hoàn tất.
- Checksum, row count hoặc integrity validation phù hợp.
- Ownership, permissions, encryption key và KMS policy.
- Mount point, filesystem, storage class và performance profile.
- Endpoint, DNS, connection string và client configuration.
- Replication lag và consistency trước cutover.

Khi thay certificate hoặc key:

- Xác định consumer và trust chain.
- Cấp credential mới theo quy trình được duyệt.
- Triển khai theo overlap window nếu giao thức hỗ trợ.
- Xác minh mọi consumer đã dùng credential mới.
- Thu hồi credential cũ và kiểm tra không còn traffic sử dụng.
- Lưu serial/fingerprint và thời điểm rotation, không lưu private key vào ticket.

### Cutover và retire tài nguyên cũ

Cutover chỉ được thực hiện khi tài nguyên mới đạt health, dữ liệu đồng bộ và owner chấp thuận. Chuyển traffic, endpoint hoặc workload theo từng bước; quan sát SLI và business metric sau mỗi bước.

Không xóa resource cũ ngay sau khi resource mới khởi động. Giữ trạng thái cũ trong khoảng thời gian an toàn nếu policy và chi phí cho phép, nhưng bảo đảm nó không tiếp tục nhận traffic hoặc ghi dữ liệu ngoài dự kiến. Khi validation hoàn tất:

- Thu hồi route, identity, credential và access không còn cần.
- Xóa hoặc archive dữ liệu theo retention policy.
- Cập nhật inventory, CMDB, monitoring và billing tags.
- Ghi resource ID mới và trạng thái retire của resource cũ.
- Xác nhận backup/restore và audit record vẫn đầy đủ.

## Ví dụ: thay Kubernetes node trong production

Giả sử node `worker-17` có lỗi disk và cần thay trong node pool `orders-workers`.

### Preconditions

- Xác nhận cluster, node ID, zone và node pool đúng.
- Node pool còn đủ capacity khi loại một node.
- Các pod còn lại healthy và có thể nhận workload.
- Queue backlog và oldest message age nằm trong giới hạn.
- Pod disruption budget cho phép drain.
- Không có deployment hoặc maintenance khác đang chạy trên cùng pool.
- Image mới đã được kiểm tra version, driver, agent và security baseline.

### Quyền và phạm vi

- SRE có quyền đọc node, pod, event và metric.
- Automation identity có quyền cordon/drain đúng node pool.
- Quyền tạo node mới giới hạn trong pool và zone được chỉ định.
- Không cấp cluster-admin nếu thao tác không cần quyền đó.
- Change record ghi rõ node cũ, node mới và nhóm workload bị ảnh hưởng.

### Các bước thực hiện

~~~bash
# Xác minh context và target
kubectl config current-context
kubectl get node worker-17 -o wide

# Kiểm tra pod đang chạy trên node
kubectl get pods -A --field-selector spec.nodeName=worker-17

# Ngừng schedule pod mới và drain theo policy
kubectl cordon worker-17
kubectl drain worker-17 --ignore-daemonsets --delete-emptydir-data

# Kiểm tra workload đã được reschedule
kubectl get pods -A -o wide
kubectl get nodes
~~~

Đây là ví dụ lệnh, không phải chuỗi lệnh áp dụng trực tiếp cho mọi cluster. Tùy workload, cần xem xét `emptyDir`, local persistent volume, daemonset, pod disruption budget, stateful workload và khả năng mất dữ liệu. Chỉ dùng tùy chọn cho phép xóa dữ liệu local khi đã xác nhận dữ liệu đó có thể tái tạo hoặc đã được bảo vệ.

Tạo node mới từ image đã duyệt, xác minh node condition, kubelet, CNI, CSI, monitoring agent, security agent và workload scheduling. Sau đó kiểm tra queue consumption, request success, latency và business completion. Chỉ xóa node cũ sau khi nhóm xác nhận không còn workload hoặc state cần thiết.

### Điều kiện dừng

- Drain bị chặn bởi PDB hoặc không thể hoàn tất job an toàn.
- Capacity còn lại không đủ.
- Pod không thể reschedule hoặc node mới không Ready.
- Queue age hoặc error rate tăng vượt ngưỡng.
- Phát hiện local state chưa được sao lưu.
- Node mới không đạt security baseline.

Nếu xảy ra, dừng việc thay node tiếp theo, đánh giá khả năng uncordon node cũ nếu nó vẫn an toàn và gọi platform/SRE owner. Không đưa node lỗi trở lại phục vụ chỉ để làm giảm backlog nếu có nguy cơ mất dữ liệu hoặc compromise.

## Rollback, roll-forward và phục hồi

Không phải patch hoặc replacement nào cũng có thể rollback bằng cách cài lại phiên bản cũ. Cần chọn phương án dựa trên trạng thái dữ liệu và compatibility.

### Rollback phù hợp khi

- Phiên bản cũ còn được hỗ trợ và tương thích với dữ liệu hiện tại.
- Thay đổi chưa tạo side effect không thể đảo ngược.
- Artifact cũ vẫn có sẵn và được xác minh.
- Cấu hình và dependency có thể quay về trạng thái trước.
- Có thể chuyển traffic hoặc workload về resource cũ an toàn.

### Roll-forward phù hợp khi

- Schema hoặc data format đã thay đổi không tương thích ngược.
- Patch đã thực hiện migration không thể đảo ngược.
- Phiên bản cũ có lỗ hổng hoặc đã hết hỗ trợ.
- Có fix tiếp theo an toàn hơn việc quay về trạng thái cũ.
- Resource cũ không còn đáng tin cậy hoặc bị compromise.

### Recovery thay vì rollback

Nếu resource cũ đã hỏng hoặc bị xâm nhập, không tái sử dụng nó chỉ để rollback. Có thể cần rebuild từ image sạch, restore dữ liệu từ backup đã xác minh, rotate credential và điều tra phạm vi ảnh hưởng.

Runbook cần ghi rõ quyết định ai có quyền chọn rollback/roll-forward, điều kiện dừng, data reconciliation, thời gian quan sát và cách xác minh trạng thái cuối.

## Xác minh sau patch hoặc replacement

Một thay đổi chỉ hoàn tất khi có bằng chứng về cả trạng thái tài nguyên và chất lượng dịch vụ.

### Kiểm tra trạng thái kỹ thuật

- Package, OS, firmware, runtime hoặc image digest đúng version đích.
- Tiến trình đang chạy đúng binary/runtime mới, không chỉ package database.
- Host/instance/node healthy, boot và service startup hoàn tất.
- Agent bảo mật, monitoring, logging và backup hoạt động.
- Configuration drift không xuất hiện ngoài dự kiến.
- Network, DNS, TLS và dependency connection thành công.
- Resource cũ được drain, detach hoặc retire đúng trạng thái.

### Kiểm tra dịch vụ và nghiệp vụ

- Health/readiness endpoint đạt.
- Synthetic check và smoke test đạt.
- Error rate, latency, throughput và saturation nằm trong guardrails.
- Queue backlog, replication lag và connection pool ổn định.
- Business transaction thành công và không có duplicate/lost operation.
- Dữ liệu có consistency/integrity theo tiêu chí.
- Alert và dashboard phản ánh đúng resource mới.
- Failover/redundancy vẫn hoạt động.

### Kiểm tra bảo mật và tuân thủ

- Vulnerability scanner xác nhận finding đã được xử lý hoặc trạng thái mới có lý do.
- Không tạo package, port, account hoặc privilege ngoài baseline.
- Credential cũ được thu hồi khi rotation/replacement hoàn tất.
- Encryption, key policy, audit và logging còn hoạt động.
- Exception có owner và expiry.
- Inventory và compliance evidence được cập nhật.

Không đóng change chỉ vì công cụ deployment báo thành công. Chờ đủ observation window phù hợp với service, kiểm tra metric trước/sau và lưu bằng chứng xác nhận.

## Runbook xử lý patch thất bại hoặc replacement không đạt

### Bước 1: Dừng mở rộng phạm vi

- Ngừng batch hoặc rollout tiếp theo.
- Giữ lại log, command output, artifact digest và trạng thái target.
- Xác định tài nguyên đã thay đổi và tài nguyên chưa thay đổi.
- Thông báo change owner, service owner và incident commander nếu có impact.

### Bước 2: Xác định failure mode

- Cài đặt thất bại, reboot loop hoặc service không khởi động.
- Compatibility issue với agent, driver, library hoặc dependency.
- Performance regression hoặc resource saturation.
- Data replication/synchronization không hoàn tất.
- Credential/certificate không được consumer chấp nhận.
- Routing hoặc health check vẫn trỏ đến resource cũ.
- Security baseline hoặc monitoring agent không hoạt động.

### Bước 3: Chọn phương án phục hồi

Đánh giá rollback, roll-forward, failback hoặc rebuild. Kiểm tra data state và side effect trước khi thực hiện. Với dữ liệu chưa rõ consistency, không chuyển traffic ghi trở lại một node cũ hoặc mới một cách tùy tiện.

### Bước 4: Xác minh phục hồi

Kiểm tra SLI, business transaction, data integrity, capacity, alert routing và redundancy. Nếu service chưa phục hồi trong mục tiêu, kích hoạt incident process và communication plan.

### Bước 5: Cập nhật change và inventory

Ghi rõ target thành công/thất bại, version thực tế, exception, owner và action item. Không để tài nguyên ở trạng thái “unknown” hoặc không được giám sát sau khi change kết thúc.

## Quản lý patch định kỳ và maintenance calendar

Một maintenance calendar giúp tránh patch dồn dập, giảm xung đột và bảo đảm người có trách nhiệm sẵn sàng.

Calendar nên có:

- Patch cycle và nhóm tài nguyên.
- Advisory/finding reference và priority.
- Target count, owner và environment.
- Maintenance window, timezone và blackout dates.
- Dependency, thứ tự và batch plan.
- Test readiness, approval và change ID.
- Rollback/recovery readiness.
- Người trực và kênh liên lạc.
- Trạng thái triển khai, exception và ngày hết hạn.
- Ngày xác minh lại hoặc scan sau patch.

Các nhóm có thể tổ chức patch cycle theo tháng, theo quý hoặc theo advisory khẩn cấp. Lịch cố định không thay thế quy trình emergency patch. Khi có exploit đang được khai thác, cần đánh giá ngoài chu kỳ và dùng emergency change process.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Inventory có owner, criticality, version và trạng thái support của từng tài nguyên.
- Nguồn inventory được xác định và có cách phát hiện tài nguyên bị bỏ sót.
- Vulnerability/advisory được ưu tiên theo exploitability, exposure và business impact.
- Exception có owner, compensating control, approval, expiry và review date.
- Patch/replacement plan có target ID, version, scope, dependency và maintenance window.
- Compatibility, vendor instructions, prerequisite và known issue đã được xem xét.
- Baseline health/SLI/capacity và backup/recovery point được ghi nhận.
- Lab/staging/pilot test có tiêu chí đạt và kết quả.
- Rollout có canary/batch, blast radius, guardrails và stop condition.
- Quyền thao tác theo least privilege và automation identity được xác định.
- Resource replacement có drain, data/identity transfer, cutover và retire plan.
- Rollback, roll-forward hoặc rebuild path đã được đánh giá và diễn tập khi phù hợp.
- Sau thay đổi có xác minh version thực tế, health, business flow, data integrity và security baseline.
- Change record và audit evidence truy vết được người thực hiện, approver, thời điểm và target.
- Inventory, CMDB, monitoring, alert, backup và ownership được cập nhật sau thay đổi.
- Có runbook khi patch thất bại hoặc resource mới không đạt.
- Maintenance calendar có owner, người trực, trạng thái và cách xử lý emergency.

Nếu không xác định được tài nguyên nào đã được patch, không chứng minh được dữ liệu đã đồng bộ khi thay thế hoặc không có phương án phục hồi khi rollout lỗi, thay đổi chưa đủ điều kiện để được xem là hoàn tất. ORR cần ghi rõ khoảng trống, phạm vi ảnh hưởng và điều kiện phải đáp ứng trước khi bàn giao production.

## Những sai lầm thường gặp

- **Chỉ dựa vào scanner:** không đối chiếu phiên bản thực tế, exposure và exploitability.
- **Chỉ dựa vào CVSS:** bỏ qua business impact và tình trạng khai thác.
- **Patch toàn bộ cùng lúc:** làm mất redundancy và tăng blast radius.
- **Không kiểm tra version skew:** các node mới/cũ không tương thích trong rollout.
- **Không lưu baseline:** khó xác định regression sau thay đổi.
- **Không xác minh tiến trình đang chạy:** package đã cập nhật nhưng process vẫn dùng binary cũ.
- **Drain mà không kiểm tra state:** mất job, session hoặc dữ liệu local.
- **Xóa resource cũ quá sớm:** không còn đường phục hồi khi resource mới lỗi.
- **Chuyển dữ liệu mà không kiểm tra consistency:** service hoạt động nhưng dữ liệu sai hoặc thiếu.
- **Rotate credential thiếu overlap:** consumer chưa cập nhật bị gián đoạn.
- **Rollback mù quáng:** schema hoặc side effect đã thay đổi không thể quay lại.
- **Đóng change khi deployment thành công:** bỏ qua SLI, business validation và security check.
- **Exception không hết hạn:** tài nguyên tiếp tục chạy phiên bản có rủi ro mà không được review.
- **Không cập nhật inventory:** CMDB và monitoring phản ánh trạng thái cũ.

## Duy trì quy trình sau go-live

Service owner chịu trách nhiệm về impact, SLO và quyết định maintenance cho service; asset/platform owner duy trì inventory, image baseline và patch mechanism; security/vulnerability management đánh giá advisory và remediation deadline; change manager kiểm soát approval và calendar; SRE/operations thực hiện rollout, theo dõi guardrails và xác minh; database/storage/network owner tham gia khi thay đổi tác động đến dữ liệu hoặc nền tảng.

Rà soát patch process khi có advisory khẩn cấp, thay đổi vendor support, nâng cấp nền tảng, thay đổi kiến trúc, chuyển region, đổi image baseline hoặc phát hiện tài nguyên ngoài inventory. Sau mỗi patch cycle, so sánh target dự kiến với target thực tế, kiểm tra tài nguyên thất bại/bị bỏ sót và cập nhật exception. Sau mỗi replacement, xác nhận tài nguyên cũ đã retire, credential được thu hồi và dependency map phản ánh đúng topology mới.

Quản lý cập nhật bản vá và thay thế tài nguyên có kiểm chứng giúp giảm rủi ro bảo mật mà vẫn bảo vệ tính sẵn sàng và tính toàn vẹn dữ liệu. Khi inventory có owner, thay đổi được ưu tiên theo rủi ro, rollout giới hạn theo giai đoạn, resource được thay thế có drain/cutover/validation rõ ràng và kết quả được xác minh bằng evidence, tổ chức có cơ sở để duy trì vận hành production an toàn.
