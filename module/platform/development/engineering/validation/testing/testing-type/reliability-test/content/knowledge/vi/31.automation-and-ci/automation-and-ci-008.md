# Giới hạn song song để các thí nghiệm không gây nhiễu nhau

Chạy nhiều thí nghiệm độ tin cậy cùng lúc giúp rút ngắn thời gian kiểm tra, tăng mức sử dụng môi trường và đưa nhiều kịch bản vào pipeline CI. Tuy nhiên, các thí nghiệm có thể cạnh tranh CPU, bộ nhớ, network, connection pool, dữ liệu, hàng đợi hoặc cùng tác động vào một phụ thuộc. Khi đó, một bài kiểm thử có thể làm thay đổi điều kiện của bài khác: tải nền tăng ngoài dự kiến, fault injection ảnh hưởng nhầm giao dịch, cache bị làm lạnh, failover xảy ra trong lúc một thí nghiệm đang đo baseline hoặc dữ liệu dùng chung bị sửa.

Một kết quả kiểm thử độ tin cậy chỉ có giá trị khi điều kiện thử nghiệm được kiểm soát và có thể giải thích. Nếu hai bài chạy song song làm thay đổi tải, topology hoặc trạng thái dữ liệu của nhau, không thể quy kết quả quan sát cho riêng kịch bản đã thiết kế. Giới hạn song song vì vậy là một phần của tính hợp lệ của phép đo, không chỉ là một cách giảm tải cho CI.

Bài học này trình bày cách xác định tài nguyên dùng chung, đặt concurrency budget, cô lập dữ liệu và fault, điều phối lịch chạy, sử dụng lock/lease có fencing, và dừng thí nghiệm an toàn. Mục tiêu là cho phép chạy song song ở nơi có thể cô lập, tuần tự hóa nơi có xung đột và giữ bằng chứng đủ rõ để phân biệt lỗi của SUT với nhiễu do các thí nghiệm khác.

## 1. Vì sao chạy song song có thể làm sai kết quả

Hai thí nghiệm độc lập về mặt mã nguồn chưa chắc độc lập về mặt vận hành. Chúng có thể dùng chung một cụm Kubernetes, database, message broker, payment sandbox, load generator, fault injector hoặc telemetry collector. Một bài test tạo tải cao có thể làm latency của bài test khác tăng dù hai bài kiểm tra các API khác nhau.

Ví dụ, thí nghiệm A đo latency baseline của API đọc. Cùng lúc, thí nghiệm B chạy soak test và làm database connection pool gần bão hòa. A ghi nhận p99 tăng, nhưng không thể biết đó là đặc tính của API hay tác động của B. Nếu A dùng kết quả này làm baseline, mọi kết luận tiếp theo đều bị lệch.

Các dạng nhiễu thường gặp:

- **Resource contention:** CPU, memory, disk I/O, network hoặc thread pool bị tranh chấp.
- **Dependency contention:** nhiều thí nghiệm cùng gọi database, broker, API ngoài hoặc dịch vụ dùng chung.
- **Data interference:** cùng sửa một bản ghi, partition, tenant hoặc trạng thái nghiệp vụ.
- **Fault overlap:** một fault injector làm mất node hoặc thêm latency trong khi thí nghiệm khác đang đo.
- **Topology interference:** autoscaling, rolling deployment hoặc failover thay đổi số node và định tuyến giữa các lượt chạy.
- **Control-plane contention:** nhiều bộ điều phối cùng thay đổi feature flag, quota, route hoặc cấu hình môi trường.
- **Observability contention:** collector, log pipeline hoặc load generator bị quá tải và làm mất dữ liệu đo.
- **Timing interference:** tác vụ nền, backup, compaction hoặc scheduled job chạy không đồng bộ giữa các lượt.

Khi có nhiễu, một test có thể false fail, false pass hoặc trở thành inconclusive. False fail xảy ra khi test thất bại do bài khác chiếm tài nguyên. False pass xảy ra khi generator không tạo đủ tải hoặc fault bị một thay đổi khác vô tình loại bỏ. Inconclusive xảy ra khi không thể xác định điều kiện thực tế trong cửa sổ đo.

## 2. Định nghĩa đơn vị tài nguyên và phạm vi xung đột

Trước khi đặt giới hạn song song, hãy lập bản đồ tài nguyên mà một thí nghiệm có thể sử dụng hoặc thay đổi. Không nên chỉ đếm số job CI; hai job có thể dùng những tài nguyên rất khác nhau.

Một đơn vị tài nguyên có thể là:

- Một cluster, namespace, node pool hoặc vùng triển khai.
- Một database instance, schema, database user hoặc connection pool.
- Một broker, topic, queue, consumer group hoặc partition.
- Một dependency endpoint, API quota hoặc sandbox account.
- Một tập dữ liệu, tenant, account hoặc business entity.
- Một load generator host, network segment hoặc nguồn IP.
- Một fault injector, chaos controller hoặc quyền điều khiển hạ tầng.
- Một môi trường có feature flag, routing rule hoặc cấu hình dùng chung.
- Một telemetry collector, log index hoặc tracing backend.
- Một cửa sổ thời gian mà baseline hoặc recovery đang được đo.

Với mỗi tài nguyên, ghi các thuộc tính:

