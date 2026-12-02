# Thiết kế các đợt triển khai để giới hạn phạm vi ảnh hưởng

> **Chương: Triển khai đa vùng.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn tổ chức release thành các đợt theo region để **một lỗi phát hành không đồng thời ảnh hưởng toàn bộ khu vực**, đồng thời giữ dữ liệu, định tuyến và khả năng phục hồi nhất quán giữa các vùng.

## 1. Triển khai đa vùng và phạm vi ảnh hưởng

Một hệ thống đa vùng (multi-region) có thể chạy workload tại nhiều region địa lý, ví dụ Singapore, Tokyo và Frankfurt. Mỗi region có thể có cluster Kubernetes, load balancer, database replica, cache, queue và các dependency riêng. Người dùng được định tuyến tới một region theo vị trí, độ trễ, chính sách dữ liệu hoặc cơ chế failover.

Khi phát hành một phiên bản mới, có hai lựa chọn cơ bản:

- **Triển khai đồng thời:** đưa phiên bản mới tới tất cả region gần như cùng lúc.
- **Triển khai theo đợt (regional waves):** lần lượt cập nhật một region hoặc một nhóm region, quan sát kết quả rồi mới mở rộng.

Triển khai đồng thời rút ngắn thời gian hoàn tất nhưng có thể nhân rộng một lỗi cấu hình, image, migration hoặc dependency trên toàn hệ thống. Triển khai theo đợt tạo khoảng dừng để phát hiện vấn đề khi phạm vi ảnh hưởng còn giới hạn.

**Blast radius (phạm vi ảnh hưởng)** là quy mô người dùng, giao dịch, dữ liệu, workload hoặc khu vực có thể bị tác động bởi một lỗi. Chia đợt không tự làm blast radius nhỏ nếu các region cùng phụ thuộc một database, control plane, queue hoặc cấu hình toàn cục. Phải xác định ranh giới lỗi thực tế trước khi thiết kế thứ tự rollout.

Ví dụ:

```text
Release v5.2
    |
    v
Wave 0: staging + region nội bộ
    |
    v
Wave 1: region pilot (traffic thấp, đủ đại diện)
    |
    v
Wave 2: nhóm region thứ hai
    |
    v
Wave 3: các region còn lại
    |
    v
Hoàn tất rollout toàn hệ thống
```

Mỗi wave có release gate riêng. Nếu wave hiện tại vi phạm ngưỡng, dừng promotion để điều tra; không tiếp tục cập nhật các region tiếp theo chỉ vì lịch phát hành đã tới.

## 2. Hiểu topology trước khi chọn thứ tự triển khai

Không có một thứ tự region phù hợp cho mọi kiến trúc. Trước tiên cần xác định workload và dữ liệu được phân bố như thế nào.

### 2.1. Active-active

Trong active-active, nhiều region cùng nhận traffic và xử lý request. Một lỗi ở region đang triển khai có thể ảnh hưởng trực tiếp tới người dùng đang được định tuyến tới region đó. Traffic có thể được chuyển sang region khác, nhưng chỉ an toàn khi region còn lại đủ capacity và dữ liệu cần thiết đã được đồng bộ.

Đặc điểm cần đánh giá:

- Mỗi region có thể phục vụ độc lập đến mức nào?
- Dữ liệu được ghi tại một region hay nhiều region?
- Có conflict khi hai vùng cập nhật cùng record không?
- Load balancer có thể chuyển traffic trong bao lâu?
- Region còn lại có đủ capacity nếu phải nhận thêm tải không?

### 2.2. Active-passive

Trong active-passive, một region chính phục vụ traffic, region dự phòng chờ tiếp quản hoặc chỉ xử lý một phần workload. Phát hành ở region passive có thể là cơ hội kiểm tra trước khi cập nhật region active, nhưng chỉ có ý nghĩa nếu passive có cấu hình, dữ liệu và dependency tương đương production.

Không nên giả định region passive luôn có thể failover ngay. Có thể cần scale up, promote database replica, cập nhật DNS/routing hoặc mở quyền truy cập. Thời gian này phải được tính vào RTO và diễn tập.

### 2.3. Regional sharding hoặc data residency

Một số hệ thống chia tenant/dữ liệu theo region. Khi đó region có thể là ranh giới dữ liệu và quyền lưu trữ. Không thể tùy tiện chuyển tenant sang region khác chỉ để tránh rollout lỗi; phải tuân thủ data residency, encryption, hợp đồng và quy định nội bộ.

Với sharding, một migration có thể tác động tới một shard hoặc nhiều shard. Cần xác định release có thay đổi schema chung hay chỉ thay đổi một nhóm shard, và thứ tự triển khai có tương thích giữa các phiên bản hay không.

