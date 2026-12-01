# Xây dựng checklist trước triển khai và lưu bằng chứng kiểm tra

## 1. Mục tiêu: chỉ phát hành khi đã chứng minh được mức sẵn sàng

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Trước khi thực hiện bất kỳ chiến lược nào, đội vận hành cần có một checklist đủ rõ để trả lời ba câu hỏi:

1. **Đã chuẩn bị đúng thứ cần phát hành chưa?** Đúng mã nguồn, image, cấu hình, manifest, môi trường và phụ thuộc.
2. **Có thể phát hiện và giới hạn sự cố không?** Có health check, metric, log, trace, ngưỡng dừng, người chịu trách nhiệm và đường rollback.
3. **Có bằng chứng để người khác xác minh quyết định không?** Có kết quả kiểm thử, ảnh chụp trạng thái, log lệnh, mã phiên bản, thời điểm, nguồn dữ liệu và người xác nhận.

Checklist trước triển khai không phải một biểu mẫu để đánh dấu cho đủ. Mỗi mục phải gắn với điều kiện chấp nhận và bằng chứng có thể kiểm tra lại. Nếu một điều kiện quan trọng chưa đạt, quyết định phù hợp là hoãn hoặc thu hẹp phạm vi phát hành cho đến khi rủi ro được xử lý.

Sau bài học, bạn có thể lập change record cho một release, kiểm tra readiness của ứng dụng và nền tảng, chọn các bước preflight phù hợp với Recreate/Rolling Update/Blue-Green/Canary, thu thập bằng chứng an toàn và đưa ra quyết định Go/No-Go có căn cứ.

## 2. Nguyên tắc lưu bằng chứng triển khai

Bằng chứng tốt phải cho người xem biết **đã kiểm tra điều gì, ở đâu, khi nào, bằng phiên bản nào, kết quả ra sao và ai xác nhận**. Một ảnh chụp màn hình không có thời gian hoặc không rõ cluster có thể không đủ để chứng minh một điều kiện triển khai.

Áp dụng các nguyên tắc sau:

- **Có thể truy vết:** liên kết bằng chứng với release ID, commit, image digest, môi trường, namespace, change ticket và người thực hiện.
- **Có thời điểm:** lưu thời gian UTC hoặc kèm múi giờ, đặc biệt với metric, log, backup và kết quả kiểm thử.
- **Có nguồn gốc:** ghi công cụ/lệnh, pipeline job, dashboard, hệ thống kiểm thử hoặc nguồn cloud tạo ra kết quả.
- **Có kết quả rõ:** PASS/FAIL/BLOCKED, exit code, ngưỡng kỳ vọng và giá trị quan sát; không chỉ ghi “đã kiểm tra”.
- **Có thể kiểm tra lại:** giữ file gốc hoặc liên kết tới hệ thống lưu trữ có quyền truy cập và thời hạn lưu phù hợp. Không chỉ giữ ảnh chụp nếu có log hoặc báo cáo máy đọc được.
- **Không làm lộ bí mật:** không ghi token, password, private key, giá trị Secret, cookie, dữ liệu cá nhân hoặc payload nhạy cảm vào log/ảnh. Redact trước khi chia sẻ và giới hạn quyền truy cập bằng phân quyền phù hợp.
- **Không sửa dấu vết:** giữ artifact gốc ở kho kiểm soát phiên bản hoặc nơi lưu trữ có audit; nếu cần chú thích, tạo bản chú giải riêng và giữ nguyên bản gốc.
- **Đủ ngữ cảnh:** ghi rõ môi trường, cluster/context, namespace, region/zone, phiên bản công cụ và phạm vi truy vấn. Một metric tổng hợp không nói rõ release có thể che khuất lỗi của bản mới.

Không phải mục nào cũng cần ảnh chụp màn hình. Kết quả CI, JSON test report, log triển khai, digest image, truy vấn metric và bản ghi change approval thường dễ truy vết và so sánh hơn. Ảnh chụp phù hợp khi cần chứng minh một trạng thái UI hoặc cấu hình không có cách xuất dữ liệu tốt hơn.

## 3. Tạo hồ sơ release trước khi kiểm tra

Trước tiên, tạo một định danh duy nhất cho lần phát hành. Ví dụ `checkout-2026-11-30.2`. Mọi checklist và bằng chứng phải dùng cùng định danh này để tránh trộn kết quả của hai lần phát hành.

