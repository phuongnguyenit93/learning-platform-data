# Phối hợp thay đổi với sao chép dữ liệu và dịch vụ dùng chung

## 1. Vì sao triển khai đa vùng cần phối hợp nhiều hơn một lần rollout?

Trong hệ thống multi-region, mỗi region có thể chạy một cụm ứng dụng, gateway, cache và worker riêng, nhưng các region thường cùng phục vụ một sản phẩm và chia sẻ một phần dữ liệu hoặc dịch vụ nền tảng. Một bản phát hành vì thế không chỉ thay image ở từng cluster. Nó có thể đồng thời ảnh hưởng tới:

- Ứng dụng đang chạy ở nhiều region và các phiên bản còn phục vụ request.
- Database primary/replica, cơ chế replication và quyền ghi.
- Event broker, queue, schema registry và consumer ở các region.
- Cache, session store, object storage và search index.
- Identity provider, secret manager, certificate, DNS, global load balancer và service mesh.
- Các dịch vụ dùng chung như payment, notification, audit, feature flag và telemetry.

Nếu mỗi region được cập nhật độc lập mà không có quy tắc tương thích, một region có thể phát message theo schema mới trong khi consumer ở region khác chỉ hiểu schema cũ. Một ứng dụng mới có thể ghi dữ liệu mà replica chưa nhận kịp; khi traffic chuyển sang region dự phòng, ứng dụng ở đó có thể đọc dữ liệu chưa đồng bộ. Một thay đổi credential hoặc API dùng chung có thể làm nhiều region mất kết nối cùng lúc.

Mục tiêu của phối hợp thay đổi đa vùng là bảo đảm **mọi tổ hợp phiên bản, dữ liệu và dịch vụ phụ thuộc có thể cùng tồn tại an toàn trong suốt cửa sổ rollout và rollback**. Cần xác định thứ tự triển khai, quyền ghi, mức replication lag chấp nhận được, health gate theo region và cách xử lý khi một region lỗi giữa chừng.

## 2. Xác định topology và phạm vi dùng chung

### 2.1. Các mô hình dữ liệu phổ biến

| Mô hình | Cách hoạt động | Điểm cần phối hợp khi phát hành |
| --- | --- | --- |
| **Active-Passive** | Một region chính nhận ghi; region dự phòng giữ bản sao và sẵn sàng được promote | Không để ứng dụng ở standby tự nhận ghi; kiểm tra replication lag, writer promotion và fencing |
| **Single-Writer, Multi-Reader** | Một writer phục vụ nhiều region đọc từ primary hoặc replica | Thay đổi schema phải tương thích với writer và reader ở mọi region; đo read lag |
| **Active-Active** | Nhiều region cùng nhận request và có thể cùng ghi | Cần ownership, conflict resolution, idempotency hoặc mô hình dữ liệu phân vùng rõ ràng |
| **Cell/Regional Data** | Mỗi region/cell sở hữu một phần tenant hoặc dữ liệu | Phải xác định tenant/record thuộc region nào và cách chuyển ownership khi failover |
| **Shared Global Service** | Nhiều region cùng dùng một database, queue, identity hoặc dịch vụ trung tâm | Thay đổi có thể tác động toàn hệ thống; cần kiểm tra capacity và compatibility trước rollout |

Không suy luận mô hình dữ liệu chỉ từ sơ đồ network. Một hệ thống có nhiều database endpoint chưa chắc là active-active; có thể chỉ có một writer và nhiều read replica. Ghi rõ nơi nhận ghi, nơi đọc, nơi xử lý event và cách chuyển writer khi failover.

### 2.2. Lập bản đồ thành phần theo region

Trước khi phát hành, lập inventory:

| Thành phần | Region A | Region B | Region C | Dùng chung hay riêng? |
| --- | --- | --- | --- | --- |
| API/worker Deployment | Phiên bản và replica | Phiên bản và replica | Phiên bản và replica | Thường riêng theo cluster |
| Gateway/load balancer | Listener và route | Listener và route | Listener và route | Global policy có thể dùng chung |
| Database | Writer/reader/replica | Writer/reader/replica | Writer/reader/replica | Phải mô tả replication topology |
| Queue/event | Broker, topic, consumer | Broker, topic, consumer | Broker, topic, consumer | Có thể local hoặc global |
| Cache/session | Endpoint và namespace | Endpoint và namespace | Endpoint và namespace | Cần xác định consistency |
| Secret/certificate | Version và identity | Version và identity | Version và identity | Nguồn quản lý có thể dùng chung |
| Feature flags | Provider/cache/revision | Provider/cache/revision | Provider/cache/revision | Phải biết propagation |
| Observability | Agent và dashboard | Agent và dashboard | Agent và dashboard | Cần nhãn region/release thống nhất |

