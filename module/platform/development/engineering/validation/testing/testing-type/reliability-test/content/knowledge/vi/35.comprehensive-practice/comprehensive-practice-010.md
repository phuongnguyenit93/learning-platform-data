# Bàn giao bộ thử nghiệm có giả thuyết, bằng chứng và điều kiện tái lập

Một bài kiểm thử độ tin cậy chỉ hữu ích khi người khác có thể hiểu câu hỏi mà nó trả lời, kiểm tra bằng chứng đã thu thập và chạy lại trong điều kiện tương đương. Kết quả “pass” hoặc “fail” đứng riêng lẻ không cho biết hệ thống đã được thử trong topology nào, tải ra sao, fault được tạo thế nào, dữ liệu ban đầu là gì hoặc tiêu chí nào đã quyết định kết luận.

**Bàn giao bộ thử nghiệm** là chuẩn bị một gói đủ để người nhận có thể kiểm tra mục tiêu, tái lập điều kiện, thực hiện lại kịch bản, đối chiếu kết quả và hiểu giới hạn của kết luận. Gói này cần liên kết giả thuyết có thể bác bỏ với thiết kế thử, cấu hình, dữ liệu, workload, fault profile, tiêu chí chấp nhận và bằng chứng gốc.

Trong kiểm thử độ tin cậy, việc bàn giao đặc biệt quan trọng vì kết quả phụ thuộc vào thời điểm, trạng thái hệ thống, tải, topology, phiên bản dependency và cách tạo lỗi. Một lần failover thành công không chứng minh mọi lần failover đều thành công; một lần chạy dài hạn không tự chứng minh không có leak; một biểu đồ latency không thay thế bằng chứng về tính toàn vẹn dữ liệu. Bộ thử nghiệm phải cho thấy điều gì đã được quan sát, điều gì được suy ra và điều gì chưa được kiểm tra.

## 1. Bàn giao để người khác kiểm tra được kết luận

Người nhận bộ thử nghiệm thường không có mặt khi test được thiết kế hoặc chạy. Họ cần đủ thông tin để trả lời:

- Bài test nhằm xác minh rủi ro hoặc yêu cầu nào?
- Giả thuyết cụ thể là gì và kết quả nào sẽ bác bỏ nó?
- Phiên bản ứng dụng, cấu hình và dependency nào đã được dùng?
- Môi trường có topology và failure domain ra sao?
- Dữ liệu ban đầu, workload và fault profile được tạo thế nào?
- Tiêu chí pass/fail/inconclusive đã được định nghĩa trước chưa?
- Kết quả gốc nằm ở đâu và có thể liên kết với từng lần chạy không?
- Có thể tái lập chính xác, tái lập tương đương hay chỉ tái hiện xu hướng?
- Những giới hạn nào khiến kết luận không thể mở rộng sang production?

Một gói tốt giúp người nhận kiểm tra lại bằng chứng mà không cần hỏi người chạy test những thông tin cơ bản. Nếu một chi tiết quan trọng chỉ tồn tại trong trí nhớ, terminal history hoặc tin nhắn rời rạc, gói bàn giao chưa đầy đủ.

## 2. Bắt đầu bằng giả thuyết có thể kiểm chứng

Giả thuyết (hypothesis) phải mô tả một dự đoán cụ thể về hành vi hệ thống trong điều kiện xác định. Câu “hệ thống có độ tin cậy tốt” quá rộng và không thể bác bỏ rõ ràng.

Một giả thuyết có thể kiểm chứng cần có:

1. **Đối tượng:** dịch vụ, endpoint, dependency, vùng hoặc luồng nghiệp vụ.
2. **Điều kiện:** tải, topology, phiên bản, dữ liệu và trạng thái ban đầu.
3. **Tác động thử:** loại fault, failover, quá tải, restart hoặc thời lượng chạy.
4. **Kết quả dự đoán:** hành vi quan sát được nếu thiết kế đúng.
5. **Ngưỡng:** SLI/SLO, RTO/RPO, giới hạn tài nguyên hoặc invariant dữ liệu.
6. **Cửa sổ đo:** khoảng thời gian và số lần lặp.

Ví dụ:

> Khi database primary mất khả năng phục vụ trong lúc dịch vụ nhận 300 request/giây, hệ thống phải chuyển sang primary mới; ít nhất 99% request hợp lệ tiếp tục hoàn tất trong 60 giây, không có giao dịch đã xác nhận bị mất và mọi request có kết quả chưa xác định phải được đối soát bằng operation ID.

