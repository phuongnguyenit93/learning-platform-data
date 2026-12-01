# Tổ chức nhóm máy chủ cũ và mới theo danh tính phiên bản

## 1. Vì sao cần tổ chức máy chủ theo nhóm phiên bản?

Khi triển khai ứng dụng trên máy ảo (VM) hoặc máy chủ vật lý, một release thường chạy trên nhiều máy. Nếu cập nhật từng máy bằng cách thay binary hoặc chỉnh cấu hình tại chỗ, fleet có thể rơi vào trạng thái không rõ phiên bản: một số máy chạy code mới, một số máy còn code cũ, một số máy đã nhận cấu hình mới nhưng chưa restart.

Điều này làm khó việc kiểm tra sức khỏe, định tuyến traffic, điều tra lỗi và rollback. Người vận hành cần trả lời được:

- Máy chủ nào thuộc release nào?
- Máy chủ đó được tạo từ image và artifact nào?
- Cấu hình nào được áp dụng khi khởi tạo?
- Nhóm nào đang nhận traffic và tỷ lệ bao nhiêu?
- Nếu release mới lỗi, có thể chuyển traffic về nhóm cũ trong bao lâu?

Một cách tổ chức rõ ràng là chia fleet thành các **nhóm máy chủ theo danh tính phiên bản** (versioned server groups). Nhóm cũ tiếp tục phục vụ trong khi nhóm mới được tạo, kiểm tra và warm-up. Khi nhóm mới đạt điều kiện, load balancer chuyển traffic sang nhóm mới. Nhóm cũ được giữ lại trong rollback window rồi mới retire.

Mô hình này thường được triển khai dưới dạng Blue-Green trên VM, Auto Scaling Group, Virtual Machine Scale Set, Managed Instance Group hoặc server pool trong data center. Hai nhóm có thể mang tên Blue/Green, Stable/Candidate hoặc release ID; điều quan trọng là mỗi nhóm có danh tính rõ ràng và không trộn lẫn thành viên giữa các release.

## 2. Nhóm máy chủ và danh tính phiên bản

### 2.1. Nhóm máy chủ là gì?

Nhóm máy chủ (server group/pool) là tập hợp các VM hoặc server có cùng vai trò phục vụ và cùng một cấu hình phát hành được quản lý. Một nhóm thường có:

- Cùng loại workload hoặc service.
- Cùng image nền hoặc image đã đóng gói ứng dụng.
- Cùng phiên bản artifact ứng dụng.
- Cùng revision cấu hình và bootstrap.
- Cùng chính sách bảo mật, network và observability.
- Cùng target group/backend pool hoặc cơ chế nhận traffic.
- Cùng lifecycle và chính sách autoscaling.

Ví dụ một dịch vụ orders có hai nhóm:

| Thuộc tính | Nhóm cũ – Blue | Nhóm mới – Green |
| --- | --- | --- |
| Group ID | orders-2026.11.18-01 | orders-2026.11.30-02 |
| Application | v2.7.4 | v2.8.0 |
| Machine image | img-linux-2026.10 | img-linux-2026.11 |
| Config revision | cfg-184 | cfg-191 |
| Desired capacity | 6 VM | 6 VM |
| Traffic | 100% trước cutover | 0% trước cutover |
| Lifecycle | Serving | Provisioning/Warm-up |

Sau khi Green được xác nhận, traffic có thể chuyển theo các bước 5%, 25%, 50%, 100%. Blue vẫn được giữ đủ capacity để nhận traffic trở lại nếu cần rollback.

### 2.2. Danh tính phiên bản không phải hostname hoặc instance ID

Hostname, IP và cloud instance ID định danh một máy cụ thể. Chúng không đủ để xác định máy đang chạy release nào. Một máy có thể bị thay thế nhưng vẫn thuộc cùng release; ngược lại, một máy có thể bị cập nhật tại chỗ và không còn khớp với image ban đầu.

Danh tính phiên bản nên là một tập thông tin bất biến hoặc có thể truy vết:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Release ID | orders-2026.11.30-02 | Định danh lần phát hành |
| Application artifact | registry/orders@sha256:... | Xác định chính xác binary/container package |
| Machine image ID | image-ami-... / image-version-... | Xác định OS và package nền |
| Launch template revision | lt-orders:42 | Xác định loại máy, disk, network và bootstrap |
| Config revision | git:8a1c... | Xác định cấu hình ứng dụng |
| Bootstrap revision | bootstrap-17 | Xác định script khởi tạo |
| Compatibility range | schema v12–v13 | Xác định phiên bản dữ liệu mà code hỗ trợ |
| Build provenance | pipeline run / commit SHA | Truy vết nguồn build và kiểm tra |

