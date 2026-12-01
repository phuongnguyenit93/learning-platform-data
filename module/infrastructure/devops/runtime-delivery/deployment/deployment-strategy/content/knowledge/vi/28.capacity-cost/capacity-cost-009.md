# Cân đối thời gian quan sát, mức rủi ro và chi phí vận hành

Một đợt triển khai không kết thúc ngay khi phiên bản mới đã chạy. Nhóm vận hành cần quan sát đủ lâu để phát hiện regression, nhưng mỗi phút giữ rollout ở trạng thái chờ cũng có chi phí: candidate tiếp tục dùng tài nguyên, hai phiên bản có thể cùng tồn tại, người trực phải theo dõi và lịch phát hành tiếp theo bị chậm. Quan sát quá ngắn làm tăng nguy cơ lỗi lan rộng; quan sát quá dài làm tăng chi phí và giảm tốc độ phát hành mà không nhất thiết tạo thêm bằng chứng có giá trị.

Vì vậy, cần cân đối ba yếu tố: **thời gian quan sát**, **mức rủi ro chấp nhận được** và **chi phí vận hành**. Quyết định này phụ thuộc vào mức độ quan trọng của dịch vụ, phạm vi thay đổi, traffic, khả năng rollback, tương thích dữ liệu, chất lượng telemetry và chi phí khi sự cố xảy ra. Không có một observation window cố định phù hợp với mọi release.

Bài học đặt bài toán này trong bốn chiến lược Recreate, Rolling Update, Blue-Green và Canary. Người học sẽ xây dựng mô hình chi phí, ước lượng exposure/blast radius, chọn sample floor và observation window, tính capacity dự phòng, rồi thiết kế quality gate để cân bằng tốc độ phát hành với độ an toàn trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thời gian triển khai, thời gian quan sát và thời gian xác minh sau rollout.
2. Đánh giá rủi ro theo xác suất, tác động, phạm vi exposure và khả năng phát hiện.
3. So sánh downtime, tài nguyên, blast radius và chi phí vận hành của Recreate, Rolling Update, Blue-Green và Canary.
4. Chọn observation window theo traffic, sample count, chu kỳ nghiệp vụ và mức độ nghiêm trọng.
5. Ước lượng chi phí compute, capacity overlap, telemetry, nhân lực, outage và rollback.
6. Tính headroom để xác định batch size hoặc traffic ramp an toàn.
7. Thiết kế quality gate có Pass, Warn, Hold và Fail, tránh promote khi thiếu dữ liệu.
8. Dùng automation và runbook để giảm toil mà vẫn giữ quyết định có thể audit.
9. Điều chỉnh policy theo risk tier và học từ dữ liệu của các release trước.

## 1. Bài toán cân đối ba yếu tố

### 1.1. Thời gian quan sát

Observation window là khoảng thời gian dùng để thu thập bằng chứng sau khi candidate bắt đầu nhận traffic hoặc sau một thay đổi quan trọng. Trong khoảng này, nhóm theo dõi error rate, latency, saturation, dependency health và business invariant để quyết định có tăng traffic, giữ nguyên, dừng hay rollback.

Thời gian quan sát cần đủ để:

- Có số lượng request/task đại diện.
- Bao phủ các hành vi quan trọng như cache warm-up, token refresh, retry hoặc batch job.
- Phát hiện regression chỉ xuất hiện dưới tải hoặc ở một nhóm khách hàng.
- Đánh giá các metric ổn định qua một khoảng thời gian, không chỉ một spike ngắn.
- Xác minh kết quả sau khi thay đổi traffic weight hoặc deployment batch.

Observation window không nhất thiết bắt đầu từ lúc pipeline chạy. Với Canary, có thể bắt đầu khi candidate thực sự nhận traffic hợp lệ; với worker, khi consumer bắt đầu xử lý message đại diện; với Blue-Green, cần quan sát cả trước và sau cutover.

### 1.2. Mức rủi ro

Rủi ro của release không chỉ là xác suất code có bug. Cần xét:

- Xác suất xuất hiện lỗi trong điều kiện production.
- Mức độ ảnh hưởng nếu lỗi xảy ra.
- Bao nhiêu traffic, tenant, region hoặc workflow đang dùng candidate.
- Lỗi được phát hiện nhanh hay chậm.
- Có thể rollback an toàn không, và rollback mất bao lâu.
- Dữ liệu hoặc side effect đã tạo có thể phục hồi/đối soát không.
- Có đủ telemetry để nhận biết lỗi không.

Một lỗi hiếm nhưng gây mất dữ liệu hoặc charge sai tiền có thể có rủi ro cao hơn lỗi latency nhẹ xảy ra thường xuyên. Một candidate chỉ nhận 1% traffic thường có exposure thấp hơn candidate nhận 100%, nhưng nếu 1% đó là toàn bộ giao dịch của một tenant quan trọng thì tác động vẫn có thể nghiêm trọng.

### 1.3. Chi phí vận hành

Chi phí không chỉ là hóa đơn compute. Cần tính:

- Tài nguyên chạy song song trong rollout.
- Capacity dự phòng phải giữ để bảo đảm SLO.
- Phí load balancer, storage, network, queue và observability.
- Nhân lực trực release, theo dõi dashboard và xử lý cảnh báo.
- Chi phí chậm phát hành do thời gian chờ.
- Chi phí outage, giao dịch thất bại, support và reconciliation.
- Chi phí rollback, roll-forward và điều tra sự cố.

Một chiến lược dùng nhiều compute hơn có thể giảm expected outage loss; ngược lại, tiết kiệm compute nhưng làm blast radius lớn có thể tăng tổng chi phí.

### 1.4. Không tối ưu một yếu tố riêng lẻ

```mermaid
flowchart TD
    A[Release candidate] --> B[Ước lượng risk và business impact]
    B --> C[Chọn strategy và traffic exposure]
    C --> D[Đặt sample floor + observation window]
    D --> E[Ước lượng compute, telemetry và on-call cost]
    E --> F[Quality gate]
    F -->|Pass| G[Tăng traffic / tiếp tục batch]
    F -->|Warn hoặc thiếu dữ liệu| H[Hold, quan sát hoặc điều tra]
    F -->|Fail / critical event| I[Containment / rollback]
    G --> J[Đo lại risk và cost ở stage tiếp theo]
    J --> D
```

## 2. So sánh bốn chiến lược theo downtime, tài nguyên và rủi ro