Giả thuyết này có điều kiện, tải, sự kiện, ngưỡng thời gian và yêu cầu dữ liệu. Người nhận có thể chỉ ra kết quả nào bác bỏ nó: phục hồi quá 60 giây, tỷ lệ request thành công thấp hơn ngưỡng, hoặc giao dịch đã xác nhận không còn trong source of truth.

### Phân biệt giả thuyết, mục tiêu và tiêu chí pass

- **Mục tiêu:** lý do cần kiểm thử, chẳng hạn xác minh khả năng phục hồi sau mất primary.
- **Giả thuyết:** dự đoán về hành vi khi điều kiện cụ thể xảy ra.
- **Tiêu chí chấp nhận:** quy tắc dùng để kết luận kết quả đạt hay không.
- **Kết quả:** dữ liệu quan sát và kết luận theo tiêu chí.

Không thay đổi tiêu chí sau khi thấy kết quả để biến một lần chạy không đạt thành đạt. Nếu yêu cầu thay đổi, ghi phiên bản giả thuyết/tiêu chí mới và chạy một lượt có định danh mới.

## 3. Liên kết yêu cầu với kịch bản và bằng chứng

Mỗi giả thuyết nên có một đường truy vết từ yêu cầu đến kết quả. Ví dụ:

| Thành phần | Ví dụ | Nội dung cần bàn giao |
| --- | --- | --- |
| Yêu cầu | Dịch vụ phục hồi trong RTO 60 giây | ID yêu cầu và nguồn phê duyệt |
| Rủi ro | Failover kéo dài làm gián đoạn ghi | Mô tả tác động và failure mode |
| Giả thuyết | 99% request phục hồi trong 60 giây | Điều kiện, tải và ngưỡng |
| Kịch bản | Mất primary trong lúc ghi | Các bước tạo fault và phục hồi |
| SLI | Tỷ lệ request hoàn tất đúng deadline | Định nghĩa tử số, mẫu số và cửa sổ |
| Bằng chứng | Timeline, trace, metric và đối soát DB | Đường dẫn, Run ID và checksum |
| Kết luận | Đạt/chưa đạt/chưa đủ bằng chứng | Phạm vi và giới hạn |

Một ID ổn định cho yêu cầu, giả thuyết, kịch bản và lần chạy giúp truy vết giữa tài liệu. Không dùng tên file hoặc tiêu đề chung chung làm định danh duy nhất nếu có thể thay đổi.

## 4. Xác định biến thử và yếu tố cần giữ cố định

Thiết kế thử nghiệm phải phân biệt biến được chủ động thay đổi với yếu tố cần kiểm soát:

- **Biến độc lập:** loại fault, mức tải, số instance, timeout, phiên bản hoặc cấu hình được thay đổi có chủ đích.
- **Biến phụ thuộc:** tỷ lệ lỗi, latency, recovery time, dữ liệu mất, queue age hoặc tài nguyên.
- **Biến kiểm soát:** dataset, seed, topology, dependency version, tải nền và cách đo được giữ ổn định.
- **Yếu tố gây nhiễu:** batch job ngoài kế hoạch, scale event, thay đổi DNS, host contention hoặc phiên bản dependency khác biệt.

Gói bàn giao cần liệt kê các biến này. Nếu cùng lúc đổi code, database image, pool size và workload, không thể quy kết thay đổi kết quả cho riêng code.

Khi chủ động thay đổi nhiều yếu tố, dùng ma trận thử nghiệm hoặc thiết kế factorial có ghi rõ các tổ hợp. Không gộp kết quả của các tổ hợp khác nhau thành một tỷ lệ chung nếu chúng đại diện cho chế độ vận hành khác nhau.

## 5. Ghi rõ điều kiện môi trường

Điều kiện tái lập bắt đầu từ mô tả môi trường. Ghi tối thiểu:

- Môi trường: local, CI, integration, staging hoặc môi trường thử chuyên biệt.
- Region/zone, host class, network path và failure domain liên quan.
- Số replica, routing, load balancer và service discovery.
- CPU/memory limit, storage type, IOPS hoặc quota nếu ảnh hưởng.
- Phiên bản hệ điều hành, runtime, JDK, container engine và orchestration.
- Phiên bản image/digest của database, broker, cache và proxy.
- Cấu hình replication, quorum, timeout, retry, pool và circuit breaker.
- DNS, TLS, credential type và cơ chế xác thực cần thiết.
- Các dịch vụ dùng chung và nguy cơ bị test ảnh hưởng.