Trong production, nên pin image và artifact bằng ID hoặc digest bất biến. Tag như latest hoặc stable có thể trỏ sang nội dung khác theo thời gian, làm mất khả năng tái tạo chính xác nhóm cũ.

### 2.3. Một nhóm chỉ nên có một release identity

Không nên đưa máy đã cập nhật tại chỗ vào cùng group với máy vẫn chạy artifact cũ mà không thay đổi group identity. Nếu một group chứa nhiều release, việc định tuyến, thống kê lỗi và rollback theo group sẽ không còn chính xác.

Nếu cần rollout kiểu rolling trên cùng pool, hãy quản lý từng instance theo revision rõ ràng và theo dõi tỷ lệ instance theo version. Với mô hình blue-green, tạo group mới tách biệt để việc chuyển traffic và quay lại group cũ trở nên rõ ràng.

## 3. Mô hình nhóm cũ và mới hoạt động song song

### 3.1. Blue-Green trên VM

Blue là nhóm đang phục vụ. Green được tạo từ image và cấu hình của release mới. Hai nhóm cùng tồn tại trong giai đoạn chuyển đổi:

~~~mermaid
flowchart TD
    U[Client traffic] --> LB[Load balancer]
    LB -->|100% trước cutover| B[Blue group - release cũ]
    LB -.->|0% trước cutover| G[Green group - release mới]
    B --> D[(Shared database / services)]
    G --> D
    G --> H[Health checks and warm-up]
    H --> Q{Quality gates pass?}
    Q -->|Có| C[Shift traffic to Green]
    Q -->|Không| X[Keep Blue serving / fix Green]
    C --> LB
~~~

Khi Green đạt readiness và smoke test, traffic được chuyển từ Blue sang Green. Nếu metric hoặc business check xấu đi, load balancer có thể chuyển traffic về Blue trong khi nhóm này vẫn còn sẵn sàng.

### 3.2. Tách group ở tầng hạ tầng

Tùy cloud, nhóm máy chủ có thể được tạo bằng:

| Nền tảng | Cách tổ chức thường gặp |
| --- | --- |
| AWS | Hai Auto Scaling Group riêng, mỗi group gắn với target group hoặc listener rule |
| Azure | Hai Virtual Machine Scale Set hoặc hai backend pool riêng |
| Google Cloud | Hai Managed Instance Group và backend service/URL map |
| VMware/private cloud | Hai VM folder/resource pool hoặc hai server pool được load balancer quản lý |
| Bare metal | Hai tập server có inventory, release label và backend pool riêng |

Tên dịch vụ và tính năng cụ thể tùy nhà cung cấp, nhưng nguyên tắc giống nhau: mỗi group có template/image revision riêng và có thể được bật/tắt traffic độc lập.

### 3.3. Không cần group mới chỉ vì một máy được thay thế

Autoscaling có thể thay một VM bị lỗi bằng VM mới cùng image/template revision. Máy thay thế vẫn thuộc cùng group và release identity. Group identity thay đổi khi nội dung phát hành hoặc cấu hình nền được thay đổi có chủ đích, không phải mỗi lần instance ID thay đổi.

## 4. Thiết kế release identity bất biến

### 4.1. Image-based deployment

Một quy trình phổ biến là build machine image trước khi triển khai:

1. Chọn base image đã được vá bảo mật.
2. Cài runtime, agent và package cần thiết.
3. Đóng gói application artifact hoặc thiết lập cách tải artifact theo digest.
4. Cấu hình user, service unit, logging, monitoring và bootstrap.
5. Quét lỗ hổng, kiểm tra package và ký/ghi provenance nếu hệ thống hỗ trợ.
6. Tạo image ID/version mới.
7. Ghi image ID, artifact digest và config revision vào release record.

Không sửa image đã phát hành tại chỗ. Khi cần thay package hoặc patch OS, tạo image version mới và group mới để có thể tái tạo và so sánh.

### 4.2. Launch template hoặc instance template

Launch template mô tả cách tạo VM:

- Machine type/CPU/memory.
- Boot disk và machine image ID.
- Network/subnet/security group.
- Service account/managed identity.
- Startup script hoặc bootstrap reference.
- Metadata và labels.
- Monitoring/logging agent.
- Disk encryption và policy bảo mật.

Mỗi lần thay đổi template có ảnh hưởng tới runtime nên tạo revision có thể truy vết. Group mới phải pin đúng revision thay vì trỏ vào một template alias có thể tự thay đổi.

### 4.3. Configuration revision

Image giống nhau nhưng config khác nhau vẫn có thể tạo hành vi khác nhau. Vì vậy, version identity cần bao gồm config revision hoặc hash của cấu hình đã render.

Phân biệt:

- Cấu hình không bí mật: lưu trong Git hoặc artifact cấu hình có version.
- Secret: lưu trong secret manager, chỉ ghi reference/version vào release record.
- Runtime-generated value: ghi nhận nếu cần truy vết nhưng không đưa vào desired config nếu nó thay đổi theo từng máy.