Đối với mỗi thành phần, ghi owner, endpoint, version, dependency, failure domain, quy trình thay đổi và phương án khôi phục. Đặc biệt đánh dấu dịch vụ có blast radius toàn cầu như identity, DNS, schema registry, payment routing và secret distribution.

### 2.3. Phân biệt thay đổi regional và global

- **Regional change:** chỉ tác động một cluster, một region hoặc một cell. Ví dụ thay image của Deployment tại Region A.
- **Global change:** ảnh hưởng nhiều region hoặc tất cả region. Ví dụ thay event schema dùng chung, certificate root, API contract hoặc DNS policy.
- **Coordinated change:** gồm nhiều regional change nhưng phải theo thứ tự và cùng một release record. Ví dụ triển khai consumer mới ở mọi region trước khi producer bắt đầu phát event mới.

Global change thường cần kiểm tra compatibility trước và rollout có kiểm soát riêng. Không để một pipeline chạy đồng thời mọi thay đổi chỉ vì chúng nằm trong cùng một release.

## 3. Thiết kế ma trận tương thích phiên bản

### 3.1. Tại sao version skew là vấn đề?

Trong thời gian rollout, các region hiếm khi chuyển phiên bản cùng một thời điểm. Region A có thể chạy v2 trong khi Region B vẫn chạy v1; một số consumer đã nâng cấp còn producer chưa đổi; replica database có thể nhận schema hoặc dữ liệu mới chậm hơn ứng dụng.

Do đó, release phải định nghĩa các tổ hợp được hỗ trợ:

| Thành phần | Tổ hợp cần kiểm tra |
| --- | --- |
| Application | v1/v2 có thể cùng chạy trong thời gian rollout không? |
| API | Client/consumer cũ có gọi được API mới không và ngược lại? |
| Database schema | Schema mở rộng có phục vụ được cả v1 và v2 không? |
| Event/message | Producer cũ/mới và consumer cũ/mới có hiểu contract không? |
| Cache/session | Key, serialization và session format có tương thích không? |
| Config/secret | Các region có thể dùng revision khác nhau trong cửa sổ chuyển tiếp không? |
| Feature flag | Flag state có đồng nhất hoặc có chủ đích khác nhau theo region/cohort không? |

Tạo một **compatibility matrix** trước khi rollout. Nếu một tổ hợp không được hỗ trợ, phải có thứ tự chuyển đổi bảo đảm tổ hợp đó không xuất hiện trong production.

### 3.2. Expand-Migrate-Contract cho schema dùng chung

Khi nhiều region cùng truy cập database hoặc schema, không nên thực hiện một migration phá hủy ngay trước khi cập nhật tất cả ứng dụng. Dùng quy trình ba giai đoạn:

1. **Expand:** thêm cột, bảng, index hoặc field mới theo cách không làm phiên bản hiện tại ngừng hoạt động.
2. **Migrate:** backfill/chuyển đổi dữ liệu theo lô, có thể chạy lại, theo dõi lock, replication lag và kiểm tra invariant.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi tất cả region, worker, client và đường rollback không còn cần đến nó.

Ví dụ, v2 cần cột delivery_window. Trước tiên thêm cột nullable và để v1 tiếp tục chạy. Sau đó deploy code có thể đọc cả dữ liệu cũ lẫn mới. Backfill dữ liệu, bật tính năng theo region khi phù hợp, rồi chỉ đặt NOT NULL hoặc bỏ cột cũ trong một release sau khi mọi consumer đã chuyển.

Không chạy migration đồng thời ở từng region nếu migration đó thay đổi cùng một database. Chọn một migration owner, có lock/leader election, timeout và ghi nhận schema revision để tránh hai pipeline cùng chạy.

### 3.3. Tương thích API và event schema

Với API:

- Thêm field tùy chọn trước khi yêu cầu client gửi field mới.
- Không đổi nghĩa field hiện có trong khi phiên bản cũ vẫn sử dụng.
- Duy trì endpoint/version cũ trong cửa sổ chuyển tiếp.
- Kiểm tra timeout, retry, authentication và authorization giữa các region.

Với event:

- Consumer mới nên đọc được event cũ.
- Consumer cũ phải bỏ qua field mới nếu contract cho phép, hoặc producer phải giữ format cũ cho đến khi mọi consumer được nâng cấp.
- Dùng schema version và compatibility rule trong schema registry.
- Theo dõi consumer lag, dead-letter và tỷ lệ deserialize failure.

Không phát event mới chỉ vì producer ở một region đã nâng cấp nếu consumer tại region khác chưa sẵn sàng.

### 3.4. Cache, session và object format

Các thay đổi dễ bị bỏ sót:

- Cache key đổi prefix hoặc serialization format.
- Session cookie/token thay đổi claim hoặc signing key.
- Object storage chuyển path, metadata hoặc encryption key.
- Search index đổi mapping nhưng query service ở region khác chưa cập nhật.
- File hoặc blob được ghi bởi v2 nhưng worker v1 không đọc được.

