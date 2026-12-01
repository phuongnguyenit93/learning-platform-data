# Chọn dữ liệu, lưu lượng và môi trường đại diện cho sản xuất

Kiểm chứng end-to-end chỉ có giá trị khi điều kiện thử nghiệm đủ gần với cách dịch vụ thực sự hoạt động trong production. Một luồng nghiệp vụ chạy thành công với vài bản ghi mẫu, một người dùng và một máy chủ nhỏ chưa chứng minh hệ thống có thể xử lý dữ liệu, lưu lượng, dependency và cấu hình mà người dùng thật sẽ tạo ra. Ngược lại, sao chép nguyên dữ liệu production sang môi trường kiểm thử hoặc phát lưu lượng thật vào một hệ thống chưa được bảo vệ có thể gây rủi ro quyền riêng tư, bảo mật và tác động ngoài ý muốn.

Chọn dữ liệu, lưu lượng và môi trường đại diện là quá trình xác định những đặc tính production cần được mô phỏng, tạo bộ dữ liệu an toàn nhưng có ý nghĩa, xây dựng workload phản ánh hành vi thực tế và chuẩn bị môi trường có độ tương đồng phù hợp với mục tiêu kiểm chứng. Nhóm cần nêu rõ điều gì được giữ giống production, điều gì được thay thế hoặc giả lập, giới hạn nào còn tồn tại và bằng chứng nào cho thấy kết quả có thể tin cậy.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bài học này kết nối kiểm chứng tổng thể với quyết định đưa dịch vụ vào production. SERVICE_NAME mô tả việc đánh giá readiness từ ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook đến ứng phó sự cố; SERVICE_NAME_DESCRIBE nhấn mạnh Operational Readiness Review dựa trên bằng chứng để triển khai và bàn giao an toàn. Vì vậy, bài kiểm chứng cần đại diện cho hành trình nghiệp vụ quan trọng, tải dự kiến, dữ liệu thực tế về cấu trúc và phân bố, cùng các dependency và giới hạn vận hành mà đội trực sẽ phải xử lý.

## Mục tiêu và phạm vi của tính đại diện

Một bộ kiểm chứng đại diện không có nghĩa phải sao chép mọi chi tiết production. Mục tiêu là mô phỏng đúng những đặc tính có thể làm thay đổi hành vi hệ thống hoặc kết luận readiness. Mức độ đại diện cần được chọn theo câu hỏi kiểm chứng.

Ví dụ:

- Kiểm thử luồng đăng nhập cần dữ liệu tài khoản, trạng thái xác thực, policy và dependency identity phù hợp.
- Kiểm thử thanh toán cần phân bố giao dịch, trạng thái pending/failed/success, idempotency và phản hồi từ payment sandbox.
- Kiểm thử capacity cần phân bố request, concurrency, payload size, read/write ratio, cache behavior và background workload.
- Kiểm thử restore cần kích thước dữ liệu, quan hệ khóa, transaction log, backup chain và recovery point phù hợp.
- Kiểm thử alert cần metric/log/trace và tín hiệu giống cách production phát hiện vấn đề.
- Kiểm thử failover cần topology, replication, routing, DNS, identity và failure domain đủ tương đồng.

Đặt câu hỏi cụ thể trước khi tạo dữ liệu hoặc môi trường:

1. Hành trình nghiệp vụ, SLI/SLO hoặc rủi ro nào cần xác minh?
2. Đặc tính dữ liệu nào ảnh hưởng đến kết quả: volume, distribution, cardinality, skew, state hay relationship?
3. Workload nào ảnh hưởng đến capacity và latency: throughput, concurrency, burst, payload, think time hay background jobs?
4. Thành phần production nào cần có thật, thành phần nào có thể giả lập?
5. Cấu hình, topology, security policy và phiên bản nào cần tương đồng?
6. Rủi ro dữ liệu, chi phí, quota và ảnh hưởng đến hệ thống khác được kiểm soát ra sao?
7. Giới hạn của mô hình thử nghiệm có làm kết quả không thể suy rộng sang production không?

### Ba chiều đại diện

| Chiều | Cần mô phỏng | Ví dụ bằng chứng |
|---|---|---|
| Data representativeness | Cấu trúc, volume, phân bố, quan hệ, trạng thái và dữ liệu biên | Data profile, synthetic dataset specification, masking report |
| Traffic representativeness | Tốc độ, concurrency, pattern theo thời gian, hành trình và hỗn hợp thao tác | Workload model, load profile, replay manifest, result metrics |
| Environment representativeness | Phiên bản, topology, cấu hình, dependency, security và capacity | Environment manifest, config diff, deployment record, dependency validation |

Ba chiều phải được đánh giá cùng nhau. Dữ liệu giống production nhưng workload chỉ có vài request tuần tự không kiểm chứng được contention. Lưu lượng giống production trên môi trường một node không thể chứng minh khả năng chịu lỗi đa vùng. Môi trường tương đồng nhưng dữ liệu quá nhỏ có thể che giấu index bloat, lock contention hoặc thời gian backup/restore.

## Xác định mục tiêu và mức đại diện cần thiết

Không phải mọi bài kiểm thử đều cần cùng một mức độ fidelity. Hãy phân loại mục tiêu trước khi đầu tư tạo dữ liệu hoặc dựng môi trường.

| Mục tiêu kiểm chứng | Đặc tính cần đại diện | Mức fidelity thường cần |
|---|---|---|
| Functional end-to-end | Schema, state transition, quan hệ dữ liệu, business rules và dependency contract | Dữ liệu có cấu trúc đúng, môi trường tích hợp đủ cho hành trình |
| Integration compatibility | API/version, auth, timeout, retry, schema và protocol | Dependency thật hoặc sandbox có contract tương đương |
| Performance/load | Data volume/distribution, traffic mix, concurrency, resource sizing và topology | Gần production ở các yếu tố tác động hiệu năng |
| Capacity/scaling | Peak/burst, growth, autoscaling, quota và shared dependency | Môi trường có sizing và quota tương đương hoặc giới hạn đã đo |
| Resilience/failover | Failure domain, replication, routing, timeout, recovery order | Topology và dependency path phải đủ tương đồng để thử failure |
| Backup/restore | Data size, consistency, backup chain, key và recovery tooling | Dữ liệu và storage path đại diện; không nhất thiết cần toàn bộ production traffic |
| Security/access | Identity, role, secret, network boundary, logging và audit | Policy và control tương đương; dùng identity/test account được quản lý |
| Operational readiness | Alert, paging, runbook, dashboard, incident workflow và vendor path | Cấu hình vận hành phải giống production hoặc khác biệt được ghi rõ |

Một thử nghiệm có thể trả lời tốt một câu hỏi nhưng không trả lời câu hỏi khác. Ví dụ, mock payment provider giúp kiểm tra logic retry và idempotency, nhưng không chứng minh latency hoặc quota của provider thật. Báo cáo cần nêu chính xác phạm vi kết luận.

## Lập data profile từ production

Trước khi tạo dữ liệu thử nghiệm, cần hiểu dữ liệu production có hình dạng và phân bố như thế nào. Data profile mô tả metadata và thống kê tổng hợp, không cần sao chép payload nhạy cảm.

### Các đặc tính cần thu thập