### 2.4. Shared control plane và shared dependencies

Nhiều hệ thống có data plane riêng theo region nhưng dùng chung control plane, identity provider, artifact registry, configuration service hoặc database toàn cục. Nếu một thay đổi ở control plane ảnh hưởng tất cả region, rollout theo region của data plane không giới hạn được blast radius.

Hãy phân loại:

| Thành phần | Phạm vi | Câu hỏi khi chia wave |
| --- | --- | --- |
| Application/API | Theo region hoặc cluster | Có thể nâng cấp độc lập không? |
| Database | Regional, replicated hoặc global | Schema và replication có tương thích chéo phiên bản không? |
| Cache | Regional hoặc shared | Key/serialization mới có tương thích với vùng chưa nâng cấp không? |
| Queue/event bus | Regional hoặc global | Consumer cũ có đọc message mới không? |
| Identity/config/secret | Có thể dùng chung | Thay đổi policy/credential có ảnh hưởng mọi vùng không? |
| Routing/DNS | Global hoặc regional | Có thể điều khiển traffic riêng theo region không? |
| Observability | Centralized hoặc regional | Khi một vùng lỗi, có còn quan sát và điều khiển được không? |

## 3. Xác định mục tiêu và giới hạn của mỗi wave

Một wave không chỉ là “cập nhật một region”. Nó cần định nghĩa rõ:

1. **Phạm vi:** region, cluster, tenant, shard hoặc nhóm workload nào được cập nhật.
2. **Mục tiêu:** kiểm tra startup, tương thích, capacity, dữ liệu, latency hay failover.
3. **Traffic share:** bao nhiêu request hoặc user bị ảnh hưởng nếu bản mới lỗi.
4. **Dependency:** những thành phần dùng chung có thể làm lỗi lan sang vùng khác.
5. **Thời gian quan sát:** đủ bao phủ chu kỳ nghiệp vụ, batch và tải cao cần thiết.
6. **Promotion gate:** metric và kiểm tra nào phải đạt.
7. **Stop/rollback:** điều kiện dừng wave, rút traffic và phục hồi.
8. **Owner:** ai chịu trách nhiệm quyết định tiếp tục hoặc dừng.

### 3.1. Ví dụ kế hoạch wave

Giả sử hệ thống có bốn region: `ap-southeast-1`, `ap-northeast-1`, `eu-central-1` và `us-east-1`.

| Wave | Phạm vi ví dụ | Mục tiêu | Điều kiện mở rộng |
| --- | --- | --- | --- |
| 0 | Staging và workload nội bộ | Xác minh artifact, config, migration và quy trình | Smoke test, security gate và rollback test đạt |
| 1 | Một region pilot | Kiểm tra end-to-end trên traffic production giới hạn | SLI vùng đạt, dữ liệu nhất quán, không có lỗi nghiêm trọng |
| 2 | Một region khác với đặc tính tải/địa lý khác | Kiểm tra khả năng lặp lại ở môi trường khác | Metric vùng và global SLO ổn định |
| 3 | Các region còn lại theo nhóm | Mở rộng có kiểm soát | Capacity, support, routing và replication đạt |
| 4 | Hoàn tất và đóng rollback window | Xác nhận toàn fleet | Không còn blocker; dữ liệu và phiên bản tương thích |

Đây chỉ là cấu trúc minh họa. Không nhất thiết region đầu tiên phải là region ít traffic nhất. Một region ít traffic có thể không tạo đủ mẫu; một region quá lớn có thể có blast radius không chấp nhận được. Chọn pilot cân bằng giữa mức rủi ro, tính đại diện và khả năng quan sát.

### 3.2. Đo cả region share và traffic share

Một region chiếm 25% số region không nhất thiết chiếm 25% request. Một vùng có thể có 5% tenant nhưng 40% traffic do khách hàng lớn tập trung ở đó.

Theo dõi tối thiểu:

- Tỷ lệ request/user/tenant theo region.
- Giao dịch nghiệp vụ và doanh thu theo region nếu phù hợp.
- Số workload/Pod/device được cập nhật.
- Mức sử dụng CPU, memory, database, queue và network.
- Số người dùng bị ảnh hưởng nếu region phải rút traffic.

Không chỉ dựa vào số region đã hoàn tất để báo cáo tiến độ. Hãy phân biệt tỷ lệ region, tỷ lệ workload, tỷ lệ traffic và tỷ lệ user thực sự đã chạy phiên bản mới.

## 4. Chọn thứ tự region theo rủi ro và tính đại diện