| Trường thông tin | Nội dung cần ghi | Ví dụ |
| --- | --- | --- |
| Release ID | Mã duy nhất của lần phát hành | `checkout-2026-11-30.2` |
| Dịch vụ | Tên service và phạm vi chức năng | `checkout-api` |
| Môi trường | Dev, staging, production; cluster, region và namespace | `prod-ap-southeast-1 / checkout` |
| Mã nguồn | Repository và commit SHA bất biến | `a1b2c3d4...` |
| Artifact | Image/container digest hoặc package checksum | `registry.example.com/checkout@sha256:...` |
| Cấu hình | Phiên bản manifest, Helm chart hoặc cấu hình IaC | `chart 3.8.1`, commit `...` |
| Chiến lược | Recreate, Rolling Update, Blue-Green hoặc Canary | `Canary theo tenant` |
| Thời gian | Cửa sổ dự kiến, thời điểm bắt đầu và kết thúc | ISO 8601 có múi giờ |
| Phụ trách | Release owner, người theo dõi và người có quyền dừng | Nhóm/ca trực được chỉ định |
| Thay đổi | Tóm tắt thay đổi, ticket, rủi ro và phụ thuộc | API, schema, cache, queue |
| Rollback | Revision/image cũ, điều kiện kích hoạt và runbook | `checkout:v41`, runbook liên kết |

Ví dụ phần đầu của change record ở dạng YAML:

```yaml
release:
  id: checkout-2026-11-30.2
  service: checkout-api
  environment: production
  cluster: prod-ap-southeast-1
  namespace: checkout
  source_commit: a1b2c3d4e5f6
  image: registry.example.com/checkout@sha256:REPLACE_WITH_REAL_DIGEST
  deployment_strategy: canary
  change_ticket: CHG-12345
  owner: checkout-on-call
  planned_window: "2026-11-30T14:00:00+07:00"
  rollback_revision: checkout-v41
```

Các giá trị trong ví dụ là dữ liệu minh họa. Khi dùng thật, phải thay bằng digest, commit, ticket và lịch đã được xác nhận. Ưu tiên image digest bất biến thay vì chỉ ghi tag như `latest`, vì tag có thể được trỏ sang nội dung khác.

## 4. Checklist chung trước mọi lần triển khai

### 4.1. Xác định phạm vi và mức độ rủi ro

- [ ] Mô tả thay đổi ở mức hành vi người dùng và thành phần kỹ thuật bị ảnh hưởng.
- [ ] Liệt kê API, database, cache, queue/event, worker, CronJob, client mobile/web và hệ thống ngoài có liên quan.
- [ ] Xác định thay đổi có phá vỡ contract, thay đổi quyền truy cập, xử lý dữ liệu cá nhân, thay đổi schema hoặc tạo side effect không thể đảo ngược hay không.
- [ ] Phân loại mức ảnh hưởng nếu lỗi xảy ra: một endpoint, một cohort, một tenant, toàn dịch vụ hay dữ liệu dùng chung.
- [ ] Xác định thời gian downtime tối đa, SLO/SLA liên quan và cửa sổ bảo trì nếu có.
- [ ] Ghi rõ giả định, rủi ro còn lại, điều kiện hoãn và người có quyền đưa ra quyết định Go/No-Go.

**Bằng chứng nên lưu:** change ticket, bản tóm tắt diff, sơ đồ phụ thuộc, danh sách thành phần bị ảnh hưởng và đánh giá rủi ro đã được người phụ trách xác nhận.

### 4.2. Xác minh mã nguồn và artifact

- [ ] Commit được phát hành đã được review và merge theo quy trình của nhóm.
- [ ] Pipeline build/test gắn với đúng commit và kết thúc thành công.
- [ ] Unit test, integration test, contract test và end-to-end test phù hợp với thay đổi đã đạt.
- [ ] Image/package được lấy từ registry hoặc artifact store tin cậy; digest/checksum khớp với kết quả build.
- [ ] Dependency, image base và artifact đã qua các kiểm tra bảo mật bắt buộc; xử lý hoặc chấp nhận rủi ro còn tồn theo quy trình.
- [ ] SBOM, chữ ký hoặc provenance được lưu nếu tổ chức yêu cầu.
- [ ] Tag/release đã được cố định; không phụ thuộc tag có thể bị ghi đè.

**Bằng chứng nên lưu:** commit SHA, URL pipeline/job, test report, image digest, scan report, SBOM/provenance và kết quả xác minh chữ ký nếu có. Không chỉ ghi “pipeline xanh”; cần liên kết đến job cụ thể.

### 4.3. Kiểm tra môi trường, quyền và cấu hình

- [ ] Xác nhận đúng tài khoản cloud, subscription/project, cluster, region, namespace và context.
- [ ] Xác nhận người hoặc service account triển khai có đúng quyền cần thiết; quyền được cấp theo nguyên tắc tối thiểu.
- [ ] Xác nhận quota, policy, admission controller, network policy và cấu hình bảo vệ không chặn workload mới.
- [ ] Đối chiếu ConfigMap, biến môi trường, tham số runtime, endpoint dependency và feature flag với môi trường đích.
- [ ] Xác nhận Secret tồn tại và được tham chiếu đúng; kiểm tra bằng cơ chế an toàn mà không xuất giá trị bí mật ra log.
- [ ] Kiểm tra chứng chỉ, DNS, TLS, firewall, service discovery, IAM/identity và quyền truy cập dịch vụ ngoài.
- [ ] Có phương án xử lý nếu cấu hình hoặc Secret cần thay đổi đồng thời với image.