Trong cửa sổ rollout, duy trì khả năng đọc format cũ và mới nếu các region có thể cùng truy cập. Với signing key/certificate, triển khai trust key mới trước khi bắt đầu ký bằng key đó; chỉ thu hồi key cũ sau khi hết thời gian overlap và đã xác minh mọi region.

## 4. Phối hợp với replication và quyền ghi

### 4.1. Đo replication lag trước và trong rollout

Replication lag là độ trễ giữa dữ liệu được commit ở nguồn và dữ liệu có thể đọc ở replica. Lag có thể tăng khi:

- Backfill hoặc migration tạo lượng ghi lớn.
- Phiên bản mới tăng write rate hoặc phát nhiều event.
- Network giữa các region chậm hoặc mất kết nối.
- Replica thiếu CPU, I/O hoặc băng thông.
- Consumer xử lý chậm hoặc backlog tăng.

Theo dõi các tín hiệu phù hợp với công nghệ dữ liệu:

- Database replication delay/seconds behind source.
- WAL/binlog/LSN hoặc replication slot lag.
- Replica apply queue và transaction replay rate.
- Event broker consumer lag và dead-letter count.
- Object replication backlog và thời điểm object cuối cùng được đồng bộ.
- Search index refresh/replication delay.

Định nghĩa ngưỡng lag theo RPO, yêu cầu nghiệp vụ và khả năng failover. Không dùng một ngưỡng chung cho mọi hệ thống. Nếu lag vượt ngưỡng, dừng promotion hoặc chuyển ghi theo runbook đã kiểm chứng.

### 4.2. Không thay đổi writer tùy tiện

Trong active-passive hoặc single-writer topology, cần một writer có thẩm quyền tại một thời điểm. Trước khi promote region dự phòng:

1. Xác định writer hiện tại và trạng thái replication.
2. Ngăn writer cũ tiếp tục ghi nếu có nguy cơ partition.
3. Dùng fencing token/epoch hoặc cơ chế tương đương để từ chối writer cũ.
4. Promote replica theo quy trình của database.
5. Cập nhật endpoint/secret/connection routing cho ứng dụng.
6. Xác minh write/read consistency trước khi mở traffic ghi.

Chỉ đổi DNS hoặc connection string mà không fencing writer cũ có thể tạo split-brain: hai region cùng nhận ghi và tạo xung đột dữ liệu.

### 4.3. Active-active cần quy tắc conflict rõ ràng

Nếu nhiều region cùng ghi, phải có chiến lược xử lý xung đột:

- Data ownership theo tenant/partition/region.
- Version vector, logical clock hoặc timestamp có quy tắc xác định.
- Conflict-free data type hoặc merge function khi phù hợp.
- Idempotency key và deduplication cho giao dịch.
- Quy trình reconciliation và phát hiện ghi trùng/mất cập nhật.

Không giả định last-write-wins luôn an toàn. Đồng hồ lệch, thứ tự event và nghiệp vụ như thanh toán có thể khiến dữ liệu mới nhất theo timestamp không phải kết quả đúng.

### 4.4. Read-after-write và chuyển region

Sau khi user ghi dữ liệu tại Region A rồi chuyển request đọc sang Region B, replica B có thể chưa nhận commit. Cần chọn semantics:

- Định tuyến session về writer/region sở hữu dữ liệu trong một khoảng thời gian.
- Dùng consistency token hoặc commit position để đợi replica bắt kịp.
- Đọc từ writer cho các thao tác cần read-after-write.
- Chấp nhận eventual consistency và thể hiện rõ trong sản phẩm.

Không dùng read replica chưa đồng bộ để xác nhận một giao dịch vừa commit là thất bại, vì người dùng có thể thử lại và tạo giao dịch trùng.

## 5. Phối hợp với dịch vụ dùng chung

### 5.1. Lập dependency graph và thứ tự cập nhật

Một release có thể phụ thuộc vào nhiều dịch vụ dùng chung. Xác định thứ tự theo quan hệ tương thích:

| Thành phần | Thứ tự chuẩn bị thường gặp | Rủi ro nếu cập nhật sai thứ tự |
| --- | --- | --- |
| Schema/database | Expand trước app; contract sau cùng | App cũ hoặc region chưa nâng cấp không đọc được schema |
| Consumer/event schema | Consumer tương thích trước producer phát event mới | Message vào dead-letter hoặc bị bỏ |
| Identity/certificate | Phân phối trust/credential mới trước khi chuyển sang sử dụng | TLS/auth lỗi diện rộng |
| Cache/session | Hỗ trợ format mới và cũ trong cửa sổ overlap | User bị logout hoặc dữ liệu cache không đọc được |
| API dùng chung | Backend/provider tương thích trước client/consumer mới | Request từ region cũ bị lỗi |
| Feature flag | Provider/rule sẵn sàng trước khi enable | Region đánh giá flag khác nhau hoặc fail open ngoài ý muốn |
| Telemetry | Dashboard/alert và release labels trước rollout | Không xác định được region/version gây lỗi |