### 2.1. Bảng so sánh tổng quan

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Cách chuyển đổi | Dừng bản cũ rồi chạy bản mới | Thay từng Pod/VM/batch | Chạy hai môi trường, sau đó cutover | Tăng dần traffic tới candidate |
| Downtime | Có thể có downtime trong khoảng chuyển đổi | Thường thấp nếu còn đủ capacity và readiness tốt | Có thể gần như không downtime nếu cutover/routing tốt | Thường thấp vì chỉ một phần traffic chuyển trước |
| Tài nguyên bổ sung | Thấp, thường không cần chạy song song lâu | Thấp đến vừa, phụ thuộc surge/batch | Cao, thường cần hai pool cùng tồn tại | Vừa, cần candidate capacity và observability |
| Exposure ban đầu | Thường gần 100% sau khi thay | Tăng theo số batch đã cập nhật | Có thể chuyển phần lớn hoặc toàn bộ tại cutover | Nhỏ theo traffic weight/cohort ban đầu |
| Blast radius khi lỗi | Có thể ảnh hưởng toàn dịch vụ | Giới hạn theo số instance đã cập nhật, nhưng shared dependency vẫn có thể bị ảnh hưởng | Cutover có thể ảnh hưởng rộng; rollback nhanh nếu pool cũ còn tốt | Thường nhỏ lúc đầu, tăng theo từng stage |
| Rollback | Cần triển khai lại bản cũ; downtime có thể xuất hiện | Roll back batch hoặc toàn bộ; cần quản lý version overlap | Chuyển routing về pool cũ nếu còn tương thích | Giảm weight về 0 hoặc về Stable |
| Độ phức tạp vận hành | Thấp hơn | Trung bình | Cao hơn do hai môi trường và routing | Cao do phân đoạn traffic, gate và phân tích metrics |
| Khi phù hợp | Dịch vụ ít critical, có maintenance window | Workload stateless, capacity đủ, muốn cập nhật liên tục | Release rủi ro cao cần cutover/rollback nhanh và đủ tài nguyên | Dịch vụ critical, thay đổi chưa chắc chắn, cần kiểm chứng trên traffic thật |

Đây là xu hướng điển hình, không phải cam kết của mọi nền tảng. Recreate có thể tránh downtime nếu có nhiều replica hoặc traffic chuyển sang pool khác; Rolling Update có thể gây gián đoạn nếu capacity thiếu; Blue-Green cần schema tương thích; Canary chỉ giảm rủi ro khi routing và metrics phân biệt candidate chính xác.

### 2.2. Recreate: tiết kiệm tài nguyên, exposure lớn

Recreate dừng workload cũ trước khi đưa workload mới vào phục vụ. Ưu điểm là không cần duy trì hai phiên bản lâu, dễ hiểu và có thể phù hợp với workload có maintenance window. Đổi lại, nếu không có pool dự phòng hoặc cơ chế chuyển traffic, dịch vụ có thể ngừng trong lúc cập nhật.

Chi phí chính:

- Compute overlap thường thấp.
- Chi phí downtime có thể cao nếu dịch vụ có traffic hoặc giao dịch quan trọng.
- Rollback cần khởi động lại bản cũ và xác minh health.
- Thời gian dừng có thể kéo dài nếu startup, migration hoặc warm-up chậm.

Chọn Recreate khi release ít rủi ro, dịch vụ chấp nhận downtime có kế hoạch, hoặc workload không hỗ trợ chạy đồng thời hai version. Với database/stateful service, cần kiểm tra migration và backup trước khi dừng bản cũ.

### 2.3. Rolling Update: cân bằng capacity và tốc độ

Rolling Update thay từng phần workload. Các instance cũ tiếp tục phục vụ trong khi instance mới được khởi động và kiểm tra. Tài nguyên tăng chủ yếu do `maxSurge`, số VM trong batch hoặc capacity dự phòng.

Chi phí chính:

- Compute overlap tăng trong thời gian rollout.
- Cần headroom để instance còn lại chịu được traffic.
- Có thể phải giữ cả v1/v2 cùng chạy, kéo theo chi phí tương thích API/schema.
- Thời gian rollout phụ thuộc batch size, readiness và termination/drain.

Rolling phù hợp với dịch vụ stateless hoặc đã thiết kế backward/forward compatibility. Nếu batch quá lớn, lợi thế blast radius giảm; nếu batch quá nhỏ, rollout kéo dài và tăng chi phí nhân lực/overlap.

### 2.4. Blue-Green: chi phí tài nguyên cao để đổi lấy khả năng chuyển nhanh

Blue-Green duy trì pool Blue đang phục vụ và pool Green đã được chuẩn bị. Sau khi kiểm tra Green, routing chuyển sang Green. Blue được giữ lại trong một khoảng rollback window.

Chi phí chính:

- Có thể gần gấp đôi compute trong thời gian hai pool cùng tồn tại.
- Có thêm chi phí LB, network, cache warm-up và observability.
- Giữ Blue lâu làm tăng chi phí, nhưng xóa Blue quá sớm làm mất đường rollback nhanh.
- Nếu Green đã ghi dữ liệu theo schema mới, quay lại Blue có thể không an toàn.

Blue-Green phù hợp khi cần cutover nhanh, có capacity đủ và có thể giữ pool cũ sẵn sàng. Cần xác định trước điều kiện kết thúc rollback window và cách xử lý dữ liệu do Green tạo.

### 2.5. Canary: giảm exposure bằng cách trả chi phí cho quan sát

Canary đưa một phần nhỏ traffic tới candidate, quan sát rồi tăng dần. Tài nguyên bổ sung thường thấp hơn Blue-Green nếu chỉ cần một nhóm candidate nhỏ, nhưng chi phí telemetry, routing, phân tích và vận hành cao hơn.

Chi phí chính:

- Compute cho candidate và đôi khi cần thêm capacity để giữ Stable.
- Chi phí metrics/traces/logs phân đoạn theo version/cohort.
- Thời gian chờ giữa các stage và nhân lực đánh giá.
- Chi phí tương thích khi hai version cùng xử lý request/message.

Canary phù hợp khi rủi ro release chưa rõ, cần xác minh trên traffic thật hoặc có thể giới hạn cohort. Canary không bảo đảm an toàn nếu 5% traffic chỉ gồm khách hàng quan trọng, candidate dùng chung database gây ảnh hưởng toàn hệ thống, hoặc metric không đủ mẫu.

## 3. Ước lượng rủi ro và exposure

### 3.1. Risk = xác suất × tác động, nhưng cần thêm exposure

Một mô hình định tính đơn giản:

\[
RiskScore = Likelihood \times Impact
\]

Để so sánh rollout stage, cần xem thêm exposure:

\[
Exposure = TrafficShare \times ObservationDuration
\]

Đây là chỉ số gần đúng để hình dung mức tiếp xúc theo thời gian, không phải xác suất lỗi chính xác. Nếu traffic share tăng từ 5% lên 50%, exposure có thể tăng mạnh dù thời gian quan sát giữ nguyên. Nhưng exposure theo request không phản ánh đầy đủ tác động theo tenant, giao dịch hoặc dependency dùng chung.

### 3.2. Ước lượng expected loss

Có thể dùng mô hình kỳ vọng để so sánh các phương án:

\[
ExpectedLoss = P(Incident) \times ImpactCost
\]

Nếu có nhiều loại sự cố:

\[
ExpectedLoss = \sum_i P(Incident_i) \times ImpactCost_i
\]

Ví dụ minh họa:

- Recreate có xác suất sự cố phát hành 4%, tác động 100 đơn vị chi phí: expected loss = 4.
- Canary có xác suất sự cố 2%, tác động trung bình 30 đơn vị nhờ exposure ban đầu nhỏ: expected loss = 0,6.
- Canary có thêm 1,5 đơn vị chi phí compute/telemetry/on-call.

Trong mô hình đơn giản này, tổng ước lượng của Canary là 2,1, thấp hơn 4 của Recreate. Đây chỉ là ví dụ để hiểu cách so sánh; xác suất và impact cần dựa trên lịch sử release, incident và business context. Không dùng điểm số giả chính xác khi dữ liệu ít.

### 3.3. Phân loại mức độ tác động

| Mức | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Thấp | Lỗi giao diện nội bộ, có workaround, không ảnh hưởng dữ liệu | Có thể dùng Rolling/Recreate với gate gọn |
| Trung bình | Một số API chậm hoặc một nhóm người dùng bị lỗi | Canary/rolling theo route, theo dõi đủ mẫu |
| Cao | Thanh toán, đăng nhập, tạo đơn, dữ liệu dùng chung | Canary/Blue-Green, business invariant và rollback rehearsal |
| Rất cao | Mất dữ liệu, sai số tiền, security boundary hoặc safety impact | Hard stop, approval, test chuyên biệt, containment và recovery plan |

Không chỉ dựa vào số lượng request. Một sự cố hiếm nhưng vi phạm quyền truy cập hoặc làm sai dữ liệu tài chính cần được coi là critical.

### 3.4. Các yếu tố làm tăng release risk

- Thay đổi database schema, event schema hoặc API contract.
- Thay đổi authentication, authorization, encryption hoặc secret handling.
- Thay đổi thuật toán tính tiền, tồn kho, quota hoặc idempotency.
- Thay đổi runtime, base image, network, service mesh hoặc dependency.
- Thay đổi đồng thời nhiều thành phần, khó cô lập nguyên nhân.
- Thiếu test đại diện, telemetry hoặc rollback path.
- Traffic mix không đều theo region/tenant.
- Migration hoặc backfill kéo dài qua nhiều release.

Release chỉ thay copy text thường có risk profile khác với release thay transaction flow. Risk tier cần dựa vào nội dung thay đổi, không chỉ version number.

## 4. Chọn thời gian quan sát

### 4.1. Observation window phải đáp ứng nhiều điều kiện

Một stage chỉ nên được đánh giá khi:

1. Đã qua thời gian tối thiểu để metrics ổn định.
2. Đã đạt số request/message tối thiểu.
3. Đã quan sát các route, region hoặc cohort quan trọng.
4. Telemetry mới và đầy đủ.
5. Không có critical event hoặc business invariant violation.
6. Các metric chính nằm trong ngưỡng trong khoảng thời gian đã định.

Do đó, thời gian quan sát thực tế là giá trị lớn nhất giữa các yêu cầu về thời lượng, sample count và chu kỳ nghiệp vụ:

\[
T_{observe} = \max(T_{minimum}, T_{samples}, T_{business\ cycle})
\]

Nếu một route ít traffic chưa đạt sample floor, cần chờ lâu hơn hoặc dùng synthetic/load test bổ sung. Không tự động promote chỉ vì timer đã hết.

### 4.2. Tính thời gian để đạt sample floor

Giả sử candidate nhận 5% của 200 request/giây tổng traffic. Candidate nhận trung bình 10 request/giây. Để đạt 3.000 request hợp lệ:

\[
T_{samples} = 3000 / 10 = 300\ giây = 5\ phút
\]

Nếu minimum observation là 10 phút, stage cần ít nhất 10 phút. Nếu một route critical chỉ nhận 0,2 request/giây ở mức 5%, cần 15.000 giây (khoảng 4 giờ 10 phút) để có 3.000 request. Khi đó có thể cần tăng cohort phù hợp, dùng synthetic traffic hoặc thiết kế test bổ sung; không nên tăng traffic mù quáng chỉ để đủ mẫu.

### 4.3. Sample count không thay thế độ đại diện

10.000 request từ một route đơn giản không chứng minh route thanh toán an toàn. Sample cần được phân đoạn theo dimension có ý nghĩa:

- Route/method và loại nghiệp vụ.
- Region/availability zone.
- Client version/platform.
- Tenant tier/cohort nếu policy cho phép.
- Request size/workload class.
- Feature flag/config revision.

Tránh metric label có cardinality cao như user ID/order ID. Dùng logs/traces cho chi tiết từng request và metric cho nhóm có cardinality kiểm soát.

### 4.4. Quan sát theo chu kỳ nghiệp vụ

Một số lỗi chỉ xuất hiện khi:

- Cache hết TTL hoặc cache cold.
- Token/session hết hạn.
- Batch job hoặc scheduled task chạy.
- Queue có message cũ được redeliver.
- Người dùng thực hiện refund/cancel/retry.
- Có giờ cao điểm, cuối ngày hoặc đối soát định kỳ.

Nếu stage không bao phủ được chu kỳ cần kiểm tra, ghi rõ giới hạn và dùng test đại diện. Không nên tuyên bố release an toàn cho một luồng chưa hề được kích hoạt.

### 4.5. Cửa sổ ngắn và dài