Không ghi password, private key hoặc token vào label, tag, startup script log hay release metadata.

### 4.4. Ví dụ khai báo group

~~~yaml
# Ví dụ mô hình dữ liệu nội bộ, không phải schema chuẩn của cloud provider.
service: orders
serverGroups:
  - id: orders-2026.11.18-01
    color: blue
    release:
      applicationVersion: 2.7.4
      artifactDigest: sha256:1111...
      machineImageId: image-linux-2026-10
      launchTemplateRevision: "41"
      configRevision: git:7b21c4a
    capacity:
      min: 4
      desired: 6
      max: 12
    targetGroup: orders-blue
    trafficWeight: 100
    lifecycle: serving
  - id: orders-2026.11.30-02
    color: green
    release:
      applicationVersion: 2.8.0
      artifactDigest: sha256:2222...
      machineImageId: image-linux-2026-11
      launchTemplateRevision: "42"
      configRevision: git:8a1c9e0
    capacity:
      min: 4
      desired: 6
      max: 12
    targetGroup: orders-green
    trafficWeight: 0
    lifecycle: warming
~~~

Đây là ví dụ để minh họa dữ liệu cần quản lý. Không áp dụng trực tiếp như manifest Terraform, CloudFormation, ARM/Bicep hoặc Kubernetes.

## 5. Vòng đời của một server group

Một group nên có trạng thái rõ ràng để pipeline, load balancer và người vận hành hiểu được máy đang ở giai đoạn nào:

| Trạng thái | Ý nghĩa | Có nhận traffic production? |
| --- | --- | --- |
| Planned | Đã tạo release record và kế hoạch | Không |
| Provisioning | Đang tạo VM từ image/template | Không |
| Bootstrapping | Đang cấu hình agent, secret reference và service | Không |
| Warming | App đã chạy, đang warm cache/connection và kiểm tra | Không hoặc chỉ synthetic |
| Ready | Health check và pre-production test đạt | Có thể nhận canary |
| Serving | Đang nhận traffic production | Có |
| Draining | Ngừng nhận request mới, chờ request cũ hoàn tất | Không nhận request mới |
| Standby | Không nhận traffic nhưng còn giữ để rollback | Không |
| Retiring | Đang gỡ group sau rollback window | Không |
| Retired | Đã kết thúc vòng đời | Không |

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Provisioning
    Provisioning --> Bootstrapping
    Bootstrapping --> Warming
    Warming --> Ready: health and smoke tests pass
    Warming --> Planned: rebuild after failure
    Ready --> Serving: traffic assigned
    Serving --> Draining: traffic moved away
    Draining --> Standby: in-flight work complete
    Standby --> Serving: rollback
    Standby --> Retiring: rollback window expired
    Retiring --> Retired
    Retired --> [*]
~~~

Chuyển trạng thái phải được ghi nhận bằng release ID và timestamp. Không coi VM ở trạng thái Running là group đã Ready; hệ điều hành có thể boot thành công trong khi application chưa khởi tạo xong hoặc chưa kết nối được dependency.

## 6. Quy trình tạo nhóm máy chủ mới

### Bước 1 – Chuẩn bị release

Trước khi tạo group mới:

- Xác nhận image ID và artifact digest bất biến.
- Ghi config revision, launch template revision và build provenance.
- Kiểm tra compatibility với database/schema và các service phụ thuộc.
- Xác định capacity cần giữ cho Blue và Green cùng tồn tại.
- Xác định target group/backend pool và routing plan.
- Xác định rollback target, thời gian giữ group cũ và người phê duyệt.

### Bước 2 – Provision Green

Tạo VM trong group mới từ đúng image/template revision. Gắn metadata có thể truy vết như service, environment, region, zone, group ID, release ID và owner. Không dùng tag có chứa secret hoặc thông tin nhạy cảm.

Đảm bảo network policy, security group, service account, disk encryption và monitoring agent tương đương với yêu cầu của môi trường production.

### Bước 3 – Bootstrap và xác minh

Bootstrap cần idempotent để VM có thể được tạo lại mà không tạo side effect trùng. Kiểm tra:

- Agent logging/metrics đã hoạt động.
- Secret reference có thể truy cập bằng identity đúng.
- Application artifact đúng digest.
- Service unit/container runtime khởi động thành công.
- DNS, TLS và dependency network path hoạt động.
- Clock synchronization và certificate hợp lệ.

### Bước 4 – Health check và warm-up

Thực hiện startup check, application readiness, dependency check và synthetic test. Warm-up cache, connection pool hoặc runtime JIT nếu cần. Chỉ đăng ký Green vào backend production khi đạt điều kiện.