Thứ tự cụ thể phụ thuộc dependency graph. Có thể deploy một adapter tương thích trước, sau đó mới chuyển consumer và producer. Ghi rõ dependency nào phải đạt toàn cầu trước khi bất kỳ region nào mở tính năng.

### 5.2. Dịch vụ dùng chung là một blast radius riêng

Một service global có thể ảnh hưởng mọi region dù ứng dụng chỉ được deploy ở một region. Ví dụ:

- Secret manager đổi policy có thể khiến tất cả Pod không lấy được credential.
- Feature flag provider outage có thể làm nhiều region dùng default khác nhau.
- Global rate limit thay đổi có thể chặn request từ các region cùng lúc.
- Schema registry đổi compatibility mode có thể chặn producer/consumer ở mọi nơi.
- Payment gateway hoặc identity provider có quota dùng chung.

Đối với thay đổi global, cần rollout riêng, canary chính dịch vụ đó nếu có thể, và có kế hoạch rollback không phụ thuộc vào cùng control plane đang gặp lỗi.

### 5.3. Capacity tổng và capacity theo region

Một dependency dùng chung có thể chịu tải tăng đột ngột khi nhiều region cùng rollout:

- Database connection pool tăng do Pod mới khởi động đồng thời.
- Cache cold làm tăng query tới database.
- Queue consumer mới tạo backlog hoặc reprocess message.
- Identity/payment API nhận burst token/authorization request.
- Telemetry pipeline nhận lượng log/trace tăng do debug mode.

Giới hạn concurrency của rollout theo region và theo dependency. Không chỉ kiểm tra capacity của từng cluster; phải kiểm tra quota và capacity tổng của dịch vụ dùng chung.

## 6. Lập kế hoạch rollout theo region và wave

### 6.1. Không chọn region đầu tiên chỉ vì ít traffic

Region canary cần đủ nhỏ để giới hạn blast radius nhưng phải đại diện cho các khác biệt có ý nghĩa. Chọn region đầu theo:

- Kiến trúc và dependency tương tự những region còn lại.
- Có đủ traffic/workload để tạo tín hiệu trong thời gian quan sát.
- Có khả năng kiểm tra các luồng dữ liệu và tích hợp quan trọng.
- Có đội vận hành và phương án hỗ trợ trong cửa sổ phát hành.
- Không nằm trong thời điểm nghiệp vụ nhạy cảm hoặc batch quan trọng.

Sau đó phải đưa các region có đặc thù khác vào wave tiếp theo: latency cao, luật dữ liệu riêng, cloud quota khác, traffic lớn, client mix khác hoặc dependency local. Một region ít traffic có thể hữu ích cho smoke test nhưng không chứng minh được khả năng chịu tải hoặc compatibility toàn cầu.

### 6.2. Ví dụ wave rollout

~~~text
Wave 0: Lab / pre-production
        |
Wave 1: Một region canary có traffic đại diện
        |
Wave 2: Một nhóm region cùng topology nhưng khác workload
        |
Wave 3: Region có traffic lớn hoặc dependency/latency đặc thù
        |
Wave 4: Các region còn lại
        |
Wave 5: Hoàn tất, giữ rollback window, sau đó mới contract
~~~

Wave là nhóm triển khai, không nhất thiết đồng nghĩa một region. Có thể rollout tuần tự từng region hoặc song song một số region có blast radius độc lập. Chỉ tăng concurrency khi global dependencies đủ capacity và có thể dừng từng region riêng.

### 6.3. Release manifest theo region

Mỗi region cần có record:

- Release ID, image digest và build provenance.
- App version và config revision.
- Schema revision và event schema version.
- Secret/certificate reference và version.
- Feature flag state và cohort.
- Region/cluster, wave, thời điểm deploy và người phê duyệt.
- Replication lag, health gate và kết quả smoke test.
- Route revision và rollback target.

Ví dụ cấu trúc:

~~~yaml
release:
  id: orders-2.8.0-build-2410
  image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
  app_version: 2.8.0
  schema_revision: 42
  event_schema_revision: 7
  config_revision: orders-prod-r21
  regions:
    ap-southeast-1:
      wave: 1
      state: canary
    eu-west-1:
      wave: 2
      state: pending
~~~

Đây là metadata minh họa, không phải manifest để apply trực tiếp. Không ghi secret value vào release record. Cần lưu record trong hệ thống có audit và liên kết tới pipeline run.

### 6.4. Quy trình phối hợp từng wave

