# Lưu kế hoạch, cấu hình và mã định danh từng phiên thử nghiệm

## Mục tiêu bài học

Một kết quả kiểm thử độ tin cậy chỉ có giá trị khi nhóm có thể giải thích nó được tạo ra trong điều kiện nào và có thể truy lại bằng chứng tương ứng. Câu ghi chú như “đã chạy fault injection với tải cao” không đủ để tái lập: cần biết kế hoạch nào được dùng, cấu hình hiệu lực ra sao, phiên bản phần mềm nào được triển khai, fault bắt đầu khi nào, dữ liệu thử nghiệm nào được sử dụng và log/metric/trace nào thuộc lần chạy đó.

Vì vậy, mỗi phiên thử nghiệm cần có kế hoạch được lưu, cấu hình có thể kiểm tra và mã định danh duy nhất. Những thông tin này tạo thành hồ sơ thí nghiệm (*experiment record*), giúp so sánh kết quả, điều tra sai khác và chứng minh việc phục hồi sau sự cố.

Sau bài học, bạn có thể:

- Phân biệt kế hoạch thí nghiệm, định nghĩa kịch bản, cấu hình hiệu lực và một lần chạy thực tế.
- Thiết kế mã định danh cho thí nghiệm, kịch bản, lần chạy và từng lần thử lại.
- Lưu phiên bản kế hoạch, cấu hình, phần mềm, hạ tầng và dữ liệu đầu vào để tái lập kết quả.
- Ghi nhận thời điểm, yếu tố fault, tải nền, SLI/SLO, RTO/RPO và các thay đổi trong lúc chạy.
- Liên kết log, metric, trace, kết quả đối soát và tệp bằng chứng với đúng phiên thử nghiệm.
- Bảo vệ thông tin nhạy cảm và phát hiện cấu hình bị thay đổi ngoài kế hoạch.

## 1. Vì sao phải lưu hồ sơ cho từng phiên thử nghiệm?

Trong reliability testing, hai lần chạy có thể mang cùng tên nhưng thực tế khác nhau. Một lần dùng image mới, một lần dùng dữ liệu khác; một lần có 4 replica, lần sau autoscaling chỉ còn 3; một lần fault kéo dài 2 phút, lần sau kéo dài 5 phút. Nếu chỉ lưu kết quả cuối cùng, nhóm không thể biết khác biệt đến từ hệ thống hay điều kiện thử.

Hồ sơ đầy đủ giúp:

- **Tái lập:** người khác có thể dựng lại điều kiện và chạy lại cùng kịch bản.
- **So sánh:** xác định hai kết quả có cùng phiên bản, workload, cấu hình và phạm vi hay không.
- **Truy vết:** nối một cảnh báo hoặc lỗi dữ liệu với đúng run, scenario và operation ID.
- **Điều tra:** biết fault thực sự được áp dụng lúc nào, cấu hình nào có hiệu lực và điều kiện nào đã thay đổi.
- **Chứng minh phục hồi:** xác định thời điểm sự cố, thời điểm chức năng ổn định, điểm dữ liệu khôi phục và bằng chứng đối soát.
- **Kiểm toán và bàn giao:** người xem kết quả có thể hiểu nguồn gốc của dữ liệu mà không phải dựa vào trí nhớ của người chạy.

Hồ sơ cần được tạo ngay từ lúc lập kế hoạch và cập nhật theo sự kiện trong suốt vòng đời phiên thử nghiệm. Chỉ ghi thông tin sau khi test kết thúc dễ làm mất timestamp, cấu hình thực tế hoặc những sai khác đã xảy ra.

## 2. Phân biệt các đối tượng cần lưu

Không nên dùng một mã duy nhất cho mọi thứ. Một thí nghiệm có thể gồm nhiều kịch bản, mỗi kịch bản được chạy nhiều lần và một lần chạy có thể có nhiều attempt do retry hoặc khởi động lại.

| Đối tượng | Ý nghĩa | Ví dụ mã |
|---|---|---|
| Experiment | Mục tiêu hoặc câu hỏi nghiên cứu tổng thể | `REL-EXP-2026-014` |
| Plan version | Phiên bản kế hoạch đã được chốt | `REL-EXP-2026-014-P03` |
| Scenario | Một kịch bản cụ thể trong kế hoạch | `DEP-LATENCY-01` |
| Run | Một lần thực thi scenario với điều kiện xác định | `RUN-20261210-00127` |
| Attempt | Một lần khởi chạy hoặc thử lại bên trong run | `ATT-02` |
| Operation ID | Một thao tác nghiệp vụ cần theo dõi đầu-cuối | `order-test-000042` |
| Fault event ID | Một sự kiện áp dụng, thay đổi hoặc gỡ fault | `FAULT-0003` |
| Artifact ID | Một tệp hoặc tập bằng chứng đã lưu | `ART-TRACE-0008` |