Health check cần phản ánh khả năng phục vụ request thật. Không chỉ ping port hoặc kiểm tra process tồn tại.

### Bước 5 – Chuyển traffic theo từng bước

Có thể chuyển 1%, 5%, 25%, 50%, 100% tùy khả năng routing và traffic. Sau mỗi bước, chờ đủ thời gian ổn định và đủ sample để đánh giá:

- 5xx, timeout và retry.
- p50/p95/p99 latency.
- CPU, memory, network và connection pool.
- Dependency error/latency.
- Business KPI như order completion hoặc payment success.
- Số target unhealthy và phân bố traffic thực tế.

Nếu gate ở vùng chưa rõ, giữ nguyên weight. Nếu có lỗi nghiêm trọng, chuyển traffic về group cũ theo runbook.

### Bước 6 – Drain và giữ Blue

Sau khi Green nhận đủ traffic và đạt quality gate, Blue chuyển sang Draining. Load balancer ngừng gửi request mới tới Blue; các request đang chạy, WebSocket, gRPC stream hoặc tác vụ nền cần được xử lý theo chính sách drain.

Giữ Blue ở trạng thái Standby trong rollback window. Không xóa group ngay khi traffic đạt 100% Green.

## 7. Chuyển traffic giữa các nhóm

### 7.1. Load balancer là điểm điều khiển chính

Mỗi group có backend pool/target group riêng. Listener hoặc routing rule quyết định tỷ lệ request tới từng group. Việc chuyển traffic nên được điều khiển tập trung và có thể quan sát.

Các cách định tuyến thường gặp:

- Weighted target groups: chia tỷ lệ traffic giữa Blue và Green.
- Separate listener/rule: chuyển toàn bộ route sang backend mới khi đủ điều kiện.
- Header/cookie routing: gửi cohort kiểm thử hoặc nhân viên nội bộ tới Green.
- DNS cutover: đổi endpoint về group mới, nhưng phải tính tới TTL và cache DNS.

Weighted load balancer thường cho phép chuyển nhanh và rollback nhanh hơn DNS-only cutover. DNS có thể vẫn được dùng ở tầng global routing hoặc failover vùng.

### 7.2. Canary trước khi Blue-Green cutover

Không nhất thiết phải chuyển 100% traffic trong một lần. Có thể dùng Green làm candidate và tăng weight từng bước. Khi canary đạt, chuyển toàn bộ traffic sang Green. Khi canary thất bại, đưa weight về 0 và tiếp tục phục vụ bằng Blue.

Canary cần traffic đủ đại diện. Nếu chỉ gửi request GET nhẹ hoặc chỉ một nhóm tenant, kết quả không thể đại diện cho toàn bộ workload.

### 7.3. Sticky session và connection dài

Sticky session có thể khiến người dùng tiếp tục gắn với Blue dù weight đã chuyển sang Green. Connection keep-alive, HTTP/2, WebSocket và gRPC stream cũng có thể tiếp tục tồn tại sau khi routing rule thay đổi.

Kế hoạch cutover cần xác định:

- Có cho phép session tiếp tục trên group cũ không?
- Session store có dùng chung và tương thích giữa hai version không?
- Connection dài được drain trong bao lâu?
- Client reconnect sẽ vào group nào?
- Có cần thông báo hoặc chủ động đóng connection không?

Không xóa Blue khi còn session hoặc request dài chưa được xử lý.

### 7.4. Đo traffic thực tế theo group

Đừng chỉ tin weight cấu hình. Theo dõi request count, byte, active connection và error theo group/version. Load balancer có thể phân phối không đúng tỷ lệ mong muốn do keep-alive, hashing, zone imbalance hoặc ít request.

## 8. Health check và quality gate theo version

Mỗi group cần health check có thể phân biệt version:

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| VM/OS | Máy có hoạt động không? | Agent heartbeat, disk, memory, network |
| Bootstrap | Máy đã cấu hình đúng chưa? | Secret reference, config checksum, service unit |
| Application startup | App đã khởi động xong chưa? | Startup endpoint hoặc systemd readiness |
| Application readiness | App có thể nhận request không? | Readiness endpoint và dependency cần thiết |
| Load balancer target | Target có thể nhận traffic không? | Health check qua đúng port/path |
| Synthetic/business | Luồng nghiệp vụ có đúng không? | Tạo/đọc đơn synthetic, kiểm tra invariant |

Health check của VM không chứng minh ứng dụng hoạt động đúng. Health check của ứng dụng cũng không chứng minh mọi business flow đúng. Kết hợp health, synthetic test và metrics.

Quality gate nên phân đoạn theo group ID/release ID. Nếu chỉ nhìn service-wide metric, Blue traffic lớn có thể che lỗi của Green hoặc ngược lại.

### 8.1. Ví dụ kiểm tra version endpoint

~~~http
GET /internal/version