| Thuộc tính | Câu hỏi |
|---|---|
| Owner | Thành phần hoặc nhóm nào sở hữu tài nguyên? |
| Capacity | Giới hạn an toàn được đo hoặc cấu hình ở đâu? |
| Scope | Tài nguyên dùng chung ở cấp process, namespace, cluster hay toàn vùng? |
| Mutability | Thí nghiệm có thể đọc, ghi, xóa, restart hoặc đổi cấu hình không? |
| Isolation key | Có thể tách theo tenant, schema, namespace, topic hay account không? |
| Conflict class | Những hành động nào không thể chạy đồng thời? |
| Recovery | Cách trả tài nguyên về trạng thái sạch là gì? |
| Evidence | Metric hoặc event nào chứng minh quyền sử dụng và trạng thái tài nguyên? |

Bản đồ này giúp phân biệt tài nguyên chỉ bị tranh chấp năng lực với tài nguyên có xung đột trạng thái. CPU có thể được chia sẻ theo ngân sách; một fault rule tác động toàn database primary thường phải được tuần tự hóa hoặc giới hạn vào một target riêng.

## 3. Phân loại mức cô lập của thí nghiệm

Có thể chia thí nghiệm thành ba lớp để lập lịch:

**Có thể chạy song song (parallel-safe).** Thí nghiệm có dữ liệu riêng, target riêng, không thay đổi topology chung và mức tiêu thụ tài nguyên nằm trong budget. Ví dụ, hai bộ test đọc độc lập trên namespace riêng với quota đã cấp.

**Chạy song song có giới hạn (parallel-limited).** Thí nghiệm có thể chia sẻ một số tài nguyên nhưng có ngân sách và điều kiện phối hợp. Ví dụ, nhiều bài test đọc cùng database nhưng tổng connection và RPS được giới hạn; hoặc nhiều test cùng cluster nhưng có CPU/memory quota riêng.

**Phải chạy độc quyền (exclusive).** Thí nghiệm thay đổi trạng thái dùng chung hoặc có blast radius lớn. Ví dụ, mất node ở cluster dùng chung, failover database primary, đổi routing toàn vùng, kiểm thử restore ghi đè môi trường hoặc thay đổi schema không tương thích. Những bài này cần khóa tài nguyên liên quan hoặc môi trường chuyên biệt.

| Loại thí nghiệm | Mức mặc định | Lý do |
|---|---|---|
| Unit test và kiểm tra cấu hình tĩnh | Parallel-safe | Không tác động môi trường dùng chung |
| API test đọc dữ liệu fixture riêng | Parallel-safe nếu quota đủ | Có thể cô lập dữ liệu và traffic |
| Load test trên namespace riêng | Parallel-limited | Vẫn có thể tranh chấp node/network/dependency |
| Soak test trên database dùng chung | Parallel-limited hoặc exclusive | Có thể tích lũy tải và thay đổi cache/IO |
| Fault injection theo request/tenant riêng | Parallel-limited | Phải chứng minh selector không ảnh hưởng target khác |
| Restart một pod riêng trong namespace cô lập | Parallel-limited | Có thể ảnh hưởng capacity node pool |
| Mất node hoặc failover toàn cluster | Exclusive | Thay đổi topology và traffic của nhiều test |
| Restore database dùng chung | Exclusive | Có thể ghi đè hoặc thay đổi dữ liệu của bài khác |
| Kiểm tra backup trên bản clone riêng | Parallel-safe nếu clone độc lập | Không ảnh hưởng nguồn backup đang phục vụ |

Phân loại phải dựa trên phạm vi tác động thực tế của công cụ. Một test mang tên “single pod failure” vẫn có thể exclusive nếu pod đó là replica duy nhất của một dependency dùng chung.

## 4. Xác định concurrency budget theo năng lực thực tế

Concurrency budget là giới hạn tổng tài nguyên mà các thí nghiệm được phép tiêu thụ đồng thời. Không nên chọn một con số job song song chung cho mọi loại test.

Bắt đầu từ năng lực an toàn của môi trường và phần tải nền:

\[
B_{\text{test}} = C_{\text{safe}} - C_{\text{baseline}} - C_{\text{reserve}}
\]

Trong đó:

- \(C_{\text{safe}}\): năng lực đã được xác minh là an toàn trong điều kiện mục tiêu.
- \(C_{\text{baseline}}\): tài nguyên tiêu thụ bởi hệ thống và workload nền.
- \(C_{\text{reserve}}\): phần dự phòng dành cho biến động, recovery và hoạt động vận hành.
- \(B_{\text{test}}\): budget còn lại có thể cấp cho các thí nghiệm.

Ví dụ minh họa: một node pool có năng lực CPU an toàn 100 đơn vị; workload nền dùng 35; nhóm vận hành giữ 20 đơn vị dự phòng. Budget còn lại cho test là 45 đơn vị. Nếu mỗi load test được cấp tối đa 15 đơn vị, có thể chạy tối đa 3 bài theo riêng budget CPU. Tuy nhiên, nếu cả ba cùng dùng một database connection pool chỉ còn 40 kết nối an toàn, giới hạn thực tế có thể thấp hơn.

Cần tính budget theo nhiều chiều:

- CPU request/limit và mức sử dụng thực tế.
- Memory working set, heap và headroom trước OOM.
- Disk IOPS, throughput, dung lượng và write amplification.
- Network bandwidth, packet rate và connection tracking.
- Database connections, query concurrency, lock contention và IOPS.
- Broker throughput, partition concurrency và consumer lag.
- API quota, rate limit và giới hạn sandbox.
- Load generator worker, socket, file descriptor và bandwidth.
- Collector ingest rate, queue depth và dung lượng spool.