Các mã trên chỉ minh họa. Tổ chức có thể dùng UUID, ULID hoặc hệ thống định danh hiện có, miễn là mã duy nhất trong phạm vi đã quy định, ổn định và có thể tra cứu.

### 2.1. Experiment ID

Experiment ID đại diện cho mục tiêu nghiên cứu tổng thể, chẳng hạn “đánh giá khả năng cô lập khi Inventory Service chậm”. Mọi scenario và run phục vụ cùng câu hỏi có thể tham chiếu về cùng experiment ID.

Không nên tạo experiment ID mới chỉ vì một run thất bại hoặc phải thử lại. Nếu mục tiêu nghiên cứu vẫn giữ nguyên, tiếp tục dùng experiment ID và tạo run/attempt ID mới. Nếu mục tiêu, phạm vi hoặc giả thuyết thay đổi đáng kể, tạo experiment mới hoặc phiên bản kế hoạch mới theo quy ước nhóm.

### 2.2. Scenario ID

Scenario ID xác định một kịch bản có ý nghĩa riêng, gồm điều kiện ban đầu, fault, tải, thời lượng, trigger và tiêu chí đánh giá. Ví dụ, `DEP-LATENCY-01` có thể là kịch bản tăng latency của một dependency; `DEP-ERROR-RATE-02` là kịch bản làm một tỷ lệ request phụ thuộc thất bại.

Nếu thay đổi mục tiêu hoặc cấu trúc kịch bản, hãy tăng phiên bản hoặc tạo scenario ID mới. Không âm thầm sửa nội dung scenario cũ trong khi vẫn giữ mã cũ, vì báo cáo trước đó sẽ không còn mô tả đúng điều kiện đã chạy.

### 2.3. Run ID và Attempt ID

Run ID đại diện cho một lần thực thi cụ thể với một bộ cấu hình hiệu lực, một môi trường và một khoảng thời gian. Nếu phải chạy lại, tạo Run ID mới để kết quả của hai lần chạy không bị ghi đè.

Attempt ID dùng khi một run có nhiều lần khởi chạy kỹ thuật, chẳng hạn runner bị mất kết nối rồi khởi động lại. Cần quy định rõ trường hợp nào là attempt tiếp tục cùng run và trường hợp nào phải tạo run mới. Nếu trạng thái ban đầu hoặc dữ liệu đã thay đổi, thông thường nên tạo run mới để tránh gộp các điều kiện không tương đương.

### 2.4. Operation ID và Fault Event ID

Operation ID giúp theo dõi một thao tác nghiệp vụ qua nhiều dịch vụ, message và lần retry. Mã này cần xuất hiện trong log hoặc trace ở những thành phần có thể quan sát được. Tránh dùng dữ liệu cá nhân thật làm mã tương quan; dùng mã thử nghiệm không mang thông tin nhận dạng.

Fault Event ID xác định từng sự kiện gây lỗi: áp dụng fault, thay đổi cường độ, tạm dừng, gỡ fault hoặc rollback. Nếu một run có nhiều fault event, ghi riêng từng mã và timestamp để có thể xác định tác động của từng sự kiện.

## 3. Lưu kế hoạch thí nghiệm và phiên bản

Kế hoạch mô tả mục tiêu, phạm vi, giả thuyết, điều kiện thử và cách đánh giá. Kế hoạch cần được chốt thành một phiên bản trước khi bắt đầu run.

### 3.1. Nội dung tối thiểu của kế hoạch

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nhận diện | Experiment ID, tên, owner, ngày lập, phiên bản kế hoạch |
| Mục tiêu | Câu hỏi, giả thuyết và rủi ro cần kiểm chứng |
| Phạm vi | Service, dependency, endpoint, tenant, vùng và môi trường |
| Scenario | Scenario ID, loại fault, điểm gây lỗi, cường độ, thời lượng, trigger |
| Workload | Request rate, concurrency, tỷ lệ loại request, dữ liệu và thời gian chạy |
| Biến kiểm soát | Phiên bản, số replica, tài nguyên, cache, cấu hình và điều kiện baseline |
| Chỉ số | Availability, latency, throughput, saturation, correctness/consistency |
| Mục tiêu | SLI/SLO, error budget hoặc ngưỡng kiểm thử đã thống nhất |
| Phục hồi | RTO, RPO, cách gỡ fault, drain backlog và đối soát dữ liệu |
| An toàn | Blast radius, điều kiện dừng, người phụ trách và phương án khôi phục |
| Bằng chứng | Log, metric, trace, báo cáo, snapshot và nơi lưu artifact |