- Số lượng bản ghi theo bảng, collection, partition, tenant hoặc loại đối tượng.
- Tốc độ tăng dữ liệu theo ngày/tuần/tháng và xu hướng mùa vụ.
- Kích thước bản ghi, payload trung bình, p95/p99 và kích thước tối đa hợp lệ.
- Phân bố giá trị, cardinality, tỷ lệ null, tỷ lệ trùng và độ lệch phân bố.
- Quan hệ giữa thực thể, foreign key, parent-child, event và transaction.
- Tỷ lệ các trạng thái nghiệp vụ: mới, đang xử lý, hoàn tất, hủy, lỗi, pending hoặc archived.
- Số lượng tenant và phân bố traffic/dữ liệu giữa tenant lớn, trung bình và nhỏ.
- Tỷ lệ đọc/ghi, cập nhật/xóa, truy vấn đơn lẻ và truy vấn tổng hợp.
- Số lượng file/object, kích thước, loại file và phân bố theo thời gian.
- Độ dài lịch sử cần giữ và dữ liệu cũ có ảnh hưởng đến query/retention không.
- Dữ liệu hiếm nhưng quan trọng như giao dịch hoàn tiền, retry, dispute hoặc trạng thái chuyển tiếp.
- Tỷ lệ dữ liệu không hợp lệ, dữ liệu cũ hoặc record được tạo bởi phiên bản ứng dụng trước.

Không chỉ lấy giá trị trung bình. Một bảng có trung bình 10 bản ghi mỗi khách hàng có thể vẫn có một số tenant chứa hàng triệu bản ghi. Một API có payload trung bình nhỏ có thể nhận request rất lớn từ một số workflow. Những đuôi phân bố này thường tạo ra vấn đề về query plan, memory, timeout hoặc giới hạn request.

### Lấy mẫu và thống kê an toàn

Ưu tiên tạo profile bằng truy vấn tổng hợp, metadata catalog hoặc công cụ profiling được phê duyệt. Nếu cần sample, xác định trường nào được phép lấy, cách mask, cách giảm số lượng và nơi lưu. Tránh export toàn bộ dữ liệu production rồi xử lý sau.

Khi lấy mẫu:

1. Chốt mục tiêu và các trường cần thiết.
2. Xác định data classification và quyền phê duyệt.
3. Chọn sampling method phù hợp với phân bố và quan hệ.
4. Loại bỏ hoặc biến đổi identifier và nội dung nhạy cảm.
5. Kiểm tra khả năng tái nhận diện sau masking.
6. Xác minh referential integrity và business constraints.
7. Ghi nguồn, thời điểm, phương pháp, phiên bản và giới hạn của sample.
8. Kiểm soát nơi lưu, người truy cập, retention và deletion.

Random sampling đơn giản có thể bỏ sót nhóm hiếm hoặc tenant lớn. Có thể cần stratified sampling theo tenant size, status, region, age hoặc data class. Tuy nhiên, stratified sample cần giữ trọng số hoặc phân bố phù hợp nếu dùng để suy luận performance.

### Phân biệt dữ liệu đại diện với dữ liệu giống hệt

Mục tiêu thường là giữ các đặc tính thống kê và quan hệ ảnh hưởng đến hành vi, không giữ nguyên danh tính hoặc nội dung thật. Có thể dùng dữ liệu tổng hợp, dữ liệu giả lập theo schema, dữ liệu đã masking hoặc sample được phê duyệt. Báo cáo cần mô tả cách tạo để người đọc biết kết quả có thể suy rộng đến đâu.

## Chọn phương pháp tạo dữ liệu kiểm thử

Không có một phương pháp phù hợp cho mọi loại dữ liệu. Chọn theo mục tiêu, độ nhạy cảm, cấu trúc, độ phức tạp và yêu cầu pháp lý/hợp đồng.

| Phương pháp | Mô tả | Phù hợp | Giới hạn cần lưu ý |
|---|---|---|---|
| Synthetic data | Sinh dữ liệu mới theo schema, rule và phân bố đã xác định | Functional, load, edge case, test tenant | Có thể không phản ánh hết tương quan phức tạp nếu generator đơn giản |
| Masked production sample | Lấy sample được phê duyệt rồi biến đổi trường nhạy cảm | Kiểm thử với quan hệ và phân bố gần thực tế | Cần kiểm tra re-identification, referential integrity và data handling |
| Tokenized/pseudonymized data | Thay identifier bằng token hoặc giá trị giả có mapping được bảo vệ | Test join/relationship và một số workflow | Mapping có thể tái liên kết; vẫn cần kiểm soát như dữ liệu nhạy cảm theo policy |
| Anonymized data | Biến đổi để không thể nhận diện lại theo tiêu chí áp dụng | Một số phân tích hoặc test dataset | Khó bảo đảm với dữ liệu nhiều chiều; phải được chuyên gia xác nhận |
| Curated fixture | Bộ dữ liệu nhỏ được thiết kế thủ công cho scenario | Regression, deterministic functional test | Không đại diện volume hoặc phân bố production |
| Production-like generated workload data | Sinh lượng lớn dữ liệu có phân bố và thời gian sống tương tự | Load, capacity, restore và soak test | Tốn tài nguyên, cần quản lý vòng đời và cleanup |
| Contract/test data from provider | Dữ liệu hoặc sandbox do vendor cung cấp | Integration với external provider | Có thể khác quota, latency và behavior production |

### Synthetic data

Synthetic data được tạo mới, không sao chép trực tiếp bản ghi cá nhân. Generator cần hiểu schema, business rules, quan hệ và phân bố. Ví dụ, tạo khách hàng, đơn hàng, payment attempt và shipment có quan hệ hợp lệ; không chỉ sinh chuỗi ngẫu nhiên vào từng cột.

Một generator tốt cần:

- Hỗ trợ số lượng và phân bố có thể cấu hình.
- Tạo identifier duy nhất và quan hệ nhất quán.
- Sinh các trạng thái nghiệp vụ hợp lệ và các edge case có chủ đích.
- Tạo tenant skew, payload size và timestamp distribution phù hợp.
- Có seed để tái lập kết quả khi cần.
- Không chứa dữ liệu thật hoặc secret trong template.
- Có thể tăng/giảm quy mô mà không làm sai business invariant.

### Masked production sample

Masked sample có thể giữ các pattern khó mô phỏng bằng generator, nhưng cần đánh giá kỹ rủi ro. Masking phải bảo vệ cả trường trực tiếp và trường có thể kết hợp để nhận diện cá nhân. Nếu thay email nhưng giữ nguyên địa chỉ, timestamp chính xác, mã giao dịch hoặc chuỗi sự kiện hiếm, người nhận vẫn có thể liên kết dữ liệu với nguồn khác.

Kiểm tra:

- Trường định danh trực tiếp đã được loại bỏ hoặc biến đổi chưa?
- Trường quasi-identifier có thể kết hợp để nhận diện lại không?
- Mapping token có bị đưa sang môi trường test không?
- Dữ liệu tự do như ghi chú, địa chỉ, log hoặc file đính kèm có được xử lý không?
- Timestamp và giá trị hiếm có cần generalize hoặc shift không?
- Các quan hệ khóa có được giữ mà không để lộ identity thật không?
- Có phê duyệt, retention và deletion cho sample không?

Pseudonymization không đồng nghĩa anonymization. Nếu có bảng mapping hoặc khả năng liên kết lại, dữ liệu vẫn cần được bảo vệ theo phân loại và policy tương ứng.

### Curated fixture và edge-case dataset

Fixture nhỏ hữu ích để tái lập lỗi và kiểm tra logic. Nên tạo các bộ riêng cho:

- Happy path.
- Thiếu trường bắt buộc, giá trị null và dữ liệu biên.
- Trạng thái chuyển tiếp không hợp lệ.
- Duplicate request/event.
- Out-of-order event.
- Retry, timeout và partial failure.
- Tenant có lượng dữ liệu lớn.
- Unicode, timezone, tiền tệ và định dạng đặc biệt.
- Record cũ theo schema/version trước.
- Dữ liệu đã xóa, archived hoặc bị giữ theo legal hold.