Giới hạn tổng thể là giới hạn chặt nhất trong các tài nguyên dùng chung, không phải trung bình của các tài nguyên. Nếu CPU còn dư nhưng database đã chạm connection limit, không thể tăng concurrency dựa trên CPU.

## 5. Dùng trọng số thay vì đếm job đồng đều

Một unit test, một API smoke test và một load test 30 phút không tiêu thụ tài nguyên như nhau. Có thể gán trọng số hoặc resource vector cho từng loại job.

Ví dụ minh họa:

| Loại job | CPU unit | DB connection unit | Network unit | Exclusive lock |
|---|---:|---:|---:|---|
| Smoke test | 1 | 1 | 1 | Không |
| Integration read test | 2 | 3 | 2 | Theo schema |
| Load test | 8 | 8 | 7 | Theo dependency |
| Soak test | 6 | 7 | 5 | Theo môi trường |
| Failover test | 5 | 6 | 4 | Cluster |
| Restore test | 8 | 9 | 6 | Database target |

Bộ điều phối chỉ cấp job khi mọi chiều resource vector đều còn budget. Có thể dùng weighted semaphore, token bucket hoặc scheduler có resource request/limit. Cần ghi đơn vị và cách hiệu chuẩn; trọng số minh họa không được xem là năng lực thực tế.

Một quy tắc đơn giản là:

\[
\sum_{i=1}^{n} r_{i,k} \leq B_k
\]

Với mỗi loại tài nguyên \(k\), tổng yêu cầu của các job đang chạy không được vượt budget \(B_k\). Job chỉ được cấp slot khi mọi resource dimension đều thỏa mãn.

Không nên chỉ dựa vào CPU limit của container để kiểm soát tác động. Một test có thể nằm trong CPU quota riêng nhưng vẫn gây quá tải database hoặc API quota dùng chung.

## 6. Cô lập môi trường theo nhiều lớp

Cô lập hiệu quả thường kết hợp nhiều lớp thay vì chỉ tạo namespace riêng.

### Lớp hạ tầng

- Namespace hoặc cluster riêng.
- Node pool hoặc workload class riêng.
- CPU/memory quota và limit range.
- Network policy và egress control.
- Resource quota cho pod, PVC và service.
- Storage class hoặc volume riêng nếu có ghi dữ liệu lớn.

Namespace riêng không bảo đảm cô lập hoàn toàn. Pod vẫn có thể tranh chấp node, network, control plane, storage backend hoặc dependency ngoài cluster.

### Lớp dữ liệu

- Schema/database riêng.
- Tenant hoặc account thử nghiệm riêng.
- Prefix key, partition hoặc topic riêng.
- Fixture có định danh duy nhất theo run ID.
- Snapshot/clone riêng cho restore và destructive test.
- Quyền truy cập giới hạn đúng phạm vi.

Tránh dùng cùng một account hoặc business entity cho nhiều bài test có thao tác ghi. Nếu cần test cùng loại dữ liệu, sinh fixture riêng và có cleanup xác minh.

### Lớp cấu hình và điều khiển

- Feature flag theo môi trường hoặc tenant.
- Routing rule giới hạn theo target.
- Fault rule gắn với run ID và resource selector cụ thể.
- Secret và credential riêng theo test identity.
- Control plane chỉ cho phép một owner thay đổi cấu hình độc quyền.
- Manifest ghi phiên bản cấu hình trước và sau test.

### Lớp quan sát

- Run ID và correlation ID riêng.
- Nhãn môi trường, scenario và owner.
- Dashboard có thể lọc theo từng thí nghiệm.
- Collector có buffer và giới hạn ingest.
- Tín hiệu nền để nhận biết tải ngoài bài test.

Mục tiêu là một test không thể vô tình ghi đè dữ liệu, đổi routing hoặc tiêm lỗi vào target của test khác.

## 7. Tạo run ID và không gian dữ liệu riêng

Mỗi lượt chạy nên có định danh duy nhất. Run ID có thể được dùng để tạo tên namespace, schema, topic, fixture prefix và đường dẫn artifact.

Ví dụ quy ước:

~~~text
run_id: rel-ci-2026-12-10-0042
namespace: test-rel-ci-2026-12-10-0042
db_schema: test_rel_ci_0042
topic_prefix: rel_ci_0042
data_prefix: run/rel-ci-2026-12-10-0042/
fault_id: fault-rel-ci-0042-01
~~~

Tên thực tế cần tuân thủ giới hạn ký tự và quy ước của nền tảng. Không dùng timestamp đơn lẻ nếu có khả năng hai pipeline khởi chạy cùng lúc; thêm ID ngẫu nhiên hoặc sequence được cấp từ hệ thống điều phối.

Run ID cần xuất hiện trong:
- Manifest cấu hình.
- Log và trace của test harness.
- Tên resource được tạo.
- Event fault injection.
- Danh sách giao dịch thử.
- Artifact và báo cáo.
- Lệnh cleanup.

Không đưa Run ID thành nhãn metric có cardinality cao nếu hệ thống metric không chịu được. Có thể dùng run ID trong log/trace hoặc metadata artifact; metric dùng nhãn giới hạn như test type, environment và dependency.

## 8. Quản lý tài nguyên độc quyền bằng lock

Một lock ngăn nhiều thí nghiệm cùng thực hiện hành động xung đột trên tài nguyên dùng chung. Ví dụ, chỉ một test được phép restart database primary hoặc thay đổi routing của một cluster tại một thời điểm.