### 3.2. Phiên bản kế hoạch bất biến sau khi bắt đầu

Khi một run bắt đầu, lưu tham chiếu đến đúng phiên bản kế hoạch đã dùng. Nếu phát hiện lỗi cần sửa kế hoạch, tạo phiên bản mới và dùng phiên bản đó cho run tiếp theo. Không sửa đè phiên bản cũ để “làm sạch” hồ sơ.

Mỗi thay đổi kế hoạch nên ghi:

- Phiên bản trước và phiên bản sau.
- Người thay đổi và thời điểm thay đổi.
- Lý do thay đổi.
- Các scenario hoặc tiêu chí bị ảnh hưởng.
- Run nào đã dùng phiên bản cũ và run nào dùng phiên bản mới.

Kết quả đã chạy phải luôn trỏ về phiên bản kế hoạch thực tế tại thời điểm thực thi, kể cả khi kế hoạch sau đó được cập nhật.

### 3.3. Phân biệt planned và actual

Kế hoạch ghi điều kiện dự kiến (*planned*). Hồ sơ run phải ghi điều kiện thực tế (*actual*). Ví dụ, kế hoạch yêu cầu 4 replica nhưng autoscaling chỉ duy trì 3 replica trong fault window; không được ghi kết quả như thể có 4 replica.

Khi planned khác actual, ghi sai khác, thời điểm phát hiện, ảnh hưởng dự kiến và quyết định tiếp tục, dừng hay đánh dấu run không hợp lệ. Không tự sửa kế hoạch để làm cho planned trùng với actual sau khi đã có kết quả.

## 4. Chụp cấu hình hiệu lực của phiên chạy

Cấu hình hiệu lực (*effective configuration*) là tập giá trị thực sự được áp dụng khi run thực thi, sau khi hợp nhất mặc định, file cấu hình, biến môi trường, tham số runner, feature flag và override của môi trường.

Chỉ lưu file cấu hình gốc có thể chưa đủ. Ví dụ, cấu hình trong repository đặt timeout 2 giây nhưng biến môi trường ở môi trường test ghi đè thành 1 giây. Hồ sơ phải cho biết giá trị cuối cùng mà ứng dụng đã sử dụng.

### 4.1. Các nhóm cấu hình cần ghi

- **Ứng dụng:** image tag/digest, commit SHA, build number, feature flag và phiên bản schema.
- **Hạ tầng:** cluster, vùng, zone, node class, replica count, CPU/memory limit và autoscaling policy.
- **Dependency:** endpoint logic, timeout, deadline, retry, circuit breaker, pool và quota.
- **Workload:** request rate, concurrency, mix, payload size, seed và thời lượng.
- **Fault injection:** loại fault, target, intensity, duration, trigger, event ID và trạng thái áp dụng.
- **Dữ liệu:** dataset version, snapshot ID, schema version, cách tạo dữ liệu và trạng thái ban đầu.
- **Quan sát:** phiên bản agent, sampling rate, metric labels và cấu hình log/trace.

Không nhất thiết phải sao chép toàn bộ cấu hình hạ tầng vào một báo cáo nếu đã có artifact tham chiếu bất biến. Tuy nhiên, hồ sơ run phải chứa định danh và phiên bản đủ để lấy lại đúng cấu hình đó.

### 4.2. Hash cấu hình và phát hiện drift

Có thể chuẩn hóa cấu hình hiệu lực rồi tính hash để nhận diện nội dung. Hash giúp phát hiện hai run có cấu hình khác nhau hoặc một file đã bị thay đổi, nhưng không thay thế việc lưu cấu hình và metadata giải thích.

Ví dụ hồ sơ có thể lưu:

```yaml
configuration:
  source_revision: "git:4a2f8c1"
  application_image: "registry.example/order-api@sha256:..."
  deployment_manifest: "artifact://rel-exp-014/deployment.yaml"
  effective_config: "artifact://rel-exp-014/effective-config-redacted.yaml"
  effective_config_sha256: "<sha256-value>"
  environment_snapshot: "artifact://rel-exp-014/environment.json"
```

Các giá trị trên là ví dụ về cách tham chiếu. Không ghi token, mật khẩu, private key, cookie hoặc secret vào báo cáo, log hay artifact. Nếu cần xác định secret version, chỉ lưu mã tham chiếu hoặc version ID không tiết lộ giá trị bí mật.

### 4.3. Ghi nhận thay đổi trong lúc chạy