| Loại cửa sổ | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Ngắn (1–5 phút) | Phát hiện spike nhanh | Nhiễu, sample ít, dễ false alarm |
| Trung bình (5–15 phút) | Cân bằng tốc độ và ổn định cho nhiều API | Có thể bỏ lỡ chu kỳ hiếm |
| Dài (30–60 phút hoặc hơn) | Bao phủ nhiều traffic pattern | Tăng release time và chi phí giữ candidate |
| Theo chu kỳ nghiệp vụ | Bao phủ batch/expiry/settlement | Có thể kéo dài nhiều giờ hoặc ngày |

Các khoảng trên chỉ là ví dụ. Chọn theo traffic và SLO của dịch vụ, không áp dụng cứng cho toàn module.

### 4.6. Nhiều cửa sổ liên tiếp và hysteresis

Để tránh rollout dao động giữa Pass/Fail, có thể yêu cầu warning threshold xuất hiện trong hai hoặc ba cửa sổ liên tiếp trước khi hold. Tuy nhiên, hard threshold hoặc critical business/security event phải dừng ngay, không chờ đủ cửa sổ.

Nếu mỗi phút đánh giá một rolling window 10 phút, các cửa sổ chồng lấn phần lớn dữ liệu. Không xem chúng là các mẫu thống kê độc lập. Dùng consecutive-window rule như cơ chế vận hành để giảm flapping, không diễn giải thành bằng chứng thống kê độc lập.

## 5. Đặt ngưỡng quan sát theo risk tier

### 5.1. Ví dụ risk tier

| Tier | Đặc điểm | Canary/rollout | Quan sát và approval |
| --- | --- | --- | --- |
| Tier 1 — Low | Thay đổi nhỏ, rollback dễ, không có migration nhạy cảm | Rolling batch nhỏ hoặc Recreate có maintenance window | Smoke + metric cơ bản, approval theo quy trình chuẩn |
| Tier 2 — Moderate | Thay đổi logic/API, tác động một phần người dùng | Rolling hoặc Canary 5–10% | Đủ sample/window, so sánh Stable/Candidate |
| Tier 3 — High | Thanh toán, đơn hàng, auth, schema hoặc dependency quan trọng | Canary nhiều stage hoặc Blue-Green | Business invariant, migration compatibility, owner/on-call review |
| Tier 4 — Critical | Data integrity, security boundary, compliance hoặc tác động lớn | Canary giới hạn/Blue-Green có kiểm soát; có thể yêu cầu rollout riêng | Hard stop, approval tăng cường, rollback/containment rehearsal và đối soát |

Risk tier chỉ là một cách chuẩn hóa quyết định. Một dịch vụ có thể có tier khác nhau theo route hoặc change set. Cần ghi lý do phân loại và người chịu trách nhiệm.

### 5.2. Ví dụ stage policy

Với một API tạo đơn hàng ở Tier 3, policy minh họa:

| Stage | Traffic candidate | Observation | Điều kiện trước khi tăng |
| --- | ---: | --- | --- |
| Smoke | 0% user traffic | Test trên target riêng | Startup, contract và business smoke pass |
| Canary 1 | 5% | Ít nhất 10 phút và 2.000 request hợp lệ | 5xx dưới hard limit, p95/p99 trong SLO, không có duplicate order |
| Canary 2 | 10% | Ít nhất 15 phút và 5.000 request | Regression so với Stable trong budget, DB/queue saturation an toàn |
| Expansion | 25–50% | Bao phủ route/region/cohort cần thiết | Không có critical event, đủ sample và business checks pass |
| Full | 100% | Quan sát sau cutover theo policy | SLO và reconciliation ổn định, rollback window được quản lý |

Con số là ví dụ, cần hiệu chỉnh theo request volume và SLO thực tế. Nếu 2.000 request chưa bao phủ một route critical, gate route đó vẫn Hold.

### 5.3. Hard stop, warning và hold

- **Pass:** đủ dữ liệu, mọi điều kiện bắt buộc đạt.
- **Warn:** có regression nhỏ hoặc tín hiệu cần theo dõi nhưng chưa vượt stop threshold.
- **Hold:** sample chưa đủ, telemetry stale hoặc chưa bao phủ chu kỳ nghiệp vụ.
- **Fail:** hard threshold bị vượt, critical event hoặc business invariant sai.
- **Error/Unknown:** evaluator hoặc nguồn dữ liệu không đáng tin.

Không coi Hold/Unknown là Pass. Không tự động rollback chỉ vì thiếu mẫu nếu chưa có dấu hiệu lỗi; thường cần pause tăng traffic và thu thập thêm bằng chứng.

## 6. Mô hình chi phí vận hành

### 6.1. Tổng chi phí của một release

Một mô hình tổng quát:

\[
C_{release} = C_{compute} + C_{network/LB} + C_{storage} + C_{observability} + C_{people} + C_{delay} + C_{incident}
\]

Trong đó:

- `C_compute`: VM/Pod/function chạy song song, surge capacity và warm pool.
- `C_network/LB`: load balancer, data transfer, cross-zone traffic và routing.
- `C_storage`: queue, artifact, log retention, snapshot và backup.
- `C_observability`: metrics, logs, traces, synthetic checks và alerting.
- `C_people`: thời gian chuẩn bị, trực release, điều tra và review.
- `C_delay`: chi phí cơ hội do release chờ lâu hoặc bị chặn lịch.
- `C_incident`: outage, giao dịch lỗi, support, reconciliation và recovery.

Không phải tất cả thành phần đều dễ quy đổi thành tiền. Có thể dùng đơn vị giờ công, compute-hour hoặc risk point để so sánh phương án, miễn là giả định được ghi rõ và không trộn đơn vị thiếu kiểm soát.

### 6.2. Chi phí compute overlap

Ước lượng đơn giản:

\[
C_{compute} = N_{extra} \times HourlyRate \times T_{overlap}
\]

Ví dụ Blue-Green giữ thêm 8 VM, mỗi VM có chi phí giả định 0,20 đơn vị/giờ và overlap 2 giờ:

\[
8 \times 0.20 \times 2 = 3.2\ đơn\ vị
\]

Đây chỉ là phần compute bổ sung, chưa tính LB, network, storage, database capacity hoặc nhân lực. Nếu giữ Blue thêm 24 giờ để bảo đảm rollback window, chi phí overlap tăng tương ứng.

### 6.3. Chi phí nhân lực và release delay

Ví dụ một release cần:

- 2 kỹ sư chuẩn bị 1 giờ.
- 1 người trực quan sát 2 giờ.
- 1 người review sau release 0,5 giờ.

Tổng là 4,5 giờ công. Nếu automation giúp giảm observation toil nhưng vẫn giữ gate tự động và escalation, chi phí người có thể giảm. Tuy nhiên, không nên xóa human review cho release critical chỉ để tiết kiệm giờ công.