Thứ tự wave nên dựa trên bằng chứng về topology, tải, dữ liệu và khả năng phục hồi.

### 4.1. Các yếu tố cần đánh giá

| Yếu tố | Câu hỏi | Ảnh hưởng tới thứ tự |
| --- | --- | --- |
| Traffic volume | Region xử lý bao nhiêu request/giao dịch? | Region lớn có blast radius lớn hơn |
| Data criticality | Dữ liệu có nhạy cảm hoặc không thể tái tạo không? | Cần kiểm tra tương thích và phục hồi kỹ hơn |
| Workload diversity | Có nhiều loại client, tenant, tích hợp hoặc job không? | Cần vùng đại diện cho các biến thể |
| Infrastructure parity | Cluster, node, network và dependency có giống nhau không? | Khác biệt lớn cần được kiểm tra riêng |
| Failure isolation | Region có thể hoạt động độc lập không? | Shared dependency làm giảm lợi ích của pilot |
| Failover capacity | Vùng khác có thể nhận tải không? | Không rollout khi failover target thiếu capacity |
| Data residency | Có giới hạn chuyển dữ liệu giữa vùng không? | Không dùng failover/replication trái chính sách |
| Support coverage | Có người trực và quyền xử lý tại vùng không? | Chọn thời điểm phù hợp với khả năng ứng cứu |

### 4.2. Tránh hai cách chọn cực đoan

- **Chọn vùng nhỏ nhất chỉ vì ít rủi ro:** có thể không đủ traffic để phát hiện lỗi và không đại diện cho topology khác.
- **Chọn vùng lớn nhất để có nhiều mẫu:** có thể khiến blast radius quá lớn nếu release lỗi.

Một pilot tốt có đủ traffic và đặc tính đại diện, nhưng vẫn có thể cô lập và phục hồi mà không ảnh hưởng quá nhiều người dùng.

### 4.3. Tránh selection bias khi chọn pilot

Selection bias xuất hiện khi region được chọn vào pilot khác có hệ thống so với các vùng còn lại. Ví dụ, chỉ chọn region có hạ tầng mới, ít tenant tích hợp hoặc traffic giờ hành chính; kết quả tốt ở đó có thể không dự báo được hành vi tại region có node cũ, workload lớn hoặc nhiều kết nối đối tác. Ghi lại tiêu chí chọn, so sánh đặc tính pilot với toàn bộ fleet và chủ động đưa các nhóm rủi ro khác nhau vào những wave đại diện tiếp theo.

### 4.3. Phân tầng wave

Nếu các region có đặc tính khác nhau, có thể chia thành strata:

- Region có traffic thấp/trung bình/cao.
- Region có database local/global.
- Region có loại node hoặc kiến trúc CPU khác nhau.
- Region có yêu cầu compliance/data residency riêng.
- Region có dependency bên ngoài khác nhau.

Mỗi tầng chọn ít nhất một đại diện để kiểm chứng. Sau khi từng tầng đạt, mới mở rộng toàn bộ nhóm còn lại trong tầng đó.

## 5. Kiểm soát traffic khi triển khai từng region

Một region đang nâng cấp không nhất thiết phải ngừng phục vụ hoàn toàn. Có thể chọn:

- Giữ traffic trong region và dùng Rolling Update/Canary ở cluster.
- Rút dần traffic khỏi region, cập nhật, kiểm thử rồi đưa traffic trở lại.
- Dùng Blue-Green trong region rồi cutover.
- Chuyển một nhóm tenant hoặc cohort vào region pilot.

Lựa chọn phụ thuộc vào kiến trúc định tuyến và khả năng chuyển dữ liệu/session.

### 5.1. Rút traffic khỏi region

Trước khi cập nhật:

1. Kiểm tra các region còn lại có đủ capacity nhận traffic bổ sung.
2. Ngừng gán request mới tới region theo routing policy.
3. Drain kết nối hiện tại và xử lý request/stream đang chạy.
4. Chuyển worker/scheduler hoặc bảo đảm job không chạy trùng.
5. Xác minh queue, replication và session state đã an toàn.
6. Thực hiện rollout trong region.
7. Chạy health check và synthetic transaction.
8. Đưa traffic trở lại theo từng bước, quan sát SLI.

Nếu các region khác không đủ capacity, rút traffic có thể gây quá tải lan truyền. Khi đó cần giảm traffic theo tỷ lệ, scale trước hoặc triển khai trong region mà vẫn giữ một phần workload phục vụ.

### 5.2. Không nhầm regional rollout với failover