Lock nên gắn với tài nguyên cụ thể, không khóa rộng toàn hệ thống nếu không cần. Ví dụ:

~~~text
lock: cluster/staging-a/failover
lock: database/orders-primary/restore
lock: dependency/payment-sandbox/account-17
lock: network/fault-domain/zone-b
~~~

Một test đọc độc lập có thể không cần lock cluster/staging-a/failover, nhưng một bài failover khác phải chờ. Cần xác định lock theo xung đột hành động, không chỉ theo tên môi trường.

Lock cần có:
- Resource key chuẩn hóa.
- Owner/run ID.
- Thời điểm cấp và thời điểm hết hạn.
- Lease renewal nếu job dài.
- Trạng thái acquire/release.
- Thông tin lý do chờ.
- Cơ chế giải phóng khi job kết thúc hoặc bị hủy.

Không dùng một file lock cục bộ trên runner để bảo vệ tài nguyên dùng chung giữa nhiều máy nếu file đó không được chia sẻ và quản lý nhất quán.

## 9. Lease, fencing token và xử lý worker bị treo

Lock có thời hạn thường được triển khai dưới dạng lease. Nếu runner chết hoặc mất kết nối, lease hết hạn để job khác có thể tiếp tục. Tuy nhiên, lease hết hạn không tự ngăn owner cũ tiếp tục chạy nếu process đó hồi phục sau một thời gian bị treo.

Ví dụ:
1. Job A nhận lease token 41.
2. Job A bị pause lâu hơn thời hạn lease.
3. Lease hết hạn và Job B nhận token 42.
4. Job A tiếp tục chạy và vẫn nghĩ mình đang sở hữu tài nguyên.
5. Nếu không có fencing, A và B có thể cùng thay đổi tài nguyên.

**Fencing token** là số thế hệ tăng đơn điệu do lock service cấp. Thành phần nhận thao tác phải từ chối token cũ hơn token mới nhất đã chấp nhận. Nhờ vậy, owner cũ không thể tiếp tục ghi sau khi lease đã được cấp lại.

Khi tài nguyên không hỗ trợ fencing, cần biện pháp thay thế: xác minh owner trước mỗi thay đổi, thu hồi credential cũ, cô lập process cũ hoặc dùng control plane duy nhất thực thi hành động. Chỉ kiểm tra lease một lần lúc bắt đầu là chưa đủ cho job dài.

Một quy trình lease an toàn:
1. Acquire lease cho resource key.
2. Lưu owner, expiry và fencing token.
3. Renew trước thời điểm hết hạn.
4. Trước thao tác nguy hiểm, xác minh lease/token còn hợp lệ.
5. Nếu mất lease, dừng tác động và chạy cleanup an toàn.
6. Release lock khi đã xác nhận tài nguyên trở về trạng thái hợp lệ.
7. Nếu cleanup không hoàn tất, giữ resource ở trạng thái quarantined để người điều phối không cấp lại.

## 10. Lập lịch theo loại xung đột và mức ưu tiên

Không nên chỉ giới hạn max-parallel toàn pipeline. Một scheduler hữu ích cần xét resource requirements, exclusive locks, deadline và ưu tiên.

Ví dụ ma trận tương thích:

| Job A | Job B | Có thể chạy cùng lúc? | Điều kiện |
|---|---|---|---|
| Unit test | Load test trên staging | Có | Unit test không dùng staging |
| API read test | API read test | Có giới hạn | Dữ liệu và quota riêng |
| Soak test | Smoke test | Có thể | Smoke không làm thay đổi workload hoặc baseline |
| Soak test | Load test khác | Thường không trên cùng target | Chỉ cho phép nếu budget và mục tiêu đã tách |
| Fault injection network | Failover test | Không trên cùng fault domain | Cả hai thay đổi điều kiện mạng/topology |
| Restore test | Integration write test | Không trên cùng database | Restore có thể thay dữ liệu |
| Backup verification trên clone | Load test staging khác | Có thể | Storage/network budget còn đủ |
| Rolling deployment | Baseline latency test | Không trên cùng service | Deployment làm thay đổi topology và version |

Scheduler nên ưu tiên:
- Job có resource budget phù hợp.
- Job độc quyền đang chờ lâu để tránh starvation.
- Job có deadline hoặc cửa sổ bảo trì.
- Job phục vụ baseline trước khi chạy fault scenario.
- Recovery/cleanup trước khi cấp lại tài nguyên.

Không để một hàng dài job nhẹ chiếm hết slot khiến một job exclusive không bao giờ chạy. Có thể dùng priority class, aging hoặc reserved slot cho exclusive job.

## 11. Điều phối các giai đoạn của một reliability experiment

Một reliability experiment thường có nhiều giai đoạn phụ thuộc nhau: chuẩn bị, baseline, fault, quan sát, recovery và cleanup. Một số giai đoạn có thể chạy song song; một số cần độc quyền.

Ví dụ:
- Hai nhóm chuẩn bị fixture riêng có thể chạy song song.
- Baseline của cùng SUT nên chạy khi không có load test khác làm nhiễu.
- Fault injection và đo tác động cần một cửa sổ đã đặt trước.
- Recovery và data reconciliation phải hoàn tất trước khi test khác sử dụng cùng dữ liệu.
- Cleanup chỉ giải phóng lock sau khi xác nhận không còn fault hoặc task nền.

Mô hình trạng thái:

~~~text
QUEUED
  |
  v