**Bằng chứng nên lưu:** context/region đã xác nhận, kết quả kiểm tra quyền, diff cấu hình đã redact, trạng thái certificate và kết quả truy cập dependency. Không lưu nội dung Secret.

### 4.4. Kiểm tra sức khỏe nền tảng và capacity

- [ ] Node/VM đang ở trạng thái sẵn sàng; không có tình trạng thiếu tài nguyên hoặc sự cố vùng ảnh hưởng đến lịch phát hành.
- [ ] CPU, memory, ephemeral storage, network, IP, quota và autoscaler có đủ dư địa cho giai đoạn rollout.
- [ ] Pod requests/limits phản ánh mức dùng thực tế; không để Pod mới Pending vì thiếu tài nguyên hoặc sai node selector/taint/toleration.
- [ ] Kiểm tra replica hiện tại, số endpoint sẵn sàng, Pod restart, sự kiện bất thường và workload đang rollout khác.
- [ ] Kiểm tra PVC, storage class, dung lượng và khả năng mount nếu ứng dụng có stateful workload.
- [ ] Kiểm tra database connection pool, cache capacity, queue throughput và giới hạn dịch vụ ngoài khi tải tăng.
- [ ] Kiểm tra autoscaling có hoạt động trong điều kiện tải dự kiến và có đủ thời gian scale-out.
- [ ] Xác định ảnh hưởng của node drain, bảo trì cluster hoặc thay đổi hạ tầng trùng thời điểm.

**Bằng chứng nên lưu:** snapshot `kubectl get nodes/pods`, `kubectl top`, quota/limit, sự kiện liên quan, dashboard capacity và trạng thái dependency tại thời điểm preflight.

Lưu ý: PodDisruptionBudget (PDB) hỗ trợ kiểm soát một số gián đoạn tự nguyện như eviction khi bảo trì node. Không giả định PDB tự bảo đảm mức sẵn sàng trong Deployment Rolling Update; mức Pod không khả dụng của rollout do `maxUnavailable` và `maxSurge` điều khiển. Phải kiểm tra cả hai cơ chế theo đúng mục đích.

### 4.5. Kiểm tra health check và vòng đời Pod

- [ ] Startup probe có đủ thời gian cho ứng dụng khởi động trong điều kiện tải và dependency thực tế.
- [ ] Readiness probe chỉ thành công khi Pod thực sự có thể nhận và xử lý request.
- [ ] Liveness probe phát hiện tình trạng ứng dụng bị treo mà không restart liên tục chỉ vì dependency ngoài tạm thời chậm.
- [ ] Probe dùng đúng path/port/protocol và có timeout, period, threshold phù hợp.
- [ ] Ứng dụng xử lý SIGTERM, `preStop` và `terminationGracePeriodSeconds` phù hợp với thời gian request đang chạy.
- [ ] Service/Ingress/Gateway chỉ định tuyến tới endpoint đủ điều kiện; kiểm tra session affinity và kết nối dài nếu có.
- [ ] Đã thử tình huống Pod mới Ready chậm, probe thất bại và Pod cũ cần drain.

**Bằng chứng nên lưu:** cấu hình probe, kết quả smoke test, trạng thái Ready, thời gian startup, sự kiện restart và kết quả kiểm tra endpoint. Pod Ready là tín hiệu hạ tầng, không thay thế kiểm thử nghiệp vụ.

### 4.6. Kiểm tra tương thích dữ liệu và phụ thuộc

- [ ] Phiên bản mới đọc được dữ liệu hiện có, kể cả record cũ, giá trị null/default và dữ liệu chưa backfill.
- [ ] Phiên bản cũ có thể đọc dữ liệu do phiên bản mới ghi trong thời gian overlap hoặc sau rollback, nếu kế hoạch cần quay lại bản cũ.
- [ ] Client cũ vẫn gọi được API mới theo contract đã cam kết; kiểm tra enum, field bắt buộc, mã lỗi và ý nghĩa response.
- [ ] Producer/consumer của queue tương thích schema event; có xử lý retry, duplicate, idempotency và dead-letter.
- [ ] Cache key/serializer, session/token, job và CronJob không bị thay đổi theo cách làm hỏng phiên bản còn chạy.
- [ ] Migration đã được review về thời gian chạy, lock, dung lượng, backward compatibility và cách phục hồi.
- [ ] Có backup hoặc snapshot phù hợp với RPO/RTO; đã xác minh khả năng restore theo quy trình được phê duyệt.
- [ ] Đã xác định side effect bên ngoài như thanh toán, gửi email, webhook và cách đối soát/compensation.

**Bằng chứng nên lưu:** migration plan, schema/contract test, kết quả restore test, báo cáo backfill, kiểm tra consumer và ma trận tương thích v1/v2. Không coi việc có file backup là bằng chứng đủ; cần biết backup hoàn tất, nhất quán và có thể khôi phục.