Không đưa secret, password hoặc token thật vào gói. Ghi tên secret reference hoặc loại credential và quy trình cấp quyền cho người nhận. Nếu không thể chia sẻ topology hoặc dữ liệu vì bảo mật, ghi rõ phần bị ẩn và cách người nhận có thể chạy trong môi trường tương đương được cấp phép.

Một container database đơn lẻ có thể phù hợp để kiểm tra xử lý connection reset nhưng không đại diện cho cụm multi-zone có quorum. Mô tả môi trường phải nói rõ phạm vi mô phỏng và những thuộc tính production chưa được bao phủ.

## 6. Khóa phiên bản và cấu hình

Một lần chạy có thể không tái lập nếu dependency image hoặc cấu hình đã thay đổi. Gói bàn giao cần xác định:

- Git commit hoặc source revision.
- Build ID, artifact checksum hoặc image digest.
- Release/config revision và feature flag.
- Dependency image tag và digest.
- Test framework, script/tool version và runtime.
- Schema/migration version.
- Load generator version và cấu hình.
- Fault injection tool/version và fault profile.

Tag image có thể được cập nhật theo thời gian; digest giúp xác định chính xác nội dung đã chạy. Nếu không thể pin digest, ghi tag, thời điểm pull và nguồn registry.

Không ghi “phiên bản mới nhất” hoặc “cấu hình mặc định” thay cho giá trị cụ thể. Nếu một cấu hình được kế thừa từ môi trường, xuất snapshot đã loại bỏ secret và đánh dấu rõ giá trị nào không được ghi nhận.

## 7. Dữ liệu và trạng thái ban đầu

Tái lập cần tái tạo được trạng thái trước test, không chỉ khởi động lại process. Ghi:

- Fixture hoặc dataset version.
- Số bản ghi, số tenant, số key và kích thước dữ liệu.
- Các operation ID/business key dùng để đối soát.
- Trạng thái transaction, queue, offset và checkpoint ban đầu.
- Cache generation, TTL hoặc trạng thái warm/cold.
- Database revision, replication lag và vai trò primary/replica.
- Cách seed dữ liệu và cách reset sau mỗi lần chạy.
- Quy tắc xử lý dữ liệu nhạy cảm và thời hạn lưu.

Nếu test yêu cầu một trạng thái đặc biệt, ví dụ replica đang chậm hoặc queue có backlog, mô tả cách tạo và cách xác nhận trạng thái đó trước khi kích hoạt fault. Không chỉ ghi “chuẩn bị dữ liệu mẫu”.

### Seed và tính xác định

Nếu workload hoặc dữ liệu được tạo ngẫu nhiên, ghi seed và thuật toán tạo dữ liệu. Seed giúp tái tạo chuỗi đầu vào trong cùng môi trường và phiên bản công cụ. Tuy nhiên, seed không bảo đảm mọi yếu tố runtime đều xác định; scheduler, concurrency, network timing và race condition có thể vẫn khác giữa các lần chạy.

Ghi rõ phần nào deterministic và phần nào stochastic. Với bài test phụ thuộc race hoặc thời điểm, có thể cần nhiều lần lặp thay vì kỳ vọng một lần chạy giống từng millisecond.

## 8. Định nghĩa workload và fault profile

Workload phải đủ chi tiết để người nhận tái tạo áp lực lên hệ thống:

- Request/message rate và concurrency.
- Tỷ lệ đọc/ghi và phân bố endpoint.
- Payload size, dữ liệu nóng/lạnh và số tenant.
- Ramp-up, steady-state, burst và ramp-down.
- Thời lượng mỗi giai đoạn.
- Client timeout, retry và deadline.
- Tỷ lệ request hợp lệ, request lỗi dự kiến và quy tắc loại trừ.

Fault profile cần ghi:

- Fault ID và target chính xác.
- Cách tạo lỗi: stop process, chặn mạng, latency, packet loss, quota hoặc resource pressure.
- Cường độ, thời điểm bắt đầu, thời lượng và điều kiện dừng.
- Failure domain bị ảnh hưởng.
- Cách xác minh fault thực sự có hiệu lực.
- Cách gỡ fault và khôi phục trạng thái.
- Giới hạn an toàn và người chịu trách nhiệm.

Không chỉ ghi “inject network failure”. Phải nêu đường mạng nào bị tác động, giữa client và dependency nào, mức latency/loss ra sao và bằng chứng nào xác nhận fault đã được áp dụng.