RESOURCE_ACQUIRED
  |
  v
PREPARED
  |
  v
BASELINE
  |
  v
FAULT_ARMED
  |
  v
FAULT_CONFIRMED
  |
  v
OBSERVING
  |
  v
FAULT_REMOVED
  |
  v
RECOVERING
  |
  v
RECONCILED
  |
  v
CLEANUP_VERIFIED
  |
  v
RELEASED
~~~

Nếu test bị hủy ở bất kỳ giai đoạn nào, bộ điều phối phải biết tài nguyên còn bị giữ, fault còn hoạt động hay dữ liệu cần đối soát. Không chuyển trực tiếp từ ABORTED sang RELEASED nếu chưa xác minh cleanup.

## 12. Không chạy baseline khi có tải gây nhiễu

Baseline là mốc so sánh cho SLI/SLO và tác động của fault. Nếu có một test khác làm thay đổi tải hoặc trạng thái hệ thống, baseline có thể không đại diện.

Trước khi bắt đầu baseline:
- Kiểm tra không có job xung đột trên target.
- Ghi nhận tải nền và hoạt động vận hành.
- Xác minh resource utilization nằm trong biên ổn định.
- Kiểm tra version, topology, cache state và phụ thuộc.
- Xác nhận generator đạt năng lực và telemetry không bị trễ.
- Đặt baseline window và ngưỡng abort nếu có thay đổi bất thường.

Nếu phát hiện job khác bắt đầu trong baseline, cần đánh dấu cửa sổ bị ảnh hưởng. Không loại bỏ dữ liệu mà không ghi lại lý do. Có thể dừng và chạy lại baseline với run ID mới.

Một bài test độc lập trên môi trường khác vẫn có thể gây nhiễu qua tài nguyên dùng chung như database ngoài cluster, API quota, network egress hoặc telemetry backend. Cần xem xét toàn đường phụ thuộc chứ không chỉ namespace.

## 13. Giới hạn song song của load generator

Load generator cũng có giới hạn. Nhiều test đồng thời trên cùng runner có thể tranh chấp CPU, socket, file descriptor và network. Khi đó, achieved rate thấp hơn target rate và kết quả không còn đại diện.

Các nguyên tắc:
- Dành worker/runner riêng cho load test nặng nếu cần.
- Đặt CPU/memory quota cho generator.
- Theo dõi achieved rate, in-flight requests và generator saturation.
- Không dùng cùng một process generator cho nhiều kịch bản có profile khác nhau nếu khó tách số liệu.
- Phân bổ nguồn phát tải theo vùng khi mục tiêu yêu cầu.
- Giới hạn tổng RPS gửi tới dependency chung.
- Dừng test nếu generator không đạt target trong biên sai số đã định.

Cần phân biệt:
- Target rate: tốc độ được cấu hình.
- Scheduled/offered rate: tốc độ generator dự định phát.
- Achieved/sent rate: tốc độ thực tế đã gửi.
- Gateway accepted rate: tốc độ hệ thống nhận.
- Completed throughput: tốc độ hoàn tất.

Nếu test A và B cùng chia một generator có năng lực 1.000 RPS, mỗi bài được cấu hình 700 RPS nhưng tổng thực tế chỉ 1.000 RPS, không thể kết luận từng bài đã chạy ở 700 RPS. Hãy dùng generator riêng hoặc điều phối tổng budget 1.000 RPS và ghi rõ phân bổ.

## 14. Kiểm soát fault injector và blast radius

Fault injection là nguồn xung đột đặc biệt vì nó thay đổi điều kiện hoạt động của SUT. Một rule mất packet, thêm latency, dừng node hoặc chặn DNS có thể tác động rộng hơn target dự kiến nếu selector sai.

Trước khi cho phép chạy song song:
- Xác định fault scope: request, pod, node, namespace, zone, dependency hay toàn cluster.
- Kiểm tra selector có run ID/tenant/resource label phù hợp.
- Giới hạn số target và thời gian tác động.
- Dùng one-shot, TTL hoặc lease.
- Có watchdog độc lập và kill switch.
- Ghi fault requested, fault confirmed và fault removed.
- Không cho hai fault rule xung đột trên cùng resource trừ khi kịch bản phối hợp đã được thiết kế.

Ví dụ, hai test có thể cùng thêm latency vào một dependency nhưng với mức khác nhau. Nếu rule của A và B chồng lấn, tổng latency có thể là tổng hai mức, hoặc rule sau ghi đè rule trước tùy injector. Cả hai trường hợp đều làm sai giả thuyết nếu không được mô tả.

Một fault injector nên có concurrency policy riêng. Nhiều rule độc lập theo request có thể song song; rule thay đổi node hoặc network policy toàn vùng cần exclusive lock. Không suy luận khả năng song song từ số lượng rule mà công cụ hỗ trợ.

## 15. Dữ liệu thử nghiệm và tính độc lập của giao dịch

Dữ liệu dùng chung là nguồn gây nhiễu phổ biến. Hai test cùng cập nhật một order ID, cùng giữ một inventory item hoặc cùng dùng một idempotency key có thể tạo kết quả khó phân biệt.

Biện pháp:
- Tạo fixture riêng cho từng run ID.
- Dùng tenant/account test riêng nếu có thể.
- Phân vùng dữ liệu theo key hoặc schema.
- Không dùng lại idempotency key giữa các lượt chạy.
- Ghi lại state trước và sau test.
- Xác minh cleanup không xóa dữ liệu của run khác.
- Dùng clone/snapshot cho destructive test.
- Đối chiếu các giao dịch pending/unknown trước khi tái sử dụng dữ liệu.