`C_delay` có thể gồm thời gian feature chưa tới người dùng, thời gian release train bị chặn và cơ hội kinh doanh bị mất. Không nhất thiết quy đổi mọi thứ thành doanh thu chính xác; có thể dùng chỉ số lead time hoặc số release bị dồn.

### 6.4. Chi phí outage và sự cố

Outage cost có thể gồm:

- Giao dịch thất bại hoặc doanh thu mất.
- SLA/service credit.
- Nhân lực incident response và support.
- Reconciliation, refund, data repair.
- Tác động uy tín và churn.
- Rủi ro pháp lý/bảo mật nếu có dữ liệu bị ảnh hưởng.

Đây thường là thành phần lớn nhất nhưng khó ước lượng. Dùng lịch sử incident và mức độ quan trọng của luồng nghiệp vụ để đặt range, không dùng một con số duy nhất có vẻ chính xác nhưng không có căn cứ.

### 6.5. Chi phí observability

Canary cần phân đoạn theo version/cohort, nên metrics/logs/traces có thể tăng. Kiểm soát chi phí bằng cách:

- Dùng metric có cardinality giới hạn.
- Giữ trace chi tiết cho lỗi/chậm hoặc sample phù hợp.
- Dùng log structured và retention theo tier.
- Giữ dashboard/alert tập trung vào decision metrics.
- Tắt debug logging sau incident.
- Lưu release metadata và link tới trace thay vì copy payload vào nhiều nơi.

Không giảm telemetry tới mức quality gate không còn đáng tin. Một pipeline quan sát rẻ nhưng không phát hiện được lỗi có thể làm tăng expected incident cost.

## 7. Tính capacity và headroom trong rollout

### 7.1. Capacity bị tiêu thụ bởi rollout

Trong Rolling Update, Blue-Green hoặc Canary, workload mới có thể chạy đồng thời với workload cũ. Cần tính:

- CPU, memory và disk của candidate.
- Connection pool và query rate tới database.
- Queue consumer concurrency.
- Network bandwidth và cross-zone transfer.
- Cache warm-up và storage IOPS.
- Autoscaling lag và quota cloud.

Một cluster đủ CPU vẫn có thể quá tải database nếu cả v1 và v2 cùng mở connection pool lớn.

### 7.2. Headroom formula

Đặt:

- `C_total`: capacity tổng có thể sử dụng.
- `C_reserved`: capacity cần giữ cho system/incident reserve.
- `D_peak`: demand dự kiến trong thời gian rollout.
- `u_max`: utilization ceiling đã kiểm chứng.

Điều kiện đơn giản:

\[
C_{available} = C_{total} - C_{reserved}
\]

\[
C_{available} \times u_{max} \ge D_{peak}
\]

Với VM không đồng nhất, tính tổng capacity từng target còn phục vụ. Với dependency dùng chung, kiểm tra từng bottleneck riêng; capacity CPU không bù được database connection đã cạn.

### 7.3. Ví dụ Rolling Update

Một cụm có 10 VM, mỗi VM chịu tải an toàn 100 request/giây. Peak demand dự kiến là 650 request/giây và utilization ceiling là 75%.

Capacity an toàn mỗi VM là 75 request/giây. Cần ít nhất:

\[
\lceil 650 / 75 \rceil = 9\ VM
\]

Theo mô hình này, chỉ rút tối đa 1 VM mỗi batch nếu không có capacity bổ sung. Nếu rút 2 VM, 8 VM còn lại chỉ có capacity mục tiêu 600 request/giây, thấp hơn demand dự kiến. Cần tăng surge capacity, giảm peak rollout window hoặc giảm batch risk.

### 7.4. Ví dụ Blue-Green

Blue hiện dùng 10 VM. Nếu dựng Green 10 VM song song, compute gần gấp đôi trong thời gian warm-up/cutover/rollback window. Có thể tối ưu bằng cách khởi tạo Green nhỏ rồi scale trước cutover, nhưng phải chứng minh Green đủ capacity cho traffic chuyển sang. Chuyển 100% traffic sang Green khi chỉ có 2 VM có thể gây overload dù health check pass.

### 7.5. Ví dụ Canary

Nếu Stable cần 10 VM cho peak traffic, candidate 5% không nhất thiết chỉ cần 0,5 VM. Cần tính minimum replica, startup overhead, cache, connection pool và traffic distribution. Candidate có thể cần ít nhất 1–2 VM để chịu spike hoặc zone failure. Shared dependency vẫn có thể chịu tác động từ candidate dù traffic share thấp.

## 8. Cân bằng thời gian quan sát với chi phí giữ rollout

### 8.1. Chi phí của việc quan sát quá ngắn

- Regression hiếm chưa xuất hiện trong sample.
- p99 không ổn định vì số request ít.
- Batch/queue/cache/expiry chưa chạy.
- Một region hoặc tenant quan trọng chưa được đại diện.
- Rollback chỉ được thực hiện sau khi impact đã lan rộng.

### 8.2. Chi phí của việc quan sát quá dài

- Candidate và Stable cùng tiêu thụ compute.
- Blue pool hoặc rollback capacity bị giữ lâu.
- Engineer/on-call phải theo dõi lâu hơn.
- Release tiếp theo bị trì hoãn.
- Queue/dual-write/schema overlap kéo dài làm tăng độ phức tạp.
- Dashboard noise có thể tạo thêm false alarm.

### 8.3. Dùng risk-based observation

Một cách thiết kế:

1. Xếp release vào risk tier.
2. Xác định critical route, business invariant và failure mode.
3. Đặt sample floor theo traffic và mức lỗi muốn phát hiện.
4. Đặt minimum duration và chu kỳ nghiệp vụ cần bao phủ.
5. Chọn short/long window và hard stop threshold.
6. Ước lượng chi phí overlap và người trực.
7. Chọn strategy/traffic ramp để giới hạn exposure.
8. Review sau release và cập nhật policy bằng dữ liệu thực.

### 8.4. Dùng synthetic test khi traffic thực tế thấp

Synthetic test có thể xác minh luồng critical khi traffic tự nhiên ít, nhưng không thay thế hoàn toàn traffic thật. Synthetic request có thể không đại diện cho dữ liệu lớn, client cũ, tenant đặc biệt hoặc dependency pattern production.

Kết hợp:

- Synthetic smoke cho các luồng quan trọng.
- Load test trong môi trường gần production.
- Canary traffic thật ở cohort phù hợp.
- Business reconciliation/aggregate checks.
- Theo dõi đủ chu kỳ nếu lỗi phụ thuộc thời gian.

Không đưa synthetic traffic vào denominator production nếu điều đó làm sai error rate của người dùng; phân biệt rõ nguồn traffic.

## 9. Tối ưu chi phí mà không giảm mức an toàn

### 9.1. Tối ưu rollout stage

- Dùng batch/canary nhỏ ở giai đoạn đầu, tăng nhanh hơn khi đã có bằng chứng.
- Tách route critical để không bắt toàn bộ service chờ một route ít traffic.
- Dùng readiness/smoke test trước khi mở traffic để rút ngắn thời gian phát hiện lỗi khởi động.
- Dùng automation pause/promote dựa trên policy thay vì yêu cầu người trực đọc mọi dashboard thủ công.
- Chỉ giữ Blue/rollback pool trong khoảng phù hợp với risk và data compatibility.

### 9.2. Tối ưu tài nguyên

- Dùng autoscaling có giới hạn và pre-scale trước peak rollout.
- Giảm batch size nếu dependency là bottleneck thay vì chỉ thêm VM.
- Warm cache theo cách kiểm soát, tránh tạo load spike đồng loạt.
- Giới hạn concurrency candidate.
- Chia region/zone rollout để giữ failure-domain capacity.
- Xóa candidate resources sau khi rollback window kết thúc và evidence đã được lưu.

### 9.3. Tối ưu observability

- Xác định decision metrics tối thiểu trước release.
- Alert theo SLO/burn rate thay vì mọi metric dao động.
- Dùng trace sampling thích hợp, tăng sampling tạm thời khi có incident.
- Đặt retention theo loại dữ liệu và compliance.
- Tránh label có cardinality cao.
- Đảm bảo telemetry freshness; metric thiếu phải thành Hold/Unknown.

### 9.4. Giảm toil của người trực

- Chuẩn bị release dashboard có version, traffic share, sample count và gate status.
- Tự động ghi decision snapshot và timeline.
- Runbook có action/owner rõ ràng.
- Tự động pause khi evaluator không có dữ liệu.
- Dùng approval chỉ ở risk tier cần thiết.
- Review false positive/false negative để sửa threshold có kiểm soát.

Không tự động hóa một policy chưa hiểu rõ. Nếu gate sai, automation chỉ làm sai nhanh và trên phạm vi lớn hơn.

## 10. Quyết định chiến lược theo bối cảnh

### 10.1. Ma trận chọn strategy

| Điều kiện | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Có maintenance window | Phù hợp | Có thể | Có thể | Có thể |
| Không chấp nhận downtime | Chỉ khi có pool/failover khác | Phù hợp nếu capacity đủ | Phù hợp nếu cutover tốt | Phù hợp |
| Capacity rất hạn chế | Thường tiết kiệm nhất | Cần surge/headroom | Khó phù hợp | Candidate nhỏ nhưng vẫn cần minimum capacity |
| Cần rollback nhanh | Có thể chậm | Phụ thuộc batch/version | Tốt nếu pool cũ còn healthy và data-compatible | Tốt nếu chỉ cần giảm candidate weight |
| Release risk cao | Thường không ưu tiên | Có thể nếu batch nhỏ/gate tốt | Tốt khi đủ tài nguyên | Tốt để giới hạn exposure ban đầu |
| Không thể chạy hai version | Có thể phù hợp | Không phù hợp nếu overlap bắt buộc | Không phù hợp | Không phù hợp |
| Cần thử trên traffic thật | Hạn chế | Có thể theo batch | Thường cutover rộng | Rất phù hợp |
| Hệ thống có migration nhạy cảm | Cần downtime/migration plan | Cần expand-contract | Cần Blue/Green cùng đọc schema | Cần producer/consumer compatibility |

### 10.2. Các câu hỏi trước khi chọn

1. Downtime tối đa cho phép là bao nhiêu?
2. Peak demand và capacity còn lại sau khi rút batch là bao nhiêu?
3. Có thể chạy hai version đồng thời không?
4. Candidate có thể nhận traffic theo route/cohort/weight không?
5. Có metric theo version và đủ sample không?
6. Rollback có tương thích schema, queue và side effect không?
7. Chi phí giữ pool cũ/candidate trong bao lâu?
8. Ai trực, ai quyết định pause/rollback và ai approve promote?

### 10.3. Ví dụ lựa chọn

- **API nội bộ ít người dùng, maintenance window rõ:** Recreate có thể là lựa chọn đơn giản nếu downtime chấp nhận được.
- **API stateless nhiều replica, traffic ổn định:** Rolling Update với `maxUnavailable` thấp và readiness tốt giúp cân bằng chi phí/capacity.
- **Dịch vụ thanh toán cần cutover nhanh và rollback nhanh:** Blue-Green có thể phù hợp nếu schema/data tương thích và đủ capacity giữ Blue.
- **Thay đổi thuật toán pricing chưa chắc chắn:** Canary theo route/cohort, sample floor và business invariant giúp giới hạn exposure.
- **Worker queue có message schema mới:** triển khai consumer tương thích trước producer; chọn rolling/canary theo subscription, không chỉ theo tỷ lệ HTTP traffic.

## 11. Ví dụ policy cân bằng thời gian, risk và cost

Một policy minh họa có thể mô tả risk tier và ngưỡng theo stage:

```yaml
releasePolicy:
  service: orders-api
  riskTier: high
  strategy: canary
  artifact:
    immutableDigestRequired: true
  capacity:
    minimumHealthyPercent: 80
    maxCandidateConcurrency: 20
    reserveForFailure: 1
  stages:
    - name: canary-small
      trafficPercent: 5
      observation:
        minDuration: 10m
        minRequests: 2000
        telemetryMaxAge: 2m
      checks:
        - metric: http_5xx_rate
          operator: lte
          threshold: 0.01
        - metric: http_p95_latency_ms
          operator: lte
          threshold: 500
        - metric: duplicate_order_count
          operator: eq
          threshold: 0
      onInsufficientData: HOLD
      onFailure: PAUSE_AND_ROLLBACK
    - name: canary-expand
      trafficPercent: 25
      observation:
        minDuration: 15m
        minRequests: 10000
      checks:
        - metric: dependency_saturation
          operator: lte
          threshold: 0.8
      onInsufficientData: HOLD
      onFailure: PAUSE
  rollbackWindow:
    keepStableCapacity: true
    duration: 30m
  costGuardrails:
    maxExtraComputeHours: 4
    maxManualObservationHours: 2
```