Không trộn fixture edge-case vào workload performance mà không ghi rõ tỷ trọng; một bộ test functional có thể cố tình dùng nhiều lỗi để kiểm tra validation, trong khi workload production có phân bố khác.

## Bảo đảm tính đại diện của cấu trúc và quan hệ dữ liệu

Một dataset có cùng số bản ghi nhưng khác phân bố hoặc quan hệ có thể tạo kết quả rất khác. Cần kiểm tra schema, constraint và workload query.

### Schema và version

Môi trường test phải dùng schema/version tương thích với release dự kiến. Bao gồm database schema, event schema, API contract, search index mapping, object metadata và serialization format. Nếu production có dữ liệu cũ được tạo bởi nhiều phiên bản ứng dụng, test cần có sample hoặc synthetic record tương ứng.

Kiểm tra:

- Required/optional field và default value.
- Primary/foreign key, unique constraint và index.
- Enum/state machine và transition rule.
- Schema migration và backward/forward compatibility.
- Event version và consumer contract.
- Timezone, precision, encoding và numeric range.
- Data retention, partitioning và archival.

### Referential integrity và business invariant

Generator hoặc masking process không được tạo dữ liệu vi phạm constraint ngoài mục tiêu kiểm thử. Ví dụ, đơn hàng tham chiếu khách hàng không tồn tại có thể làm test fail sai nguyên nhân; payment success không có order tương ứng có thể phá reconciliation. Mặt khác, một số test cần cố tình tạo dữ liệu bất thường để kiểm tra khả năng phát hiện và xử lý.

Phân biệt rõ:

- Dataset hợp lệ theo business rules.
- Dataset cố ý bất thường để kiểm tra validation/recovery.
- Dataset lịch sử có trạng thái cũ nhưng hợp lệ theo thời điểm tạo.
- Dataset không đầy đủ do quá trình migration hoặc partial failure cần được xử lý.

Mỗi dataset cần có mục đích, owner và validation report. Không dùng một bộ dữ liệu “đã chạy được” cho mọi loại test mà không kiểm tra invariant.

### Skew, cardinality và hot key

Production thường không phân bố đều. Một tenant lớn, một product phổ biến, một partition nóng hoặc một key có tần suất cao có thể tạo contention. Nếu synthetic generator chia đều mọi thứ, load test có thể đánh giá thấp vấn đề.

Hãy mô phỏng:

- Tenant size distribution và một số tenant lớn.
- Hot key/hot partition và burst theo một nhóm resource.
- Cardinality của label, tag, user, product hoặc request key.
- Tỷ lệ cache hit/miss theo nhóm dữ liệu.
- Query range rộng và truy vấn trên dữ liệu cũ.
- Transaction dài, lock contention và concurrent update.

Không dùng dữ liệu cá nhân thật để tạo hot key. Dùng identifier tổng hợp nhưng giữ pattern truy cập.

## Mô hình hóa lưu lượng production

Traffic profile mô tả cách người dùng, hệ thống tích hợp và background job tạo tải. Cần dựa trên metric, log đã làm sạch, API gateway statistic hoặc telemetry tổng hợp; không cần lưu payload người dùng.

### Các chiều của workload

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| Throughput | Có bao nhiêu request/transaction mỗi giây hoặc phút? | Average, peak, p95/p99 rate |
| Concurrency | Bao nhiêu request hoặc session đồng thời? | Active users, in-flight request, worker count |
| Traffic mix | Tỷ lệ từng loại thao tác? | Read/write, search/checkout, login/report |
| Payload size | Kích thước request/response ra sao? | Median, p95, max hợp lệ |
| Temporal pattern | Tải thay đổi theo thời gian thế nào? | Daily peak, weekly cycle, seasonal burst |
| Think time | Người dùng chờ bao lâu giữa thao tác? | Session journey và pacing |
| Retry behavior | Client retry khi timeout hoặc lỗi thế nào? | Retry rate, backoff, duplicate request |
| Geographic distribution | Traffic đến từ region nào? | Region share, network latency |
| Tenant distribution | Tenant nào tạo phần lớn tải? | Large/medium/small tenant mix |
| Background workload | Job nào chạy ngoài request path? | Batch, scheduler, reconciliation, backup |
| Dependency mix | Request gọi dependency nào và bao nhiêu lần? | Payment, identity, search, email |
| Cache behavior | Tỷ lệ cache hit/miss và warm-up? | Cold start, invalidation, hot key |

Average throughput không đủ để mô tả peak. Cần xem các cửa sổ ngắn, burst và concurrency; cùng một throughput trung bình có thể tạo độ trễ rất khác nếu traffic đến theo đợt.

### Xây dựng workload mix

Chọn các hành trình nghiệp vụ theo tỷ trọng gần production. Ví dụ, hệ thống commerce có thể gồm xem danh mục, tìm kiếm, xem chi tiết, thêm giỏ, tạo đơn, thanh toán, tra cứu đơn và tác vụ fulfillment. Tỷ lệ phải lấy từ telemetry phù hợp và được làm sạch, không dùng số minh họa như target thực.

Một workload mix nên nêu:

- Tỷ trọng mỗi journey/API.
- Số request trong một journey và thứ tự gọi.
- Tỷ lệ thành công, lỗi, retry và cancel.
- Session duration và think time.
- Payload distribution.
- Tỷ lệ user/tenant mới và hiện hữu.
- Tỷ lệ cache warm/cold.
- Tác vụ background đồng thời.
- Tỷ lệ traffic theo region.

Nếu chỉ replay request độc lập, có thể bỏ qua trạng thái phiên và quan hệ giữa các thao tác. End-to-end load test nên mô hình hóa journey và data state khi đó là yếu tố ảnh hưởng.

### Baseline, peak, burst và growth

Nên có nhiều profile thay vì một mức tải:

- **Baseline:** mức tải thường gặp để kiểm tra behavior ổn định.
- **Peak sustained:** tải cao kéo dài trong khoảng thời gian có ý nghĩa.
- **Burst/spike:** tăng tải nhanh trong thời gian ngắn.
- **Seasonal/event:** mẫu tăng theo chiến dịch, ngày đặc biệt hoặc chu kỳ nghiệp vụ.
- **Growth scenario:** tải dự kiến trong horizon kế hoạch.
- **Degraded dependency:** một dependency chậm hoặc lỗi làm thay đổi retry/concurrency.
- **Recovery/replay:** tải phát sinh khi backlog được xử lý sau outage.

Growth scenario cần nêu giả định và nguồn dữ liệu. Không cộng một hệ số tùy ý vào baseline rồi coi đó là forecast. Kết hợp tăng user, tăng transaction, tăng payload và thay đổi workload mix.

### Think time và closed/open workload model

Closed workload thường giữ số virtual user/session cố định; mỗi user gửi request sau khi thao tác trước hoàn tất và think time kết thúc. Khi hệ thống chậm, tốc độ request tự giảm. Open workload phát request theo tốc độ mục tiêu độc lập với response time; phù hợp mô phỏng arrival rate và có thể bộc lộ queue buildup.

Chọn model theo câu hỏi:

- Dùng closed model khi muốn mô phỏng số lượng user/session đồng thời với think time.
- Dùng open model khi cần kiểm tra hệ thống trước arrival rate hoặc event rate xác định.
- Ghi rõ generator có thể tạo đủ load hay không; load generator bão hòa sẽ làm sai kết quả.
- Đo cả offered load và achieved throughput; nếu hai số lệch, cần phân tích nguyên nhân.