Nếu nhiều test cần cùng một tập dữ liệu chỉ đọc, có thể dùng snapshot bất biến. Nếu dữ liệu cần thay đổi, hãy tạo bản sao hoặc cấp quyền ghi theo phạm vi. Tránh xóa toàn bộ bảng hoặc reset database dùng chung để làm sạch một test.

Với eventual consistency, test A có thể đang chờ dữ liệu hội tụ trong khi test B thay đổi cùng partition. Hãy tách partition hoặc dùng version/sequence để xác định bản ghi thuộc run nào.

## 16. Kiểm soát tài nguyên dùng chung ngoài cluster

Một namespace riêng không cách ly được các dịch vụ ngoài cluster. Ví dụ:
- Nhiều pipeline dùng chung payment sandbox account.
- Các test cùng gọi API bên thứ ba có quota theo credential.
- Nhiều namespace dùng chung database cluster.
- Các generator khác nhau cùng đi qua một NAT gateway.
- Collector và tracing backend dùng chung ingest quota.
- Backup và load test tranh chấp storage backend.

Hãy lập dependency budget và giới hạn ở điểm có thẩm quyền. Với API quota, có thể dùng credential riêng nếu quota tách biệt; nếu quota tính theo tổ chức, cần scheduler cấp token từ một pool chung. Với database, namespace riêng vẫn có thể tranh chấp connection, buffer pool, lock và IOPS.

Theo dõi tải nền và nguồn ngoài bài test. Nếu không thể tách traffic, ghi lại phần tải không kiểm soát và phân loại mức tin cậy của kết quả phù hợp.

## 17. Tự động hóa concurrency trong CI

Pipeline CI có thể giới hạn số job song song ở nhiều tầng:

1. **Workflow-level concurrency:** giới hạn số pipeline cùng chạy cho một nhánh, module hoặc môi trường.
2. **Job-level max parallel:** giới hạn số job trong một ma trận.
3. **Resource semaphore:** cấp budget theo database, cluster, dependency hoặc generator.
4. **Exclusive lock:** tuần tự hóa hành động phá hủy hoặc thay đổi topology.
5. **Environment lease:** đảm bảo một run sở hữu môi trường trong khoảng thời gian đã cấp.
6. **Cleanup gate:** không cấp lại tài nguyên cho tới khi cleanup được xác minh.

Một cấu hình trung lập minh họa:

~~~yaml
reliability_pipeline:
  max_parallel_jobs: 4

  resource_budgets:
    staging_cluster:
      cpu_units: 40
      memory_gb: 48
      max_fault_experiments: 1
    orders_database:
      max_connections_for_tests: 30
      max_write_experiments: 1
    payment_sandbox:
      requests_per_second: 20
      max_concurrent_transactions: 5
    load_generators:
      max_active_profiles: 2

  exclusive_resources:
    - cluster/staging-a/failover
    - database/orders-primary/restore

  cleanup_required_before_release: true
~~~

Đây là schema minh họa, không phải cấu hình của một nền tảng CI cụ thể. Trong hệ thống thật, cần ánh xạ sang concurrency group, matrix limit, resource lock service hoặc scheduler hiện có. Budget phải được đo và phê duyệt theo năng lực môi trường.

### Ví dụ ma trận job

| Job | Resource request | Parallel policy |
|---|---|---|
| Unit tests | Runner CPU nhỏ | Song song rộng |
| Contract tests | Dependency mock hoặc sandbox riêng | Song song theo quota |
| Integration tests | Database schema riêng | Song song có giới hạn |
| Load test | Generator và target budget lớn | Một hoặc vài slot |
| Soak test | Target và cửa sổ dài | Độc quyền trên target |
| Failover | Cluster/fault domain | Exclusive lock |
| Restore validation | Database clone riêng | Song song trên clone; exclusive trên nguồn |
| Evidence validation | Artifact read-only | Song song |

CI nên ghi rõ lý do job đang chờ resource. Một job ở trạng thái QUEUED vì exclusive lock không phải lỗi test. Tuy nhiên, thời gian chờ quá dài có thể là tín hiệu scheduler starvation.

## 18. Xử lý job bị hủy, timeout hoặc runner mất kết nối

Một pipeline bị cancel không đồng nghĩa mọi hành động đã dừng. Runner có thể mất kết nối trong khi fault rule vẫn còn hiệu lực, process generator vẫn chạy hoặc lease vẫn còn.

Quy trình xử lý:
1. Ghi event RUN_CANCEL_REQUESTED với run ID.
2. Dừng phát tải mới.
3. Gỡ fault theo thứ tự an toàn hoặc để TTL/watchdog xử lý.
4. Chờ tác vụ đang chạy hoàn tất hoặc hủy theo deadline.
5. Đối soát giao dịch và message chưa rõ kết quả.
6. Flush log/metric và lưu artifact cuối.
7. Xác minh resource không còn bị chiếm hoặc bị lỗi.
8. Chỉ sau đó release lease/lock.

Nếu không thể xác nhận cleanup, chuyển resource sang QUARANTINED/NEEDS_REVIEW. Không cấp resource cho run khác chỉ vì lease đã hết hạn. Fencing hoặc xác minh owner cũ đã bị dừng là cần thiết với hành động có tác động lâu dài.