Một số hệ thống có autoscaling, rotation, feature flag hoặc cập nhật cấu hình động. Ghi lại các thay đổi này thành sự kiện có timestamp, giá trị trước/sau và nguồn thay đổi. Nếu không thể chụp cấu hình liên tục, ít nhất cần snapshot ở đầu run, tại các mốc fault quan trọng và cuối run.

Nếu cấu hình thay đổi ngoài kế hoạch và có thể ảnh hưởng biến phản hồi, run cần được đánh dấu có sai khác hoặc không hợp lệ theo quy tắc đã định. Không gộp các giai đoạn có cấu hình khác nhau thành một kết quả duy nhất nếu không thể giải thích tác động.

## 5. Ghi nhận môi trường, phiên bản và dữ liệu đầu vào

Để tái lập, cần biết phần mềm và môi trường nào đã tạo ra kết quả.

### 5.1. Phiên bản phần mềm

Ghi commit SHA hoặc revision, build ID, image digest, dependency lockfile hoặc package version quan trọng. Tag như `latest` có thể trỏ đến nội dung khác ở thời điểm sau, nên không đủ làm định danh bất biến.

Với nhiều service, lưu phiên bản từng thành phần trong run manifest. Một test có thể dùng Order Service mới nhưng Inventory Service cũ; chỉ ghi phiên bản của service chính sẽ không mô tả đầy đủ hệ thống.

### 5.2. Phiên bản hạ tầng và môi trường

Ghi môi trường, cluster/region/zone, số replica, loại tài nguyên, network policy, service mesh hoặc phiên bản nền tảng có ảnh hưởng đến kết quả. Với môi trường dùng chung, ghi thêm thông tin tải cạnh tranh hoặc giới hạn tài nguyên quan sát được.

Không cần lưu dữ liệu nhận dạng hạ tầng nhạy cảm vào tài liệu chia sẻ rộng. Dùng mã tham chiếu nội bộ phù hợp và áp dụng quyền truy cập theo chính sách của nhóm.

### 5.3. Dataset và trạng thái ban đầu

Ghi dataset ID hoặc snapshot ID, schema version, số lượng bản ghi, cách tạo dữ liệu, seed sinh dữ liệu và các điều kiện quan trọng như cache warm/cold. Nếu dữ liệu thay đổi trong quá trình thử, lưu checkpoint hoặc mốc sequence phù hợp.

Với kiểm thử tính nhất quán, cần xác định tập giao dịch tham chiếu và cách đối soát trước/sau. Không dùng một mô tả chung như “dữ liệu test” nếu nhóm không thể xác định chính xác tập dữ liệu nào đã được sử dụng.

### 5.4. Random seed

Workload generator, fault scheduler hoặc dữ liệu giả lập có thể sử dụng số ngẫu nhiên. Ghi seed giúp tái tạo chuỗi đầu vào trong các công cụ hỗ trợ seed xác định. Tuy nhiên, cùng seed không đảm bảo toàn bộ hệ thống phân tán tạo ra cùng thứ tự sự kiện nếu scheduler, network hoặc thời gian thực khác nhau. Hãy ghi seed cùng phiên bản công cụ và các điều kiện runtime liên quan.

## 6. Thiết kế vòng đời và trạng thái của một run

Một run nên có vòng đời rõ ràng để người xem biết nó đang chuẩn bị, thực thi, phục hồi hay đã kết thúc.

| Trạng thái | Ý nghĩa | Bằng chứng chuyển trạng thái |
|---|---|---|
| `PLANNED` | Đã có kế hoạch và scenario | Experiment ID, plan version |
| `PREPARING` | Đang kiểm tra môi trường, dữ liệu và telemetry | Preflight result, baseline readiness |
| `READY` | Điều kiện bắt đầu đã đạt | Config snapshot, environment check |
| `RUNNING` | Đang thực thi workload hoặc fault | Run ID, start timestamp, active scenario |
| `RECOVERING` | Đã gỡ fault và đang xác minh phục hồi | Fault release event, recovery checks |
| `COMPLETED` | Run kết thúc và đã lưu đủ bằng chứng | End timestamp, artifact manifest, result |
| `ABORTED` | Dừng theo điều kiện an toàn hoặc quyết định vận hành | Stop reason, action taken |
| `INVALID` | Điều kiện thực tế không đáp ứng kế hoạch hoặc thiếu bằng chứng cốt yếu | Deviation record, invalidation reason |
| `FAILED` | Công cụ hoặc hệ thống không hoàn thành run theo định nghĩa | Error details, partial artifacts |

Tên trạng thái có thể khác giữa các công cụ. Điều quan trọng là định nghĩa rõ trạng thái, điều kiện chuyển và dữ liệu bắt buộc ở mỗi giai đoạn. Không đánh dấu `COMPLETED` chỉ vì workload generator đã dừng; phần kiểm tra phục hồi và lưu artifact cũng phải hoàn tất.