## 9. Định nghĩa tiêu chí pass, fail và inconclusive trước khi chạy

Một bộ thử nghiệm cần quy tắc quyết định rõ:

| Kết quả | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| PASS | Tất cả hard gate và tiêu chí định lượng đã định trước đều đạt | Recovery dưới RTO, dữ liệu đúng, SLI trong ngưỡng |
| FAIL | Có tiêu chí bắt buộc bị vi phạm với bằng chứng hợp lệ | Mất giao dịch đã xác nhận hoặc vượt RTO |
| INCONCLUSIVE | Thiếu mẫu, telemetry, điều kiện hoặc môi trường hợp lệ để kết luận | Load generator lỗi hoặc thiếu trace ở giai đoạn phục hồi |
| BLOCKED | Không thể bắt đầu hoặc tiếp tục do phụ thuộc/hạ tầng/ủy quyền | Môi trường không sẵn sàng hoặc thiếu quyền fault injection |

Không gộp INCONCLUSIVE vào PASS. Một lần chạy không có bằng chứng đủ không chứng minh hệ thống đạt yêu cầu. Cũng không tự động gộp mọi lỗi môi trường thành lỗi sản phẩm; cần phân loại theo nguyên nhân và giữ lại log.

Hard gate có thể gồm correctness, data integrity, security và điều kiện an toàn. Một cải thiện latency không bù được dữ liệu mất hoặc vi phạm quyền truy cập.

## 10. Kế hoạch bằng chứng trước khi chạy

Xác định trước bằng chứng cần thu thập, nguồn tạo ra nó và cách liên kết:

| Câu hỏi | Bằng chứng | Nguồn |
| --- | --- | --- |
| Fault bắt đầu lúc nào? | Fault event, target, timestamp và profile | Fault controller/proxy |
| Dịch vụ bị ảnh hưởng ra sao? | Request rate, error rate, latency và trace | Client, gateway, APM |
| Dependency có phục hồi không? | Health, role, replication lag, connection state | Database/broker/cache |
| RTO có đạt không? | Timeline từ mốc bắt đầu đến luồng nghiệp vụ phục hồi | Experiment controller và synthetic client |
| RPO có đạt không? | Đối chiếu dữ liệu đã xác nhận trước/sau sự cố | Source of truth và audit log |
| Có backlog hoặc xử lý trùng không? | Queue depth/age, message ID, business operation ID | Broker và ứng dụng |
| Tài nguyên có tăng không? | Heap/live set, RSS, thread, FD, disk và pool | Runtime, host và container |
| Kết luận có tái lập được không? | Manifest, seed, artifact/config revision và raw output | Test harness và kho artifact |

Thu thập bằng chứng cần có trước, trong và sau fault. Chỉ chụp dashboard ở thời điểm cuối sẽ bỏ mất timeline và nguyên nhân chuyển trạng thái.

## 11. Phân biệt dữ liệu gốc, dữ liệu xử lý và kết luận

Gói bàn giao nên tách ba lớp:

1. **Raw evidence:** log, trace, metric export, response record, event timeline và dữ liệu đối soát gốc.
2. **Derived data:** bảng tổng hợp, phân vị, CI, biểu đồ, kết quả tính toán và dữ liệu đã lọc.
3. **Interpretation:** kết luận, giải thích nguyên nhân, quyết định và giới hạn.

Không ghi đè dữ liệu gốc khi lọc hoặc chuẩn hóa. Lưu script hoặc truy vấn dùng để tạo derived data, cùng phiên bản công cụ và tham số. Nếu một bản ghi bị loại, ghi quy tắc và số lượng bị loại; không xóa âm thầm các outlier hoặc lần chạy xấu.

Khi làm tròn số, giữ độ chính xác gốc trong artifact và nêu quy tắc làm tròn ở báo cáo. Không để biểu đồ chỉ hiển thị trung bình nếu mục tiêu yêu cầu p95/p99 hoặc phân phối thời gian phục hồi.

## 12. Tính toàn vẹn và khả năng truy nguyên của bằng chứng

Bằng chứng có thể bị đổi tên, chỉnh sửa hoặc tách khỏi lần chạy nếu không có định danh. Một gói có thể dùng:

- Run ID duy nhất cho từng lần chạy.
- Experiment ID liên kết các lần chạy thuộc cùng một giả thuyết.
- Artifact manifest liệt kê tên, kích thước, định dạng và checksum.
- Timestamp có timezone và nguồn đồng hồ.
- Git commit/config revision gắn với kết quả.
- Quyền truy cập và thời hạn lưu artifact.