1. Kiểm tra dependency global và compatibility matrix.
2. Xác minh region mục tiêu có quota, capacity, route và credential.
3. Deploy app với tính năng mới OFF nếu có feature flag.
4. Kiểm tra readiness, synthetic request và dependency local.
5. Xác nhận replication lag, consumer lag và schema compatibility.
6. Mở cohort/traffic nhỏ trong region.
7. So sánh metrics theo region, version và business flow.
8. Chỉ promotion khi regional và global gates cùng đạt.
9. Ghi trạng thái wave và chuẩn bị wave tiếp theo.

Nếu một wave HOLD, các wave phụ thuộc phải dừng. Không để pipeline tiếp tục theo lịch trong khi một region chưa có đủ bằng chứng.

## 7. Health gate ở cấp region và toàn hệ thống

### 7.1. Regional gate

Mỗi region cần kiểm tra:

- Pod/instance Ready, restart, scheduling và resource saturation.
- Gateway route, TLS, DNS và synthetic request từ đúng region.
- API error rate, p95/p99 latency và throughput.
- Database connection, local replica lag và read/write consistency.
- Queue lag, consumer health, event deserialize failure.
- Dependency local và external API có quota/latency phù hợp.
- Business KPI và data integrity của cohort trong region.

### 7.2. Global gate

Một region có thể healthy riêng lẻ nhưng toàn hệ thống vẫn suy giảm. Theo dõi:

- Global request success và latency theo user origin.
- Tổng write rate, database primary load và replication lag liên vùng.
- Tổng queue lag, event throughput và duplicate event.
- Shared API quota, rate limit, identity/payment error.
- Global load balancer distribution và tỷ lệ failover.
- Dữ liệu trùng/xung đột hoặc reconciliation mismatch giữa region.
- Tổng capacity dự phòng nếu một region phải nhận traffic của region khác.

### 7.3. PASS, HOLD và ABORT

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| **PASS** | Regional và global metrics đạt; replication/data compatibility đạt; đủ mẫu | Promotion wave kế tiếp |
| **HOLD** | Thiếu telemetry, replication lag tăng, một dependency chưa ổn định hoặc chưa đủ sample | Giữ wave hiện tại, không mở rộng |
| **ABORT/ROLLBACK** | Mất dữ liệu, split-brain, lỗi auth diện rộng, SLO vi phạm nghiêm trọng hoặc side effect không kiểm soát | Dừng promotion, cô lập region và chạy recovery runbook |

Đặt ngưỡng theo SLO, RPO/RTO và baseline của từng hệ thống. Không dùng một ngưỡng latency hoặc replication lag chung cho tất cả region.

## 8. Điều phối triển khai trên Kubernetes và cloud

### 8.1. Tách context và release theo cluster

Với nhiều Kubernetes cluster, pipeline phải xác định rõ context/cluster trước mỗi thao tác. Ví dụ lệnh đọc:

~~~bash
kubectl config get-contexts
kubectl --context=cluster-ap-southeast-1 -n prod rollout status deployment/orders --timeout=5m
kubectl --context=cluster-ap-southeast-1 -n prod get pods -l app=orders -o wide
kubectl --context=cluster-eu-west-1 -n prod rollout status deployment/orders --timeout=5m
kubectl --context=cluster-eu-west-1 -n prod get pods -l app=orders -o wide
~~~

Tên context là ví dụ; thay bằng context đã được xác nhận. Không dựa vào context mặc định của shell cho thao tác production. Mỗi bước cần ghi cluster, namespace, release ID và người thực hiện.

### 8.2. Kustomize overlay theo region

Một cách quản lý cấu hình là dùng base chung và overlay riêng cho từng region:

~~~text
deploy/
  base/
    deployment.yaml
    service.yaml
  overlays/
    ap-southeast-1/
      kustomization.yaml
    eu-west-1/
      kustomization.yaml
~~~

Overlay có thể thay endpoint, replica, resource, topology spread, storage class hoặc region label. Không copy toàn bộ manifest thành nhiều bản độc lập nếu có thể dùng base chung; drift giữa region sẽ khó phát hiện. Tuy nhiên, mọi khác biệt theo region cần được khai báo rõ và review.

Ví dụ phần image trong overlay:

~~~yaml
images:
  - name: registry.example.com/orders
    newName: registry.example.com/orders
    digest: sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

Digest giữ chỗ cần thay bằng digest đã phê duyệt. Kiểm tra output render cho từng overlay trước khi GitOps controller đồng bộ.

### 8.3. Điều phối bằng pipeline/GitOps

Pipeline nên có state machine hoặc release controller ghi trạng thái từng region:

~~~text
PENDING
  -> PRECHECKED
  -> DEPLOYED
  -> HEALTHY
  -> CANARY
  -> PROMOTED
  -> COMPLETE

Các nhánh ngoại lệ:
  HEALTHY -> HOLD
  CANARY -> ABORTED
  PROMOTED -> ROLLBACK_REQUIRED
~~~