Regional rollout là thay đổi phiên bản có kế hoạch. Failover là chuyển dịch vụ khỏi vùng lỗi sang vùng khác để duy trì hoạt động. Cả hai có thể dùng routing, nhưng mục tiêu và tiêu chí khác nhau:

| | Regional rollout | Disaster failover |
| --- | --- | --- |
| Trigger | Kế hoạch phát hành | Sự cố hoặc mất khả năng phục vụ |
| Mục tiêu | Đưa phiên bản mới vào một vùng an toàn | Khôi phục dịch vụ từ vùng khác |
| Dữ liệu | Kiểm tra tương thích giữa phiên bản | Kiểm tra replication lag, RPO và tính nhất quán |
| Traffic | Có thể chuyển dần theo wave | Có thể cần chuyển khẩn cấp |
| Quyết định | Release gate/owner | Incident commander/on-call |
| Kết thúc | Promotion sang wave tiếp | Failback hoặc tái đồng bộ sau sự cố |

Không dùng thao tác failover khẩn cấp như một bước rollout thông thường nếu chưa hiểu tác động dữ liệu và routing.

## 6. Tương thích dữ liệu giữa region đang ở phiên bản khác nhau

Trong rollout theo wave, có thể tồn tại một khoảng thời gian:

- Region A chạy v5.2.
- Region B vẫn chạy v5.1.
- Region C chưa được cập nhật.

Nếu các vùng chia sẻ database, event bus hoặc API, hai phiên bản phải tương thích trong giai đoạn này. Nếu dữ liệu được replicate, thay đổi do v5.2 ghi ở một region có thể tới region v5.1 trước khi region đó được nâng cấp.

### 6.1. Database schema

Dùng chiến lược expand-contract:

1. Expand: thêm cột/bảng/index mới theo hướng phiên bản cũ vẫn hoạt động.
2. Deploy code có thể đọc cả cấu trúc cũ và mới.
3. Migrate/backfill dữ liệu theo batch và đối chiếu.
4. Nâng cấp các region còn lại.
5. Chỉ contract (xóa cột/field cũ) sau khi mọi region/consumer đã ngừng dùng cấu trúc cũ và rollback window kết thúc.

Không chạy migration phá hủy ở region đầu tiên nếu các region còn lại vẫn cần schema cũ. Với database global, migration có thể có hiệu lực trên toàn hệ thống ngay cả khi chỉ một region thực hiện lệnh.

### 6.2. Event và queue

Producer ở region mới có thể phát message mà consumer ở region cũ chưa hiểu. Cần:

- Schema version và contract compatibility rõ.
- Consumer cũ bỏ qua field mới một cách an toàn nếu hợp đồng cho phép.
- Không thay đổi semantics hoặc enum theo cách consumer cũ xử lý sai.
- Có chiến lược retry, dead-letter và idempotency.
- Theo dõi queue lag và lỗi parse theo region/version.

Nếu dùng event bus global, rollout theo region không cô lập được consumer; một producer mới có thể ảnh hưởng tất cả region ngay khi phát event.

### 6.3. Replication và consistency

Với dữ liệu replicate bất đồng bộ:

- Ghi nhận replication lag theo từng hướng.
- Xác định vùng nào là writer/source of truth.
- Kiểm tra conflict resolution và thứ tự cập nhật.
- Không promotion nếu lag vượt ngưỡng khiến vùng khác chưa thấy dữ liệu cần thiết.
- Kiểm tra RPO/RTO nếu phải failover trong lúc rollout.

Với active-active, hai vùng có thể ghi cùng record. Nếu bản mới thay đổi logic conflict resolution, key hoặc schema, cần kiểm thử tương thích giữa phiên bản cũ và mới trước khi mở rộng.

### 6.4. Cache, session và token

Cache key, serialization, session format và token claim có thể thay đổi giữa phiên bản. Trong giai đoạn mixed-version:

- Giữ khả năng đọc format cũ/mới.
- Version hóa cache key khi cần.
- Không phụ thuộc session chỉ tồn tại trong memory của một region nếu traffic có thể chuyển vùng.
- Giữ signing/verification key tương thích trong thời gian cần thiết.
- Không thu hồi credential cũ trước khi các vùng và worker đã chuyển xong.

## 7. Quản lý capacity và dependency trong wave

Một đợt rollout có thể làm thay đổi phân bố tải giữa các region. Nếu rút traffic khỏi region A, vùng B/C có thể nhận thêm request, database global có thể tăng connection và cache hit rate có thể thay đổi.

Trước wave, tính:

- Baseline traffic theo region và peak multiplier.
- Capacity hiện có và headroom của các region nhận traffic.
- CPU/memory/network của cluster và node pool.
- Database connection, query throughput, replication lag.
- Queue throughput, consumer concurrency và downstream quota.
- Chi phí tăng thêm khi scale hoặc giữ Blue/Green song song.

### 7.1. Tránh failover storm

Nếu nhiều region cùng rút traffic về một vùng, vùng đích có thể quá tải, rồi tiếp tục lỗi và gây chuyển traffic dây chuyền. Đây là failover storm.

Biện pháp:

- Chỉ rút một region hoặc một phần traffic trong mỗi wave.
- Có giới hạn tải nhận thêm ở region đích.
- Dùng load shedding, rate limit và priority cho luồng nghiệp vụ cốt lõi.
- Scale trước khi promotion hoặc failover.
- Kiểm tra autoscaler có đủ quota và thời gian khởi động.
- Không để health check nhạy quá mức khiến traffic liên tục đổi vùng do dao động ngắn.

### 7.2. Region đích phải đủ khả năng nhận traffic

Không chỉ kiểm tra CPU tổng. Hãy kiểm tra database connection pool, cache, queue, downstream API, network egress và giới hạn dịch vụ bên thứ ba. Một region có CPU còn dư nhưng database đã đạt connection limit vẫn không thể nhận thêm tải.

## 8. Release gate cho từng region

Mỗi wave nên có gate trước, trong và sau triển khai.

### 8.1. Preflight trước wave

- Artifact digest và config revision đúng với release đã phê duyệt.
- Region/cluster mục tiêu đang khỏe.
- Database, queue, cache, secret và dependency sẵn sàng.
- Migration tương thích với các region chưa nâng cấp.
- Capacity của region mục tiêu và vùng failover đủ.
- Routing, health check và rollback đã được kiểm tra.
- Có người trực và quyền dừng wave.

### 8.2. Gate sau khi triển khai

| Nhóm | Metric/kiểm tra | Điều kiện tiếp tục minh họa |
| --- | --- | --- |
| Health | Pod Ready, restart, startup failure | Đủ replica Ready, không có crash loop bất thường |
| Availability | 5xx, timeout, request success | Trong SLO và không xấu hơn baseline quá ngưỡng |
| Performance | p95/p99, CPU, memory, throttling | Không vượt giới hạn đã định |
| Data | Schema error, replication lag, invariant | Không có lỗi dữ liệu; lag trong ngưỡng |
| Queue | Lag, retry, dead-letter | Không tăng kéo dài |
| Business | Tỷ lệ giao dịch thành công | Luồng cốt lõi đạt tiêu chí |
| Global impact | SLI tổng và metric các region khác | Không gây suy giảm ngoài vùng đang rollout |
| Recovery | Routing back, rollback duration | Đã chứng minh khả năng phục hồi |

Các ngưỡng phải được định nghĩa theo SLO và workload. Không dùng một giá trị 5xx/latency chung cho mọi region nếu baseline và đặc tính khác nhau.

### 8.3. Continue, Pause, Abort

- **Continue:** preflight và post-deploy gate đạt, đủ mẫu và thời gian quan sát.
- **Pause:** telemetry thiếu, metric chưa đủ mẫu, replication lag tăng hoặc có dấu hiệu bất thường cần xác minh.
- **Abort:** lỗi nghiêm trọng, vi phạm dữ liệu/bảo mật, SLO bị đe dọa hoặc không thể đảm bảo vùng khác nhận tải.

Một lỗi data integrity hoặc security có thể yêu cầu abort ngay, không đợi hai cửa sổ đo. Nếu metric thiếu, không coi đó là pass.

## 9. Ví dụ triển khai theo wave trên Kubernetes/GitOps

Giả sử mỗi region có một Kubernetes cluster riêng và GitOps quản lý manifest. Cùng một image digest được promote qua các cluster; chỉ config overlay/region values khác nhau.

### 9.1. Cấu trúc repository minh họa

```text
deploy/
  base/
    orders-api/
      deployment.yaml
      service.yaml
  overlays/
    ap-southeast-1/
      kustomization.yaml
      values.yaml
    ap-northeast-1/
      kustomization.yaml
      values.yaml
    eu-central-1/
      kustomization.yaml
      values.yaml
    us-east-1/
      kustomization.yaml
      values.yaml
  releases/
    orders-api-v5.2.0.yaml
```

Release record có thể mô tả:

```yaml
release:
  service: orders-api
  version: "5.2.0"
  image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  configRevision: "git-sha-of-region-overlay"
  waves:
    - name: pilot
      regions:
        - ap-southeast-1
      requiredApprovals: 1
      observationWindow: 30m
    - name: representative
      regions:
        - ap-northeast-1
      requiredApprovals: 1
      observationWindow: 60m
    - name: expansion
      regions:
        - eu-central-1
        - us-east-1
      requiredApprovals: 2
      observationWindow: 60m
  gates:
    max5xxIncreasePercentagePoints: 0.3
    maxP95LatencyIncreasePercent: 20
    requireDataIntegrity: true
    requireReplicationLagWithinSlo: true
```

Đây là schema release minh họa, không phải API chuẩn của Kubernetes hoặc GitOps controller. Các giá trị thời gian/ngưỡng cần được xác định theo dịch vụ thực tế. Trong thực thi, nên có một promotion controller/pipeline kiểm tra gate và yêu cầu approval theo policy thay vì đọc YAML rồi tự suy diễn.

### 9.2. Kustomize overlay theo region

Ví dụ overlay:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: production
resources:
  - ../../base/orders-api
images:
  - name: registry.example.com/team/orders-api
    newName: registry.example.com/team/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
configMapGenerator:
  - name: orders-api-config
    literals:
      - REGION=ap-southeast-1
      - LOG_LEVEL=info
generatorOptions:
  disableNameSuffixHash: false
```

Mỗi region có overlay tương ứng. Dùng cùng image digest giúp đảm bảo artifact đã test không bị build lại khác nhau giữa các vùng; config revision vẫn được ghi riêng theo region.

### 9.3. Promotion qua GitOps

Một quy trình điển hình:

1. CI build và ký artifact một lần.
2. Tạo release record với image digest, source commit, SBOM/provenance và test evidence.
3. Cập nhật overlay của pilot region.
4. GitOps controller reconcile cluster pilot.
5. Pipeline chờ rollout, synthetic test và regional/global guardrail.
6. Nếu đạt, tạo promotion commit/PR cho wave kế tiếp.
7. Nếu không đạt, dừng promotion và revert config/image revision theo quy trình.

Không nên thay image tag `latest` riêng ở mỗi cluster. Ghi lại commit overlay và digest thực tế để có thể xác định region nào đang chạy release nào.

## 10. Ví dụ điều phối traffic và rollback một region

Giả sử `ap-southeast-1` đang rollout và cần rút traffic về các vùng khác. Trước khi đổi routing, kiểm tra capacity và dữ liệu. Một route policy minh họa có thể là:

```yaml
regions:
  ap-southeast-1:
    release: "5.2.0"
    trafficWeight: 20
    state: observing
  ap-northeast-1:
    release: "5.1.4"
    trafficWeight: 40
    state: stable
  eu-central-1:
    release: "5.1.4"
    trafficWeight: 40
    state: stable
