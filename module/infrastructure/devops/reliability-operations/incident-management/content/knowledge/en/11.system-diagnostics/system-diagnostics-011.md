# Thay đổi từng yếu tố có kiểm soát và ghi nhận kết quả

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

- Giải thích vì sao **thay đổi từng yếu tố có kiểm soát** giúp tách tác dụng của một can thiệp khỏi biến động lưu lượng, lỗi phụ thuộc và các thao tác production đồng thời.
- Chuyển một giả thuyết chẩn đoán thành **kế hoạch can thiệp** có biến thay đổi, phạm vi, đường so sánh, chỉ số kết quả, guardrails, thời điểm có hiệu lực, điều kiện dừng và phương án hoàn tác.
- Phân biệt **quan sát không tác động**, **giảm thiểu**, **thử nghiệm có kiểm soát**, **rollback** và **kiểm định sau sự cố**; ưu tiên an toàn và tác động người dùng trong Incident Command.
- Đọc kết quả **trước–sau** và **canary–nhóm đối chứng** theo số mẫu, độ trễ telemetry, mức độ ổn định, cơ chế kỹ thuật và những yếu tố gây nhiễu; không mặc định một cải thiện trùng thời điểm chứng minh quan hệ nhân quả.
- Ghi nhật ký can thiệp đủ tái hiện: ai quyết định, thay đổi gì, áp dụng ở đâu, khi nào bắt đầu có hiệu lực, dự đoán, dữ liệu quan sát, tác dụng phụ và quyết định tiếp theo.
- Áp dụng kết quả vào giảm thiểu an toàn, xác nhận khôi phục theo **business SLI**, truyền thông trạng thái, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

## 1. Vì sao cần thay đổi có kiểm soát trong chẩn đoán hệ thống?

Khi một dịch vụ đang lỗi, đội ứng cứu có thể đồng thời tăng replica, nới timeout, đổi retry, restart pods và chuyển traffic. Nếu sau đó tỷ lệ lỗi giảm, **không thể xác định biện pháp nào tạo ra cải thiện**, biện pháp nào không tác dụng hoặc biện pháp nào gây rủi ro mới. Đôi khi cải thiện chỉ do traffic giảm tự nhiên hay một phụ thuộc tự phục hồi.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, mục đích không phải biến production thành phòng thí nghiệm. Mục đích là ra quyết định **nhanh, an toàn và có thể kiểm chứng** trong vòng đời sự cố: phát hiện và phân cấp tác động, điều phối Incident Command, thu thập bằng chứng, giảm thiểu, xác nhận khôi phục, truyền thông và học từ postmortem không đổ lỗi.

**Thay đổi từng yếu tố có kiểm soát** có nghĩa là, khi điều kiện cho phép, chỉ thay đổi **một biến can thiệp đã xác định** trong một phạm vi và cửa sổ thời gian đã ghi, giữ các yếu tố quan trọng khác ổn định hoặc ít nhất **ghi lại** các thay đổi đồng thời. Trước khi thực hiện, đội phải biết sẽ đo gì và sẽ dừng/hoàn tác ở điều kiện nào.

Ví dụ ngắn:

- **Câu hỏi:** Retry ở checkout có làm tình trạng inventory quá tải nặng hơn không?
- **Biến can thiệp:** Chính sách số lần thử lại đối với một **lời gọi đọc** availability.
- **Giữ nguyên trong phạm vi thử:** Version, route, timeout, worker concurrency, pool size và quy tắc định tuyến.
- **Phạm vi:** Một cohort canary có assignment ổn định, dưới sự điều phối của Incident Commander.
- **Dự đoán:** Attempts/logical checkout giảm, pool wait giảm, tỷ lệ hoàn thành hoặc thời gian trả kết quả có cải thiện, không tăng lỗi nghiệp vụ ngoài ngưỡng.
- **Bằng chứng đối chiếu:** Cùng cohort trước–sau và một cohort tương đương chưa thay đổi, với các giới hạn do dùng chung phụ thuộc được ghi rõ.
- **Điều kiện dừng:** Business success suy giảm, retry trên đường có side effect không còn an toàn, hoặc downstream/nhóm khác xấu đi.

> **Nguyên tắc:** Thay đổi ít biến **giúp diễn giải kết quả**, nhưng không quan trọng hơn bảo vệ người dùng. Trong incident nghiêm trọng, IC có thể cần thực hiện nhiều biện pháp giảm thiểu đồng thời. Khi đó hãy **ghi nhận chính xác các can thiệp và không khẳng định đã cô lập tác dụng riêng của từng biện pháp**.

## 2. Phân biệt quan sát, thử nghiệm và giảm thiểu

| Hoạt động | Mục tiêu chính | Ví dụ | Cách đánh giá |
| --- | --- | --- | --- |
| **Quan sát thụ động** | Tìm bằng chứng không thay đổi luồng xử lý | Xem dashboard, log có giới hạn, traces | Chất lượng và tính đại diện của dữ liệu |
| **Kiểm tra giả thuyết không làm thay đổi trạng thái** | Phân biệt các cơ chế lỗi | Đối chiếu config diff, version, cohort, traces | Dấu hiệu ủng hộ/bác bỏ giả thuyết |
| **Can thiệp có kiểm soát** | Đánh giá tác dụng của một biến có rủi ro chấp nhận được | Đổi một feature flag trên cohort nhỏ có guardrails | Business outcome và cơ chế dự đoán thay đổi |
| **Giảm thiểu khẩn cấp** | Giảm tác động hiện tại, đôi khi trước khi rõ nguyên nhân | Rollback toàn bộ release có nghi ngờ cao theo runbook | Người dùng có phục hồi và dữ liệu có an toàn không |
| **Kiểm định sau incident** | Cô lập cơ chế còn chưa chắc chắn trong môi trường được phép | Load test staging, fault injection, game day | Kết quả tái hiện và tác dụng của cải tiến |

Cần phân biệt **biện pháp giảm thiểu có ích** với **thí nghiệm chứng minh nguyên nhân**. Rollback xong tình hình tốt hơn là bằng chứng phù hợp với giả thuyết về bản phát hành, nhưng nếu cùng lúc DB tự hết lock wait và traffic giảm, chưa thể xác định phần đóng góp của rollback.

### 2.1. Đơn vị “một yếu tố” phải đủ rõ

“Mở rộng capacity” là một mục tiêu quá rộng để được xem là một biến can thiệp. Có thể phải nêu chính xác:

- `maxReplicas` của một HPA từ 6 lên 8, **không** đồng thời đổi CPU requests.
- `retry.maxAttempts` trên **một outbound GET** từ 3 xuống 1, **không** đổi timeout và backoff.
- Giới hạn concurrency của **một consumer group** từ 4 lên 6, không đồng thời tăng DB pool.
- Một feature flag để tắt **một đường xử lý mới**, không gộp thêm deploy khác.
- Một thay đổi routing chỉ cho region/cohort được xác định, không đồng thời chuyển toàn bộ traffic sang vùng khác.

Thay đổi một tham số vẫn có thể kéo theo **nhiều tác động thứ cấp**: giảm retry làm outbound RPS thấp hơn, giảm queue wait, làm downstream phục hồi và ảnh hưởng tới cả nhóm chưa thay đổi. Đây là **cơ chế và hiệu ứng lan truyền** cần đo; không phải bằng chứng “đã thay nhiều biến cấu hình”.

### 2.2. Khi nào không nên thử nghiệm trên production?

Không tổ chức thử nghiệm chỉ để xác nhận suy đoán nếu nó có thể gây:

- Thu tiền, hoàn tiền, giữ hàng hoặc tạo đơn trùng do retry thiếu idempotency.
- Mất dữ liệu, vi phạm thứ tự event, sai trạng thái trong workflow bất đồng bộ.
- Tải bổ sung lên DB/provider đang bão hòa, hoặc vi phạm giới hạn hợp đồng.
- Rò rỉ thông tin cá nhân do bật full debug logs/traces.
- Chuyển người dùng từ hệ thống đang suy giảm sang nhóm không đủ capacity.
- Mở rộng phạm vi lỗi vượt quyền hạn hoặc độ rủi ro đã được IC chấp nhận.

Đối với các trường hợp này, chọn **quan sát hiện có, kiểm định trong staging hoặc giảm thiểu đã được đánh giá an toàn**. Câu trả lời “chưa đủ bằng chứng để thực hiện test chủ động” là kết quả chẩn đoán có trách nhiệm.

## 3. Tư duy nhân quả: một thay đổi và nhiều yếu tố gây nhiễu

### 3.1. Vì sao “sau khi sửa thì tốt lên” chưa đủ?

Quan sát sau can thiệp có ít nhất các cách giải thích khác nhau:

1. Can thiệp thực sự làm giảm lỗi.
2. Lỗi ban đầu tự hết vì dependency khôi phục.
3. Lưu lượng/nhóm khách hàng thay đổi, làm tỷ lệ thành công trông tốt hơn.
4. Autoscaler, cache warmup, TTL hoặc rollout khác cùng lúc phát huy tác dụng.
5. Telemetry lấy mẫu/ingest khác nhau khiến biểu đồ thay đổi nhưng outcome không đổi.

Để suy luận, cần đặt một **dự đoán có thể bác bỏ**. Ví dụ: giảm retry làm `attempts_per_operation` giảm ngay tại cohort áp dụng, và tiếp đó `downstream_pool_wait` giảm theo sau. Nếu attempts không giảm dù policy báo đã bật, có thể thay đổi **chưa thực sự có hiệu lực** hoặc metric chưa đo đúng. Nếu attempts giảm nhưng user success xấu hơn, đó không phải giảm thiểu thành công dù metric tải đẹp hơn.

### 3.2. Sơ đồ logic của một can thiệp

```mermaid
flowchart TD
    H[Giả thuyết: retry khuếch đại tải] --> P[Kế hoạch đổi đúng retry maxAttempts]
    P --> G{Cổng an toàn: scope, quyền, idempotency, rollback?}
    G -- Không --> X[Không thay đổi production; quan sát hoặc thử trong staging]
    G -- Có --> B[Ghi baseline, cohort, guardrails, dự đoán]
    B --> A[Áp dụng cho cohort và xác minh đã có hiệu lực]
    A --> W[Chờ propagation và cửa sổ outcome đủ trưởng thành]
    W --> R[So business SLI, attempts, pool wait, nhóm đối chứng]
    R --> D{Tác động an toàn và đúng dự đoán?}
    D -- Không --> S[Dừng/rollback, ghi phản chứng và tác dụng phụ]
    D -- Có --> K[IC quyết định giữ, mở rộng có kiểm soát hoặc kiểm tra thêm]
    S --> L[Nhật ký, timeline, postmortem]
    K --> L
```

Không dùng sơ đồ làm điều kiện “chờ đủ mọi phép đo mới được giảm thiểu”. Nếu người dùng chịu tác động lớn, IC có thể chuyển thẳng sang rollback hoặc cô lập đã được phê duyệt rồi ghi **mức tin cậy giới hạn** của suy luận.

### 3.3. Baseline và cohort: điều gì cần giữ tương đương?

Một phép so trước–sau tốt cần cố gắng giữ:

| Yếu tố | Cách kiểm tra | Bẫy |
| --- | --- | --- |
| **Cửa sổ thời gian** | Ghi UTC hoặc timezone chung, độ phân giải và mức tải theo giờ | So peak hour với low traffic |
| **Tập operations** | Route, logical job type, payment method, region, client version | Trộn tác vụ nhẹ với tác vụ nặng |
| **Assignment** | Cohort cố định trước outcome, routing ổn định | Chỉ chọn request lỗi hoặc người dùng được route lại |
| **Version/config** | Version thực tế phục vụ request và effective time của flag | Job deploy kết thúc trước khi pod nhận traffic |
| **Nguồn telemetry** | Sampling, ingest lag, metric name/labels, số mẫu | Thiếu dữ liệu bị đọc như 0 lỗi |
| **Tải và capacity** | Logical RPS, attempts, concurrency, node/pool/DB saturation | Cache/DB phục hồi cùng lúc bị quy cho can thiệp |
| **Tài nguyên chung** | DB, broker, provider, shared cache | Can thiệp ở A làm B cũng thay đổi (*interference*) |
| **Outcome nghiệp vụ** | Định nghĩa success/timeout/pending và hạn quan sát | HTTP 202 tưởng là hoàn thành đơn |

**Không có baseline hoàn hảo** trong incident. Hãy ghi mức sai khác còn tồn tại; kết quả có thể là “ủng hộ giả thuyết” thay vì “chứng minh nhân quả”.

## 4. Đặt phép đo và guardrails trước khi thay đổi

### 4.1. Chỉ số mục tiêu phải bám hành trình người dùng

Đừng chọn “CPU giảm” làm kết quả duy nhất nếu người dùng đang không nhận được xác nhận đơn. Với một checkout bất đồng bộ, nên theo dõi:

- **Outcome chính:** tỷ lệ logical checkouts hoàn tất đúng hạn và số operation chưa có trạng thái cuối.
- **Thời gian:** p50/p95 end-to-end, tính từ lúc bắt đầu hành trình đến trạng thái nghiệp vụ thành công hoặc thất bại xác định.
- **Tác động xấu:** request bị từ chối, thanh toán/đơn trùng, DLQ, backlog quá hạn, lỗi trong nhóm không áp dụng thay đổi.
- **Chỉ số cơ chế:** attempts/operation, dependency timeout, pool wait, in-flight, queue age, successful throughput.
- **Chất lượng dữ liệu:** count/denominator, freshness, sampling, mất chuỗi metric, thay đổi nhãn hoặc event time/ingest time.

**Chỉ số cơ chế** giúp biết thay đổi tác động đúng chỗ; **business outcome** quyết định có giảm tác động người dùng hay không. Có thể một biện pháp làm outbound RPS giảm nhưng tỷ lệ hoàn tất giảm mạnh hơn vì đã ngăn các retry thực sự hữu ích.

### 4.2. Dự đoán nên đi kèm phản chứng

Mẫu ngắn:

> **Giả thuyết:** Chính sách retry ba attempts trên lời gọi đọc `inventory-availability` làm nhân tải khi inventory bắt đầu chậm.
>
> **Nếu đúng:** Sau khi giảm `maxAttempts` ở cohort A, attempts/logical checkout giảm, pool wait giảm, throughput thành công và tỷ lệ hoàn tất trong hạn không xấu đi; một phần cohort không đổi sẽ không giảm attempts tương tự.
>
> **Làm yếu giả thuyết:** Attempts không thay đổi dù flag đã có hiệu lực; triệu chứng đã hết trước can thiệp; hoặc success A giảm đáng kể trong khi B ổn định.

Nên ghi dự đoán **trước thao tác** để tránh giải thích lại bất kỳ kết quả nào thành “đúng như mong đợi”.

### 4.3. Guardrails phải có ngưỡng hoặc quy tắc rõ ràng

Các ví dụ dưới đây là **mẫu minh họa**, không phải ngưỡng chung áp dụng cho mọi công ty:

| Guardrail | Mục đích | Ví dụ hành động khi vi phạm |
| --- | --- | --- |
| Checkout success không thấp hơn mức chấp nhận đã xác định | Tránh giảm tải bằng cách từ chối thêm người dùng | Dừng rollout; rollback can thiệp nếu do can thiệp |
| Không xuất hiện duplicate reservation/charge | Bảo vệ tính đúng đắn dữ liệu | Dừng ngay, cô lập can thiệp và kích hoạt đối soát |
| Downstream error/queue age không tăng quá giới hạn | Không tạo lỗi dây chuyền | Hạn chế traffic, trở về cấu hình an toàn |
| Cohort đối chứng không suy giảm bất thường | Phát hiện spillover | Tạm dừng và xem shared dependency |
| Collector/metrics còn đủ fresh và complete | Tránh quyết định từ dữ liệu khuyết | Dùng business-state nguồn độc lập hoặc dừng test |
| Canary exposure không vượt phạm vi được duyệt | Giới hạn blast radius | Dừng mở rộng, kiểm tra routing/flag propagation |

Cần nêu **owner theo dõi**, nguồn tín hiệu, khoảng quan sát, điều kiện dừng tự động/thủ công và phương án hoàn tác. Một guardrail vô nghĩa nếu người trực không thể thực sự phát hiện nó khi telemetry suy giảm.

### 4.4. Chờ hiệu lực và cửa sổ đủ dài

Giữa lệnh “đổi config” và tác động thật có thể có:

- Propagation của feature flag qua cache, client và gateway.
- Rolling update, pod readiness, connection draining và worker warmup.
- Autoscaler observation delay, scheduling, image pull hoặc rebalance consumer.
- TTL/cache expiration; job cũ tiếp tục xử lý theo logic/version cũ.
- Metrics sử dụng `rate()[5m]`, ingest lag và độ trễ indexing.
- Thời gian thành công nghiệp vụ: webhook/queue processing có thể cần vài phút để hoàn tất.

Vì vậy, ghi ít nhất **T_decide**, **T_apply**, **T_effective** và **T_evaluate**. So sánh từ lúc ra lệnh chứ không phải lúc thay đổi có hiệu lực có thể trộn hai trạng thái, tạo kết luận sai.

Không có một thời gian “chờ 5 phút” dùng chung. Chọn thời gian theo cơ chế propagation, độ trưởng thành của business SLI và tốc độ rủi ro phát triển. Guardrails nguy hiểm phải được giám sát **liên tục**, không chờ hết cửa sổ rồi mới phản ứng.

## 5. Quy trình thay đổi từng yếu tố có kiểm soát

### Bước 1. Ghi câu hỏi chẩn đoán và độ ưu tiên theo user impact

Ví dụ: “Retry ở service A có làm tăng timeout dây chuyền không?” Ghi T0 ước lượng, phạm vi người dùng, severity, mức độ chắc chắn hiện tại và mục tiêu giảm thiểu. Đội không cần biết root cause mới được khởi động Incident Command.

### Bước 2. Chọn biến can thiệp nhỏ nhất có giá trị

Cân nhắc một feature flag có thể quay lại trạng thái cũ nhanh, hoặc một rollback đã có runbook. **Không** đổi cùng lúc retry count, timeout, concurrency, pool và routing nếu không thực sự cần bảo vệ người dùng khẩn cấp.

Đồng thời xét lựa chọn **không can thiệp**: nếu đã đủ bằng chứng từ log/trace/config diff hoặc thay đổi có nguy cơ mất dữ liệu, một phép thử production không cần thiết.

### Bước 3. Qua cổng an toàn

Kiểm tra người được quyền ra quyết định, blast radius, tác dụng phụ, idempotency, compatibility, tài nguyên downstream, quyền truy cập và chuẩn bị rollback. Nếu hành động có thể ảnh hưởng thanh toán hay dữ liệu khách hàng, cần cơ chế đối soát, không thực hiện thí nghiệm dựa trên trực giác.

### Bước 4. Đăng ký dự đoán và baseline

Đặt mốc đo trước, chọn một chỉ số outcome, ít nhất một metric cơ chế và các guardrails. Xác định cohort so sánh và số mẫu, dùng cùng route/workload, đánh dấu tác động của time-of-day và traffic.

### Bước 5. Áp dụng một thay đổi, ghi phạm vi thực và mốc có hiệu lực

Một lệnh trả “success” không đảm bảo workload thực sự đã nhận cấu hình mới. Kiểm tra routing labels, phiên bản, flag evaluation, số pod ready, active config hoặc log sự kiện thay đổi. Ghi **ai**, **làm gì**, **ở đâu**, **từ giá trị nào sang giá trị nào**, **khi nào** và **ticket/decision link**.

### Bước 6. Quan sát theo thời gian, ưu tiên guardrails

Không chỉ chụp hai ảnh dashboard. Theo dõi liên tục các chỉ số chính và sự thay đổi của cohort đối chứng. Nếu tiêu chí dừng bị chạm, **dừng hoặc hoàn tác ngay** theo thẩm quyền; không tiếp tục để “đủ mẫu” nếu người dùng chịu hại.

### Bước 7. So kết quả và lập luận có điều kiện

Phân biệt:

1. **Thay đổi đã có hiệu lực?** Có đúng biến đổi đã kiểm tra?
2. **Cơ chế được dự đoán có đổi?** Ví dụ attempts/order giảm.
3. **Tác động nghiệp vụ có tốt hơn?** Completion success và thời gian trả kết quả.
4. **Có tác dụng phụ hoặc spillover?** Shared database, đội khác, region khác.
5. **Có yếu tố đồng thời làm kết luận không chắc?** Rollout khác, traffic giảm, cache warmup.
6. **Dữ liệu đủ tin cậy?** Sampling, count, time window, pending outcomes.

Kết quả có thể là **ủng hộ**, **không ủng hộ**, **không đủ dữ liệu** hoặc **cải thiện nhưng không phân biệt được tác dụng riêng**. Những trạng thái này đều hữu ích để chọn bước tiếp theo.

### Bước 8. Quyết định giữ, mở rộng, rollback hoặc chuyển sang kiểm định sau incident

IC quyết định theo **impact, safety và độ chắc chắn**, không theo nhu cầu chứng minh lý thuyết. Nếu một canary an toàn cho thấy cải thiện rõ, có thể mở rộng từng nấc với guardrails và đo lại; nếu outage cần xử lý nhanh, IC có thể chuyển thẳng sang rollback diện rộng. Khi mở rộng, mỗi nấc là một can thiệp có mốc hiệu lực riêng.

## 6. Thiết kế nhóm đối chứng và diễn giải kết quả

### 6.1. Chênh lệch trước–sau

Giả sử một cohort A có completion rate từ 80% lên 94% sau thay đổi. Chênh lệch là **+14 điểm phần trăm**. Đây là sự khác biệt **theo thời gian**, chưa chứng minh thay đổi gây ra toàn bộ +14 điểm vì phụ thuộc có thể cũng tự hồi phục.

Điều cần thêm:

- Một cohort **B tương đương nhưng chưa đổi cấu hình** trong cùng khoảng.
- Các điều kiện liên quan: arrival rate, region, version, request mix, resource limits.
- Thời điểm hiệu lực và tính trưởng thành của outcome.
- Chất lượng phép đo: tử số, mẫu số, sampling và missingness.

### 6.2. Chênh lệch của các chênh lệch: ví dụ tính toán

**Các số liệu sau đều giả định.** A/B được gán theo quy tắc ổn định *trước* khi nhìn kết quả và cùng loại logical checkout. Mỗi hàng là 1.000 operations đã đủ thời gian đánh giá:

| Cohort | Trước can thiệp | Sau can thiệp | Thay đổi |
| --- | ---: | ---: | ---: |
| A – thay đổi retry | 800/1.000 = **80%** | 940/1.000 = **94%** | **+14 điểm %** |
| B – giữ retry cũ | 810/1.000 = **81%** | 820/1.000 = **82%** | **+1 điểm %** |

Phép **difference-in-differences (DiD)** mô tả mức thay đổi của A vượt mức thay đổi của B:

```text
DiD = (94 - 80) - (82 - 81)
    = 14 - 1
    = +13 điểm phần trăm
```

Kết quả này cho thấy dữ liệu **phù hợp với một ảnh hưởng có lợi** của việc giảm retry ở A. Nó **không tự động** là hiệu ứng nhân quả +13 điểm. Diễn giải nhân quả chỉ hợp lý khi các giả định như **xu hướng song song nếu không can thiệp, không có thay đổi đặc thù khác, cohort ổn định và không có spillover đáng kể** có cơ sở. Trong hệ thống phân tán, A và B có thể dùng chung DB/pool/provider; giảm tải ở A cũng làm B cải thiện, khiến đối chứng không độc lập.

Ngoài ra, nhiều request từ cùng người dùng hoặc cùng instance không hoàn toàn độc lập; không lấy một kiểm định thống kê giản đơn trên “số request” làm bằng chứng tuyệt đối. Trong incident, bảng dữ liệu và cơ chế kỹ thuật thường quan trọng hơn cố tạo ra p-value nhanh.

### 6.3. Khi không có đối chứng tốt

Nếu toàn bộ vùng đang lỗi, mọi người dùng đều chịu chung phụ thuộc và không thể giữ cohort đối chứng, bạn vẫn có thể:

- Xem trước/sau **với giới hạn suy luận ghi rõ**.
- So thay đổi **chỉ số cơ chế** tại đúng điểm can thiệp, ví dụ config đã đổi và attempts/operation giảm.
- Đối chiếu sự kiện độc lập: DB lock wait, version rollout, traffic, autoscaler, provider.
- Kiểm tra đường không sử dụng phụ thuộc nghi ngờ như một *negative control* nếu có.
- Tập trung giảm thiểu và để việc kiểm định nhân quả nghiêm ngặt vào staging/game day sau khi ổn định.

**Không trì hoãn phục hồi chỉ để có nhóm đối chứng “đẹp”.** Đồng thời, không gọi một chuỗi trước–sau đơn giản là “thí nghiệm A/B” nếu chưa có cách phân nhóm và kiểm soát phù hợp.

## 7. Nhật ký thay đổi: phần bắt buộc của phép kiểm tra

### 7.1. Một bản ghi đủ tái hiện

Khi sự cố có nhiều đội, **nhật ký can thiệp** là căn cứ để đối chiếu tác động với timeline và tránh thao tác mâu thuẫn. Bản ghi nên có:

| Trường | Cần ghi gì |
| --- | --- |
| **Incident / Change ID** | Liên kết incident và quyết định; dùng tên định danh nội bộ |
| **Owner / approver** | Ai thực hiện, IC hoặc người có quyền duyệt |
| **Vấn đề và giả thuyết** | Hành trình lỗi, cơ chế dự đoán và phản chứng |
| **Phạm vi / cohort** | Region, route, version, nhóm traffic, % exposure, dịch vụ phụ thuộc |
| **Đúng một biến can thiệp** | Config/flag từ giá trị cũ sang mới, phiên bản và phương thức áp dụng |
| **Giá trị giữ nguyên** | Timeout, pool/concurrency, routing hoặc thông số liên quan không đổi |
| **T_decide / T_apply / T_effective** | Ghi event time, timezone và phương pháp xác nhận hiệu lực |
| **Baseline và nguồn** | Cửa sổ trước, metrics và business SLI có count/denominator |
| **Dự đoán / guardrails** | Dấu hiệu mong đợi, ngưỡng dừng, data correctness |
| **Quan sát / tác dụng phụ** | Các cửa sổ sau, traffic, missing data, spillover |
| **Kết luận và độ tin cậy** | Cải thiện? Hỗ trợ giả thuyết? Yếu tố gây nhiễu? |
| **Rollback / follow-up** | Quyết định cuối, bước hoàn tác và đối soát tồn đọng |

### 7.2. Mẫu nhật ký trong incident

Mẫu **YAML minh họa để chép vào công cụ incident**, không phải cấu hình production:

```yaml
incident: INC-EXAMPLE-204
change: CHG-EXAMPLE-07
owner: "Remediation lead"
approver: "Incident Commander"
question: "Retry đọc inventory có khuếch đại queueing không?"
hypothesis: "Giảm attempts -> giảm pool wait -> tăng completion"
scope:
  service: checkout-api
  route: "POST /checkout"
  region: region-A
  cohort: "canary-assignment-A"
  exposure: "10% theo assignment cố định"
variable:
  key: "inventory_read_retry.maxAttempts"
  before: 3
  after: 1
  unchanged:
    - "per_attempt_timeout"
    - "pool_size"
    - "worker_concurrency"
times_utc:
  decided: "2026-12-01T02:15:00Z"
  applied: "2026-12-01T02:17:00Z"
  effective_verified: "2026-12-01T02:18:00Z"
  review_window: "02:20–02:30 UTC, cohort đủ hạn đánh giá"
success_metric: "checkout completion đúng hạn + count"
mechanism_metric: "inventory attempts/logical checkout; pool wait"
guardrails:
  - "business SLI không suy giảm ngoài ngưỡng được IC duyệt"
  - "không có double reservation/payment"
  - "shared dependency không suy giảm"
rollback: "Khôi phục maxAttempts=3 qua feature flag"
result: "Điền số đo, phản chứng và kết luận sau khi quan sát"
confidence: "Chưa kết luận"
```

Số ID, timestamp và tên flag đều là ví dụ. Nhật ký thực cần chính sách phân quyền/retention, liên kết dashboard ở mốc snapshot, và một định nghĩa rõ về người có thể dừng/hoàn tác. Không lưu PII, token hoặc payload thanh toán vào bản ghi chung.

### 7.3. Bảng sự kiện thao tác để không mất thứ tự

```text
02:12 UTC  SLI checkout giảm, inventory attempts/operation tăng (quan sát)
02:15 UTC  IC phê duyệt thay đổi retry cho cohort A (quyết định)
02:17 UTC  Flag được cập nhật (thao tác)
02:18 UTC  Log flag evaluation xác nhận cohort A dùng maxAttempts=1 (hiệu lực)
02:20 UTC  Bắt đầu cửa sổ đánh giá sau khi ổn định (đo)
02:30 UTC  Window đủ thời hạn hoàn tất, kiểm tra guardrails (kết quả)
02:32 UTC  IC quyết định giữ/mở rộng hoặc rollback; ghi lý do (quyết định)
```

Không dùng thời điểm “ấn nút triển khai” thay cho thời điểm traffic **thực sự** nhận cấu hình. Nếu log đến trễ, timestamp ghi trong log có thể là event time hay ingest time; cần chuẩn hóa.

## 8. Những yếu tố làm sai kết luận khi thay đổi từng biến

### 8.1. Hiệu ứng chồng lấn và can thiệp đồng thời

Một tình huống thường thấy: đội A giảm retry lúc 02:17, đội B tăng database pool lúc 02:18, đội C khởi động lại worker lúc 02:19. Nếu completion tốt lên lúc 02:22, kết quả **không còn là một kiểm tra cô lập**. Thay vì xóa các sự kiện này khỏi timeline, hãy ghi đầy đủ và viết: “Có cải thiện sau chuỗi hành động; không thể phân rã đóng góp từng thay đổi bằng số liệu hiện có”.