Với thay đổi schema, ưu tiên **Expand → Migrate → Contract**: mở rộng schema theo cách bản cũ vẫn chạy được; triển khai code hỗ trợ cả dạng cũ và mới, backfill có kiểm soát; chỉ xóa trường cũ khi không còn runtime/client/job hay nhu cầu rollback phụ thuộc. Tránh migration phá hủy dữ liệu cùng lúc với lần chuyển traffic nếu chưa có kế hoạch phục hồi đã thử nghiệm.

### 4.7. Chuẩn bị quan sát và điều kiện dừng

- [ ] Dashboard có thể lọc theo service, environment, version/release, route và cohort/tenant khi cần.
- [ ] Log và trace có release ID hoặc version; đồng hồ hệ thống đồng bộ để đối chiếu sự kiện.
- [ ] Có baseline trước release cho error rate, latency p95/p99, throughput, saturation và chỉ số nghiệp vụ.
- [ ] Có ngưỡng cảnh báo/dừng cụ thể dựa trên SLO và mức biến động bình thường.
- [ ] Có đủ lưu lượng và thời gian quan sát để đánh giá; tránh kết luận từ mẫu quá nhỏ.
- [ ] Theo dõi cả tài nguyên dùng chung: database, cache, queue, worker, external API và cluster.
- [ ] Xác định người theo dõi dashboard, kênh điều phối nội bộ và người có quyền pause/rollback.

**Bằng chứng nên lưu:** liên kết dashboard có bộ lọc release, snapshot baseline, truy vấn metric, alert rule và quyết định ngưỡng dừng. Nếu dùng ảnh chụp, phải hiển thị khoảng thời gian và bộ lọc.

### 4.8. Chuẩn bị rollback và khôi phục

- [ ] Biết chính xác image digest, manifest/chart revision và cấu hình của bản ổn định trước đó.
- [ ] Đã xác nhận artifact cũ còn tồn tại và có thể kéo từ registry.
- [ ] Runbook rollback có người thực hiện, lệnh/hành động, điều kiện kích hoạt, thời gian dự kiến và cách xác minh.
- [ ] Đã xác định có thể rollback workload độc lập với schema hay cần forward-fix/khôi phục dữ liệu.
- [ ] Có cách đưa traffic về bản cũ, đóng feature flag hoặc ngừng Canary.
- [ ] Đã tính đến queue backlog, event đã phát, job đang chạy, cache, session và side effect bên ngoài.
- [ ] Có backup/restore plan và người có quyền thực hiện nếu cần; không khôi phục database một cách máy móc khi việc đó có thể làm mất write mới.
- [ ] Tiêu chí kết thúc rollback bao gồm sức khỏe nghiệp vụ và dữ liệu, không chỉ Pod Ready.

**Bằng chứng nên lưu:** link runbook, revision cũ, kết quả diễn tập rollback, backup/restore evidence, thời gian phục hồi đo được và danh sách side effect cần đối soát.

## 5. Checklist riêng theo chiến lược triển khai

Các mục chung ở phần 4 áp dụng cho mọi release. Bổ sung các kiểm tra sau tùy chiến lược đã chọn.

### 5.1. Recreate

Recreate dừng workload cũ trước khi khởi động workload mới. Đây là lựa chọn đơn giản và ít cần tài nguyên chạy song song, nhưng phải chủ động chấp nhận khoảng gián đoạn.

- [ ] Downtime dự kiến đã được đo trong môi trường tương đương và nằm trong giới hạn được chấp nhận.
- [ ] Cửa sổ bảo trì, nhóm người dùng bị ảnh hưởng và thông báo vận hành đã được xác nhận theo quy trình.
- [ ] Client có timeout/retry phù hợp; queue hoặc cơ chế tiếp nhận công việc có thể giữ request trong thời gian dịch vụ dừng nếu cần.
- [ ] Không còn tác vụ ghi dữ liệu hoặc job cần hoàn tất trước khi dừng bản cũ.
- [ ] Bản mới có đủ capacity để khởi động; đã tính thời gian startup và warm-up cache.
- [ ] Có image/config cũ và cách khởi động lại đã được thử nghiệm.
- [ ] Migration dữ liệu không làm bản cũ mất khả năng khởi động nếu cần rollback.

**Bằng chứng đặc thù:** kết quả diễn tập thời gian dừng/khởi động, thời điểm endpoint mất và xuất hiện lại, kết quả smoke test sau khi lên bản mới, kế hoạch khôi phục bản cũ.

### 5.2. Rolling Update

Rolling Update thay Pod theo từng đợt. Chiến lược này phù hợp với thay đổi tương thích tốt, có thể vận hành hai phiên bản cùng lúc và cần bổ sung ít tài nguyên hơn Blue-Green.