HTTP/1.1 200 OK
Content-Type: application/json

{
  "service": "orders",
  "releaseId": "orders-2026.11.30-02",
  "applicationVersion": "2.8.0",
  "artifactDigest": "sha256:2222...",
  "configRevision": "git:8a1c9e0"
}
~~~

Endpoint nội bộ này giúp xác nhận request thực sự tới đúng release. Bảo vệ endpoint bằng network policy hoặc authentication phù hợp; không đưa thông tin nhạy cảm ra public response.

### 8.2. Gate minh họa

Một gate có thể yêu cầu:

- Tất cả target Green healthy trong thời gian liên tiếp.
- Synthetic test qua load balancer thành công.
- Sample count tối thiểu đạt yêu cầu.
- Error/timeout và p95/p99 nằm trong SLO.
- Không có business invariant bị vi phạm.
- Capacity và dependency saturation còn headroom.

Ngưỡng phải được thiết kế theo SLO và baseline của service, không dùng một bộ số chung cho mọi server group.

## 9. Capacity và chi phí khi giữ hai nhóm

Blue-Green cần tài nguyên cho hai group cùng tồn tại. Nếu Blue có 10 VM và Green cũng cần 10 VM, trong giai đoạn overlap có thể cần gần gấp đôi compute, cộng thêm load balancer, disk, IP, license và quota.

### 9.1. Capacity planning

Trước rollout, tính:

- Desired/min/max capacity của từng group.
- Peak load và headroom cần thiết.
- Số zone cần phân bố để chịu lỗi.
- Cloud quota, IP/subnet capacity và instance family availability.
- License theo core/VM và chi phí disk/snapshot.
- Capacity của database và dependency dùng chung khi hai version cùng chạy.

Không giả định Green có thể nhận 100% traffic chỉ vì có cùng số VM với Blue. Workload, cache state và request mix có thể khác nhau.

### 9.2. Giữ rollback capacity

Trong rollback window, Blue cần đủ capacity để nhận traffic quay lại. Nếu đã scale Blue xuống 0 hoặc xóa VM, rollback có thể mất thời gian provision và warm-up, làm tăng downtime.

Có thể giảm Blue xuống mức standby tiết kiệm chi phí sau khi Green ổn định, nhưng phải tính thời gian scale-up và giới hạn SLO phục hồi. Với dịch vụ critical, giữ một phần hoặc toàn bộ Blue warm có thể đáng giá hơn chi phí.

### 9.3. Scale độc lập theo group

Blue và Green nên có autoscaling policy tách biệt hoặc metric có label group/version. Nếu gộp hai group vào một autoscaler mà không phân biệt capacity, controller có thể scale sai nhóm hoặc không duy trì đủ rollback capacity.

Khi chuyển traffic, scale Green theo tải thực; đồng thời duy trì Blue theo rollback requirement. Đặt giới hạn max để tránh cả hai group cùng scale mạnh và làm cạn quota hoặc dependency.

## 10. Tương thích dữ liệu và dependency khi hai version cùng chạy

Hai group cũ và mới có thể cùng truy cập database, cache, queue và service bên ngoài. Đây là điểm cần thiết kế trước khi triển khai song song.

### 10.1. Database schema expand-contract

Trong thời gian Blue và Green cùng tồn tại:

- Schema mới nên tương thích với code cũ trong rollback window.
- Thêm cột/index hoặc bảng theo cách additive trước.
- Code mới có thể đọc cả dạng dữ liệu cũ và mới nếu cần.
- Chỉ xóa cột/đổi semantics sau khi mọi instance cũ đã retire và rollback window đóng.
- Backfill dữ liệu phải có checkpoint và có thể chạy lại an toàn.

Không chạy migration phá hủy ngay trước cutover nếu code Blue còn cần schema cũ. Rollback binary không thể tự khôi phục cột hoặc dữ liệu đã xóa.

### 10.2. Cache và session

Nếu hai version dùng cache key hoặc serialized session format khác nhau, request có thể đi qua Blue rồi sang Green và đọc dữ liệu không tương thích.

Giải pháp:

- Duy trì backward/forward compatibility trong thời gian overlap.
- Version hóa cache key hoặc payload.
- Dùng shared session store với schema tương thích.
- Tránh cache invalidation toàn bộ nếu nó tạo tải đột biến.
- Có chiến lược warm cache trước khi tăng traffic.

### 10.3. Queue và background jobs

Nếu cả hai group cùng chạy scheduler hoặc consumer, có thể xử lý một job hai lần. Cần leader election, distributed lock hoặc phân vai worker để tránh hai release cùng chạy tác vụ singleton.

Message schema phải tương thích giữa producer/consumer cũ và mới trong thời gian coexistence. Consumer nên xử lý idempotent; không giả định rollback code sẽ hoàn tác message đã phát hoặc side effect đã thực hiện.