Cần phân biệt CANCELLED, TIMED_OUT, ABORTED, CLEANUP_FAILED và COMPLETED. Một job timeout sau khi test đã kết thúc nhưng cleanup chưa hoàn tất không thể được xem là hoàn tất bình thường.

## 19. Công bằng, hàng đợi và tránh starvation

Giới hạn song song quá chặt có thể khiến job nặng chờ mãi nếu job nhẹ liên tục được cấp slot. Một scheduler nên cân bằng thông lượng với công bằng.

Các kỹ thuật:
- FIFO trong cùng priority class.
- Aging: tăng ưu tiên theo thời gian chờ.
- Reserved slot cho job exclusive hoặc recovery.
- Weighted fair queue theo nhóm test.
- Quota theo team hoặc project.
- Deadline-aware scheduling.
- Giới hạn số job liên tiếp của cùng một tenant.
- Ưu tiên cleanup và recovery trước job mới.

Không nên ưu tiên job chỉ dựa trên thời gian chạy ngắn. Soak test và restore test có thể lâu nhưng cần thiết cho chất lượng reliability. Ghi queue wait time, thời gian giữ resource và số lần bị preempt để phát hiện starvation.

Nếu có thể preempt một job, phải xác định checkpoint và cleanup. Không preempt một fault experiment giữa lúc fault đang tác động nếu không có đường dừng an toàn.

## 20. Đo và phát hiện nhiễu giữa các thí nghiệm

Mỗi run cần có metric riêng và tín hiệu nền để nhận biết tác động ngoài dự kiến.

Theo dõi:
- Số run đang hoạt động theo environment/resource.
- Budget được cấp và mức sử dụng thực tế.
- Lock owner, lease age và fencing token.
- CPU, memory, I/O, network, connections và queue depth.
- Offered/achieved load của từng generator.
- Fault rules active theo target và run ID.
- Baseline drift và SLI của target.
- Collector lag, dropped samples và telemetry gaps.
- Cleanup status và resource quarantine count.

Nên có một tín hiệu interference_suspected hoặc quy tắc tương đương khi:
- Có run mới dùng chung resource trong cửa sổ baseline.
- Tổng load vượt budget.
- Fault rule không thuộc run hiện tại xuất hiện trên target.
- Topology hoặc version thay đổi giữa baseline và fault.
- Generator achieved rate tụt ngoài biên.
- Queue hoặc dependency latency thay đổi mạnh không giải thích được.

Khi phát hiện nhiễu, không tự động gán lỗi cho SUT. Đánh dấu khoảng thời gian bị ảnh hưởng, lưu danh sách run liên quan và phân loại kết quả theo từng tiêu chí.

## 21. Xác định khi nào nên chạy song song và khi nào tuần tự

Một quyết định có thể dựa trên bốn câu hỏi:

1. Hai thí nghiệm có dùng chung resource hoặc dependency không?
2. Một thí nghiệm có thay đổi trạng thái mà thí nghiệm kia đang đo không?
3. Có thể cô lập bằng namespace, tenant, schema, topic, account, quota hoặc target riêng không?
4. Có thể chứng minh bằng metric/event rằng hai thí nghiệm không gây nhiễu không?

Nếu không dùng chung tài nguyên và không thay đổi trạng thái nhau, chạy song song thường phù hợp. Nếu dùng chung nhưng có thể tách bằng budget và isolation key, chạy song song có giới hạn. Nếu cùng thay đổi topology, fault domain hoặc dữ liệu có thẩm quyền, nên tuần tự hóa hoặc dùng môi trường riêng.

Ví dụ:
- Hai test API đọc trên tenant khác nhau có thể chạy song song nếu quota đủ.
- Hai test tạo đơn có thể song song nếu order ID, inventory và payment sandbox được tách.
- Hai test cùng làm mất database primary không thể chạy đồng thời trên cùng cluster.
- Một test baseline và một test soak trên cùng database không nên chạy cùng cửa sổ đo.
- Test backup verification trên bản clone có thể chạy song song với load test trên staging nếu storage/network budget đủ.

Không cần tuần tự hóa toàn bộ pipeline. Chỉ tuần tự hóa tài nguyên và hành động xung đột, giữ các job độc lập chạy song song để tối ưu thời gian.

## 22. Ví dụ điều phối một bộ reliability test

Giả sử pipeline có sáu job:
- J1: API contract test.
- J2: integration read test.
- J3: load test.
- J4: soak test.
- J5: failover test.
- J6: restore validation.

Môi trường có staging cluster, database orders, payment sandbox và một database clone cho restore.

Một lịch chạy phù hợp có thể là:

| Giai đoạn | Job | Chính sách |
|---|---|---|
| A | J1 + J2 | Song song; J2 dùng schema riêng |
| B | J3 | Dùng load budget riêng; không chạy cùng J4 trên cùng target |
| C | J4 | Giữ slot độc quyền trên target trong cửa sổ soak |
| D | J5 | Exclusive lock cho cluster/fault domain |
| E | J6 | Chạy song song với job khác nếu chỉ dùng clone và storage budget còn đủ |
| F | Evidence/cleanup | Có thể chạy song song read-only; resource chỉ release sau cleanup verify |

Nếu J6 cần restore lên database orders-primary, nó phải giữ exclusive lock và không chạy cùng J2/J3/J4 trên database đó. Nếu J6 restore trên clone độc lập, có thể chạy đồng thời với J3 nếu storage/network budget còn đủ.