Không diễn giải latency chỉ từ công cụ load test nếu model không phản ánh traffic thực. Ghi rõ pacing, concurrency, connection reuse, TLS, client timeout và retry policy.

## Thu thập và replay traffic an toàn

Traffic replay có thể giúp giữ pattern request gần thực tế, nhưng request production có thể chứa dữ liệu nhạy cảm và side effect. Cần có quy trình capture, transform, approve, replay và cleanup.

### Nguồn traffic profile

- API gateway metrics và request count tổng hợp.
- Application metrics theo endpoint/operation.
- Distributed trace đã loại bỏ payload nhạy cảm.
- Log đã redact và có retention phù hợp.
- Business event count và transaction summary.
- Scheduler/job history.
- CDN/cache statistics.
- Vendor usage/quota report.

Không cần sao chép raw traffic nếu chỉ cần tỷ lệ, kích thước, thời gian và loại operation. Khi cần replay request, dùng dữ liệu synthetic hoặc transform; không gửi request production chứa token/session thật vào môi trường test.

### Kiểm soát replay

Trước khi replay, xác định:

1. Target là môi trường test hoặc sandbox được chỉ định.
2. Credential là test identity, không phải production token.
3. External side effect bị mock, sandbox hoặc route đến sink an toàn.
4. Request được lọc và biến đổi dữ liệu nhạy cảm.
5. Idempotency key được tạo lại hoặc quản lý để không va chạm với production.
6. Traffic rate, concurrency và duration có giới hạn.
7. Có kill switch và người giám sát.
8. Data cleanup và reset state sau test đã được chuẩn bị.
9. Không có route ngoài ý muốn đến production endpoint.
10. Kết quả và manifest có thể tái lập.

### Replay có thể làm thay đổi hệ thống

Một request tạo đơn, gửi email, thanh toán hoặc kích hoạt webhook có side effect. Chỉ dùng sandbox, mock hoặc sink đã được xác nhận. Không giả định endpoint staging tự động không gửi thông báo thật; kiểm tra cấu hình và network route. Với payment sandbox, dùng test instrument theo hướng dẫn provider, không dùng thông tin thẻ thật.

Nếu cần kiểm thử tích hợp với production dependency, phải có kế hoạch riêng được phê duyệt, giới hạn scope, test account/tenant, idempotency và cơ chế dừng. Không coi việc “chỉ gửi một vài request” là đủ an toàn.

## Thiết kế môi trường đại diện production

Environment fidelity là mức độ môi trường thử nghiệm phản ánh những đặc tính production có ảnh hưởng đến kết quả. Cần phân biệt những gì phải giống, những gì có thể nhỏ hơn và những gì được giả lập.

### Các lớp cần so sánh

| Lớp | Những yếu tố cần kiểm tra |
|---|---|
| Application/runtime | Build, language/runtime version, container image, startup flags, feature flags |
| Infrastructure | Compute class, CPU/memory, autoscaling, storage type, IOPS, network bandwidth |
| Topology | Số node, zone/region, replica, load balancer, service mesh, failure domain |
| Data platform | Database engine/version, schema, index, partition, replication và storage |
| Messaging | Broker type/version, partition, retention, schema registry, consumer group |
| Network | DNS, routing, TLS, firewall, proxy, egress, latency và packet limits |
| Identity/security | SSO, workload identity, RBAC, secret manager, KMS, admission policy |
| Dependencies | Managed service, external API, sandbox, mock, contract version và quota |
| Observability | Metrics, logs, traces, alert rules, dashboard và paging integration |
| Operations | Runbook, deployment, rollback, backup, restore và incident workflow |

Không phải mọi test environment cần cùng số node production. Nếu quy mô nhỏ hơn, phải hiểu hệ quả: một node không thể kiểm chứng failover đa zone; database nhỏ không đại diện index size hoặc storage latency; quota thấp có thể tạo throttling không xuất hiện ở production hoặc ngược lại che mất giới hạn thật.

### Environment manifest

Tạo manifest ghi phiên bản và cấu hình quan trọng của môi trường kiểm thử. Manifest nên liên kết với release candidate và thời điểm chạy test.

Thông tin có thể gồm:

- Environment ID, owner, purpose và data classification.
- Application build, image digest, runtime và dependency version.
- Infrastructure profile, node count, CPU/memory/storage class.
- Topology, region/zone, network path và routing.
- Database engine/version, schema migration và data profile version.
- Broker/queue, schema và retention config.
- Identity provider, role/policy và secret reference version.
- External dependency mode: real sandbox, mock, simulator hoặc unavailable.
- Quota/rate limit và autoscaling policy.
- Observability/alert config version.
- Deployment, feature flag và rollback version.
- Known deviations so với production.

Không đưa secret value vào manifest. Dùng reference/version đến secret manager. Manifest phải có thể đối chiếu được với cấu hình thực tế và được lưu cùng test report.

### Configuration parity và drift

So sánh cấu hình theo các nhóm có tác động: timeout, retry, pool size, connection limit, thread/worker count, cache TTL, queue retention, database parameter, TLS, IAM, autoscaling và resource request/limit. Không nhất thiết mọi giá trị phải giống nhau nếu môi trường nhỏ hơn; nhưng mọi khác biệt cần có rationale và impact.

Drift có thể phát sinh khi staging được cấu hình thủ công hoặc dùng phiên bản dependency khác. Dùng Infrastructure as Code, config repository hoặc export đã kiểm soát để phát hiện khác biệt. Tránh so sánh chứa secret; chỉ so sánh key/metadata và giá trị không nhạy cảm.

### Network và latency fidelity

Một môi trường cùng region nhưng mọi service chạy trên một network segment có thể không phản ánh production có cross-zone hop, NAT, firewall inspection hoặc service mesh. Nếu latency và connection behavior quan trọng, mô phỏng network path hoặc ghi rõ giới hạn.

Kiểm tra:

- DNS resolution và TTL.
- TLS handshake, certificate chain và rotation.
- Egress/ingress policy và NAT.
- Service-to-service latency và packet loss nếu có.
- Connection reuse, keepalive và timeout.
- Rate limit, proxy và load balancer behavior.
- Cross-zone/region path và failover route.

Không tạo network fault trên môi trường dùng chung nếu chưa có cô lập và phê duyệt. Dùng test environment riêng hoặc fault injection có scope.

## Dependency thật, sandbox, mock và simulator

Mỗi dependency cần một quyết định rõ: dùng production-like instance, vendor sandbox, mock hay simulator. Lựa chọn ảnh hưởng đến độ tin cậy của kết quả.

| Cách tích hợp | Khi phù hợp | Điều không chứng minh được |
|---|---|---|
| Real isolated dependency | Cần kiểm tra protocol, engine, latency hoặc behavior gần thật | Không đại diện production scale nếu sizing/quota khác |
| Vendor sandbox | Kiểm tra contract và workflow với provider | Có thể khác latency, quota, feature và failure behavior production |
| Mock | Kiểm tra logic client, error handling và state transition | Không chứng minh tương thích backend/provider thật |
| Simulator | Tạo behavior có thể điều khiển như timeout, throttling hoặc outage | Chỉ đáng tin trong phạm vi model đã cài đặt |
| Recorded response | Regression với response đã biết | Không phản ánh response mới, stateful behavior hoặc timing |

### Contract fidelity

Mock/simulator cần phản ánh contract thật: schema, status code, error class, timeout, retry semantics, idempotency, pagination, rate limit và version. Nếu mock luôn trả thành công, test sẽ bỏ qua failure path quan trọng.

Thiết lập contract test hoặc conformance check để so sánh behavior sandbox/provider với mock. Khi API vendor thay đổi version, cập nhật fixture và kiểm tra tương thích. Ghi rõ test nào dùng mock để tránh kết luận rằng toàn bộ integration đã được xác minh.