IC có thể chủ động **đặt hàng đợi thay đổi**: các kiểm tra chỉ đọc làm song song, nhưng thao tác tác động cùng luồng được trình tự hóa khi rủi ro cho phép. Khi có nhu cầu cấp bách phải can thiệp nhiều nơi cùng lúc, ưu tiên khôi phục, không ép giữ cấu trúc thử nghiệm.

### 8.2. Điều kiện ẩn và đường phản hồi

- **Cache warmup/TTL:** thay đổi route hay version có thể làm cold cache tăng latency trước khi ổn định.
- **Autoscaling:** desired replicas tăng không đảm bảo pods đã ready và nhận việc.
- **Retry/thundering herd:** sau timeout, các attempts cũ còn tồn làm kết quả vài phút đầu bị nhiễu.
- **Queue drain:** processing time có thể phục hồi sớm hơn end-to-end completion của các job đã chờ lâu.
- **Cohort drift:** routing stickiness, session affinity, client type và phần trăm rollout thay đổi làm mẫu mất tương đương.
- **Shared dependencies:** can thiệp ở A giảm tải DB chung, khiến B thay đổi dù policy B không đổi.
- **Telemetry changes:** sampling, collector lag, metric labels hoặc dashboard smoothing tạo “kết quả” không có thật.
- **Regression to the mean:** sau một spike bất thường, số liệu có thể tự quay gần baseline dù không can thiệp.

Vì vậy, thời điểm kết luận phải xét cơ chế: tác động của flag tới attempts có thể xuất hiện nhanh; tác động tới số đơn pending cần lâu hơn; còn full recovery đòi hỏi xử lý trạng thái cuối.

### 8.3. “Đổi một biến” không phải tối ưu tham số kiểu thử ngẫu nhiên

Đừng lặp đi lặp lại nhiều giá trị config trên production đến khi đồ thị nhìn tốt mà không có guardrails, sample size hoặc phối hợp. Trong một hệ phân tán, thay đổi concurrency, retry và timeout có **tương tác phi tuyến**: giá trị tốt ở tải thấp có thể tệ ở peak. Sau incident, nên dùng test matrix trong môi trường an toàn để kiểm tra tương tác thay vì tưởng rằng một chuỗi single-factor tests chứng minh được cấu hình tối ưu.

### 8.4. Dùng bằng chứng âm tính đúng cách

Nếu `attempts_per_order` không giảm sau khi đổi retry flag, có thể:

1. Cấu hình chưa được triển khai tới process đang nhận traffic.
2. Job cũ vẫn chạy với config cũ; cửa sổ đo chưa trưởng thành.
3. Metric đếm attempt của hoạt động khác hoặc cohort khác.
4. Retry nằm ở tầng khác (SDK, gateway, worker) không bị điều khiển bởi flag.
5. Phần lớn operations không retry nên mẫu thiếu tín hiệu.

**Không vội kết luận “retry không liên quan”** trước khi kiểm tra biến đã có hiệu lực và chỉ số đo đúng chỗ. Đồng thời, nếu outcome không cải thiện dù attempts giảm, đó là bằng chứng rằng giảm tải chưa đủ để đạt mục tiêu người dùng.

## 9. Case study giả định: thay đổi retry một cohort khi inventory chậm

> **Tất cả hệ thống, số liệu, thời điểm và tỷ lệ dưới đây là giả định để luyện phương pháp.** Không dùng các ngưỡng hoặc cấu hình này như khuyến nghị sẵn áp dụng production.

### 9.1. Kiến trúc và triệu chứng

Một nền tảng có hành trình checkout gồm:

```mermaid
flowchart LR
    U[Khách đặt hàng] --> G[Gateway]
    G --> C[Checkout API]
    C --> I[Inventory availability - read-only]
    I --> D[(Inventory DB)]
    C --> Q[[Order processing queue]]
    Q --> W[Order worker]
    W --> S[(Order state)]
    S --> N[Thông báo hoàn tất]
```

Checkout API gọi **một API đọc availability có idempotent semantics**. Nếu lời gọi đọc chậm, checkout có thể timeout trước khi tạo đơn hoặc phản hồi có kiểm soát. Khi đã tiếp nhận đơn, nghiệp vụ chỉ thành công nếu trạng thái cuối được xác nhận đúng thời hạn. Phần demo **không can thiệp vào lệnh thu tiền, reserve inventory có side effect hoặc replay message**.

Lúc **09:02**, inventory DB có lock wait tăng do một tác vụ batch, khiến một số lời gọi đọc chậm. Từ **09:03**, tỷ lệ checkout hoàn tất đúng hạn giảm; mặc dù lượng logical checkout gần như không đổi, `inventory_read_attempts` tăng do policy retry cho phép 3 attempts. Alert được phát lúc **09:09**; Incident Commander mở bridge và phân công đo user impact, điều tra DB và kiểm tra retry policy.

Có hai giả thuyết **có thể cùng đúng**:

- **H1 – Trigger:** DB lock wait làm read availability chậm.
- **H2 – Khuếch đại:** Retry nhiều lần tạo thêm traffic vào inventory, làm pool wait và queueing tăng, khiến lỗi lan rộng.

Mục tiêu can thiệp là **kiểm tra xem giảm retry có giảm amplification mà không làm user success xấu hơn không**. Việc xác định nguồn lock wait gốc có thể điều tra song song, nhưng không thực hiện thay đổi DB trong cửa sổ kiểm tra nếu không có nhu cầu giảm thiểu khẩn cấp.

### 9.2. Thiết kế cohort và cổng an toàn

IC chọn **A** và **B**, mỗi nhóm khoảng 10% logical checkout tại cùng region/route, phân bổ bằng assignment ổn định và kiểm tra input mix, phiên bản, phương thức xử lý tương đương. Cả hai nhóm hiện dùng retry maxAttempts=3; B sẽ giữ cấu hình, chỉ A đổi sang 1. Phần traffic còn lại được giám sát về impact; không tự coi nó là đối chứng tốt nếu routing/nguồn tải khác.

Hai nhóm vẫn dùng chung inventory DB nên **không hoàn toàn độc lập**. Đội ghi rõ nguy cơ **spillover**: giảm tải từ A có thể giúp B tốt lên đôi chút. Guardrails theo dõi B và toàn vùng để tránh canary làm hại nhóm khác.

Trước khi áp dụng:

- Xác minh API bị đổi chỉ là **đọc availability**, không chứa side effect.
- Chính sách tiếp nhận/reject khi đọc lỗi đã có hành vi rõ, không để người dùng rơi vào trạng thái “đơn nửa chừng”.
- Giữ nguyên timeout mỗi attempt, pool, worker concurrency, version và routing.
- Kiểm tra flag áp dụng đúng A, có công tắc rollback nhanh và owner.
- Chốt business SLI, attempts/logical checkout, inventory pool wait, lỗi fail-fast, pending và telemetry coverage.
- Đảm bảo việc tắt retry không làm **lỗi thiếu hàng** hoặc thông tin inventory sai; nếu có tác động nghiệp vụ bất thường phải dừng.

### 9.3. Timeline can thiệp