- [ ] Số replica, `maxSurge` và `maxUnavailable` phù hợp với SLO và capacity thực tế.
- [ ] Cluster đủ tài nguyên cho số Pod surge tối đa; quota và autoscaler không cản scheduling.
- [ ] v1 và v2 có thể đồng thời đọc/ghi database, cache, queue, session và gọi API phụ thuộc.
- [ ] Readiness probe đủ tin cậy để Pod mới chỉ nhận traffic sau khi sẵn sàng.
- [ ] Shutdown/drain của Pod cũ đủ thời gian cho request đang chạy.
- [ ] Có cách pause hoặc dừng rollout khi metric xấu; biết revision dùng để rollback.
- [ ] Theo dõi tỷ lệ lỗi và latency tách theo version để lỗi v2 không bị metric tổng che khuất.

**Bằng chứng đặc thù:** manifest strategy, phép tính capacity theo surge, kết quả kiểm tra tương thích v1/v2, trạng thái ReplicaSet/Pod trong rollout và lịch sử rollout trước đó.

Ví dụ với 5 replica, `maxSurge: 1` cho phép controller tạo tối đa một Pod vượt số replica mong muốn trong quá trình rollout; `maxUnavailable: 0` đặt mục tiêu không giảm số Pod khả dụng do chính sách rollout. Điều đó không bảo đảm dịch vụ không downtime nếu node lỗi, probe sai, dependency hỏng hoặc ứng dụng không xử lý kết nối đúng cách.

### 5.3. Blue-Green

Blue là môi trường đang phục vụ; Green là môi trường mới được dựng song song và kiểm tra trước cutover. Lợi ích là có điểm chuyển traffic rõ ràng và có thể quay về Blue nhanh khi Blue vẫn khỏe.

- [ ] Có đủ capacity để duy trì Blue và Green cùng lúc, bao gồm quota, node, IP, database connection và chi phí.
- [ ] Green tương đương production về cấu hình, policy, dependency và dữ liệu cần thiết; khác biệt đã được ghi rõ.
- [ ] Đã chạy smoke test và kiểm tra nghiệp vụ trên Green mà không vô tình tạo giao dịch production ngoài ý muốn.
- [ ] Quy tắc cutover của Service, Gateway, Ingress, load balancer hoặc DNS đã được kiểm tra.
- [ ] Đã xem xét DNS propagation, connection draining, sticky session, WebSocket và request đang chạy.
- [ ] Blue được giữ đủ lâu và không bị thay đổi cấu hình khiến rollback mất tác dụng.
- [ ] Schema và dữ liệu do Green tạo ra vẫn tương thích với Blue nếu cần chuyển ngược.
- [ ] Đã xác định điều kiện chuyển sang Green, điều kiện chuyển về Blue và ai có quyền thực hiện.

**Bằng chứng đặc thù:** báo cáo parity Blue/Green, kết quả smoke test Green, cấu hình routing trước/sau, kiểm tra endpoint backend, kết quả cutover rehearsal và bằng chứng Blue vẫn sẵn sàng.

### 5.4. Canary

Canary chuyển một tỷ lệ traffic hoặc một cohort xác định sang phiên bản mới rồi tăng dần khi tín hiệu vẫn trong ngưỡng. Chiến lược này cần routing có chủ đích và khả năng quan sát đủ chi tiết.

- [ ] Thành phần routing thực sự hỗ trợ weighted routing hoặc phân nhóm theo header, cookie, user, tenant hay vùng.
- [ ] Đã xác nhận tỷ lệ traffic thực tế và hành vi sticky session/retry; không suy ra tỷ lệ từ số lượng Pod.
- [ ] Cohort ban đầu được xác định rõ, có cách loại trừ hoặc quay về bản ổn định.
- [ ] Có các bước tăng traffic, thời gian quan sát, lượng request tối thiểu và ngưỡng dừng cho từng bước.
- [ ] Dashboard và alert phân biệt được v1/v2, cohort và chỉ số nghiệp vụ.
- [ ] Side effect trên database, cache, queue và dịch vụ ngoài đã được đánh giá; traffic nhỏ không mặc nhiên giới hạn các tác động này.
- [ ] Có thao tác đưa traffic v2 về 0 hoặc loại cohort Canary nhanh chóng.
- [ ] Đã kiểm tra khả năng phát hiện lỗi xuất hiện trễ từ batch job, queue consumer, cache TTL hoặc webhook.

**Bằng chứng đặc thù:** cấu hình routing đã áp dụng, số request thực tế theo version/cohort, các mốc tăng traffic, dashboard trong từng cửa sổ quan sát và quyết định tiếp tục/dừng có người xác nhận.

Lưu ý trên Kubernetes: Deployment và Service mặc định không cung cấp weighted HTTP routing tổng quát giữa hai Deployment. Canary theo phần trăm cần chức năng từ Ingress controller, Gateway API implementation, service mesh hoặc cloud load balancer cụ thể. Phải lưu tên/version thành phần routing và cấu hình đã dùng.