Đây là schema minh họa, không phải cấu hình trực tiếp cho Argo Rollouts, Flagger hoặc cloud provider. Tên metric, đơn vị, operator và precedence cần được định nghĩa trong hệ thống thật. `maxExtraComputeHours` và `maxManualObservationHours` là budget tham khảo, không được dùng để bỏ qua hard safety gate.

### 11.1. Đánh giá policy

Policy này thể hiện một số nguyên tắc:

- Risk tier cao nên bắt đầu với traffic nhỏ và có business invariant.
- Sample floor và duration cùng phải đạt.
- Telemetry stale dẫn tới Hold.
- Giữ Stable capacity trong rollback window tạo chi phí compute có chủ đích.
- Cost guardrail giúp dự báo và cảnh báo chi phí, nhưng không override điều kiện an toàn.

Nếu candidate chưa đủ request sau 10 phút, có thể tiếp tục quan sát nhưng cần kiểm tra cost/time budget. Khi budget gần chạm, người có thẩm quyền quyết định giữ, dùng synthetic test, thay đổi cohort hoặc hoãn release; không tự động promote vì muốn tiết kiệm chi phí.

## 12. Tình huống vận hành

### Tình huống A — Traffic thấp, observation window hết nhưng sample chưa đủ

Canary 5% đã chạy 10 phút nhưng chỉ có 150 request, trong khi policy yêu cầu 2.000. Metrics không có lỗi.

**Cách xử lý:** trạng thái Hold vì sample chưa đủ. Xem xét tăng thời gian, chọn cohort có traffic phù hợp hoặc chạy synthetic test cho luồng critical. Không kết luận error rate thực bằng 0 chỉ từ 150 request.

### Tình huống B — Blue-Green giữ pool cũ quá lâu

Green đã nhận 100% traffic và ổn định 2 giờ, nhưng Blue vẫn chạy nguyên capacity 24 giờ dù rollback window policy chỉ yêu cầu 30 phút.

**Cách xử lý:** xác minh SLO, data compatibility, reconciliation và điều kiện kết thúc rollback window. Nếu đạt, scale down Blue và lưu artifact/config để có thể triển khai lại theo recovery plan. Ghi lại compute cost tránh lãng phí kéo dài.

### Tình huống C — Rolling batch quá lớn gây saturation

Nhóm rút 4/10 VM cùng lúc. 6 VM còn lại nhận traffic tăng, database connection pool và p99 latency vượt ngưỡng.

**Cách xử lý:** dừng batch, khôi phục target healthy nếu có thể, giảm batch và tính lại capacity theo peak demand cùng dependency headroom. Không chỉ tăng CPU cho VM nếu database là bottleneck.

### Tình huống D — Canary 5% nhưng ảnh hưởng toàn hệ thống

Candidate 5% tạo query pattern mới khiến database shared bị lock contention; Stable cũng bắt đầu timeout.

**Cách xử lý:** exposure ở tầng request nhỏ nhưng dependency impact toàn cục. Dừng candidate, kiểm tra DB saturation/lock và rollback hoặc disable query path. Bổ sung dependency guardrail vào gate.

### Tình huống E — Quan sát dài nhưng không tăng thêm độ tin cậy

Release đã có đủ sample, bao phủ peak, SLO và business checks pass trong nhiều cửa sổ; nhóm tiếp tục giữ Canary thêm 8 giờ chỉ vì không có quy định kết thúc.

**Cách xử lý:** định nghĩa promotion/exit criteria trước release. Khi bằng chứng đủ và không còn chu kỳ quan trọng chưa bao phủ, promote theo policy; không chờ tùy ý.

### Tình huống F — Metrics rẻ nhưng không phân biệt version

Dashboard chỉ hiển thị error rate tổng. Stable chiếm 95% traffic và candidate 5%; error của candidate bị che khuất.

**Cách xử lý:** thêm `service.version`/release dimension, candidate-vs-Stable comparison và sample count. Giữ cardinality thấp bằng label version/route/region, không dùng user ID.

### Tình huống G — Cost budget chạm trước khi risk gate pass

Canary đã dùng hết compute overlap budget nhưng route critical vẫn thiếu sample và chưa qua chu kỳ batch.

**Cách xử lý:** Hold và đưa quyết định cho release owner. Có thể hoãn, chọn synthetic/load test, đổi rollout window hoặc phê duyệt budget bổ sung. Không tự promote khi thiếu bằng chứng.

## 13. Runbook quyết định sau mỗi observation window

| Bước | Câu hỏi | Hành động |
| --- | --- | --- |
| 1. Exposure | Candidate đang nhận bao nhiêu traffic/tenant/region? | Xác minh routing thực tế và release version |
| 2. Data quality | Metrics fresh, đủ sample và đúng dimension chưa? | Hold nếu thiếu hoặc sai dữ liệu |
| 3. Reliability | Error, latency, saturation có trong ngưỡng không? | So sánh Stable/Candidate và hard SLO |
| 4. Business | Có duplicate, sai dữ liệu hoặc side effect bất thường không? | Hard stop nếu invariant critical fail |
| 5. Capacity | Còn headroom cho stage kế tiếp không? | Giảm batch/weight hoặc pre-scale |
| 6. Time | Đã bao phủ minimum duration và chu kỳ cần thiết chưa? | Chờ thêm nếu chưa đủ |
| 7. Cost | Compute overlap, telemetry và on-call cost có trong budget không? | Dự báo, ghi nhận và xin quyết định nếu vượt |
| 8. Decision | Pass, Warn, Hold hay Fail? | Promote, giữ, pause hoặc rollback |
| 9. Audit | Ai quyết định và dựa trên bằng chứng nào? | Lưu snapshot, policy version và timestamp |

### 13.1. Khi nào nên promote?

Promote khi sample floor, duration, telemetry freshness, SLO, dependency guardrail và business checks đều đạt; không có critical event; capacity stage kế tiếp đã được xác minh. Ghi rõ release ID, digest, traffic weight và người/automation ra quyết định.

### 13.2. Khi nào nên Hold?

Hold khi thiếu mẫu, traffic chưa đại diện, metrics stale, chưa qua chu kỳ nghiệp vụ hoặc capacity chưa đủ. Giữ nguyên weight hoặc pause rollout, đặt owner và thời điểm đánh giá lại. Hold cần có timeout/escalation để không kéo dài vô hạn.

### 13.3. Khi nào nên rollback?