| Mốc giờ giả định | Sự kiện | Loại |
| --- | --- | --- |
| 09:02 | DB lock wait tăng | Ứng viên trigger đã quan sát |
| 09:03 | Checkout completion SLI giảm | T0 tác động người dùng |
| 09:09 | Alert phát và IC tiếp nhận | T_detect |
| 09:11 | Team kiểm tra business outcome, retry count, pool wait | Quan sát không thay đổi trạng thái |
| 09:15 | IC chấp thuận giảm `maxAttempts` chỉ cho cohort A | Quyết định có guardrails |
| 09:17 | Config flag được cập nhật | T_apply |
| 09:18 | Flag evaluation xác nhận A dùng 1, B vẫn dùng 3 | T_effective |
| 09:20–09:30 | Cửa sổ đủ trạng thái cuối để so A/B | Quan sát can thiệp |
| 09:31 | IC quyết định mở rộng giảm retry có kiểm soát | Giảm thiểu, không kéo dài test |
| 09:38 | DB lock wait được xử lý theo runbook | Can thiệp thứ hai, không dùng để giải thích riêng kết quả canary |
| 09:50 | Completion SLI và giao dịch tồn đáp ứng tiêu chí khôi phục | T_recover giả định |

**Lưu ý:** Giai đoạn trước can thiệp được lấy **09:05–09:15**, giai đoạn sau là **09:20–09:30**. Tại 09:30, các operations trong cửa sổ cuối cần **đủ hạn quan sát** để xác nhận đúng hạn, có thể đến sau 09:30 tùy SLI. Bảng dưới giả định đội chỉ đánh giá khi cohort đã trưởng thành, không lấy số job mới nhất còn pending rồi gán thành công.

### 9.4. Kết quả đo theo đúng một biến

| Chỉ số (giả định) | A trước 09:05–09:15 | B trước 09:05–09:15 | A sau 09:20–09:30 | B sau 09:20–09:30 |
| --- | ---: | ---: | ---: | ---: |
| Logical checkouts đủ hạn | 1.000 | 1.000 | 1.000 | 1.000 |
| Hoàn tất đúng hạn | 800 | 810 | 940 | 820 |
| Completion rate | **80%** | **81%** | **94%** | **82%** |
| Inventory attempts/logical checkout (xấp xỉ) | 2,4 | 2,4 | 1,05 | 2,3 |
| Inventory pool-acquire p95 | 900 ms | 890 ms | 260 ms | 790 ms |
| Pending quá hạn (snapshot liên quan, ví dụ) | 260 | 250 | 150 | 230 |

Cách đọc dữ liệu:

1. **Thay đổi có hiệu lực đúng chỗ:** attempts tại A giảm từ 2,4 xuống gần 1, trong khi B vẫn cao.
2. **Tín hiệu cơ chế phù hợp:** pool wait tại A giảm mạnh; tại B cũng giảm nhẹ, có thể do dùng chung DB và can thiệp A làm giảm tải toàn vùng.
3. **Outcome cải thiện:** A tăng **14 điểm phần trăm** completion, B tăng **1 điểm phần trăm**; DiD quan sát là **+13 điểm phần trăm**.
4. **B chưa khỏe:** B vẫn chỉ hoàn thành 82%; không được công bố toàn hệ thống đã phục hồi vì A đã cải thiện.
5. **Chưa chứng minh độc lập về nhân quả:** DB lock wait có thể biến động trong cả hai cửa sổ. Phải xem timeline và nguồn đối chứng để đánh giá phần cải thiện liên quan đến A.

Giả sử số phiên bản, route, logical traffic và cách đo không đổi, kết quả **ủng hộ** H2: chính sách retry đã khuếch đại tải trong điều kiện inventory chậm. Nó không bác bỏ H1: cần tiếp tục xử lý nguồn lock wait. Đối với các paths không phải availability read-only, không ngoại suy chính sách này một cách máy móc.

### 9.5. Không tăng phạm vi nếu guardrails chưa đạt

Trước khi mở rộng sau 09:31, IC kiểm tra:

- Business completion A có cải thiện **trên đủ cohort và khoảng thời gian** không?
- Số checkout bị từ chối sớm có tăng bất thường dù completion của những request còn lại cải thiện không?
- Có read lỗi khiến hàng hóa không thể đặt hoặc gây trạng thái giao dịch không nhất quán không?
- B/nhóm còn lại có xuất hiện lỗi mới, latency, queue age hoặc provider saturation xấu hơn không?
- Nhóm A có đang nhận đúng policy mới, không lẫn với phiên bản khác?
- Backlog và các đơn pending cũ có người phụ trách đối soát không?

Với lỗi ảnh hưởng lớn, có thể cần rollback policy toàn vùng sớm hơn thời điểm lý tưởng cho thí nghiệm. **Giải pháp ưu tiên là bảo vệ người dùng**; nhật ký sẽ ghi rõ vì sao không giữ đối chứng đủ lâu.

### 9.6. Xác nhận khôi phục theo trạng thái nghiệp vụ

Giả định đến 09:50, sau giảm retry và sửa DB lock wait, user completion SLI trở gần baseline, inventory p95/pool wait ổn định, và các đơn pending đã hoàn tất hoặc có quy trình khắc phục được kiểm soát.

Không kết luận “thay đổi retry giải quyết root cause” vì **DB contention được xử lý sau đó**. Những thay đổi ở 09:31 và 09:38 là các can thiệp **khác thời điểm**, mỗi can thiệp cần ghi riêng. Việc xác nhận khôi phục dựa trên cùng tiêu chí end-to-end, không chỉ CPU hoặc outbound RPS.

### 9.7. Truyền thông có điều kiện

**Thông báo giả định lúc 09:14:**

> Từ khoảng 09:03, tỷ lệ checkout hoàn tất đúng hạn giảm tại region A. Lượng checkout đầu vào gần như không đổi, trong khi số lần gọi đọc inventory trên một thao tác tăng và thời gian chờ kết nối cao hơn baseline. Đội đang xem xét tương tác giữa lock wait của inventory và chính sách retry. Incident Commander đã xác định phương án giảm tải có kiểm soát, chưa kết luận nguyên nhân duy nhất.

**Thông báo giả định lúc 09:32:**

> Sau khi giảm số lần retry trong một nhóm checkout, tỷ lệ hoàn tất đúng hạn và thời gian chờ đã cải thiện rõ tại nhóm này; các nhóm khác vẫn đang chịu tác động. Đội tiếp tục giảm thiểu theo runbook và xử lý tình trạng chờ tại inventory, đồng thời theo dõi đơn hàng pending. Chúng tôi chưa xác nhận khôi phục toàn bộ và tiếp tục đối soát giao dịch.

Truyền thông tập trung **tác động người dùng, thay đổi đã làm, kết quả đã xác minh và điều chưa chắc chắn**. Không chuyển một phép thử có kết quả tốt thành tuyên bố “đã tìm thấy root cause duy nhất”.

## 10. Incident Command: thay đổi có kiểm soát là công việc phối hợp

| Vai trò | Trách nhiệm trong can thiệp |
| --- | --- |
| **Incident Commander (IC)** | Xác định impact/severity, chọn ưu tiên khôi phục, phê duyệt phạm vi và quyết định giữ/rollback/mở rộng |
| **Investigator / SME** | Đặt giả thuyết, thiết kế biến và đối chứng, đo chỉ số, xác định phản chứng và yếu tố gây nhiễu |
| **Operations / Remediation lead** | Kiểm tra an toàn, thực hiện chính xác một thay đổi, xác minh hiệu lực, theo dõi guardrails và rollback |
| **Communications lead** | Truyền thông người dùng và stakeholder đúng với trạng thái phục hồi, tránh hứa hẹn hoặc quy kết sớm |
| **Scribe / Timeline owner** | Ghi quyết định, config diff, cohort, timestamp, dữ liệu trước/sau, thay đổi khác và kết luận có giới hạn |