### 10.4. External API và side effects

Blue và Green có thể cùng gọi payment, email hoặc partner API. Kiểm tra API contract, idempotency key, rate limit, side effect không thể rollback và khả năng tắt riêng hành vi mới bằng feature flag.

Synthetic test cần tránh tạo giao dịch thật hoặc gửi thông báo không mong muốn.

## 11. Quản lý cấu hình và bảo mật giữa các group

Hai group cần có cấu hình tương đương về security baseline nhưng có thể khác release-specific settings. Quản lý cấu hình theo version:

- Image và package được pin.
- Config bundle có revision.
- Secret lấy từ secret manager bằng managed identity/service account.
- Certificate có rotation plan.
- Firewall/security group và IAM policy theo least privilege.
- Agent logging/metrics/tracing cùng chuẩn.
- Tag/label phục vụ owner, environment, release và cost allocation.

Không sửa tay một số VM trong Green rồi để các VM còn lại dùng config cũ. Nếu cần thay đổi, cập nhật config source và tạo revision mới hoặc rollout lại group theo quy trình.

### 11.1. Configuration drift

Định kỳ so sánh image/config thực tế với release record. Nếu một VM khác revision so với group, đánh dấu unhealthy hoặc đưa khỏi backend pool cho tới khi được sửa. Không tự động thay đổi identity để che drift.

### 11.2. Patch OS và base image

OS security patch cũng tạo ra một machine image identity mới. Nếu patch chỉ thay một số VM trong group cũ mà không ghi revision, fleet có thể khó tái tạo. Tạo image mới, build provenance và rollout theo nhóm tương tự application release.

## 12. Rollback bằng cách chuyển traffic về group cũ

Rollback Blue-Green thường là chuyển traffic về Blue. Điều này chỉ nhanh nếu Blue còn hoạt động, có đủ capacity, health check pass và dữ liệu vẫn tương thích.

### 12.1. Điều kiện rollback

Trước khi chuyển traffic:

1. Xác nhận Blue vẫn healthy và artifact/image còn khả dụng.
2. Kiểm tra Blue tương thích với database/schema hiện tại.
3. Đảm bảo Blue có capacity hoặc scale-up trong thời gian chấp nhận được.
4. Kiểm tra session/cache/message compatibility.
5. Xác định side effect do Green đã tạo và cách đối soát.
6. Ghi release ID, lý do rollback và người quyết định.

### 12.2. Thực hiện rollback

1. Dừng tăng traffic vào Green.
2. Đưa weight của Blue lên theo routing plan.
3. Theo dõi target health và request distribution thực tế.
4. Drain Green khi traffic đã rời đi, trừ khi cần giữ để điều tra.
5. Theo dõi error rate, latency, business KPI và dependency.
6. Đối soát dữ liệu và giữ Green để điều tra theo chính sách retention.

### 12.3. Khi không thể rollback về Blue

Nếu Green đã ghi dữ liệu không tương thích, schema đã thay đổi phá hủy hoặc external side effect không thể đảo, chuyển traffic về Blue có thể làm lỗi nặng hơn. Khi đó:

- Tắt feature mới bằng feature flag nếu an toàn.
- Roll forward bằng bản sửa tương thích.
- Cô lập route hoặc chức năng bị lỗi.
- Chạy migration bù/compensation theo quy trình dữ liệu.
- Giữ nhóm cũ để hỗ trợ điều tra nhưng không nhận traffic nếu không an toàn.

Không chạy down migration chỉ để làm cho Blue khởi động được nếu có nguy cơ mất dữ liệu.

## 13. Retire nhóm cũ sau rollback window

Chỉ retire Blue khi:

- Green đã phục vụ ổn định qua các chu kỳ tải quan trọng.
- Quality gate và business KPI đạt.
- Không còn request/session/stream/job cần Blue.
- Database và message schema không còn yêu cầu backward compatibility với Blue.
- Rollback window đã kết thúc và release owner chấp thuận.
- Image/artifact và release record đã được lưu theo retention policy.

Quy trình retire:

1. Đảm bảo traffic weight của Blue bằng 0.
2. Drain connection và background task.
3. Gỡ target khỏi load balancer.
4. Thu hồi credential/identity không còn cần.
5. Xóa VM hoặc scale group về 0 theo chính sách.
6. Dọn disk/snapshot/network resource theo retention.
7. Giữ release metadata, logs và audit cần thiết.

Không xóa machine image hoặc artifact ngay khi xóa VM; chúng có thể cần cho điều tra hoặc tái tạo release.

## 14. So sánh các cách cập nhật server fleet