Rollback/contain khi hard threshold bị vượt, business invariant critical sai, security event xuất hiện hoặc regression có tác động không thể chấp nhận. Kiểm tra schema, queue, side effect và compatibility trước khi chọn rollback code hay roll-forward.

## 14. Checklist cân đối risk, observation và cost

### Trước release

- [ ] Phân loại risk tier theo change set và business impact.
- [ ] Chọn deployment strategy dựa trên downtime, capacity và rollback.
- [ ] Xác định critical routes, tenants, regions và business invariants.
- [ ] Đặt absolute threshold và regression threshold.
- [ ] Đặt sample floor, minimum observation duration và chu kỳ cần bao phủ.
- [ ] Kiểm tra telemetry freshness, version label và query.
- [ ] Tính compute overlap, headroom, LB/network và observability cost.
- [ ] Xác định người trực, approver, owner và escalation.
- [ ] Xác minh rollback/roll-forward, schema và side effect.

### Trong rollout

- [ ] Theo dõi traffic share thực tế, không chỉ weight đã cấu hình.
- [ ] Đánh giá candidate riêng và toàn service.
- [ ] Theo dõi error, p95/p99, saturation, dependency và business checks.
- [ ] Chỉ promote khi sample, time và coverage đều đạt.
- [ ] Hold khi thiếu dữ liệu hoặc telemetry stale.
- [ ] Dừng ngay với critical event/hard threshold.
- [ ] Theo dõi chi phí overlap và thời gian người trực.
- [ ] Ghi lại quyết định và bằng chứng sau mỗi stage.

### Sau rollout

- [ ] Xác minh SLO/business invariant trên toàn traffic.
- [ ] Kết thúc rollback window theo policy; scale down pool dư đúng lúc.
- [ ] Đối soát dữ liệu, queue và side effect.
- [ ] Lưu release cost, observation duration và incident/false alarm.
- [ ] So sánh dự báo với chi phí thực tế.
- [ ] Điều chỉnh policy cho release sau bằng review có kiểm soát.

## 15. Bài tập thực hành

### Bài tập 1 — Tính observation window

Một service nhận 400 request/giây. Canary bắt đầu ở 2% traffic. Policy yêu cầu tối thiểu 4.800 request và observation duration ít nhất 8 phút. Hãy tính thời gian cần để đạt sample floor và chọn observation window.

**Gợi ý:** Candidate nhận trung bình 8 request/giây; 4.800 request cần 600 giây, tức 10 phút. Observation window tối thiểu là 10 phút vì phải thỏa cả sample floor và 8 phút duration. Kiểm tra route/cohort critical có cùng traffic rate hay không.

### Bài tập 2 — So sánh chi phí Blue-Green và Canary

Blue-Green cần giữ thêm 6 VM trong 3 giờ. Mỗi VM tốn 0,25 đơn vị/giờ. Canary cần thêm 2 VM trong 4 giờ, cộng 0,8 đơn vị telemetry/on-call. Tính phần chi phí bổ sung đơn giản của từng phương án và nêu yếu tố chưa được tính.

**Gợi ý:** Blue-Green: `6 × 0,25 × 3 = 4,5` đơn vị compute. Canary: `2 × 0,25 × 4 + 0,8 = 2,8` đơn vị. Chưa tính LB/network, incident risk, opportunity cost, data compatibility và chi phí giữ Stable capacity.

### Bài tập 3 — Chọn strategy theo risk

Một release thay đổi logic tính tiền, traffic lớn, có thể chạy hai version song song nhưng cần rollback nhanh. Hãy chọn giữa Rolling, Blue-Green và Canary; nêu gate, observation window và data checks.

**Gợi ý:** Canary hoặc Blue-Green có thể phù hợp; Canary giới hạn exposure theo stage, Blue-Green giúp cutover/rollback nhanh nếu schema tương thích. Cần idempotency, payment amount invariant, đối soát, absolute/regression threshold, sample floor và approval phù hợp. Lựa chọn cuối phụ thuộc capacity và khả năng phân đoạn traffic.

### Bài tập 4 — Canary nhỏ nhưng shared dependency bị ảnh hưởng

Candidate chỉ nhận 5% request nhưng làm database CPU tăng 40% và Stable cũng chậm. Giải thích vì sao traffic share không phản ánh toàn bộ blast radius và đề xuất hành động.

**Gợi ý:** Candidate tạo query/lock/connection pressure trên dependency shared. Dừng tăng traffic hoặc đưa weight về 0, theo dõi DB saturation, query count và lock; thêm dependency guardrail và capacity test vào gate.

### Bài tập 5 — Cost budget và thiếu dữ liệu

Observation đã vượt budget 2 giờ, nhưng một route critical chưa đủ sample và batch job chưa chạy. Release owner muốn promote để kịp lịch. Hãy đề xuất quyết định và phương án thay thế.

**Gợi ý:** Hold vì chưa đủ bằng chứng. Có thể hoãn, chạy synthetic/load test có kiểm soát, chọn cohort đại diện hoặc phê duyệt budget bổ sung. Cost budget không override hard safety gate; ghi rõ risk acceptance nếu có ngoại lệ được duyệt.

## Ghi nhớ

- Observation window cần đủ sample, thời lượng, coverage và chu kỳ nghiệp vụ; timer hết không tự động có nghĩa release an toàn.
- Rủi ro phụ thuộc xác suất, tác động, exposure, dependency shared và khả năng phát hiện/rollback.
- Recreate tiết kiệm overlap nhưng có thể gây downtime; Rolling cân bằng capacity; Blue-Green tốn tài nguyên để cutover nhanh; Canary trả chi phí quan sát để giới hạn exposure.
- Tổng chi phí gồm compute, network/LB, storage, observability, nhân lực, release delay và incident impact.
- Tính batch/traffic stage theo peak demand, headroom và bottleneck dependency; CPU dư không bù được database quá tải.
- Candidate ít traffic vẫn có thể ảnh hưởng toàn hệ thống nếu dùng chung database, cache hoặc queue.
- Dùng Pass/Warn/Hold/Fail/Unknown; thiếu sample hoặc telemetry stale phải Hold, không Pass.
- Cost budget giúp kiểm soát vận hành nhưng không được override critical safety gate.
- Kết thúc rollback window và scale down tài nguyên dư khi đã xác minh data compatibility, SLO và reconciliation.
- Dùng lịch sử release để hiệu chỉnh policy; mục tiêu là giảm expected total cost mà vẫn giữ mức rủi ro chấp nhận được.