```

Nếu cần abort, không thể đơn giản chuyển 20% traffic của region A sang B/C mà chưa tính capacity, session và data locality. Có thể:

1. Giảm traffic tới A theo các bước đã định.
2. Chuyển các request mới sang region có capacity và dữ liệu cần thiết.
3. Giữ session affinity hoặc chuyển session state theo thiết kế.
4. Drain kết nối cũ ở A.
5. Rollback A về image/config trước hoặc giữ region cô lập để điều tra.
6. Kiểm tra replication lag và các write đã xác nhận trước khi mở lại thao tác ghi.

Với tenant có data residency, chỉ chuyển traffic sang vùng được phép xử lý dữ liệu đó. Nếu không có vùng thay thế hợp lệ, cần chế độ degraded/maintenance cho nhóm tenant thay vì vi phạm chính sách lưu trữ.

## 11. Rollback khi một wave thất bại

Rollback đa vùng có nhiều cấp:

- **Regional rollback:** quay lại artifact/config cũ ở region vừa cập nhật, giữ các vùng khác ở phiên bản hiện tại.
- **Global stop:** dừng mọi promotion để không mở rộng release.
- **Global feature disable:** tắt chức năng mới bằng feature flag nếu code và dữ liệu cho phép.
- **Traffic failover:** rút traffic khỏi region lỗi và chuyển tới vùng khác.
- **Data recovery/forward-fix:** xử lý schema hoặc record không tương thích; đôi khi không thể rollback binary ngay.

### 11.1. Trình tự xử lý

1. Dừng promotion ở tất cả wave chưa bắt đầu.
2. Xác định lỗi chỉ nằm ở region hay có shared dependency/global schema.
3. Đánh giá phạm vi user, tenant, request và dữ liệu bị ảnh hưởng.
4. Quyết định regional rollback, global feature disable hoặc failover.
5. Xác nhận vùng nhận traffic đủ capacity và được phép xử lý dữ liệu.
6. Thực hiện routing/draining và phục hồi artifact/config.
7. Kiểm tra health, SLI, transaction, queue, session và replication.
8. Nếu dữ liệu không tương thích, kích hoạt forward-fix/data recovery plan.
9. Ghi release ID, region, thời gian phát hiện, thời gian phục hồi và quyết định.

### 11.2. Không mặc định rollback region là cô lập được lỗi

Nếu migration đã thay đổi database global, rollback code tại một region có thể khiến phiên bản cũ lỗi ngay. Nếu message schema mới đã được phát vào event bus global, consumer cũ ở các vùng chưa rollout có thể bị ảnh hưởng. Nếu secret hoặc config toàn cục bị thay đổi, mọi region có thể chịu tác động cùng lúc.

Trước release, hãy liệt kê các thay đổi có phạm vi global và thực hiện chúng theo cách tương thích ngược. Chia wave ở tầng application nhưng thay đổi phá hủy ở tầng global sẽ làm mất lợi ích của rollout theo vùng.

## 12. Theo dõi tiến độ toàn hệ thống

Một dashboard multi-region nên hiển thị cả tiến độ release và sức khỏe dịch vụ.

| Nhóm thông tin | Trường nên hiển thị |
| --- | --- |
| Release identity | Release ID, source commit, image digest, config revision |
| Regional state | Region, cluster, wave, state, owner, timestamp |
| Deployment | Desired/ready replicas, rollout revision, restart, failed Pod |
| Traffic | Request/user/tenant share, routing weight, active connections |
| Reliability | Error rate, timeout, availability, latency theo region |
| Data | Schema version, migration status, replication lag, conflict/error |
| Dependencies | Database, queue, cache, identity, external API |
| Recovery | Rollback revision, failover target, RTO/RPO, last drill |
| Decision | Continue/Pause/Abort, approval, reason, evidence link |

Không gộp metric các vùng thành một con số duy nhất. SLI global có thể tốt trong khi một region đang lỗi nặng; ngược lại, một region ít traffic có thể có error rate cao nhưng tác động tổng nhỏ. Cần xem đồng thời global SLO, regional SLI và business outcome.

### 12.1. Theo dõi trạng thái wave

Mỗi region nên có một trạng thái có thể kiểm toán:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Planned | Nằm trong kế hoạch, chưa preflight |
| Ready | Preflight đạt, chờ triển khai |
| Deploying | Đang reconcile artifact/config |
| Observing | Đã cập nhật, đang thu thập metric |
| Paused | Promotion dừng để xác minh |
| Approved | Đạt gate, được phép vào wave tiếp |
| Aborted | Wave bị dừng do vi phạm gate |
| Rolled back | Đã phục hồi phiên bản/config trước |
| Completed | Đã hoàn tất và ghi bằng chứng |

Trạng thái `Approved` phải gắn với thời gian quan sát, số mẫu, kết quả gate và người phê duyệt. Không chuyển trạng thái chỉ dựa vào việc pipeline kết thúc thành công.

## 13. Những lỗi thường gặp khi triển khai đa vùng

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Cập nhật tất cả region cùng lúc | Lỗi release lan toàn hệ thống | Chia wave và có promotion gate |
| Chọn pilot chỉ vì traffic thấp | Không đủ mẫu hoặc thiếu tính đại diện | Cân bằng blast radius và workload diversity |
| Coi số region là tỷ lệ traffic | Ước lượng sai phạm vi ảnh hưởng | Đo request/user/tenant share |
| Quên shared dependency | Lỗi global dù chỉ rollout một vùng | Lập dependency map và phân loại global/regional |
| Migration phá hủy ở wave đầu | Region cũ không đọc được schema mới | Expand-contract và compatibility window |
| Event mới tới consumer cũ | Queue backlog hoặc xử lý sai | Version schema và contract test |
| Failover target thiếu capacity | Quá tải dây chuyền | Capacity test và headroom trước wave |
| Không kiểm tra data residency | Chuyển dữ liệu sai vùng | Enforce routing/data policy |
| Metric chỉ có global aggregate | Lỗi regional bị che khuất | Dashboard theo region/version |
| Không có failback/rollback drill | RTO thực tế vượt cam kết | Diễn tập theo vùng và đo thời gian |
| Rollback code nhưng bỏ qua dữ liệu | Ứng dụng cũ lỗi hoặc làm sai record | Data recovery/forward-fix plan |

## 14. Bài thực hành: thiết kế wave cho dịch vụ đa vùng

### Bối cảnh

Một dịch vụ đặt hàng chạy tại bốn region. Hai vùng APAC active-active, một vùng EU có yêu cầu data residency, và một vùng US phục vụ tenant riêng. Release v7.1 thay đổi query database và thêm một event field. Các region hiện chưa chạy cùng phiên bản:

| Region | Phiên bản hiện tại | Traffic share | Đặc điểm |
| --- | --- | ---: | --- |
| APAC-1 | v7.0 | 35% | Active, traffic cao |
| APAC-2 | v7.0 | 25% | Active, replica dữ liệu |
| EU-1 | v6.9 | 20% | Data residency riêng |
| US-1 | v7.0 | 20% | Tenant riêng, dependency khác |

### Nhiệm vụ

1. Xác định shared dependency và failure domain.
2. Chọn region pilot và giải thích thứ tự wave.
3. Xác định migration/event compatibility cần có trước khi triển khai.
4. Thiết kế release gate theo region và global SLO.
5. Tính tình huống rút traffic APAC-1: vùng nào được nhận thêm traffic và cần kiểm tra capacity nào?
6. Xác định điều kiện regional rollback và global stop.
7. Giải thích vì sao EU-1 không thể failover tùy ý sang APAC.

### Gợi ý lời giải

Không nên chọn pilot chỉ theo traffic. Cần kiểm tra mức độ đại diện của workload, cluster, database và dependency. Có thể bắt đầu ở một vùng có đủ traffic để đo nhưng có blast radius chấp nhận được, sau đó kiểm tra một vùng có đặc tính khác. Trước mọi wave, migration phải additive và event field mới phải tương thích với consumer v6.9/v7.0 hoặc được phát theo schema version riêng.

Nếu rút APAC-1, APAC-2 và các vùng khác chỉ nhận thêm traffic khi có capacity ở application, database, queue, cache và downstream. Kiểm tra replication lag, session và data locality. EU-1 có data residency riêng nên không được chuyển tenant sang APAC nếu chính sách không cho phép. Nếu lỗi nằm ở schema global hoặc event bus global, dừng mọi wave và đánh giá toàn hệ thống, không chỉ rollback region vừa cập nhật.

## 15. Checklist trước khi mở wave tiếp theo

### Topology và phạm vi

- [ ] Đã phân loại active-active, active-passive, sharded và shared dependency.
- [ ] Đã xác định blast radius thực tế của region/wave.
- [ ] Pilot đủ đại diện nhưng có phạm vi ảnh hưởng chấp nhận được.
- [ ] Đã đo traffic share, user/tenant share và workload share.
- [ ] Data residency và routing policy được tuân thủ.

### Artifact, cấu hình và dữ liệu

- [ ] Các region dùng đúng artifact digest đã kiểm thử.
- [ ] Config revision riêng của từng region được ghi nhận.
- [ ] Database schema tương thích với các region chưa nâng cấp.
- [ ] Event/queue/API contract tương thích chéo phiên bản.
- [ ] Replication lag, conflict và cache/session format trong ngưỡng.
- [ ] Secret/certificate/identity policy không bị thay đổi gây ảnh hưởng toàn cục.

### Capacity và phục hồi

- [ ] Region nhận traffic có đủ headroom.
- [ ] Database, queue, cache và downstream chịu được tải mới.
- [ ] Không tạo failover storm khi rút một vùng.
- [ ] RTO/RPO và failover target đã được kiểm chứng.
- [ ] Có regional rollback, global stop và forward-fix plan.

### Promotion gate

- [ ] Health, availability, latency và business SLI đạt.
- [ ] Không có lỗi dữ liệu hoặc bảo mật nghiêm trọng.
- [ ] Đủ mẫu và thời gian quan sát phù hợp.
- [ ] Metric theo region/version và global SLO đều được kiểm tra.
- [ ] Owner/phê duyệt và promotion record được ghi lại.

## Ghi nhớ

Triển khai đa vùng theo wave giúp giới hạn blast radius khi một bản phát hành gặp lỗi, nhưng hiệu quả phụ thuộc vào failure domain thật sự. Hãy hiểu topology active-active/active-passive, shard và shared dependency; chọn pilot vừa đủ đại diện vừa có thể phục hồi; đo traffic thực thay vì đếm số region.

Trong thời gian các vùng chạy phiên bản khác nhau, database, event, cache, session và API phải tương thích. Chỉ mở wave tiếp theo khi regional health, global SLO, capacity, replication và rollback đều đạt gate. Nếu thay đổi global hoặc dữ liệu không tương thích, dừng promotion toàn hệ thống và xử lý theo kế hoạch dữ liệu/forward-fix đã chuẩn bị.