### 6.1. Run thất bại và chạy lại

Nếu runner lỗi trước khi fault được áp dụng, có thể ghi run là `FAILED` hoặc `ABORTED` tùy quy ước. Nếu fault đã được áp dụng và hệ thống đã chịu tác động, không xóa run chỉ vì kết quả không như mong đợi. Lưu dữ liệu một phần, ghi lý do và tạo Run ID mới khi chạy lại.

Nếu chỉ một thành phần của quá trình thu thập telemetry lỗi, đánh dấu rõ nguồn bằng chứng bị thiếu. Không tự suy ra kết quả từ dữ liệu còn lại nếu thiếu metric thiết yếu cho tiêu chí đạt.

### 6.2. Thời gian và đồng bộ đồng hồ

Ghi timestamp theo UTC với định dạng thống nhất, chẳng hạn ISO 8601 có hậu tố `Z`. Ghi cả thời gian wall-clock và thời lượng đo bằng monotonic clock khi cần tính khoảng thời gian, vì đồng hồ hệ thống có thể được điều chỉnh trong lúc chạy.

Các mốc nên gồm:

- Thời điểm bắt đầu chuẩn bị và hoàn tất baseline.
- Thời điểm workload bắt đầu.
- Thời điểm fault được yêu cầu, có hiệu lực, thay đổi cường độ và được gỡ.
- Thời điểm phát hiện, failover và chức năng phục hồi ổn định.
- Thời điểm backlog về ngưỡng và đối soát dữ liệu hoàn tất.
- Thời điểm run kết thúc và artifact manifest được chốt.

Nếu nhiều máy có độ lệch đồng hồ, ghi thông tin đồng bộ thời gian hoặc độ lệch ước lượng để không diễn giải sai thứ tự sự kiện.

## 7. Liên kết log, metric, trace và artifact với Run ID

Mọi bằng chứng cần truy ngược được về đúng run. Cách phổ biến là thêm experiment ID, scenario ID và run ID vào metadata hoặc nhãn telemetry. Với từng request, bổ sung trace ID và operation ID khi phù hợp.

### 7.1. Log

Log nên chứa timestamp, service, environment, run ID, scenario ID, operation/correlation ID và event type. Với fault event, ghi target, intensity, thời điểm áp dụng và kết quả xác nhận.

Không nhúng toàn bộ cấu hình hoặc dữ liệu nhạy cảm vào log. Dùng tham chiếu artifact và giữ log ở nơi có quyền truy cập phù hợp.

### 7.2. Metric

Metric có thể được gắn nhãn run/scenario nếu cardinality được kiểm soát. Không nên thêm Run ID duy nhất vào mọi metric dài hạn nếu hệ thống metrics không chịu được cardinality cao. Thay vào đó, có thể lọc theo khoảng thời gian và liên kết dashboard hoặc query snapshot trong artifact manifest.

Các chỉ số quan trọng gồm:

- Availability theo thời gian và theo request.
- p50/p95/p99 latency và timeout rate.
- Request rate, throughput hoàn tất và số request đang xử lý.
- CPU, memory, worker/connection pool và queue depth/age.
- Retry rate, circuit breaker state, replication lag và dead-letter count.
- Số giao dịch thiếu/trùng, thời gian hội tụ và kết quả đối soát.

### 7.3. Distributed trace

Trace cần cho phép nối các span của một operation qua nhiều dependency. Lưu trace ID mẫu hoặc truy vấn tham chiếu cùng Run ID. Ghi sampling rate vì trace bị sampling có thể không bao gồm mọi request; không kết luận không có lỗi chỉ vì không tìm thấy một trace.

### 7.4. Artifact manifest

Artifact manifest là danh sách tệp và nguồn dữ liệu thuộc một run. Ví dụ:

```yaml
run_id: RUN-20261210-00127
experiment_id: REL-EXP-2026-014
scenario_id: DEP-LATENCY-01
artifacts:
  - id: ART-PLAN-0001
    type: plan
    uri: artifact://REL-EXP-2026-014/plan-v3.yaml
    sha256: "<sha256-value>"
  - id: ART-CONFIG-0002
    type: effective-config
    uri: artifact://REL-EXP-2026-014/RUN-20261210-00127/config-redacted.yaml
    sha256: "<sha256-value>"
  - id: ART-METRICS-0003
    type: metrics-export
    uri: artifact://REL-EXP-2026-014/RUN-20261210-00127/metrics.json
    sha256: "<sha256-value>"
  - id: ART-TRACE-0004
    type: trace-query
    uri: "observability://traces?run_id=RUN-20261210-00127"
```