Chỉ cho phép chuyển trạng thái khi gate tương ứng đạt. Cần idempotency để pipeline retry không deploy/migrate hai lần. Giới hạn số region chạy đồng thời và khóa release để hai pipeline không sửa cùng tài nguyên hoặc cùng schema.

### 8.4. Không để control plane trở thành điểm lỗi chung

Nếu một release orchestrator hoặc GitOps control plane ở một region điều phối tất cả region, lỗi của nó có thể chặn hoặc làm sai rollout toàn hệ thống. Cần:

- Lưu release state bền vững và có audit.
- Có cơ chế pause/freeze toàn bộ wave.
- Tách quyền regional deploy và global promotion.
- Có cách xác minh trạng thái thực tế khi control plane mất kết nối.
- Tránh tự động retry vô hạn các thay đổi không idempotent.

## 9. Xử lý khi một region lỗi giữa rollout

### 9.1. Đóng băng promotion trước khi sửa

Khi một region gặp lỗi:

1. Pause wave hiện tại và các wave phụ thuộc.
2. Ghi lại release ID, app/config/schema revision của từng region.
3. Xác định traffic và dữ liệu đã đi qua region lỗi.
4. Xác định writer/consumer ownership hiện tại.
5. Kiểm tra region còn lại có đủ capacity nếu cần chuyển traffic.
6. Chọn rollback, roll forward hoặc cô lập region theo nguyên nhân.

Không vội rollback toàn bộ region nếu lỗi chỉ do một route local. Ngược lại, nếu lỗi ở schema hoặc shared service, không giới hạn xử lý trong một region.

### 9.2. Failover trong lúc rollout

Nếu region primary lỗi và region standby đang chạy phiên bản cũ:

- Xác minh standby có schema/API/event compatibility với dữ liệu hiện tại.
- Kiểm tra replication lag và xác định lượng dữ liệu có thể chưa được sao chép.
- Fencing writer cũ trước khi promote writer mới.
- Cập nhật routing và connection endpoint theo runbook.
- Theo dõi request retry, idempotency và giao dịch chưa rõ kết quả.
- Dừng rollout phiên bản mới cho đến khi topology ổn định.

Không đồng thời failover database, đổi route và tiếp tục rollout app nếu chưa xác định thứ tự phụ thuộc. Thay nhiều lớp cùng lúc làm khó xác định nguyên nhân và tăng nguy cơ split-brain.

### 9.3. Region bị cô lập mạng

Khi mất kết nối giữa các region:

- Xác định region nào còn quyền ghi và chính sách consistency đang áp dụng.
- Tránh để hai phía cùng nhận ghi nếu hệ thống không hỗ trợ multi-writer conflict resolution.
- Có thể giới hạn một số thao tác hoặc chuyển sang read-only nếu nghiệp vụ cho phép.
- Theo dõi queue/outbox để replay sau khi kết nối phục hồi.
- Khi reconnect, đối soát replication, event ordering và duplicate trước khi mở lại traffic đầy đủ.

### 9.4. Failback sau sự cố

Failback không đơn giản là đổi DNS về region cũ. Cần:

1. Xác minh region cũ đã phục hồi và chạy phiên bản/config phù hợp.
2. Đồng bộ dữ liệu từ writer hiện tại về region cũ.
3. Kiểm tra replication lag bằng 0 hoặc trong ngưỡng đã phê duyệt.
4. Fencing và chuyển writer ownership theo quy trình.
5. Chuyển traffic từng bước, kiểm tra session và read-after-write.
6. Theo dõi business KPI và giữ đường quay lại nếu failback không đạt.

## 10. Rollback đa vùng: ứng dụng, route và dữ liệu là ba việc khác nhau

### 10.1. Rollback ứng dụng theo region

Có thể đưa một region về image/config trước đó nếu:

- Artifact cũ còn sẵn sàng.
- Schema và dữ liệu hiện tại tương thích với code cũ.
- Event producer/consumer vẫn tương thích.
- Secret/certificate cũ chưa bị thu hồi.
- Region đó không đang giữ writer ownership cần thiết.

Rollback một region có thể tạo version skew lâu hơn dự kiến. Ghi rõ thời gian và giới hạn phiên bản được hỗ trợ; không để region cũ chạy vô thời hạn nếu contract đã bị loại bỏ.

### 10.2. Rollback routing

Chuyển traffic khỏi region lỗi chỉ thay đổi đường đi. Nó không tự dừng worker, hoàn tác message hoặc khôi phục dữ liệu. Cần kiểm tra:

- Request đang xử lý và connection draining.
- CronJob, scheduler và consumer ở region bị cô lập.
- Session, cache và client retry.
- Route revision, DNS TTL và global load balancer health.

### 10.3. Rollback schema và dữ liệu

Migration phá hủy có thể không đảo ngược an toàn. Nếu dữ liệu đã được ghi theo format mới:

- Ưu tiên roll forward nếu có thể sửa code tương thích với dữ liệu hiện tại.
- Dùng backup/PITR chỉ sau khi đánh giá RPO, dữ liệu phát sinh và ảnh hưởng tới region khác.
- Đối soát queue/event và hệ thống ngoài sau restore.
- Không restore một replica cũ lên writer mới nếu chưa hiểu replication lineage.

### 10.4. Giữ rollback window đủ lâu

Rollback window phải bao phủ:

- Thời gian triển khai tất cả region.
- Chu kỳ batch, billing, reconciliation và event replay.
- Thời gian phát hiện lỗi hiếm.
- Thời gian replication bắt kịp và kiểm tra consistency.
- Thời gian khôi phục region hoặc dependency.

Chỉ contract schema, xóa artifact cũ hoặc thu hồi credential cũ khi mọi region đã hoàn tất và owner dữ liệu xác nhận không còn phụ thuộc.

## 11. Case study: phát hành orders v2.8 trên ba region

**Bối cảnh:** orders chạy ở ap-southeast-1, eu-west-1 và us-east-1. Database có writer tại ap-southeast-1 và read replica ở hai region còn lại. Queue có consumer tại từng region. v2.8 thêm field delivery_window và event schema revision 7.

### 11.1. Trước phát hành

1. Xác nhận v1 đọc được schema sau khi thêm delivery_window ở trạng thái nullable.
2. Deploy consumer có khả năng đọc cả event schema cũ và mới tới các region.
3. Xác minh registry, secret, certificate, feature flag và telemetry ở cả ba region.
4. Kiểm tra database replication lag và queue consumer lag.
5. Ghi release manifest theo region và chỉ định migration owner.
6. Chốt RPO/RTO, ngưỡng HOLD/ABORT và người có quyền dừng wave.

### 11.2. Triển khai theo wave

| Wave | Region | Phạm vi | Điều kiện trước khi sang wave sau |
| --- | --- | --- | --- |
| 0 | Pre-production | Test migration, event, failover và rollback | Compatibility matrix đạt |
| 1 | ap-southeast-1 | Canary một phần traffic, vì đây là writer region | Write/read, queue, latency và data integrity đạt |
| 2 | eu-west-1 | Deploy v2, kiểm tra read replica và consumer | Replication lag trong ngưỡng, read path đúng |
| 3 | us-east-1 | Deploy v2 và kiểm tra latency/consumer | Regional/global gates đạt |
| 4 | Cả ba | Bật feature theo cohort rồi mở rộng | Business KPI và reconciliation đạt |

Thứ tự region chỉ là ví dụ. Nếu writer region không phải nơi có blast radius nhỏ nhất, có thể chọn region khác làm canary trước, nhưng phải kiểm tra topology và quyền ghi. Không chọn region đầu chỉ dựa trên traffic thấp.

### 11.3. Nếu Region B lỗi sau khi đã deploy

1. Dừng promotion các region còn lại.
2. Xác định Region B lỗi ở app, consumer, route hay replica.
3. Nếu chỉ app lỗi và schema vẫn tương thích, rollback app Region B.
4. Nếu consumer lỗi, pause consumer và giữ message trong queue.
5. Nếu replication lag vượt ngưỡng, không chuyển traffic ghi sang B.
6. Kiểm tra dữ liệu và event đã xử lý trước khi resume.
7. Chỉ tiếp tục wave sau khi regional/global gates đạt lại.

## 12. Runbook phối hợp release đa vùng

### Giai đoạn A – Chuẩn bị

- Chốt release ID, digest, config, schema và event schema.
- Lập dependency graph, compatibility matrix và ownership.
- Xác nhận replication topology, writer và failover/fencing.
- Kiểm tra quota/capacity từng region và shared services.
- Định nghĩa wave, guardrail, sample size, RPO/RTO và rollback window.

### Giai đoạn B – Mở rộng tương thích

- Deploy consumer/API tương thích trước producer/client nếu cần.
- Expand schema và xác minh tất cả replica.
- Phân phối secret/certificate trust mới trước khi chuyển credential.
- Cập nhật cache/session reader có khả năng đọc format cũ và mới.
- Xác minh telemetry, dashboard và alert theo region/release.

### Giai đoạn C – Rollout từng wave

- Deploy candidate với feature OFF hoặc traffic nhỏ.
- Kiểm tra readiness, smoke test và dependency.
- Theo dõi replication lag, event lag và regional/global metrics.
- Bật feature hoặc tăng traffic theo gate.
- Ghi release state từng region; không promotion khi một gate HOLD.

### Giai đoạn D – Hoàn tất và contract

- Xác nhận tất cả region đã đạt release target.
- Đối soát dữ liệu, event, queue và business KPI.
- Giữ phiên bản/config/credential cũ trong rollback window.
- Chỉ contract schema và xóa compatibility code sau phê duyệt.
- Cập nhật release record và post-deployment review.