Checksum như SHA-256 giúp phát hiện file bị thay đổi sau khi thu thập. Checksum không chứng minh nội dung đúng; nó chỉ hỗ trợ xác minh tính toàn vẹn so với giá trị đã ghi nhận.

Nếu có nhiều nguồn timestamp, ghi timezone, clock synchronization và độ lệch ước tính. Thời lượng trong cùng process nên dùng monotonic clock; thời điểm liên hệ giữa nhiều máy cần đồng bộ hoặc có cách hiệu chỉnh rõ.

Không đưa dữ liệu cá nhân, secret hoặc payload nhạy cảm vào artifact nếu không cần. Có thể mask hoặc tổng hợp, nhưng phải giữ đủ thông tin để kiểm tra invariant và truy vết. Nếu masking làm thay đổi hành vi dữ liệu, ghi rõ ảnh hưởng.

## 13. Mức độ tái lập và giới hạn

Không phải mọi bài test đều có thể tái tạo từng chi tiết giống hệt. Hãy phân loại mức tái lập:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Exact replay | Cùng đầu vào và môi trường, có thể phát lại cùng chuỗi sự kiện theo cơ chế deterministic | Replay event log hoặc request sequence có timestamp kiểm soát |
| Repeatable setup | Có thể dựng lại cùng phiên bản, cấu hình, dữ liệu và workload; kết quả có thể dao động | Soak test hoặc load test với scheduler/network thực |
| Statistical reproduction | Chạy nhiều lần trong điều kiện tương đương để so sánh phân phối | Failover time, error rate hoặc recovery success rate |
| Environment-specific reproduction | Chỉ tái lập trong môi trường được cấp quyền hoặc topology chuyên biệt | Test multi-zone hoặc quota của provider |

Ghi mức phù hợp cho từng kịch bản. Không tuyên bố exact replay nếu hệ thống có concurrency, network timing hoặc external dependency không deterministic.

Điều kiện tái lập tối thiểu cần có:

- Cách dựng môi trường và quyền cần thiết.
- Artifact/config version.
- Dataset/seed và trạng thái ban đầu.
- Workload/fault profile.
- Lệnh hoặc trình tự chạy.
- Cửa sổ đo và tiêu chí.
- Cách thu thập, kiểm tra và dọn dẹp.

Nếu người nhận không thể truy cập môi trường gốc, cung cấp một đường chạy tương đương hoặc chỉ rõ phần cần chủ sở hữu môi trường thực hiện. Không chia sẻ credential để thay thế quy trình cấp quyền.

## 14. Ví dụ manifest cho một lần chạy

Manifest là bản ghi máy đọc được của điều kiện chạy. Cấu trúc sau chỉ là mẫu minh họa; trường thực tế cần phù hợp test harness:

```yaml
experiment:
  id: reliability-failover-2026-12
  hypothesis_id: HYP-DB-FAILOVER-01
  run_id: RUN-0042
  title: Database primary failover under write load

software:
  application_commit: "abc1234"
  image_digest: "sha256:..."
  config_revision: "config-27"
  test_harness_version: "2.4.0"

environment:
  name: staging-reliability
  region: region-a
  zones: [zone-a, zone-b]
  application_replicas: 3
  database_topology: primary-replica
  dependency_images:
    database: "postgres:16@sha256:..."

dataset:
  fixture_version: "orders-v5"
  seed: 481516
  initial_revision: "db-revision-9001"
  expected_committed_operations: 5000

workload:
  rate_per_second: 300
  concurrency: 120
  duration: "20m"
  read_write_mix: "30/70"

fault:
  id: FAULT-DB-PRIMARY-01
  type: primary-unavailable
  target: database-primary
  start_condition: steady-state-confirmed
  duration_limit: "90s"
  removal: controlled-failover

acceptance:
  recovery_time_objective: "60s"
  max_error_ratio: 0.01
  acknowledged_data_loss_allowed: 0
  result_rule_version: "criteria-v3"

evidence:
  run_timeline: "evidence/RUN-0042/timeline.json"
  metrics: "evidence/RUN-0042/metrics/"
  traces: "evidence/RUN-0042/traces/"
  reconciliation: "evidence/RUN-0042/reconciliation.csv"
```

Các giá trị trong ví dụ không phải cấu hình mặc định hoặc mục tiêu cho mọi hệ thống. Người bàn giao phải thay bằng giá trị thực tế, không để placeholder như `sha256:...` trong manifest của một lần chạy hoàn tất.