Điều kiện kết thúc mỗi giai đoạn không chỉ là process exit code bằng 0. Cần xác nhận artifact đã lưu, fault đã gỡ, dữ liệu đã đối soát và resource đã sạch trước khi cấp slot tiếp theo.

## 23. Ma trận kiểm thử concurrency control

| Tình huống | Thao tác kiểm thử | Kết quả mong đợi |
|---|---|---|
| Vượt CPU budget | Khởi chạy thêm job nặng | Scheduler giữ job ở QUEUED hoặc từ chối cấp slot |
| Vượt DB connection budget | Nhiều test yêu cầu connection đồng thời | Tổng test connections không vượt budget |
| Hai job cần exclusive lock | Gửi hai yêu cầu cùng resource key | Chỉ một owner được cấp lock |
| Owner mất heartbeat | Dừng runner khi đang giữ lease | Lease expiry kích hoạt recovery; owner cũ bị fencing |
| Fault rule chồng lấn | Hai run cùng target và fault domain | Scheduler chặn hoặc yêu cầu cấu hình phối hợp rõ |
| Cleanup thất bại | Làm injector không thể gỡ rule | Resource bị quarantine, không cấp cho run mới |
| Baseline bị test khác làm nhiễu | Khởi chạy load test trong baseline window | Interference được phát hiện và baseline bị đánh dấu |
| Generator bão hòa | Chạy nhiều profile trên cùng host | Achieved rate giảm được phát hiện; test không kết luận theo target |
| Dữ liệu dùng chung | Hai run cập nhật cùng fixture | Isolation ngăn xung đột hoặc test phát hiện collision |
| Job exclusive chờ lâu | Liên tục enqueue job nhẹ | Aging/reserved slot ngăn starvation |
| Runner bị cancel | Cancel trong lúc fault active | Dừng tải, cleanup và xác minh trước release |
| Nhiều job kết thúc cùng lúc | Cleanup đồng thời | Không xóa nhầm resource hoặc artifact của run khác |

Một bài test concurrency control đạt khi scheduler cấp đúng tài nguyên, ngăn hành động xung đột, phát hiện owner cũ, giữ resource sau cleanup failure và cung cấp bằng chứng về tải thực tế của từng run.

## 24. Báo cáo và giới hạn kết luận

Báo cáo của reliability experiment cần ghi điều kiện song song để người đọc hiểu mức tin cậy của kết quả.

Thông tin nên có:
- Run ID, scenario ID, pipeline/job ID và owner.
- Environment, namespace, target và dependency.
- Resource request, budget được cấp và mức tiêu thụ thực tế.
- Các run khác dùng chung tài nguyên trong cửa sổ đo.
- Lock/lease owner, fencing token và thời điểm acquire/release.
- Target load và achieved load.
- Fault rule active, target và thời gian tác động.
- Baseline, fault, recovery và cleanup timeline.
- Telemetry gap, interference flag và resource quarantine.
- Tiêu chí PASS/FAIL/INCONCLUSIVE theo từng mục tiêu.

Nếu một run có xung đột không được kiểm soát, kết luận phải bị giới hạn. Có thể một số chỉ số vẫn hợp lệ nếu nguồn độc lập và phạm vi không bị ảnh hưởng; các tiêu chí bị nhiễu cần đánh dấu inconclusive hoặc chạy lại.

Không so sánh latency của hai lượt chạy nếu một lượt chạy đơn lẻ và lượt còn lại chạy cùng nhiều test nặng mà không ghi điều kiện. Không công bố năng lực tối đa của SUT từ một run mà generator hoặc dependency budget đã bão hòa trước SUT.

## 25. Checklist trước khi bật chạy song song

- [ ] Đã lập bản đồ tài nguyên, dependency và phạm vi fault.
- [ ] Đã phân loại job parallel-safe, parallel-limited hoặc exclusive.
- [ ] Đã đo năng lực an toàn, tải nền và reserve capacity.
- [ ] Đã đặt budget riêng cho CPU, memory, DB, network, broker, API quota và telemetry.
- [ ] Đã gán resource vector hoặc trọng số theo loại job.
- [ ] Đã cô lập namespace, schema, tenant, topic, account và fixture khi cần.
- [ ] Mỗi run có ID duy nhất và manifest riêng.
- [ ] Hành động độc quyền dùng lock/lease có expiry và fencing phù hợp.
- [ ] Fault injector có scope, TTL, watchdog và cleanup.
- [ ] Baseline không bị run khác thay đổi tải hoặc topology.
- [ ] Load generator được giám sát achieved rate và tài nguyên.
- [ ] CI có concurrency limit, semaphore và exclusive resource gate.
- [ ] Job cancel/timeout có quy trình dừng và cleanup.
- [ ] Resource chỉ release sau khi cleanup được xác minh.
- [ ] Có cơ chế phát hiện interference, starvation và telemetry gap.
- [ ] Báo cáo ghi các run dùng chung resource và giới hạn kết luận.

Giới hạn song song tốt không có nghĩa là giảm mọi concurrency xuống một. Nó có nghĩa là biết tài nguyên nào có thể chia sẻ, tài nguyên nào cần ngân sách và hành động nào phải độc quyền. Khi mỗi run có định danh, budget, dữ liệu và fault scope riêng; khi scheduler dùng lock/lease có fencing; và khi cleanup được xác minh trước khi cấp lại tài nguyên, nhiều thí nghiệm có thể chạy hiệu quả mà vẫn giữ được tính hợp lệ của bằng chứng reliability.