## 13. Bài thực hành: phối hợp thay đổi với replication và dịch vụ dùng chung

**Bối cảnh:** dịch vụ orders chạy ba region, dùng chung một database writer và hai read replica. Release mới thay schema, event contract và credential của payment adapter. Người học phải lập thứ tự triển khai để không làm region cũ mất khả năng phục vụ.

### Phần A – Lập bản đồ

1. Vẽ topology active-passive/single-writer và đường replication.
2. Liệt kê app, database, queue, consumer, payment, identity, secret và routing theo region.
3. Đánh dấu global dependency và owner.
4. Xác định các phiên bản đang tồn tại và tổ hợp cần hỗ trợ.

**Kết quả cần ghi:** topology map, dependency graph và compatibility matrix.

### Phần B – Lập thứ tự thay đổi

1. Xác định migration nào cần Expand trước.
2. Xác định consumer nào phải hiểu event schema mới trước producer.
3. Xác định thời điểm phân phối credential/certificate mới.
4. Chọn migration owner và cơ chế lock.
5. Xây dựng wave rollout theo region, có lý do về tính đại diện và blast radius.

**Kết quả cần ghi:** change sequence, owner, gate và rollback target cho từng bước.

### Phần C – Diễn tập rollout và replication

1. Deploy candidate ở region canary với feature OFF.
2. Theo dõi replication lag, read-after-write và consumer lag.
3. Mở traffic nhỏ và kiểm tra business KPI.
4. Mô phỏng replication lag vượt ngưỡng hoặc consumer lỗi.
5. Pause wave và xác định điều kiện để tiếp tục.

**Kết quả cần ghi:** metric trước/sau, thời gian propagation, trạng thái từng region và quyết định PASS/HOLD.

### Phần D – Diễn tập failover và rollback

1. Mô phỏng region writer mất kết nối.
2. Xác định fencing, promote standby và route update.
3. Kiểm tra phiên bản ứng dụng ở standby đọc được schema/event hiện tại.
4. Mô phỏng rollback một region và đối soát dữ liệu.
5. Viết failback plan và điều kiện mở lại rollout.

**Tiêu chí hoàn thành:** người học chứng minh được thứ tự phối hợp app/schema/event/shared services; phân biệt regional và global gate; kiểm soát writer ownership và replication lag; và xử lý được trường hợp một region lỗi giữa rollout mà không tạo split-brain hoặc làm mất dữ liệu.

## 14. Checklist trước khi triển khai đa vùng

### Topology và compatibility

- [ ] Đã xác định active-passive, single-writer, active-active hoặc cell ownership.
- [ ] Có inventory theo region và dependency graph.
- [ ] Compatibility matrix bao phủ app/API/schema/event/cache/session.
- [ ] Có version skew budget và thời hạn loại bỏ phiên bản cũ.
- [ ] Migration có owner, lock và kế hoạch Expand-Migrate-Contract.

### Replication và dữ liệu

- [ ] Đã xác định writer và quyền ghi tại từng region.
- [ ] Replication lag và consumer lag có metric/alert.
- [ ] Có fencing/epoch để ngăn split-brain khi promote writer.
- [ ] Read-after-write và consistency behavior đã được định nghĩa.
- [ ] Có idempotency, deduplication và reconciliation cho event/giao dịch.
- [ ] Backup/PITR, RPO/RTO và restore test đã được kiểm chứng.

### Dịch vụ dùng chung

- [ ] API, identity, payment, secret, certificate, cache và telemetry đã được đánh giá.
- [ ] Shared service có capacity cho rollout đồng thời và traffic failover.
- [ ] Consumer tương thích trước khi producer phát contract mới.
- [ ] Feature flag/config propagation theo region được quan sát.
- [ ] Thay đổi global có rollout/rollback riêng.

### Rollout và recovery

- [ ] Có wave, release manifest và trạng thái từng region.
- [ ] Region canary đủ đại diện; các region đặc thù có wave kiểm chứng.
- [ ] Regional và global health gates đã định nghĩa.
- [ ] Có cơ chế pause/freeze promotion toàn hệ thống.
- [ ] Failover/failback được diễn tập và không tạo split-brain.
- [ ] Rollback ứng dụng, route và dữ liệu được xem là các hành động riêng.
- [ ] Rollback window đủ dài trước khi contract hoặc thu hồi artifact/credential cũ.

**Ghi nhớ:** triển khai đa vùng an toàn phụ thuộc vào thứ tự thay đổi và khả năng tương thích trong suốt thời gian các phiên bản cùng tồn tại. Hãy chuẩn bị schema, event consumer và dịch vụ dùng chung trước khi mở tính năng; đo replication lag và giữ quyền ghi rõ ràng; rollout theo wave có cả regional lẫn global gate; và chỉ contract khi mọi region đã hoàn tất, dữ liệu đã đối soát và cửa sổ rollback đã kết thúc.