## 15. Ví dụ: bàn giao thử nghiệm failover theo RTO/RPO

Giả sử nhóm cần xác minh database failover khi dịch vụ vẫn nhận ghi. Một bộ bàn giao có thể tổ chức như sau:

**Giả thuyết**

- Khi primary mất khả năng phục vụ trong điều kiện tải đã định, dịch vụ chuyển sang primary mới trong tối đa 60 giây.
- Không có giao dịch đã được xác nhận mất khỏi source of truth.
- Request có kết quả chưa xác định được đối soát bằng operation ID.
- Sau failover, tỷ lệ lỗi và latency trở lại ngưỡng SLO trong cửa sổ đã định.

**Thiết kế**

- Chạy ba application replica và topology database primary/replica.
- Nạp fixture có ID ổn định và ghi revision ban đầu.
- Chạy workload đọc/ghi theo tỷ lệ đã định.
- Chờ steady-state rồi tạo primary outage bằng fault controller được phép.
- Ghi thời điểm fault, role change, kết nối lại và request nghiệp vụ đầu tiên thành công.
- Duy trì tải sau phục hồi để xác minh hệ thống ổn định.

**Bằng chứng**

- Manifest chứa commit, image digest, config, topology, dataset, seed và workload.
- Fault event xác nhận target và thời điểm tạo lỗi.
- Metric/trace theo release, instance và request cohort.
- Database role/replication log và timeline failover.
- Danh sách operation ID đã được client xác nhận trước fault.
- Kết quả truy vấn source of truth để đối soát các operation ID sau fault.
- Báo cáo request có kết quả chưa xác định và cách xử lý.

**Kết luận**

Kết luận phải tách RTO, RPO, SLI và tính toàn vẹn. Ví dụ, thời gian đến khi database primary mới healthy có thể ngắn hơn thời gian đến khi API ghi thành công. Chỉ mốc nghiệp vụ được định nghĩa trong tiêu chí mới được dùng để đánh giá RTO.

Nếu telemetry mất trong khoảng failover, không thể kết luận RTO chỉ từ hai timestamp rời rạc. Nếu client xác nhận ghi thành công nhưng bản ghi không tồn tại sau phục hồi, đó là vi phạm integrity/RPO theo tiêu chí đã đặt dù availability đã trở lại.

## 16. Quy trình chạy để người nhận có thể tái lập

Runbook bàn giao nên mô tả tuần tự:

1. Kiểm tra quyền, môi trường, quota và giới hạn an toàn.
2. Xác minh artifact, image digest và config revision.
3. Dựng dependency topology và chờ readiness.
4. Nạp dataset/fixture và kiểm tra trạng thái ban đầu.
5. Khởi chạy telemetry, log, trace và bộ đo client.
6. Chạy workload warm-up rồi xác nhận steady-state.
7. Kích hoạt fault theo profile đã định.
8. Theo dõi recovery, SLI/SLO, RTO/RPO và invariant dữ liệu.
9. Gỡ fault, dừng workload và xác minh hệ thống ổn định.
10. Đối soát dữ liệu, queue, cache, transaction và tài nguyên.
11. Thu thập artifact, tạo checksum manifest và ghi kết luận.
12. Reset hoặc teardown môi trường theo quy trình.

Mỗi bước cần nêu điều kiện bắt đầu, đầu ra mong đợi và cách xử lý nếu thất bại. Người nhận cần biết khi nào dừng, ai có quyền dừng fault và cách khôi phục môi trường nếu test không đi đến cuối.

Không tự động chạy lại toàn bộ bài test sau lỗi nếu lần đầu đã tạo tác động hoặc thay đổi trạng thái. Trước khi rerun, xác định dữ liệu và dependency đã được reset đúng chưa, đồng thời lưu lại lần chạy đầu.

## 17. Xử lý lần chạy thất bại, flaky và rerun

Một lần chạy không đạt cần được giữ nguyên bằng chứng. Không xóa kết quả xấu hoặc chỉ lưu lần rerun thành công.

Phân loại:

- **Product failure:** hệ thống vi phạm giả thuyết/tiêu chí trong môi trường hợp lệ.
- **Test infrastructure failure:** Docker, load generator, telemetry hoặc host test lỗi.
- **Invalid setup:** fixture, config hoặc trạng thái ban đầu không đúng.
- **Flaky/unexplained:** kết quả thay đổi giữa các lần chạy mà chưa xác định nguyên nhân.
- **Inconclusive:** bằng chứng không đủ để kết luận.