| Cách triển khai | Cách thay máy | Downtime | Tài nguyên overlap | Rollback |
| --- | --- | --- | --- | --- |
| In-place update | Cập nhật từng máy trong group hiện có | Có thể thấp nhưng fleet pha trộn version | Thấp | Khó hơn nếu không giữ artifact/config cũ |
| Rolling replacement | Thay lần lượt instance bằng revision mới | Thường thấp nếu capacity đủ | Thấp đến vừa | Thay ngược từng đợt, chậm hơn |
| Blue-Green groups | Tạo group mới, chuyển traffic giữa hai group | Có thể gần như không downtime nếu routing và data tương thích | Cao trong overlap | Nhanh nếu group cũ còn warm |
| Recreate | Dừng group cũ rồi tạo group mới | Có downtime trong khoảng thay thế | Thấp | Chậm nếu phải provision lại group cũ |

Blue-Green phù hợp khi cần ranh giới phiên bản rõ và rollback nhanh, đổi lại phải trả chi phí giữ hai group. Rolling replacement tiết kiệm tài nguyên hơn nhưng trong quá trình rollout có thể tồn tại nhiều version trong cùng service fleet; cần theo dõi từng instance theo revision.

## 15. Quan sát và audit theo group/version

Các metric và log nên mang label service, environment, region, group ID, release ID, image ID và application version:

- Desired/healthy/unhealthy instance count theo group.
- Traffic request/byte/connection theo backend group.
- p50/p95/p99 latency và 4xx/5xx/timeout theo version.
- CPU, memory, disk, network và connection pool.
- Dependency latency/error và database connection count.
- Bootstrap duration, time-to-ready và instance replacement.
- Drain duration, active connections và unfinished jobs.
- Rollback/cutover event, actor và reason.

Tránh cardinality quá cao bằng cách không gắn instance ID vào mọi metric nếu không cần. Có thể giữ instance-level detail trong logs/traces và group-level labels trong metrics.

Mỗi thay đổi traffic nên có audit event:

~~~json
{
  "service": "orders",
  "releaseId": "orders-2026.11.30-02",
  "fromGroup": "orders-blue",
  "toGroup": "orders-green",
  "oldWeight": 100,
  "newWeight": 5,
  "action": "canary_step",
  "actor": "release-controller",
  "timestamp": "2026-11-30T11:00:00Z"
}
~~~

Ví dụ event giúp truy vết ai hoặc controller nào đã đổi weight, vào thời điểm nào và giữa những group nào.

## 16. Lỗi thường gặp khi quản lý nhóm máy chủ

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng tag image có thể thay đổi | Không tái tạo được group cũ | Pin image ID và artifact digest |
| Trộn nhiều release trong một group | Metric và rollback không rõ ràng | Một group gắn một release identity |
| Chỉ kiểm tra VM Running | App chưa sẵn sàng vẫn nhận traffic | Startup/readiness/synthetic checks |
| Chuyển 100% traffic ngay | Regression ảnh hưởng toàn bộ người dùng | Canary/weighted cutover |
| Xóa Blue ngay sau cutover | Mất đường rollback nhanh | Giữ rollback window và capacity |
| Autoscaler không phân biệt group | Scale nhầm hoặc mất rollback capacity | Scale policy theo group/version |
| Schema mới không tương thích code cũ | Rollback application gây lỗi dữ liệu | Expand-contract và compatibility test |
| Hai group cùng chạy singleton job | Job/message xử lý trùng | Leader election, lease hoặc role separation |
| Sticky session giữ traffic ở Blue | Cutover không hoàn tất | Đo traffic thực và drain session |
| Secret/config khác nhau giữa VM | Lỗi chỉ xuất hiện trên một số máy | Version hóa config và kiểm tra drift |
| Retire group khi còn stream/job | Mất request hoặc tác vụ đang chạy | Drain và xác nhận in-flight work |

## 17. Runbook triển khai nhóm mới

### Trước rollout

1. Ghi release ID, image ID, artifact digest, template revision và config revision.
2. Kiểm tra schema/data compatibility và rollback target.
3. Xác nhận capacity/quota cho Blue và Green cùng tồn tại.
4. Kiểm tra routing rule, health check và monitoring labels.
5. Xác nhận owner và rollback decision authority.

### Trong rollout

1. Tạo Green từ image/template đã pin.
2. Bootstrap và kiểm tra security/agent/config.
3. Chờ startup, readiness, synthetic test và warm-up.
4. Đăng ký Green vào target group ở trạng thái không nhận traffic hoặc canary.
5. Tăng weight theo từng bước và đánh giá metrics theo group/version.
6. HOLD khi thiếu sample; abort khi có regression hoặc invariant nghiêm trọng.

### Sau rollout

1. Chuyển Blue sang Draining và xử lý request/stream/job còn lại.
2. Giữ Blue ở Standby trong rollback window.
3. Theo dõi Green và dependency qua chu kỳ tải quan trọng.
4. Retire Blue sau khi compatibility và rollback window kết thúc.
5. Lưu release metadata, audit và kết quả rollout.