### External dependency và quota

Sandbox có thể có quota thấp, dữ liệu hạn chế hoặc behavior khác. Ghi quota thực tế, rate limit, support hours và các tính năng không có. Với performance test, không để giới hạn sandbox trở thành bottleneck mà không phân biệt với bottleneck của ứng dụng. Có thể mô phỏng latency/error của provider ở simulator và chạy một bộ contract test riêng với sandbox.

## Kiểm soát cô lập và an toàn môi trường

Môi trường kiểm thử cần cô lập đủ để dữ liệu và traffic không tác động production hoặc hệ thống khách hàng thật.

### Network isolation

- Dùng account/project/subscription hoặc network boundary riêng khi phù hợp.
- Chặn route đến production database, queue, payment endpoint và webhook thật.
- Chỉ mở egress đến sandbox hoặc allowlist đã phê duyệt.
- Tách DNS zone hoặc dùng domain test rõ ràng.
- Kiểm tra load balancer và service discovery không trỏ nhầm production.
- Giới hạn peering/VPN/private link và quyền truy cập chéo.

### Identity và credential isolation

- Dùng test identity và workload identity riêng.
- Không sao chép production secret sang staging.
- Giới hạn role và permission theo environment.
- Dùng credential ngắn hạn hoặc sandbox credential.
- Kiểm tra token audience, issuer và endpoint để không thể dùng nhầm giữa môi trường.
- Thu hồi credential sau test hoặc khi môi trường bị hủy.

### Side effect isolation

- Email/SMS đi vào sink hoặc sandbox recipient.
- Payment/settlement dùng sandbox provider.
- Webhook chỉ trỏ đến receiver test.
- File export lưu trong bucket test.
- Message publish chỉ đến broker test.
- Notification, CRM, ticket và analytics không tạo bản ghi production.

### Quản lý vòng đời môi trường

Gán owner, mục đích, thời hạn, chi phí, quota và cleanup policy. Môi trường tạm cần có ngày hết hạn, cách xóa dữ liệu và cách thu hồi credential. Không để test data tồn tại vô thời hạn hoặc chia sẻ giữa các nhóm ngoài phạm vi.

## Xây dựng test matrix cho dữ liệu, traffic và environment

Test matrix giúp bảo đảm các chiều quan trọng được bao phủ mà không tạo quá nhiều tổ hợp không có giá trị. Chọn các scenario theo rủi ro và hành trình nghiệp vụ.

| Scenario | Data profile | Traffic profile | Environment/dependency | Mục tiêu |
|---|---|---|---|---|
| Happy path | Dataset nhỏ, hợp lệ, có quan hệ | Low steady traffic | Full integration hoặc sandbox | Xác minh luồng nghiệp vụ và contract |
| Large tenant | Tenant lớn, hot key và dữ liệu lịch sử | Concurrent reads/writes | Database/index gần production | Phát hiện skew, lock và query degradation |
| Peak load | Volume và payload phân bố đại diện | Peak sustained, workload mix thật | Sizing/topology gần production | Xác minh latency, saturation và SLO |
| Burst | Dữ liệu đủ lớn để tạo contention | Arrival spike và retry | Autoscaling/quota thật hoặc tương đương | Xác minh queue, scale và backpressure |
| Dependency slow | Dữ liệu có giao dịch đang xử lý | Request mix bình thường và retry | Simulator inject latency | Kiểm tra timeout, retry storm và degraded mode |
| Dependency unavailable | Pending/failed state và backlog | Traffic tiếp tục trong giới hạn | Dependency mock/simulator outage | Kiểm tra fallback, queue và alert |
| Restore/replay | Dataset có quan hệ và event history | Controlled replay | Backup, DB, broker và KMS path | Xác minh RPO, consistency và reconciliation |
| Migration compatibility | Record từ schema/version cũ và mới | Read/write trong rollout | Expand/contract deployment path | Kiểm tra backward/forward compatibility |
| Multi-region failover | Dữ liệu có replication state | Traffic chuyển vùng | Topology và routing tương đương | Xác minh failover, fencing và data integrity |
| Security/access | Synthetic identity và data classification | Access pattern theo role | IAM, network, audit policy gần production | Kiểm tra quyền, logging và isolation |
| Soak | Dataset lớn và state tích lũy | Load ổn định kéo dài | Resource/monitoring gần production | Phát hiện leak, drift và queue accumulation |

Không cần chạy mọi scenario trên mọi commit. Gắn test matrix với release risk, thay đổi kiến trúc, data migration, dependency change và mức độ criticality.

## Chọn volume và phân bố dữ liệu cho từng loại test

### Functional test

Ưu tiên fixture nhỏ nhưng bao phủ state transition, business invariant và edge case. Cần dữ liệu đủ để thể hiện quan hệ, quyền truy cập, tenant boundary và lifecycle. Không cần hàng triệu record nếu mục tiêu chỉ là logic của một hành trình.

### Performance và capacity test

Volume cần đủ lớn để các cấu trúc dữ liệu và cache hoạt động gần production. Nếu database production có hàng tỷ record nhưng test chỉ có vài nghìn, query plan và index behavior có thể khác. Có thể dùng synthetic data để tăng volume, giữ phân bố và skew đã profile.

### Restore và disaster recovery

Data volume cần phản ánh thời gian backup, restore, replication và validation. Một backup test vài MB không chứng minh RTO cho dataset nhiều TB. Đo cả thời gian transfer, decrypt, replay log, index rebuild và integrity check.

### Migration test

Dataset cần bao phủ schema cũ, record thiếu field, dữ liệu có giá trị biên và volume đủ để đo thời gian migration. Kiểm tra idempotency/restartability nếu migration có thể bị gián đoạn.

### Retention và deletion test

Tạo dữ liệu có tuổi khác nhau quanh boundary retention, bao gồm record đang bị hold, bản sao, cache và backup. Kiểm tra job xóa, báo cáo và khả năng phục hồi theo policy. Không dùng dữ liệu cá nhân thật chỉ để test deletion.

## Thiết kế traffic profile theo hành trình nghiệp vụ

Traffic nên phản ánh cách người dùng và hệ thống tạo ra trạng thái, không chỉ số request tổng. Xác định journey và operation mix trước khi chọn tool.

Ví dụ một journey đặt hàng:

1. Đăng nhập hoặc refresh token.
2. Tìm kiếm sản phẩm.
3. Xem chi tiết và tồn kho.
4. Thêm vào giỏ.
5. Tạo order.
6. Gửi payment authorization đến sandbox.
7. Nhận kết quả và cập nhật trạng thái.
8. Phát event đến fulfillment.
9. Tra cứu trạng thái đơn.

Một workload có thể gồm nhiều session đồng thời ở các bước khác nhau. Nếu tất cả virtual user chỉ gọi endpoint tạo đơn, test sẽ bỏ qua read path, auth, search, payment và event processing.

### Tỷ trọng và phân bố

Tỷ lệ journey nên dựa trên dữ liệu tổng hợp thực tế hoặc forecast đã được owner xác nhận. Nêu rõ khoảng thời gian nguồn, ngày thường/ngày cao điểm, region và segment. Khi không có telemetry, ghi giả định và mức tin cậy; không trình bày giả định như dữ liệu quan sát.

### Retry và client behavior

Retry có thể khuếch đại tải khi dependency chậm. Mô phỏng:

- Exponential backoff và jitter.
- Retry budget/maximum attempt.
- Client timeout và server timeout.
- Circuit breaker open/half-open.
- Request cancellation và client disconnect.
- Duplicate request với cùng idempotency key.
- Partial response hoặc timeout sau khi server đã commit.