Các phép kiểm tra **quan sát thụ động** có thể thực hiện song song. Các thay đổi production **cùng ảnh hưởng một đường xử lý** cần được sắp thứ tự và chia sẻ timeline, trừ khi có lý do an toàn/cấp bách để làm đồng thời. Trong cuộc ứng cứu nhỏ, một người có thể kiêm vai trò nhưng quyền ra quyết định và owner thao tác phải rõ.

### 10.1. Khi buộc phải thay nhiều yếu tố cùng lúc

Ví dụ inventory đang quá tải nặng, IC cần **giảm traffic**, **rollback retry policy** và **cô lập pool** gần như đồng thời để bảo vệ user SLI. Khi đó cách thực hiện có trách nhiệm là:

1. Ghi rõ **ba thay đổi** với mốc tác động của từng cái.
2. Ưu tiên sự an toàn dữ liệu và blast radius, có guardrails tổng.
3. Theo dõi overall business outcome và tác dụng phụ.
4. Không suy rằng một thay đổi riêng lẻ đã tạo toàn bộ cải thiện.
5. Sau phục hồi, xác minh từng giả thuyết trong staging hoặc thử nghiệm được phê duyệt.

Đây **không phải thất bại phương pháp**. Việc ghi chính xác giới hạn của suy luận quan trọng hơn trình bày một câu chuyện nguyên nhân gốc chắc chắn nhưng không có bằng chứng.

### 10.2. Phân biệt “giữ can thiệp” với “đã giải quyết incident”

Một can thiệp có ích có thể chỉ **giảm blast radius**. Ví dụ circuit breaker làm request thất bại nhanh hơn nên p95 giảm, nhưng business success vẫn thấp. Hoặc tăng worker giúp queue rút dần mà còn hàng nghìn giao dịch trễ; đây là **đang phục hồi**, không phải đã khôi phục.

Quyết định đóng incident cần xem **toàn hệ thống**, không chỉ cohort được thay đổi: success, pending, trạng thái cuối, duplicate side effects, recovery window và tiêu chí của tổ chức.

## 11. Các mẫu can thiệp cần đặc biệt thận trọng

| Biến muốn thay | Điều có thể cải thiện | Rủi ro khi đổi | Cần đo trước/sau |
| --- | --- | --- | --- |
| Retry maxAttempts | Giảm amplification hoặc tăng khả năng qua lỗi ngắn | Giảm cơ hội thành công, tạo retry ở tầng khác, side effect trùng | Attempts/operation, business success, downstream saturation |
| Per-attempt timeout | Giảm chờ vô ích hoặc tránh timeout quá sớm | Giữ pool lâu hơn, vượt parent deadline, unknown outcome | Deadline, pool wait, p95 end-to-end, trạng thái cuối |
| Worker concurrency | Tăng throughput khi đủ tài nguyên | Bão hòa DB/API bên ngoài, out-of-order jobs | Successful throughput, queue age, downstream headroom |
| DB pool size | Giảm pool acquire nếu DB còn capacity | Quá nhiều connections, lock contention tăng | Acquire latency, DB active/lock wait, error |
| Autoscaler maxReplicas | Thêm capacity nếu bottleneck có thể scale | Không đủ node, partition, downstream quota; scale delay | Ready/assigned consumers, throughput, CPU/memory |
| Circuit breaker threshold | Giảm gọi tới phụ thuộc lỗi | Tăng fail-fast, loại request có thể thành công | Rejected rate và business outcome |
| Feature flag / rollout | Cô lập đường lỗi, rollback nhanh | Cấu hình khác nhau, tương thích state/message | Per-version SLI, compatibility, cohort assignment |
| Log/tracing sampling | Có thêm bằng chứng khi đủ capacity | Collector/storage quá tải, PII, thiên lệch | Coverage, drops, ingest lag, CPU/network |

**Không** tự ý thay trên production vì một ví dụ trong bài. Các thay đổi liên quan thanh toán, thông điệp, database hoặc dữ liệu người dùng đòi hỏi quy trình và quyền hạn riêng.

## 12. Postmortem không đổ lỗi và cải tiến runbook

Một postmortem tốt ghi cả **những gì được kiểm chứng** và **những gì không thể cô lập**. Tránh “người trực đổi sai ba tham số” như kết luận duy nhất; đặt câu hỏi tại sao runbook/Incident Command chưa có phương pháp tuần tự thay đổi hoặc vì sao guardrails, dashboard và config history không đủ để đo.

Mẫu phân tích:

```text
Incident / user journey / impact:
T0 / T_detect / T_mitigate / T_recover:
Giả thuyết trước can thiệp, cơ chế và phản chứng:
Các biến, giá trị và phạm vi thay đổi theo từng mốc:
T_effective và bằng chứng config đã có hiệu lực:
Baseline, cohort, nguồn dữ liệu, số mẫu và sampling:
Business outcome, mechanism metrics, safety guardrails:
Nhóm đối chứng, shared dependencies và sự kiện đồng thời:
Kết quả từng can thiệp: ủng hộ / làm yếu / không chắc:
Tác dụng phụ, rollback, giao dịch pending/unknown:
Lỗ hổng quy trình, telemetry, phân quyền và canary:
Action items, owner, cách kiểm chứng, game day:
```

### 12.1. Từ bài học sang hành động

| Phát hiện | Cải tiến | Cách xác minh hiệu quả |
| --- | --- | --- |
| Nhiều thay đổi production không có timeline chung | Runbook buộc ghi change ID, effective time, owner và rollback | Game day nhiều đội; kiểm tra khả năng dựng lại thứ tự |
| Không có chỉ số business theo canary | Completion SLI theo cohort và guardrails tự động phù hợp | Canary thử nghiệm an toàn với business outcome rõ |
| Flag đã bật nhưng metric không đổi | Telemetry flag evaluation, version/config tags | Integration test propagation và thời gian hiệu lực |
| Retry gây tải khi dependency chậm | Retry budget, backoff, idempotency và deadline propagation | Fault injection staging đo attempts/operation và success |
| Không có đối chứng hoặc baseline tương đương | Sticky cohort assignment, snapshot config/load, số mẫu | Bài tập so trước–sau có phản chứng |
| Collector log/trace thiếu đúng lúc rủi ro | Alert coverage, ingest lag và bảo vệ nguồn business metrics | Diễn tập mất một phần telemetry, vẫn xác định impact |
| Rollback có nguy cơ thay state không tương thích | Quy trình compatibility review, deployment guardrails | Test rollback với dữ liệu/schema đang tồn và queue |
| Đội nhầm “CPU/p95 xanh” với recovery | Checklist pending/backlog/operation state | Game day khôi phục kỹ thuật nhưng nghiệp vụ còn tồn |

### 12.2. Gợi ý game day có kiểm soát

Một buổi diễn tập trong môi trường được phép có thể thực hiện:

1. Tạo phụ thuộc giả lập chậm, giữ **logical traffic** ổn định.
2. Đo before: completion SLI, attempts/operation, queue age, p95 và downstream saturation.
3. Đặt giả thuyết, chọn **một biến** thay đổi có thể hoàn tác.
4. Ghi kế hoạch, owner, guardrails, T_effective và nhóm so sánh.
5. Thực hiện can thiệp trong phạm vi test; đo outcome và kiểm tra tác dụng phụ.
6. Đưa về trạng thái ban đầu hoặc chọn thay đổi kế tiếp **sau khi** kết thúc cửa sổ đo, có ghi mốc rõ.
7. Diễn tập thêm tình huống telemetry đến trễ hoặc B bị spillover để luyện nhận biết bất định.
8. Tổng kết thành action items có người chịu trách nhiệm.

Không thực hiện fault injection, load test hoặc replay thanh toán thật trên production khi chưa có ủy quyền, giới hạn phạm vi và kế hoạch hồi phục.