Đường dẫn và hash trong ví dụ chỉ minh họa. Dùng URI hoặc ID thực tế của kho artifact trong tổ chức. Hash giúp kiểm tra tính toàn vẹn của tệp sau khi lưu hoặc chuyển giao.

## 8. Hồ sơ một phiên thử nghiệm reliability

Một run manifest nên kết nối kế hoạch, cấu hình, môi trường, fault event, chỉ số và kết quả. Có thể dùng YAML hoặc JSON tùy công cụ; điều quan trọng là schema được thống nhất và có thể kiểm tra tự động.

### 8.1. Ví dụ run manifest

```yaml
experiment:
  id: REL-EXP-2026-014
  title: Order service dependency reliability
  plan_version: 3
  owner: reliability-test-team
scenario:
  id: DEP-LATENCY-01
  version: 2
  objective: Verify isolation when inventory dependency slows
run:
  id: RUN-20261210-00127
  attempt_id: ATT-01
  status: COMPLETED
  started_at: "2026-12-10T02:00:00Z"
  ended_at: "2026-12-10T02:18:30Z"
environment:
  name: isolated-test
  region: test-region-a
  deployment_revision: "git:4a2f8c1"
  services:
    order_api: "registry/order-api@sha256:<digest>"
    inventory_api: "registry/inventory-api@sha256:<digest>"
configuration:
  effective_config_ref: artifact://REL-EXP-2026-014/RUN-20261210-00127/config.yaml
  effective_config_sha256: "<sha256-value>"
  dataset_snapshot: DATASET-ORDERS-2026-12-09-01
  workload_seed: 481516
workload:
  request_rate: 200
  request_rate_unit: requests_per_second
  concurrency: 100
  duration_seconds: 600
fault_events:
  - id: FAULT-0003
    type: added_latency
    target: inventory-service
    intensity: 800ms
    triggered_at: "2026-12-10T02:05:00Z"
    released_at: "2026-12-10T02:10:00Z"
results:
  availability_request: 99.92
  latency_p95_ms: 420
  latency_p99_ms: 780
  completed_throughput_rps: 194
  duplicate_operations: 0
recovery:
  rto_seconds: 210
  rpo_seconds: 0
  backlog_reconciled: true
  end_to_end_verified: true
artifacts_manifest: artifact://REL-EXP-2026-014/RUN-20261210-00127/manifest.yaml
```

Các giá trị trên là dữ liệu giả lập để minh họa cấu trúc, không phải kết quả của một hệ thống thực hoặc ngưỡng khuyến nghị. Trong hồ sơ thật, giá trị SLI phải kèm định nghĩa, cửa sổ đo, tử số/mẫu số và nguồn đo; RTO/RPO phải kèm mốc tham chiếu và cách tính.

### 8.2. Không nhầm dữ liệu dự kiến với kết quả đo

Manifest nên tách phần `planned` và `actual` nếu có sai khác. Ví dụ, `planned_request_rate` là tải dự kiến; `actual_request_rate` là tải thực tế. Nếu chỉ lưu một trường, người xem có thể tưởng hệ thống đã chịu đúng tải mục tiêu trong khi generator thực tế chỉ phát được một nửa.

Tương tự, tách fault được cấu hình khỏi fault đã xác nhận có hiệu lực; tách thời gian fault dự kiến khỏi khoảng ảnh hưởng quan sát được; tách RTO mục tiêu khỏi RTO đo thực tế.

## 9. Ghi nhận bằng chứng SLI/SLO và phục hồi

### 9.1. Availability và latency

Ghi công thức SLI, cửa sổ đo, mẫu số và các quy tắc loại trừ. Với request-based availability, xác định request hợp lệ và điều kiện thành công nghiệp vụ. Với time-based availability, lưu nguồn probe và độ phân giải lấy mẫu.

Latency nên có phân vị, đơn vị và phạm vi request. Không chỉ lưu một giá trị trung bình nếu mục tiêu kiểm thử liên quan đến tail latency.

### 9.2. Fault và failover

Mỗi fault event cần có ID, target, intensity, trigger, thời điểm yêu cầu áp dụng, thời điểm có hiệu lực và thời điểm gỡ. Với failover, ghi replica/vùng nguồn, replica/vùng đích, thời điểm phát hiện, thời điểm chuyển tải và thời điểm giao dịch đầu-cuối hoạt động ổn định.

### 9.3. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian tối đa nghiệp vụ chấp nhận để chức năng được khôi phục.
- **RPO (Recovery Point Objective):** khoảng thời gian dữ liệu tối đa có thể bị mất, dựa trên điểm dữ liệu khôi phục hợp lệ.