Nếu rerun:

- Tạo Run ID mới.
- Giữ Run ID và artifact của lần trước.
- Ghi lý do rerun và thay đổi giữa hai lần.
- Chỉ so sánh trực tiếp nếu điều kiện tương đương.
- Không thay tiêu chí chấp nhận trong lúc rerun.
- Báo cáo cả số lần thử, số lần hợp lệ và lý do loại.

Một test chỉ pass sau khi chạy lại nhiều lần không tự động chứng minh hệ thống ổn định. Nếu lỗi xuất hiện ngẫu nhiên, cần ước lượng tỷ lệ, điều kiện kích hoạt và độ bất định thay vì bỏ qua các lần thất bại.

## 18. Cấu trúc gói bàn giao

Một cấu trúc dễ kiểm tra có thể như sau:

```text
reliability-test-handoff/
  README.md
  hypothesis/
    hypothesis.md
    acceptance-criteria.md
  manifest/
    experiment.yaml
    environment.txt
  runbook/
    setup.md
    execute.md
    recovery-and-cleanup.md
  workload/
    profile.yaml
    data-generator-version.txt
  faults/
    fault-profile.yaml
    safety-limits.md
  evidence/
    RUN-0042/
      timeline.json
      raw/
      metrics/
      traces/
      logs/
      reconciliation/
      derived/
      checksums.sha256
  reports/
    RUN-0042-report.md
    limitations.md
```

Đây là ví dụ tổ chức tài liệu, không bắt buộc dùng đúng tên thư mục. Điều quan trọng là người nhận biết vị trí của giả thuyết, điều kiện chạy, dữ liệu gốc, kết quả đã xử lý và kết luận. Tránh để artifact cùng tên của nhiều lần chạy ghi đè nhau.

## 19. Nội dung README và báo cáo kết quả

README nên trả lời nhanh:

- Bộ thử nghiệm xác minh điều gì?
- Trạng thái gần nhất và Run ID nào là kết quả tham chiếu?
- Cần quyền hoặc môi trường nào để chạy?
- Bắt đầu từ tài liệu/runbook nào?
- Tiêu chí pass/fail nằm ở đâu?
- Bằng chứng gốc và báo cáo nằm ở đâu?
- Có rủi ro hoặc giới hạn an toàn nào người nhận cần biết?

Báo cáo của từng lần chạy nên có:

1. Hypothesis ID, Experiment ID và Run ID.
2. Ngày giờ, người/agent thực hiện và môi trường.
3. Commit, artifact, config và dependency versions.
4. Điều kiện dữ liệu, workload và fault profile.
5. Timeline sự kiện.
6. SLI/SLO, RTO/RPO và tiêu chí integrity.
7. Bảng kết quả quan sát, cỡ mẫu và phương pháp tính.
8. Link/đường dẫn artifact gốc cùng checksum.
9. Kết luận PASS/FAIL/INCONCLUSIVE và lý do.
10. Giới hạn, sai lệch và bước tiếp theo.

Kết luận nên có câu trả lời trực tiếp cho giả thuyết. Ví dụ: “Không đủ bằng chứng để xác nhận tỷ lệ vượt RTO dưới 1% vì chỉ có bốn lần failover hợp lệ; không có mất dữ liệu được xác nhận trong các lần đã quan sát.” Cách viết này rõ hơn câu “test gần như đạt”.

## 20. Hướng dẫn người nhận kiểm tra lại

Người nhận nên có thể thực hiện một walkthrough ngắn:

1. Đọc giả thuyết và tiêu chí trước khi xem kết quả.
2. Kiểm tra manifest có đầy đủ và khớp artifact không.
3. Xác minh checksum của file bằng chứng.
4. Đọc timeline để hiểu thứ tự fault và recovery.
5. Mở dữ liệu gốc hoặc truy vấn đã dùng để xác nhận kết luận.
6. Chạy lại một kịch bản đại diện trong môi trường được phép.
7. So sánh kết quả mới với baseline và tiêu chí, không kỳ vọng mọi timestamp giống tuyệt đối nếu test không deterministic.
8. Ghi lại khác biệt môi trường và mọi bước thủ công.

Nếu người nhận không thể chạy lại, họ vẫn phải kiểm tra được nguồn gốc và tính toàn vẹn của bằng chứng đã lưu. Khi thiếu quyền hoặc môi trường, ghi rõ blocker và người sở hữu bước tiếp theo.

## 21. Quản lý thay đổi sau khi bàn giao