## 13. Checklist trực on-call trước–trong–sau thay đổi

- [ ] Đã mô tả **tác động người dùng** và business SLI cần khôi phục.
- [ ] Đã phân biệt quan sát, can thiệp có kiểm soát và giảm thiểu khẩn cấp.
- [ ] Đã viết giả thuyết với dự đoán và phản chứng **trước khi thay đổi**.
- [ ] Chỉ có **một biến can thiệp** trong scope đang thử, trừ khi IC ghi lý do ngoại lệ.
- [ ] Đã xác định route, version, region, cohort/assignment và tài nguyên dùng chung.
- [ ] Đã có baseline, outcome, số mẫu, cơ chế và guardrails; ghi giới hạn telemetry.
- [ ] Đã kiểm tra idempotency, bảo mật, capacity, rollback và quyền hạn.
- [ ] Đã có owner, approver và timeline cho `T_decide`, `T_apply`, `T_effective`.
- [ ] Đã xác minh thay đổi **thực sự có hiệu lực**, không chỉ API deploy trả thành công.
- [ ] Đã theo dõi tác dụng phụ và điều kiện dừng **liên tục**.
- [ ] Cửa sổ sau thay đổi đủ thời gian propagation và trưởng thành của business outcome.
- [ ] Đã kiểm tra yếu tố gây nhiễu: traffic, rollout khác, autoscale, DB, sampling và spillover.
- [ ] Đã ghi kết quả, mức tin cậy, quyết định giữ/mở rộng/rollback và các việc cần theo dõi.
- [ ] Đã xác nhận **toàn bộ user journey**, các giao dịch pending/unknown và nhóm không thử trước khi đóng incident.
- [ ] Đã chuyển thiếu sót về runbook, monitoring, canary và diễn tập vào postmortem không đổ lỗi.

## 14. Bài tập tự kiểm tra

**Bài 1 – Một biến hay nhiều biến?** Trong 1 phút, người trực tăng `maxReplicas` từ 6 lên 12, tăng DB pool từ 20 lên 50 và đổi timeout từ 500 ms thành 2 giây. Sau đó p95 giảm. Đội có thể kết luận tham số nào có tác dụng?

**Gợi ý:** Không thể cô lập từ chuỗi này. Phải ghi thời điểm/hiệu lực từng thay đổi, theo dõi outcome và guardrails. Nếu có nhu cầu an toàn cấp bách, việc làm đồng thời có thể hợp lý; sau phục hồi mới kiểm định riêng trong môi trường được phép.

**Bài 2 – Flag bật nhưng không thấy tác động.** `retry.maxAttempts` được đặt từ 3 thành 1 lúc 10:00 nhưng attempts/order vẫn 2,3 đến 10:04. Có thể kết luận retry không gây tải không?

**Gợi ý:** Chưa. Kiểm tra flag evaluation thực tế, cache TTL, pod readiness, job in-flight, cohort routing, retry ở tầng khác và cửa sổ rate/sampling. Chỉ đánh giá sau khi biết T_effective.

**Bài 3 – Chênh lệch trước–sau.** A từ 80% lên 94%, B từ 81% lên 82%. Chênh lệch thay đổi A so với B?

**Gợi ý:** A +14 điểm %, B +1 điểm %, DiD quan sát **+13 điểm phần trăm**. Đây không tự chứng minh hiệu quả nhân quả nếu A/B dùng chung dependency hoặc có thay đổi đồng thời.

**Bài 4 – Kết quả “tốt” nhưng người dùng lỗi thêm.** Sau giảm retry, outbound RPS giảm 40% nhưng tỷ lệ checkout thành công giảm từ 96% xuống 88%. Có nên giữ thay đổi?

**Gợi ý:** Không dựa vào outbound RPS thấp để gọi là thành công. Đây là dấu hiệu vi phạm guardrail business outcome; IC cần dừng/rollback hoặc đánh giá phương án an toàn khác, kiểm tra số mẫu và yếu tố gây nhiễu.

**Bài 5 – Không có nhóm đối chứng.** Toàn vùng chịu provider outage, không thể giữ nhóm chưa can thiệp. Có cần trì hoãn rollback cho đến khi có đối chứng?

**Gợi ý:** Không. Ưu tiên bảo vệ người dùng và rollback theo runbook nếu được đánh giá an toàn. Ghi giới hạn của suy luận nhân quả và dùng metrics cơ chế/timeline; kiểm định sâu sau incident.

**Bài 6 – Nguy cơ side effect.** Bạn muốn gửi lại một payment request đã timeout bằng idempotency key mới để xem nó có thành công không. Đây có phải phép kiểm tra hợp lệ?

**Gợi ý:** Không. Timeout không chứng minh payment chưa commit; key mới có thể tạo khoản thu thứ hai. Dùng đối soát trạng thái và idempotency theo hợp đồng, không dùng giao dịch thật như phép thử chủ động tùy tiện.

**Bài 7 – Cửa sổ đánh giá chưa trưởng thành.** Config đổi lúc 13:00, SLI đo “order hoàn thành trong 10 phút”. Lúc 13:02 completion rate của các order vừa bắt đầu thấp. Có được kết luận can thiệp làm xấu không?

**Gợi ý:** Không từ một cohort chưa đủ 10 phút, nhưng vẫn phải giám sát guardrails trực tiếp để tránh hại người dùng. Đọc cohort đã đủ hạn, event time, outstanding/pending và các tín hiệu sớm; nêu bất định.

**Bài 8 – Shared dependency.** A giảm retry; pool wait của A giảm, B cũng giảm nhẹ dù cấu hình không đổi. Điều này chứng minh B bị đổi sai flag?

**Gợi ý:** Chưa. A/B có thể dùng chung DB hoặc service nên giảm tải A cũng giúp B (*spillover*). Kiểm tra flag evaluation của B, shared resource metrics, request mix và ngữ nghĩa của đối chứng.

**Bài 9 – Nhật ký khôi phục.** Một kỹ sư đã rollback xong, nói “xong rồi” trên incident channel nhưng không ghi mốc hiệu lực, version hoặc business outcome. Bước còn thiếu?

**Gợi ý:** Ghi change ID, config/version và phạm vi, T_apply/T_effective, baseline và kết quả, guardrails, pending operations, người chịu trách nhiệm và quyết định IC. Không xác nhận recovered chỉ dựa vào thao tác hoàn tất.

**Bài 10 – Phân loại tác dụng.** Giới hạn retry khiến 5xx giảm nhưng số đơn pending vẫn tăng. Đây là khôi phục hoàn toàn chưa?

**Gợi ý:** Chưa. Có thể giảm tải hay đổi cách biểu hiện lỗi nhưng workflow bất đồng bộ vẫn kẹt. Kiểm tra end-to-end completion SLI, queue age, state transitions, DLQ và đối soát trước khi đóng incident.

---

**Ghi nhớ:** **Thay đổi từng yếu tố có kiểm soát** là cách tạo bằng chứng tốt hơn cho chẩn đoán: xác định đúng một biến và phạm vi, dự đoán trước kết quả, có guardrails/rollback, ghi T_effective, đo cả cơ chế lẫn business outcome và thừa nhận những yếu tố gây nhiễu. Khi incident nghiêm trọng, **an toàn người dùng và phục hồi dịch vụ vẫn là ưu tiên**; nhiều thay đổi đồng thời có thể cần thiết, nhưng phải được ghi nhận trung thực. Nhật ký can thiệp chất lượng giúp Incident Command phối hợp quyết định, truyền thông thận trọng, xác nhận khôi phục và cải tiến runbook/postmortem không đổ lỗi.