Hồ sơ cần lưu RTO/RPO mục tiêu và giá trị đo thực tế riêng biệt. Với RTO, ghi mốc bắt đầu sự cố và mốc chức năng đầu-cuối phục hồi ổn định. Với RPO, ghi timestamp hoặc sequence cuối cùng được khôi phục đầy đủ so với mốc tham chiếu.

### 9.4. Tính nhất quán dữ liệu

Gắn kết quả đối soát với Run ID và Operation ID. Lưu số lượng thao tác được phát, commit, publish, consume và hoàn tất; số bản ghi thiếu/trùng; số message dead-letter; thời gian hội tụ và quy tắc replay. Không lưu dữ liệu cá nhân hoặc payload nhạy cảm nếu chỉ cần ID thử nghiệm và kết quả tổng hợp.

## 10. Tổ chức lưu trữ và tra cứu hồ sơ

Một cấu trúc thư mục hoặc kho artifact nhất quán giúp tìm nhanh toàn bộ dữ liệu của một experiment và từng run. Ví dụ:

```text
reliability-experiments/
  REL-EXP-2026-014/
    plan/
      plan-v1.yaml
      plan-v2.yaml
      plan-v3.yaml
    scenarios/
      DEP-LATENCY-01-v2.yaml
    runs/
      RUN-20261210-00127/
        run-manifest.yaml
        effective-config-redacted.yaml
        environment-snapshot.json
        fault-events.jsonl
        metrics/
          availability.json
          latency.json
          saturation.json
        traces/
          trace-query.txt
        logs/
          log-query.txt
        reconciliation/
          data-check.json
        reports/
          result.md
        artifacts-manifest.yaml
```

Đây là ví dụ tổ chức, không phải yêu cầu về đường dẫn cụ thể. Nếu hệ thống dùng object storage hoặc artifact registry, có thể dùng prefix theo Experiment ID/Run ID thay cho thư mục. Cần bảo đảm quyền truy cập, retention và khả năng truy xuất theo chính sách của tổ chức.

### 10.1. Quy tắc đặt tên

- Dùng mã dễ đọc và duy nhất trong phạm vi quy định.
- Không đưa tên người dùng, email, số điện thoại hoặc dữ liệu bí mật vào ID.
- Dùng một định dạng timestamp và timezone thống nhất.
- Không tái sử dụng Run ID cho lần chạy khác.
- Giữ nguyên ID khi liên kết giữa báo cáo, dashboard, trace và artifact.
- Lưu phiên bản schema của manifest để công cụ đọc được hồ sơ cũ.

### 10.2. Retention và quyền truy cập

Không phải mọi artifact cần giữ vô thời hạn. Xác định thời gian lưu theo giá trị điều tra, yêu cầu kiểm toán, dung lượng và chính sách dữ liệu. Log/trace có thể chứa dữ liệu nhạy cảm, vì vậy cần kiểm soát truy cập, masking và thời hạn lưu.

Khi hết thời hạn, xóa theo quy trình được quản lý và giữ metadata tối thiểu nếu chính sách cho phép. Không sao chép artifact sang nơi chia sẻ rộng chỉ để tiện truy cập nếu nơi đó không có quyền tương ứng.

## 11. Quy trình vận hành một phiên thử nghiệm

### Trước khi chạy

1. Tạo hoặc chọn Experiment ID và chốt plan version.
2. Chọn Scenario ID cùng phiên bản scenario.
3. Tạo Run ID duy nhất và ghi owner, môi trường, thời điểm dự kiến.
4. Kiểm tra phiên bản phần mềm, hạ tầng, dataset, seed và cấu hình hiệu lực.
5. Xác nhận telemetry, correlation ID, điều kiện dừng và phương án gỡ fault.
6. Chạy baseline và lưu kết quả tham chiếu.

### Trong khi chạy

1. Ghi timestamp bắt đầu workload và từng fault event.
2. Xác nhận fault đã có hiệu lực tại đúng target.
3. Lưu cấu hình thực tế và các thay đổi runtime.
4. Liên kết metric, log, trace và operation ID với Run ID.
5. Ghi deviation, điều kiện dừng hoặc quyết định abort ngay khi xảy ra.

### Sau khi chạy

1. Gỡ fault và chuyển run sang trạng thái phục hồi.
2. Xác minh chức năng đầu-cuối và trạng thái các dependency.
3. Theo dõi backlog, replication lag và circuit breaker đến khi ổn định.
4. Đối soát dữ liệu và tính RTO/RPO theo mốc đã định.
5. Chốt kết quả, artifact manifest, hash và trạng thái run.
6. Tạo Run ID mới nếu cần chạy lại; giữ hồ sơ lần trước để so sánh.