Kiểm tra rằng retry không tạo duplicate transaction hoặc retry storm. Nếu test generator tự retry khác với client thật, kết quả sẽ không phản ánh production.

### Background workload

Đưa batch, scheduler, cleanup, reconciliation, index refresh, backup và event consumer vào workload nếu chúng cạnh tranh cùng tài nguyên. Chạy load test chỉ với request API có thể đánh giá thấp saturation vào giờ batch hoặc lúc backlog replay.

## Điều kiện môi trường và dữ liệu cho kiểm chứng end-to-end

Một hành trình end-to-end thường đi qua nhiều service và trust boundary. Trước khi chạy, xác nhận các thành phần được kết nối đúng môi trường và có test identity/data.

Checklist trước test:

- Release candidate và dependency version được pin hoặc ghi nhận.
- Database schema/migration đã ở trạng thái dự kiến.
- Dataset được tạo/import và validation pass.
- Tenant, role và identity test đã sẵn sàng.
- Secret/config reference đúng environment.
- API endpoint, DNS và certificate trỏ đúng target.
- Queue/topic, subscription và schema registry được tạo riêng.
- Payment/email/webhook/notification dùng sandbox hoặc sink.
- Observability và test correlation ID hoạt động.
- Load generator có đủ CPU/network để tạo workload.
- Quota, rate limit, autoscaling và resource limits được ghi nhận.
- Cleanup/reset và kill switch đã được thử.

### State reset và tính tái lập

Test end-to-end có thể thay đổi trạng thái: tạo đơn, tiêu thụ queue, gửi event hoặc cập nhật inventory. Cần xác định cách reset dữ liệu giữa các lần chạy. Có thể dùng namespace/tenant riêng, snapshot, seed dataset, idempotent setup hoặc teardown procedure.

Mỗi test run nên có:

- Run ID duy nhất.
- Dataset version/seed.
- Environment manifest/version.
- Release/build identifier.
- Workload profile và tham số.
- Thời gian bắt đầu/kết thúc UTC.
- Test account/tenant references.
- External dependency mode.
- Kết quả, log/trace reference và cleanup status.

Nếu test không tái lập được, ghi rõ biến động như random seed, external sandbox behavior hoặc shared environment contention.

## Kiểm soát sai lệch giữa test và production

Không có môi trường nào giống production tuyệt đối. Điều quan trọng là nhận diện sai lệch, hiểu ảnh hưởng và tránh kết luận vượt quá bằng chứng.

### Environment parity matrix

| Yếu tố | Production | Test | Ảnh hưởng có thể có | Cách xử lý |
|---|---|---|---|---|
| App version | Release đang chạy | Release candidate | Hành vi khác do build | Pin cùng artifact hoặc ghi rõ khác biệt |
| Database size | Large/production | Smaller synthetic | Query plan/index/cache khác | Tăng volume hoặc giới hạn kết luận |
| Node topology | Multi-zone | Single-zone | Không kiểm chứng failover | Dùng environment đa zone cho resilience test |
| Quota | Contract limit | Sandbox limit | Throttling không tương đương | Ghi quota, mô phỏng limit riêng |
| Identity | Production IdP | Test IdP | Federation/policy khác | Dùng cấu hình tương đương và test contract |
| Network | Cross-zone/region | Flat network | Latency và failure khác | Mô phỏng path hoặc ghi deviation |
| External API | Provider production | Sandbox/mock | Timing/behavior khác | Chạy contract test và simulator bổ sung |
| Observability | Production rules | Test rules | Alert/route khác | Đồng bộ rule và test notification path |
| Data distribution | Skewed/long tail | Uniform | Bỏ sót hot key | Sinh skew theo data profile |

### Deviation register

Mỗi khác biệt có thể ảnh hưởng kết quả cần ghi:

- Deviation ID và thành phần.
- Giá trị/behavior production đã biết.
- Giá trị/behavior test.
- Lý do khác biệt.
- Test objective bị ảnh hưởng.
- Hướng sai lệch: kết quả có thể lạc quan hay bi quan hơn.
- Biện pháp bù trừ hoặc test bổ sung.
- Owner và ngày review.
- Giới hạn kết luận trong test report.

Ví dụ, staging dùng database nhỏ hơn nhiều có thể làm query nhanh hơn production. Báo cáo performance cần nêu đây là giới hạn và bổ sung test ở environment có volume phù hợp hoặc dùng benchmark đã hiệu chỉnh. Không chỉ ghi “staging khác production” mà không nói ảnh hưởng.

### Khi nào cần production validation?

Một số hành vi chỉ có thể xác minh trên production như traffic routing thật, quota thực, cache distribution, user behavior hoặc dependency contract đầy đủ. Khi cần production validation, thiết kế theo canary hoặc controlled rollout, giới hạn traffic/cohort, đặt guardrail, có owner theo dõi và rollback. Không dùng production như môi trường load test không kiểm soát.

Production smoke test cần tránh side effect thật hoặc dùng test tenant/account được phê duyệt. Nếu tạo transaction, phải có quy trình cleanup/reconciliation và nhận diện rõ test data.

## Đo lường và đánh giá kết quả

Kết quả cần liên kết với workload model, data profile và environment manifest. Nếu thiếu bối cảnh, một con số latency hoặc throughput không thể được diễn giải đúng.

### Chỉ số kỹ thuật

- Throughput offered và achieved.
- Latency p50, p90, p95, p99 theo journey/operation.
- Error rate theo loại lỗi và dependency.
- Concurrency, queue depth, oldest message age và consumer lag.
- CPU, memory, disk I/O, storage latency và network.
- Connection pool, thread pool, lock wait và saturation.
- Cache hit/miss, eviction và warm-up behavior.
- Autoscaling delay, scale events và resource headroom.
- Retry, timeout, circuit breaker và duplicate rate.
- Recovery/restore duration, replication lag và data loss window.

### Chỉ số nghiệp vụ

- Tỷ lệ hoàn thành journey.
- Số transaction thành công/thất bại/pending.
- Duplicate order/payment hoặc event.
- Thời gian hoàn tất workflow.
- Reconciliation mismatch.
- Tỷ lệ dữ liệu bị bỏ, trễ hoặc xử lý sai thứ tự.
- Số tenant hoặc nhóm người dùng bị ảnh hưởng.

### Guardrail và pass criteria

Pass criteria cần được xác định trước khi chạy. Ví dụ:

- Critical journey đạt success rate và latency theo target đã phê duyệt.
- Error rate không vượt ngưỡng guardrail trong cửa sổ đánh giá.
- Không có data corruption, duplicate side effect hoặc invariant violation.
- Resource utilization có headroom phù hợp cho peak và burst.
- Queue/backlog ổn định hoặc có tốc độ drain nằm trong mục tiêu.
- Dependency timeout/retry không tạo cascade failure.
- Alert phát hiện và route đến đúng người.
- Runbook và rollback có thể thực hiện.

Không đặt một ngưỡng chung cho mọi service. Dùng SLO, business target, capacity plan và risk appetite đã được owner phê duyệt. Ghi số lần chạy, thời gian warm-up, thời gian đo, confidence và điều kiện môi trường.

## Ví dụ: chọn data, traffic và environment cho Orders API

Giả sử một dịch vụ xử lý đơn hàng có API, database, message broker, worker, payment provider và notification provider. Mục tiêu là kiểm chứng release trước khi mở production traffic.

### Data profile