Gói bàn giao cần có phiên bản. Khi thay đổi code, image, workload, fault profile, fixture hoặc tiêu chí, hãy cập nhật manifest và tạo Run ID mới.

Các quy tắc:

- Không sửa ngược artifact của một lần chạy đã hoàn tất.
- Không thay đổi tiêu chí cũ mà không lưu phiên bản trước.
- Ghi rõ khác biệt giữa các lần chạy.
- Giữ quan hệ giữa giả thuyết, test version và report.
- Đặt thời hạn lưu dữ liệu gốc theo chính sách.
- Xóa dữ liệu nhạy cảm hoặc artifact hết hạn theo quy trình được phê duyệt.
- Ghi owner chịu trách nhiệm duy trì test harness, dependency image và runbook.

Khi một test không còn phù hợp với topology hoặc yêu cầu hiện hành, đánh dấu deprecated và ghi test thay thế. Không để người nhận nhầm một kết quả cũ là bằng chứng cho release mới.

## 22. Những lỗi thường gặp khi bàn giao

- Giả thuyết quá rộng, không có điều kiện hoặc ngưỡng bác bỏ.
- Chỉ ghi pass/fail mà không có tiêu chí đã định trước.
- Thiếu commit, image digest, config revision hoặc dataset version.
- Không mô tả topology và failure domain.
- Không ghi seed, workload hoặc fault profile.
- Chỉ lưu biểu đồ đã tổng hợp, không giữ bằng chứng gốc.
- Không có timeline chung giữa fault, dependency và request.
- Xóa lần chạy thất bại sau khi rerun thành công.
- Coi seed là bảo đảm mọi thứ deterministic.
- Dùng số request thay cho số lần diễn tập độc lập khi câu hỏi yêu cầu đơn vị sự cố.
- Không phân biệt RTO của dependency với RTO của luồng nghiệp vụ.
- Không đối soát dữ liệu đã xác nhận trước/sau sự cố.
- Chia sẻ secret hoặc dữ liệu nhạy cảm trong gói.
- Không nêu giới hạn của môi trường thử so với production.
- Để artifact bị ghi đè hoặc không có checksum/Run ID.

## 23. Checklist hoàn tất bộ bàn giao

- [ ] Giả thuyết có đối tượng, điều kiện, tác động, kết quả và ngưỡng rõ.
- [ ] Yêu cầu, rủi ro, kịch bản, SLI/SLO và bằng chứng có liên kết truy vết.
- [ ] Biến độc lập, biến phụ thuộc, biến kiểm soát và yếu tố gây nhiễu được ghi.
- [ ] Topology, failure domain và môi trường được mô tả đủ để tái tạo.
- [ ] Commit, artifact digest, config và dependency versions được khóa.
- [ ] Dataset, fixture, seed và trạng thái ban đầu có thể tái tạo.
- [ ] Workload và fault profile có cường độ, thời lượng và cách xác minh.
- [ ] Pass/fail/inconclusive, hard gate và điều kiện dừng được định nghĩa trước.
- [ ] Kế hoạch thu thập metric, log, trace, timeline và đối soát đã sẵn sàng.
- [ ] Raw evidence được giữ nguyên; derived data có script/phương pháp tạo.
- [ ] Run ID, Experiment ID, timestamp và checksum cho phép truy nguyên.
- [ ] Secret và dữ liệu nhạy cảm được bảo vệ.
- [ ] Mức tái lập và giới hạn môi trường được nêu rõ.
- [ ] Runbook có setup, execute, recovery, cleanup và cách xử lý lỗi.
- [ ] Rerun có ID mới, giữ kết quả cũ và ghi lý do.
- [ ] README, báo cáo và walkthrough giúp người nhận kiểm tra độc lập.
- [ ] Owner, phiên bản và chính sách lưu trữ được xác định.

Một bộ thử nghiệm được bàn giao tốt cho phép người nhận lần theo đường từ giả thuyết đến điều kiện chạy, từ fault đến hành vi quan sát, rồi từ bằng chứng gốc đến kết luận. Khi phiên bản, dữ liệu, workload, tiêu chí và giới hạn đều được ghi rõ, kết quả kiểm thử độ tin cậy có thể được kiểm tra lại và tái lập ở mức phù hợp. Điều đó giúp quyết định về SLI/SLO, failover, RTO/RPO và tính toàn vẹn dựa trên bằng chứng có thể truy nguyên thay vì một nhãn pass/fail thiếu ngữ cảnh.