## 12. Ví dụ điều tra một kết quả không tái lập

Giả sử hai run của cùng scenario cho kết quả khác nhau: run đầu p99 là 500 ms, run sau p99 là 1.400 ms dù cả hai cùng ghi “Inventory latency +300 ms”.

Nhóm dùng hồ sơ run để so sánh:

| Thuộc tính | Run A | Run B | Khả năng ảnh hưởng |
|---|---|---|---|
| Application image | Digest A | Digest B | Logic hoặc dependency client đã thay đổi |
| Worker count | 8 | 4 | Năng lực xử lý thấp hơn |
| Request rate thực tế | 150 req/s | 260 req/s | Tải nền khác nhau |
| Dataset snapshot | DS-01 | DS-02 | Kích thước/phân bố dữ liệu khác |
| Retry policy | 1 retry | 3 retries | Tải khuếch đại có thể cao hơn |
| Fault intensity | +300 ms | +300 ms | Cùng cấu hình fault nhưng điều kiện tổng thể khác |

Run B không phải phép lặp tương đương với Run A. Nhờ lưu cấu hình hiệu lực và actual workload, nhóm có thể xác định các sai khác cần kiểm tra thay vì kết luận hệ thống tự nhiên biến động. Nếu mục tiêu là so sánh cùng điều kiện, hãy tạo run mới với cấu hình được chuẩn hóa và ghi rõ những biến được kiểm soát.

## 13. Những sai lầm thường gặp

- **Dùng tên scenario làm Run ID:** nhiều lần chạy ghi đè hoặc trộn dữ liệu với nhau.
- **Không lưu plan version:** không biết tiêu chí nào đã được dùng tại thời điểm chạy.
- **Chỉ lưu file cấu hình gốc:** bỏ sót override từ biến môi trường, feature flag hoặc runner.
- **Dùng tag thay đổi được như `latest`:** không xác định được chính xác image đã chạy.
- **Không phân biệt planned và actual:** tưởng tải hoặc fault đạt mục tiêu dù thực tế chưa đạt.
- **Không ghi fault event timestamp:** không nối được tác động với thời điểm gây lỗi.
- **Gộp retry thành cùng một run mà không lưu attempt:** khó hiểu trạng thái và dữ liệu dở dang.
- **Đưa secret vào artifact:** tạo rủi ro lộ thông tin và làm bản sao lưu khó kiểm soát.
- **Gắn Run ID vào mọi metric mà không xét cardinality:** có thể làm hệ thống metrics quá tải.
- **Chỉ lưu dashboard ảnh chụp:** mất khả năng truy vấn và phân tích lại chuỗi thời gian.
- **Đánh dấu hoàn tất khi workload dừng:** bỏ qua phục hồi, backlog và đối soát dữ liệu.
- **Chạy lại bằng cùng Run ID:** làm mất lịch sử và không phân biệt được kết quả cũ/mới.

## 14. Checklist hoàn thành

- [ ] Có Experiment ID, plan version và Scenario ID rõ ràng.
- [ ] Mỗi lần thực thi có Run ID duy nhất; attempt được ghi riêng khi cần.
- [ ] Operation ID và Fault Event ID giúp nối luồng nghiệp vụ với sự kiện fault.
- [ ] Kế hoạch đã chốt và không bị sửa đè sau khi run bắt đầu.
- [ ] Đã lưu cấu hình hiệu lực, hash, phiên bản ứng dụng và môi trường.
- [ ] Đã ghi dataset/snapshot, schema version, seed và trạng thái ban đầu.
- [ ] Đã tách planned khỏi actual và ghi mọi deviation quan trọng.
- [ ] Timestamp dùng định dạng thống nhất và có mốc fault/recovery.
- [ ] Log, metric, trace và artifact có thể truy về đúng Run ID.
- [ ] Secret được loại bỏ hoặc tham chiếu an toàn; quyền truy cập artifact phù hợp.
- [ ] Đã lưu SLI/SLO, kết quả đối soát, RTO/RPO và điều kiện dừng.
- [ ] Run chỉ được chốt sau khi phục hồi và artifact manifest hoàn tất.

Lưu kế hoạch, cấu hình hiệu lực và mã định danh riêng cho từng phiên thử nghiệm giúp kết quả reliability testing có thể truy vết và tái lập. Khi mọi log, metric, trace, fault event và bằng chứng phục hồi đều liên kết với đúng Run ID, nhóm có thể so sánh công bằng giữa các lần chạy, điều tra sai khác và chứng minh hệ thống đã phục hồi đúng cả về chức năng lẫn dữ liệu.