Nhóm lấy thống kê tổng hợp về số order theo tenant, trạng thái, tuổi dữ liệu, số item mỗi order, payload size, tỷ lệ refund/cancel và phân bố giao dịch theo giờ. Từ profile đó tạo synthetic dataset gồm tenant nhỏ/vừa/lớn, order history, pending payment, cancelled order, refund và event history. Dataset có seed để tái lập và validation kiểm tra foreign key, state transition và transaction invariant.

Không đưa email, địa chỉ, thông tin thanh toán hoặc nội dung ghi chú thật vào dataset. Test account và customer identity được sinh riêng.

### Traffic profile

Workload mix mô phỏng các hành trình xem đơn, tạo đơn, thanh toán sandbox, cập nhật trạng thái và tra cứu. Tạo baseline, peak sustained, burst và recovery replay. Giữ tỷ lệ read/write và tenant skew theo profile đã xác nhận. Background worker chạy song song để kiểm tra queue age và database contention.

### Environment

Môi trường test dùng cùng application image, database engine/version, schema, broker protocol, auth policy và alert rule như release dự kiến. Sizing có thể nhỏ hơn production cho functional test, nhưng capacity test dùng topology gần production và ghi rõ quota. Payment/email/webhook trỏ đến sandbox/sink. Network policy chặn mọi route đến production data plane.

### Kết quả và giới hạn

Functional E2E chứng minh journey và state transition với sandbox. Load test chứng minh capacity trong sizing/topology đã mô tả. Test không chứng minh latency của payment provider production vì dùng sandbox; giới hạn này được ghi trong deviation register và cần theo dõi canary sau triển khai. ORR nhận test report, data profile, workload manifest, environment manifest, security isolation evidence và rollback exercise.

## Mẫu manifest cho dataset, workload và environment

Các mẫu dưới đây minh họa metadata cần quản lý; không phải schema chuẩn của một công cụ cụ thể. Không ghi payload thật, secret hoặc thông tin cá nhân vào manifest.

### Dataset manifest

    dataset:
      id: orders-e2e-v4
      purpose: end-to-end-and-capacity-validation
      owner: test-data-owner
      classification: synthetic
      source_profile: production-aggregate-profile-reference
      generator:
        name: orders-data-generator
        version: 2.4.0
        seed: 483921
      scale:
        tenants: 500
        orders: 2000000
        history_window_days: 180
      distribution:
        tenant_sizes: production-like-skew
        order_states: production-profile-v4
        payload_sizes: p50-p95-p99-profile
      integrity:
        foreign_keys: pass
        business_invariants: pass
        edge_case_suite: included
      lifecycle:
        created_at: YYYY-MM-DDTHH:MM:SSZ
        expires_at: YYYY-MM-DD
        cleanup_owner: test-environment-owner

### Workload manifest

    workload:
      id: orders-peak-v3
      owner: performance-test-owner
      target_environment: preproduction-perf
      model: open-arrival-rate
      duration_minutes: 45
      phases:
        - name: warmup
          rate: baseline-profile
          duration_minutes: 10
        - name: peak
          rate: peak-profile
          duration_minutes: 25
        - name: recovery
          rate: ramp-down-profile
          duration_minutes: 10
      journey_mix:
        browse: profile-share
        create_order: profile-share
        payment_authorization: sandbox-share
        order_lookup: profile-share
      safeguards:
        max_rate: approved-limit
        max_concurrency: approved-limit
        kill_switch: enabled
        external_side_effects: sandbox-only

### Environment manifest

    environment:
      id: preproduction-perf
      owner: platform-test-environment
      purpose: release-capacity-validation
      release:
        application_build: release-candidate-id
        image_digest: approved-image-digest
      topology:
        region: test-region
        zones: 3
        application_nodes: approved-node-profile
      data:
        dataset_id: orders-e2e-v4
        schema_version: migration-version
      dependencies:
        database: isolated-managed-instance
        broker: isolated-test-cluster
        payment: provider-sandbox
        notification: test-sink
      security:
        identity: test-identity-provider
        production_network_route: denied
        secrets: test-secret-references-only
      deviations:
        - id: DEV-001
          description: sandbox payment latency differs from production
          impact: provider-latency-not-proven
          mitigation: contract-test-and-production-canary

Các con số và identifier trong mẫu là dữ liệu minh họa, không phải khuyến nghị sizing. Thay bằng profile được đo và phê duyệt. Nếu dữ liệu tổng hợp không đủ để giữ phân bố cần thiết, ghi rõ giới hạn và bổ sung phương pháp kiểm chứng khác.

## Quy trình chuẩn bị và chạy kiểm chứng

Một quy trình lặp lại được giúp giảm lỗi do dữ liệu sai, môi trường drift hoặc traffic vượt giới hạn.

### Trước khi chạy

1. Chốt test objective, scope và pass criteria.
2. Xác định data profile và nguồn thống kê được phép dùng.
3. Chọn synthetic, masked sample, fixture hoặc sandbox data.
4. Kiểm tra data classification, approval, masking và retention.
5. Xác định workload mix, rate, concurrency, think time và duration.
6. Chọn environment, dependency mode và parity target.
7. Ghi manifest, deviations, quota và owner.
8. Xác minh network/identity/side-effect isolation.
9. Kiểm tra load generator, observability, correlation ID và alert route.
10. Thử kill switch, cleanup và rollback của test.

### Trong khi chạy

- Theo dõi offered load, achieved load và generator saturation.
- Kiểm tra health, SLI/SLO, resource saturation và dependency behavior.
- Theo dõi side effect, duplicate, queue backlog và data invariant.
- Dừng khi guardrail vượt ngưỡng hoặc có dấu hiệu tác động ngoài scope.
- Ghi run ID, timestamp, thay đổi cấu hình và sự kiện bất thường.
- Không thay đổi nhiều tham số cùng lúc nếu cần xác định nguyên nhân.
- Giữ người chịu trách nhiệm theo dõi và người có quyền dừng test.

### Sau khi chạy

1. Dừng generator và xác nhận không còn request/background task ngoài dự kiến.
2. Kiểm tra trạng thái side effect, queue, webhook và sandbox transaction.
3. Chạy data integrity/reconciliation checks.
4. Thu thập report, logs, traces, dashboard snapshot và manifest.
5. Ghi deviations, limitation, failed test và giả thuyết chưa xác minh.
6. Reset hoặc xóa dữ liệu theo cleanup plan.
7. Thu hồi credential, temporary access và network rule.
8. Đóng environment hoặc gia hạn có owner và expiry.
9. Tạo remediation action cho finding.
10. Đưa kết quả vào ORR và release decision.

## Điều kiện dừng và xử lý sự cố trong test

Test có thể gây tải cao hoặc làm lộ lỗi thật. Cần định nghĩa stop condition trước khi chạy.

Stop condition có thể gồm:

- Traffic vô tình đi đến production endpoint hoặc external recipient thật.
- SLI/SLO của hệ thống dùng chung bị ảnh hưởng.
- Load generator vượt rate/concurrency đã phê duyệt.
- Database, broker hoặc dependency chạm saturation/limit nguy hiểm.
- Xuất hiện data corruption, duplicate side effect hoặc mất integrity.
- Secret/PII bị phát hiện trong log hoặc artifact chia sẻ.
- Network isolation bị phá vỡ hoặc credential test có quyền production.
- Test không thể dừng hoặc cleanup không hoạt động.
- Vendor sandbox hoặc quota tạo rủi ro account/contract.

Người điều phối test cần có quyền dừng, liên hệ platform/security và mở incident nếu có impact thật. Ghi lại thời điểm dừng, điều kiện kích hoạt, trạng thái hệ thống và action cleanup. Không tiếp tục test chỉ để hoàn thành benchmark khi guardrail đã bị vi phạm.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh dữ liệu, lưu lượng và môi trường kiểm chứng đủ đại diện cho mục tiêu readiness và mọi giới hạn đều được công khai. Người đánh giá nên kiểm tra:

1. Test objective và pass criteria có gắn với business capability, SLI/SLO và risk không?
2. Data profile có mô tả volume, distribution, skew, cardinality, state và history không?
3. Dữ liệu dùng thử có synthetic/masked/sandbox phù hợp và có approval, retention, cleanup không?
4. Referential integrity, schema version và business invariant đã được kiểm tra chưa?
5. Traffic model có baseline, peak, burst, workload mix, concurrency, think time, retry và background job không?
6. Offered load và achieved load có được phân biệt; generator có đủ capacity không?
7. Environment manifest ghi build, runtime, topology, sizing, dependency, quota và security policy chưa?
8. Configuration drift và các deviation so với production đã được đánh giá tác động chưa?
9. External dependency dùng thật, sandbox, mock hay simulator? Contract fidelity và giới hạn đã được ghi chưa?
10. Network, identity, secret và side effect được cô lập khỏi production chưa?
11. Có guardrail, kill switch, owner theo dõi và cleanup plan không?
12. Kết quả có liên kết run ID, dataset, workload, environment, release và evidence không?
13. Có kiểm tra business outcome, data consistency, SLI/SLO, capacity và alert không?
14. Các giới hạn của test có được chuyển thành canary/production validation hoặc risk decision không?
15. Finding có owner, deadline, retest và tiêu chí đóng không?

Bằng chứng có thể gồm data profile, dataset manifest, masking approval, workload model, load-test report, environment manifest, config diff, dependency mode, isolation test, kill-switch exercise, cleanup record, SLI/SLO dashboard và deviation register. Bằng chứng cần gắn với đúng release candidate, môi trường, thời điểm và mục tiêu kiểm thử.

Nếu test dùng dữ liệu quá nhỏ, traffic không phản ánh peak hoặc environment khác production ở thành phần ảnh hưởng trực tiếp đến kết quả, nhóm không nên tuyên bố đã chứng minh mục tiêu đó. Có thể chạy bổ sung, giới hạn phạm vi kết luận hoặc đưa guardrail vào canary. Mọi ngoại lệ cần owner và quyết định theo thẩm quyền.

## Checklist chọn data, traffic và environment

- [ ] Test objective, business journey, risk và pass criteria được xác định.
- [ ] Data profile mô tả volume, growth, distribution, skew, cardinality, state và history.
- [ ] Sampling method phù hợp; nhóm hiếm và tenant lớn không bị bỏ sót.
- [ ] Dataset là synthetic, masked hoặc sandbox data theo policy; không dùng production secret/payload.
- [ ] Masking/pseudonymization được kiểm tra khả năng tái nhận diện và giữ integrity.
- [ ] Schema/version, referential integrity và business invariant được xác minh.
- [ ] Edge case, duplicate, out-of-order, retry và dữ liệu lịch sử có test riêng.
- [ ] Workload model có throughput, concurrency, mix, payload, think time và temporal pattern.
- [ ] Baseline, peak, burst, growth, dependency degradation và recovery replay được xem xét.
- [ ] Retry/client behavior và background workload phản ánh hành vi cần kiểm chứng.
- [ ] Load generator đủ năng lực; offered load và achieved load được ghi.
- [ ] Environment manifest ghi build, runtime, topology, sizing, data, dependency và policy.
- [ ] Deviation so với production có impact, mitigation, owner và giới hạn kết luận.
- [ ] Dependency mode (real/sandbox/mock/simulator) và contract fidelity được ghi rõ.
- [ ] Network, identity, secret và external side effect được cô lập.
- [ ] Quota, rate limit, kill switch, monitoring và test owner được xác nhận.
- [ ] Cleanup, data retention, credential revoke và environment expiry có kế hoạch.
- [ ] Kết quả liên kết run ID, dataset/workload/environment version và evidence.
- [ ] SLI/SLO, business outcome, data integrity, capacity và alert được kiểm tra.
- [ ] Finding được gán owner, deadline, retest và ORR disposition.

Mục không áp dụng cần ghi lý do. Mục đạt phải có bằng chứng từ manifest, test result hoặc kiểm tra môi trường. Không đánh dấu đạt chỉ vì test chạy đến cuối mà không có lỗi; phải xác minh tải đã được tạo đúng, dữ liệu đúng, môi trường đúng và các guardrail vẫn được giữ.

## Những sai lầm thường gặp

- **Chỉ dùng dữ liệu nhỏ và sạch:** bỏ sót skew, lịch sử, cardinality và dữ liệu biên. Dùng data profile và dataset theo mục tiêu.
- **Sao chép nguyên production database:** tạo rủi ro quyền riêng tư và bảo mật. Ưu tiên synthetic hoặc sample đã được phê duyệt, biến đổi và kiểm tra.
- **Coi pseudonymization là anonymization:** dữ liệu vẫn có thể liên kết lại. Đánh giá quasi-identifier và mapping.
- **Chỉ giữ số bản ghi, bỏ qua phân bố:** query plan và contention khác production. Giữ skew, hot key và tenant distribution.
- **Chỉ đo average throughput:** bỏ qua peak, burst và tail latency. Mô hình hóa temporal pattern và percentile.
- **Dùng workload chỉ gọi một endpoint:** không phản ánh journey, dependency và background processing. Tạo workload mix.
- **Dùng closed model nhưng kết luận về arrival rate:** hệ thống chậm làm request rate tự giảm. Chọn open/closed model đúng mục tiêu.
- **Không tính retry:** dependency chậm có thể tạo retry storm. Mô phỏng timeout, backoff, jitter và idempotency.
- **Load generator bị bão hòa:** achieved load thấp hơn mục tiêu nhưng report vẫn ghi cấu hình dự kiến. Đo generator resource và offered/achieved rate.
- **Staging nhỏ hơn nhiều nhưng kết luận capacity production:** môi trường không phản ánh index, cache và storage. Tăng fidelity hoặc giới hạn kết luận.
- **Mock luôn trả thành công:** bỏ qua timeout, throttling và error contract. Dùng simulator và contract test.
- **Sandbox được coi như production:** quota, latency và feature khác nhau. Ghi deviation và test bổ sung.
- **Để test traffic gọi endpoint thật:** gây email, payment hoặc webhook ngoài ý muốn. Dùng sink/sandbox, network isolation và kill switch.
- **Không pin build/config:** kết quả không tái lập được. Gắn release, manifest và version vào từng run.
- **Không reset state:** lần chạy sau bị ảnh hưởng bởi dữ liệu cũ. Dùng run ID, seed, cleanup và validation.
- **Không có stop condition:** test tiếp tục khi hệ thống đã vượt guardrail. Định nghĩa người dừng và kill switch trước khi chạy.
- **Không ghi giới hạn môi trường:** người đọc hiểu kết quả rộng hơn thực tế. Dùng deviation register và nêu scope kết luận.
- **Không kiểm tra cleanup:** test data, credential và network rule tồn tại sau thử nghiệm. Có owner, expiry và bằng chứng xóa/thu hồi.

Chọn dữ liệu, lưu lượng và môi trường đại diện giúp kiểm chứng end-to-end phản ánh đúng những yếu tố quyết định hành vi production. Khi data profile có căn cứ, workload mô phỏng được journey và peak, environment manifest ghi rõ parity cùng deviation, và mọi thử nghiệm được cô lập, giám sát, tái lập, nhóm có thể giải thích chính xác điều gì đã được chứng minh. Đó là nền tảng để ORR đưa ra quyết định triển khai và bàn giao dịch vụ dựa trên bằng chứng.