### Khi rollback

1. Dừng promotion và xác định Blue có còn an toàn để phục vụ không.
2. Kiểm tra schema, session, queue và side effect.
3. Chuyển traffic về Blue theo routing plan.
4. Drain Green và giữ lại để điều tra nếu cần.
5. Đối soát dữ liệu, ghi incident và mở release attempt mới sau khi fix.

## 18. Bài thực hành: triển khai orders bằng hai server groups

**Bối cảnh:** orders API đang chạy trên 6 VM thuộc Blue group, application v2.7.4. Nhóm mới Green cần chạy v2.8.0 và image OS mới. Load balancer hỗ trợ weighted target group. Database được dùng chung và cần tương thích cả hai version.

### Phần A – Xác định release identity

1. Tạo release ID cho Green.
2. Ghi application artifact digest, machine image ID, launch template revision và config revision.
3. Gắn group ID cho từng VM.
4. Xác định schema compatibility và rollback window.
5. Tạo release record cho Blue và Green.

**Kết quả cần ghi:** bảng inventory và release identity của hai group.

### Phần B – Provision và kiểm tra Green

1. Tạo 6 VM từ image/template mới.
2. Xác minh bootstrap, secret reference, monitoring agent và network policy.
3. Kiểm tra application version endpoint.
4. Chạy startup/readiness và synthetic test.
5. Đăng ký Green vào target group với weight bằng 0.

**Kết quả cần ghi:** danh sách target healthy và bằng chứng version.

### Phần C – Canary và cutover

1. Chuyển 5% traffic tới Green.
2. Chờ đủ sample và đánh giá latency/error/business KPI.
3. Tăng lên 25%, 50% rồi 100% nếu các gate đạt.
4. Kiểm tra traffic distribution thực tế và sticky session.
5. Chuyển Blue sang Draining sau khi Green nhận toàn bộ traffic.

**Kết quả cần ghi:** traffic timeline và metrics theo release group.

### Phần D – Diễn tập rollback

1. Giả lập p95 hoặc business error vượt guardrail trên Green.
2. Kiểm tra Blue còn healthy, đủ capacity và tương thích schema.
3. Chuyển traffic về Blue.
4. Drain Green và kiểm tra side effect.
5. Ghi audit event, nguyên nhân và kế hoạch release attempt mới.

**Tiêu chí hoàn thành:** người học tạo được hai group có version identity rõ; chứng minh mỗi VM thuộc đúng group; chuyển traffic theo bước; xác minh health và compatibility; rollback về group cũ; và chỉ retire group cũ sau rollback window.

## 19. Checklist tổ chức nhóm máy chủ theo phiên bản

### Identity và inventory

- [ ] Mỗi group có ID duy nhất gắn với release.
- [ ] Image ID, artifact digest, template revision và config revision được pin.
- [ ] Instance có tag/label service, environment, region, group và release.
- [ ] Có thể truy vết build provenance và owner.

### Provision và health

- [ ] Group mới được tạo từ image/template bất biến.
- [ ] Bootstrap và cấu hình có thể lặp an toàn.
- [ ] Secret được lấy từ secret manager, không nằm trong metadata.
- [ ] Có startup, readiness, load balancer và synthetic checks.
- [ ] Chỉ target healthy mới nhận traffic.

### Traffic và capacity

- [ ] Blue/Green có backend pool riêng.
- [ ] Có routing plan, canary weight và rollback path.
- [ ] Đã tính capacity/quota khi hai group cùng tồn tại.
- [ ] Autoscaling được theo dõi riêng theo group/version.
- [ ] Sticky session, stream và connection dài có drain plan.

### Data compatibility và rollback

- [ ] Database schema tương thích trong rollback window.
- [ ] Cache/session/message format tương thích giữa hai version.
- [ ] Singleton job không chạy trùng trên hai group.
- [ ] Blue giữ đủ capacity và artifact/image còn sẵn sàng.
- [ ] Có kiểm tra side effect trước rollback.
- [ ] Chỉ retire group cũ sau khi rollback window kết thúc.

### Observability và audit

- [ ] Metric được phân đoạn theo group/release/version.
- [ ] Có traffic distribution thực tế, latency, error và saturation.
- [ ] Cutover/rollback có audit event.
- [ ] Có runbook, owner và release record.

**Ghi nhớ:** nhóm máy chủ cũ và mới cần có danh tính phiên bản rõ ràng, gắn với image, artifact, template và cấu hình có thể tái tạo. Giữ hai nhóm độc lập giúp chuyển traffic và rollback nhanh, nhưng cần tính capacity overlap, health check, session/connection drain và tương thích dữ liệu. Chỉ retire nhóm cũ khi release mới ổn định và rollback window đã đóng.