## 6. Preflight trên Kubernetes: kiểm tra trước khi thay đổi

Các lệnh dưới đây minh họa cách thu thập thông tin. Hãy thay namespace, tên workload và đường dẫn manifest theo lab. Xác nhận context trước; chạy lệnh trong tài khoản có quyền phù hợp. Các lệnh đọc trạng thái không thay thế quy trình phê duyệt release.

```bash
# Xác nhận cluster/context và namespace đích.
kubectl config current-context
kubectl get namespace

# Kiểm tra workload, Pod, node và trạng thái rollout hiện tại.
kubectl -n checkout get deployments,statefulsets,daemonsets
kubectl -n checkout get pods -o wide
kubectl get nodes -o wide
kubectl -n checkout rollout history deployment/checkout-api

# Kiểm tra tài nguyên và các giới hạn liên quan.
kubectl top nodes
kubectl -n checkout top pods
kubectl -n checkout get resourcequotas,limitranges,poddisruptionbudgets

# Kiểm tra Service và endpoint có thể nhận traffic.
kubectl -n checkout get services
kubectl -n checkout get endpointslices

# Kiểm tra sự kiện gần đây và trạng thái Deployment.
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
kubectl -n checkout describe deployment checkout-api

# Kiểm tra quyền cần thiết mà không thay đổi tài nguyên.
kubectl auth can-i get deployments -n checkout
kubectl auth can-i patch deployments -n checkout
```

Lưu kết quả vào hồ sơ release theo cơ chế của tổ chức. Nếu xuất YAML/JSON để làm bằng chứng, kiểm tra nội dung trước khi lưu vì một số resource hoặc annotation có thể chứa thông tin nhạy cảm. Không xuất giá trị Secret. Khi cần chứng minh Secret đã tồn tại, chỉ lưu trạng thái kiểm tra và tên tham chiếu đã redact theo chính sách.

### 6.1. Kiểm tra manifest trước khi áp dụng

Có thể dùng server-side dry-run để yêu cầu API server kiểm tra manifest mà không lưu thay đổi:

```bash
# Xác thực manifest với API server; thao tác dry-run không lưu resource.
kubectl apply --dry-run=server -f ./k8s/

# Xem khác biệt dự kiến giữa manifest và trạng thái cluster.
kubectl diff --server-side -f ./k8s/
```

`kubectl diff` có thể trả exit code `1` khi có khác biệt; cần phân biệt trường hợp “có diff” với lỗi thực thi. Dry-run không chứng minh ứng dụng sẽ chạy tốt, không kiểm tra mọi luồng nghiệp vụ và không thay thế test trong môi trường tương đương production. Lưu manifest commit, đầu ra dry-run/diff, thời gian và context đã dùng.

### 6.2. Kiểm tra tài nguyên và hành vi rollout

Đối chiếu `resources.requests` và `resources.limits` của Pod với mức sử dụng thực tế. Với Rolling Update, tính số Pod có thể tồn tại cùng lúc theo `replicas` và `maxSurge`; với Blue-Green, tính capacity của cả hai môi trường; với Canary, tính thêm workload mới và thành phần routing/telemetry. Kiểm tra quota namespace, capacity node, autoscaler và giới hạn kết nối database. Đừng chỉ nhìn CPU trung bình: memory, ephemeral storage, IP, connection pool hoặc quota cloud có thể là nút thắt.

Với Deployment, xem lại:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

Đây là ví dụ chính sách rollout, không phải cấu hình tối ưu mặc định. Nếu `maxSurge` là 1, cluster cần capacity cho Pod bổ sung trong lúc Pod cũ còn tồn tại. Nếu `maxUnavailable` là 0, rollout có thể chờ lâu khi Pod mới không Ready; cần theo dõi nguyên nhân Pending/NotReady và đặt timeout phù hợp trong pipeline.

## 7. Mẫu lưu bằng chứng có thể dùng lại

Tạo một thư mục hoặc record cho mỗi release, theo cấu trúc đã được nhóm thống nhất. Ví dụ:

```text
evidence/
  checkout-2026-11-30.2/
    00-release-record.yml
    01-change-and-risk-review.md
    02-ci-test-report.json
    03-image-digest-and-scan.txt
    04-config-diff-redacted.txt
    05-cluster-preflight.txt
    06-capacity-and-health.png
    07-data-compatibility.md
    08-observability-baseline.md
    09-rollback-plan.md
    10-go-no-go.md
```

Tên file là gợi ý. Tổ chức có thể dùng ticketing system, CI artifact store, object storage hoặc hệ thống quản lý thay đổi thay cho thư mục. Điều quan trọng là mọi liên kết phải truy cập được với đúng quyền và có thời hạn lưu phù hợp.

Mỗi lần kiểm tra nên có record theo mẫu:

| Trường | Ví dụ |
| --- | --- |
| Check ID | `PRE-HEALTH-04` |
| Mô tả | Tất cả replica hiện tại sẵn sàng |
| Môi trường | `production / cluster-a / checkout` |
| Thời điểm | `2026-11-30T07:00:00Z` |
| Người/công cụ | `release-bot` hoặc người phụ trách |
| Điều kiện đạt | `readyReplicas = desiredReplicas` |
| Kết quả | `PASS` |
| Giá trị quan sát | `4/4 Ready` |
| Nguồn bằng chứng | Link log/pipeline/dashboard |
| Ghi chú | Không có restart bất thường trong cửa sổ đã chọn |

Không ghi PASS nếu chưa có dữ liệu chứng minh. Nếu không thể kiểm tra, ghi `BLOCKED` cùng lý do và người cần xử lý; nếu điều kiện không đạt, ghi `FAIL` và nêu hành động khắc phục. Không đổi FAIL thành PASS chỉ vì đã tạo ticket xử lý.

### 7.1. Ví dụ bảng kết quả checklist

| ID | Điều kiện | Kết quả | Bằng chứng | Người xác nhận |
| --- | --- | --- | --- | --- |
| PRE-ART-01 | Image digest khớp pipeline đã duyệt | PASS | Artifact registry + pipeline job | Release owner |
| PRE-TEST-02 | Contract test với client cũ đạt | PASS | Test report URL | QA/Dev |
| PRE-CAP-03 | Đủ capacity cho surge tối đa | PASS | Capacity dashboard + quota | Platform on-call |
| PRE-DATA-04 | v1 đọc được dữ liệu do v2 ghi | BLOCKED | Thiếu kiểm thử enum mới | Service owner |
| PRE-OBS-05 | Dashboard tách lỗi theo release | PASS | Dashboard URL | On-call |
| PRE-RB-06 | Rollback workload và dữ liệu đã diễn tập | FAIL | Runbook, chưa có restore test | Database owner |

Với ví dụ này, quyết định là **No-Go** vì còn điều kiện dữ liệu bị BLOCKED và rollback dữ liệu chưa được diễn tập. Bằng chứng giúp xác định chính xác việc cần hoàn tất trước khi đánh giá lại.

## 8. Đưa ra quyết định Go/No-Go

Trước khi bắt đầu, release owner rà soát checklist, các rủi ro còn lại và bằng chứng. Có thể dùng quy tắc sau:

<table>
  <thead>
    <tr><th>Trạng thái</th><th>Ý nghĩa</th><th>Hành động</th></tr>
  </thead>
  <tbody>
    <tr><td>PASS</td><td>Điều kiện đạt và có bằng chứng kiểm tra được</td><td>Cho phép chuyển sang bước tiếp theo trong phạm vi đã duyệt</td></tr>
    <tr><td>FAIL</td><td>Điều kiện không đạt</td><td>Khắc phục và kiểm tra lại; chưa phát hành nếu là điều kiện bắt buộc</td></tr>
    <tr><td>BLOCKED</td><td>Thiếu quyền, dữ liệu hoặc phụ thuộc để kiểm tra</td><td>Gỡ blocker hoặc xin quyết định ngoại lệ theo quy trình</td></tr>
    <tr><td>N/A</td><td>Điều kiện không áp dụng và có giải thích</td><td>Ghi lý do; không dùng N/A để bỏ qua một kiểm tra khó</td></tr>
  </tbody>
</table>

**Go** chỉ khi các điều kiện bắt buộc đều PASS hoặc có ngoại lệ được phê duyệt đúng thẩm quyền, có thời hạn và có biện pháp giảm thiểu. **No-Go** khi còn lỗi nghiêm trọng, thiếu đường rollback, chưa chứng minh tương thích dữ liệu, thiếu quan sát cần thiết hoặc chưa đủ tài nguyên. Việc chấp nhận rủi ro phải được ghi lại cùng người phê duyệt và phạm vi cụ thể.

Sơ đồ quyết định tối giản:

```mermaid
flowchart TD
    A[Chốt release ID và phạm vi] --> B[Chạy checklist preflight]
    B --> C{Có điều kiện bắt buộc FAIL hoặc BLOCKED?}
    C -->|Có| D[No-Go: ghi blocker và chủ sở hữu]
    D --> E[Khắc phục và thu thập bằng chứng mới]
    E --> B
    C -->|Không| F{Ngoại lệ còn lại đã được duyệt?}
    F -->|Chưa| D
    F -->|Đã duyệt hoặc không có| G[Go: ghi người xác nhận và thời điểm]
    G --> H[Thực hiện release theo runbook]
    H --> I[Theo dõi, lưu bằng chứng và xác nhận hậu triển khai]
```

## 9. Sau triển khai: đóng vòng bằng chứng

Checklist trước triển khai cần nối tiếp với kiểm tra sau triển khai. Khi release hoàn tất:

- [ ] Ghi image digest, commit, revision và cấu hình thực tế đã được triển khai.
- [ ] Xác nhận desired/ready/available replicas, Pod, Service, EndpointSlice và backend của load balancer.
- [ ] Chạy smoke test và kiểm tra luồng nghiệp vụ quan trọng.
- [ ] So sánh error rate, latency, throughput và saturation với baseline; lọc riêng release mới.
- [ ] Kiểm tra database, cache, queue, worker, event backlog và tác vụ chạy trễ.
- [ ] Xác nhận traffic đã chuyển đúng tỷ lệ/cohort hoặc đã cutover đúng môi trường.
- [ ] Ghi nhận sự cố, quyết định pause/continue/rollback và người đưa ra quyết định.
- [ ] Nếu ổn định, ghi thời điểm hoàn tất, điều kiện kết thúc quan sát và người xác nhận.
- [ ] Chỉ xóa môi trường cũ hoặc bỏ cơ chế tương thích khi hết nhu cầu rollback và không còn client/job phụ thuộc.

Với Canary, lưu kết quả ở từng bước tăng traffic. Với Blue-Green, lưu thời điểm cutover và thời điểm quyết định giữ/xóa Blue. Với Rolling Update, lưu revision và trạng thái kết thúc. Với Recreate, lưu thời gian dừng và thời điểm dịch vụ phục hồi. Nếu có rollback, mở hồ sơ sự cố riêng và liên kết với release gốc; giữ bằng chứng trước, trong và sau rollback.

## 10. Bài thực hành: chuẩn bị release checkout trên Kubernetes

Bạn phụ trách phát hành `checkout-api` phiên bản v2. Dịch vụ có 4 replica trong namespace `checkout`, sử dụng PostgreSQL, Redis và queue xử lý thanh toán. v2 bổ sung giá trị `EXPRESS` cho phương thức giao hàng, thay cấu trúc cache giỏ hàng và có thể thay đổi thời gian xử lý request. Client mobile cũ sẽ tiếp tục hoạt động trong hai tháng. Cluster còn capacity cho tối đa 2 Pod ứng dụng bổ sung trong giờ cao điểm. Gateway hỗ trợ weighted routing; dashboard có thể lọc theo release.

Hãy chuẩn bị hồ sơ trước khi triển khai:

1. Tạo release record với commit, image digest, môi trường, chiến lược, owner và revision rollback.
2. Lập danh sách phụ thuộc và đánh dấu thành phần có thể bị ảnh hưởng ngoài nhóm traffic v2.
3. Kiểm tra quota/capacity; tính số Pod tối đa trong Rolling Update với `maxSurge: 1` và `maxSurge: 2`; đánh giá capacity Blue-Green.
4. Kiểm tra contract với client cũ, khả năng v1 đọc enum `EXPRESS`, cache key/serializer và event consumer.
5. Viết checklist health probe, routing, dashboard, baseline, ngưỡng dừng và cửa sổ quan sát.
6. Lập kế hoạch rollback workload, database, cache và event; nêu rõ thao tác nào không thể tự động đảo ngược.
7. Thu thập output preflight, test report, cấu hình routing, kết quả restore test và runbook vào thư mục evidence.
8. Đưa ra Go/No-Go dựa trên kết quả, không dựa trên giả định.

Một quyết định tham khảo là Canary theo cohort hoặc weighted routing, sau khi đã chứng minh v1/client cũ tương thích với dữ liệu và event mới. Gateway và dashboard theo release là điều kiện hỗ trợ; chúng không thay thế kiểm thử cache/database. Nếu v1 không đọc được enum mới hoặc cache format mới, phải hoàn tất thay đổi tương thích trước khi mở traffic Canary. Nếu restore/rollback chưa được thử nghiệm, ghi BLOCKED/No-Go theo mức độ bắt buộc của hệ thống.

### Tiêu chí hoàn thành

- [ ] Release record có thể truy vết đến commit và image digest bất biến.
- [ ] Checklist chung và checklist theo chiến lược có điều kiện đạt rõ ràng.
- [ ] Mỗi kiểm tra quan trọng có kết quả, thời gian, nguồn bằng chứng và người xác nhận.
- [ ] Không có giá trị Secret hoặc dữ liệu nhạy cảm trong hồ sơ được chia sẻ.
- [ ] Có bằng chứng về capacity, health check, routing, observability và tương thích dữ liệu.
- [ ] Rollback bao gồm cả workload lẫn hệ quả dữ liệu/event, có runbook và bằng chứng diễn tập phù hợp.
- [ ] Quyết định Go/No-Go giải thích được blocker và rủi ro còn lại.

Một release sẵn sàng khi nhóm có thể chứng minh artifact đúng, môi trường đủ capacity, phiên bản mới và cũ tương thích trong giai đoạn cần thiết, tín hiệu sức khỏe có thể quan sát, traffic có thể điều khiển và kế hoạch phục hồi đã được kiểm chứng. Checklist cùng bằng chứng biến những điều kiện đó thành quyết định rõ ràng, có thể bàn giao và kiểm tra lại.
