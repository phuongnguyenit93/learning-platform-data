# Kiểm chứng phục hồi từ góc nhìn người dùng thay vì chỉ tài nguyên

Một đợt sự cố làm người dùng không thể hoàn tất thanh toán. Sau khi đội trực rollback một bản triển khai, CPU giảm từ 95% xuống 35%, database connection pool trở lại bình thường và dashboard hạ tầng chuyển xanh. IC tuyên bố đã phục hồi. Nhưng khách hàng vẫn thấy một số đơn hàng ở trạng thái “đang xử lý”, trang lịch sử đơn tải rất chậm ở một vùng, và những giao dịch bị timeout trước đó chưa được đối soát. Hệ thống đã **hết quá tải ở một số tài nguyên**, nhưng hành trình của người dùng vẫn chưa trở lại bình thường.

Đây là khoảng cách giữa **resource recovery** và **user recovery**. CPU, memory, connection pool, queue depth hay replica count giúp giải thích tình trạng kỹ thuật. Chúng không tự chứng minh người dùng đã có thể hoàn thành việc họ cần làm. Muốn xác nhận phục hồi, phải kiểm tra **hành trình đầu-cuối, kết quả nghiệp vụ, thời hạn hoàn tất, nhóm người dùng từng bị ảnh hưởng, dữ liệu và những công việc còn tồn**, sau đó duy trì quan sát đủ lâu để phát hiện tái phát.

Bài thuộc chương **Sự cố hiệu năng** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Phân biệt **hạ tầng ổn định, dịch vụ sẵn sàng, request thành công và hành trình nghiệp vụ hoàn tất**.
2. Xây dựng tiêu chí recovery từ **SLI/SLO, logical outcomes, user journey và deadline**, không chỉ từ CPU hoặc HTTP status.
3. Kết hợp **Real User Monitoring (RUM), synthetic probes, canary transactions, logs, traces và business ledger** để xác minh độc lập.
4. Kiểm tra **cohort, region, tenant, client version, payment method và nhóm ít traffic**, tránh aggregate che khuất tác động.
5. Thiết kế **Monitoring window, recovery evidence pack, quyết định Resolved, truyền thông và postmortem** có thể kiểm chứng.

## 1. Phục hồi là gì khi nhìn từ phía người dùng?

Một dịch vụ có thể trả lời HTTP 200 nhưng vẫn không hoàn thành nhu cầu. Ví dụ:

- Trang checkout trả 200 nhưng nút xác nhận không gửi được lệnh.
- API trả 202 Accepted nhưng đơn hàng không bao giờ được worker xử lý.
- Payment API trả thành công nhưng lịch sử đơn chưa cập nhật hoặc webhook chưa tới.
- Trang sản phẩm tải nhanh nhưng hiển thị giá cũ hoặc tồn kho sai.
- Người dùng đăng nhập được nhưng không truy cập được dữ liệu thuộc tenant của họ.
- Một giao dịch đã charge nhưng client nhận timeout và tiếp tục thử lại.

Vì vậy, **phục hồi** cần được định nghĩa theo kết quả mà người dùng mong đợi, trong một thời hạn và theo đúng hợp đồng nghiệp vụ.

### 1.1. Bốn lớp trạng thái

| Lớp | Câu hỏi | Ví dụ bằng chứng | Không đủ để kết luận |
|---|---|---|---|
| **Resource health** | Tài nguyên có còn bão hòa? | CPU, memory, DB pool, locks, queue, network. | CPU giảm hoặc pod Ready. |
| **Service health** | Các endpoint/dependency có đáp ứng hợp đồng? | API success/error, latency, dependency checks. | Một endpoint health trả 200. |
| **User journey health** | Người dùng có hoàn tất tác vụ từ đầu đến cuối? | Login → tìm kiếm → checkout → xác nhận đơn. | Một request trung gian thành công. |
| **Business/data correctness** | Kết quả cuối có đúng, không trùng/mất và được ghi nhận? | Order ledger, payment reconciliation, authorization, inventory. | Response 2xx hoặc không có alert. |

Các lớp này liên quan nhưng **không thay thế nhau**. Resource health có thể phục hồi trước user journey; user journey có thể dùng fallback khi một dependency phụ vẫn degraded; dữ liệu có thể cần đối soát sau khi request path đã ổn.

### 1.2. Định nghĩa “đã phục hồi” trước khi incident xảy ra

Một recovery contract nên trả lời:

1. **Ai là người dùng/đối tượng?** Người dùng cuối, tenant, đối tác API, nhân viên vận hành hay consumer nội bộ?
2. **Họ đang cố hoàn tất việc gì?** Tìm sản phẩm, tạo đơn, thanh toán, truy cập báo cáo, nhận webhook?
3. **Thành công nghĩa là gì?** Một response, một transaction được commit, hay một trạng thái cuối được nhìn thấy?
4. **Trong bao lâu?** Deadline, SLO hoặc thời gian chấp nhận của nghiệp vụ.
5. **Những nhóm nào phải được xác minh?** Region, client version, tenant, payment method, route hoặc mức ưu tiên.
6. **Tính đúng dữ liệu cần chứng minh thế nào?** Không trùng, không mất, không sai quyền, không stale vượt giới hạn.
7. **Cửa sổ ổn định ra sao?** Bao lâu, bao nhiêu mẫu, có cần đi qua một chu kỳ xử lý/refresh/queue?

Không phải dịch vụ nào cũng có một SLO duy nhất. Có thể cần nhiều SLI cho **availability, latency, correctness, freshness và completion**. Các ngưỡng phải theo hợp đồng dịch vụ và impact policy, không tự lấy ví dụ trong bài làm chuẩn production.

## 2. Request success không đồng nghĩa business success

Một request có thể trả 200 trong khi hành trình thất bại ở bước tiếp theo. Ngược lại, một request có thể timeout dù upstream đã hoàn tất tác vụ. Cần định nghĩa rõ **đơn vị được đếm**.

| Đại lượng | Đơn vị | Ví dụ | Bẫy |
|---|---|---|---|
| **HTTP request** | Một request tại một endpoint. | GET /checkout/status trả 200. | Một giao dịch có thể tạo nhiều requests. |
| **Attempt** | Một lần gọi cụ thể, có thể là retry. | Payment call lần 2 sau timeout. | Attempts tăng không có nghĩa logical demand tăng. |
| **Logical operation** | Một nhu cầu nghiệp vụ duy nhất. | Một ý định thanh toán cho đơn O-123. | Không đếm lại thành đơn mới khi retry. |
| **Accepted operation** | Hệ thống đã nhận trách nhiệm xử lý theo contract. | API trả 202 và ghi durable job. | Chưa phải final success. |
| **Completed operation** | Một tác vụ đạt trạng thái cuối được định nghĩa. | Đơn đã xác nhận và payment đã đối soát. | Có thể hoàn tất sau deadline. |
| **On-time success** | Logical operation thành công trước deadline. | Đơn được xác nhận trong 10 giây. | Không tính thành công muộn là on-time. |
| **User-visible success** | Người dùng nhìn thấy và có thể tiếp tục từ kết quả. | Trang lịch sử hiển thị đơn vừa tạo. | Backend commit nhưng UI/cache/webhook chưa đồng bộ. |

### 2.1. Ví dụ: API 202 nhưng queue không xử lý

Một endpoint nhận 1.000 jobs/s và trả 202 cho tất cả. Worker chỉ hoàn tất 700 jobs/s. Nếu không có thay đổi khác ở ranh giới đo, backlog tăng khoảng **300 jobs/s**. HTTP success rate là 100%, nhưng business completion không theo kịp.

### 2.2. Ví dụ: client timeout nhưng giao dịch đã commit

~~~text
1. Client gửi yêu cầu tạo đơn với logical_operation_id = O-123.
2. Server ghi đơn và payment provider đã capture.
3. Response bị mất trên mạng; client thấy timeout.
4. Client thử lại.
5. Nếu hệ thống không idempotent, có nguy cơ tạo đơn/charge trùng.
~~~

Ở đây, response failure phía client không chứng minh business failure. Recovery cần **status inquiry, stable idempotency reference và reconciliation**. Không hướng dẫn người dùng gửi lại một giao dịch có trạng thái chưa xác định.

## 3. Chọn user journey làm đơn vị xác minh

Một user journey gồm các bước người dùng cần hoàn thành, cùng những phụ thuộc và trạng thái chuyển tiếp.

~~~mermaid
flowchart LR
    A["Mở ứng dụng"] --> B["Đăng nhập"]
    B --> C["Tìm sản phẩm"]
    C --> D["Xem chi tiết / giá"]
    D --> E["Tạo checkout"]
    E --> F["Xác nhận payment"]
    F --> G["Đơn được ghi nhận"]
    G --> H["Người dùng nhìn thấy xác nhận"]
~~~

Nếu sự cố chỉ ảnh hưởng recommendation, journey có thể vẫn hoàn tất với nội dung fallback. Nếu sự cố ảnh hưởng payment status hoặc ghi nhận đơn, journey cốt lõi chưa phục hồi dù trang sản phẩm đã nhanh.

### 3.1. Mô tả từng bước và điều kiện hoàn tất

| Bước | Điều kiện người dùng thấy thành công | Telemetry cần có |
|---|---|---|
| **Mở ứng dụng** | Nội dung khởi tạo và session load được. | RUM page/app startup, JS/native errors, synthetic. |
| **Đăng nhập** | Authentication thành công, session/token có hiệu lực. | Auth result, latency, MFA outcome, permission errors. |
| **Tìm kiếm** | Kết quả đúng query và quyền, trong deadline. | Search logical request, result count, p95/p99, zero-result context. |
| **Xem chi tiết** | Dữ liệu đúng version/freshness policy. | Product detail completion, stale age, cache/origin. |
| **Tạo checkout** | Logical order intent được ghi nhận bền vững. | Accepted operation, order reference, idempotency. |
| **Thanh toán** | Payment outcome xác định và đúng. | Provider reference, success/failure/pending, reconciliation. |
| **Ghi đơn** | Order state chuyển hợp lệ. | Business event/ledger, duplicate/missing checks. |
| **Xác nhận** | Người dùng nhìn thấy trạng thái cuối hoặc trạng thái đang xử lý đúng contract. | UI/RUM, read-after-write, notification/webhook delivery. |

### 3.2. Journey có thể có nhánh

Không phải mọi người dùng đều đi qua cùng một bước. Một người có thể dùng guest checkout, người khác có tài khoản; một số payment methods yêu cầu redirect/3DS; một số đơn được xử lý async. Cần chọn **representative journeys** theo các nhánh có rủi ro, không dùng một synthetic path duy nhất để đại diện tất cả.

### 3.3. Hành trình quan trọng hơn availability của một dependency phụ

Một dependency recommendation có thể vẫn lỗi nhưng checkout hoạt động với fallback đã được product duyệt. Nếu user journey và dữ liệu đúng, dịch vụ có thể **phục hồi trong chế độ degraded** theo scope đã định. Trạng thái incident phải ghi rõ feature nào chưa phục hồi, owner và thời hạn khôi phục; không nói tất cả thành phần đã bình thường.

## 4. SLI/SLO từ góc nhìn người dùng

SLI (Service Level Indicator) là chỉ số đo một khía cạnh dịch vụ; SLO (Service Level Objective) là mục tiêu cho SLI trong một cửa sổ. Một SLI tốt cần có **event, good/bad definition, denominator, scope, window và nguồn dữ liệu**.

### 4.1. Availability theo logical outcome

Một cách định nghĩa:

\[
\text{Availability SLI}=
\frac{\text{Eligible logical operations thành công}}
{\text{Eligible logical operations đã kết thúc}}
\]

Nhưng nếu các operations còn pending, denominator này chưa thể hiện đủ impact hiện tại. Cần đo riêng **pending/unknown, deadline misses và accepted backlog**. Không coi một operation chưa có kết quả là thành công chỉ vì chưa ghi failure.

### 4.2. On-time completion

\[
\text{On-time success ratio}=
\frac{\text{Logical operations thành công trước deadline}}
{\text{Logical operations đến hạn trong cohort}}
\]

Định nghĩa này giúp tránh nhầm giao dịch hoàn tất muộn với thành công đúng hạn. Phải xác định **deadline từ thời điểm nào**, ví dụ accepted_at, user action hoặc provider handoff, và cách xử lý cancellations hợp lệ.

### 4.3. Latency SLI

Latency có thể đo theo:

- **User-perceived E2E duration:** từ lúc người dùng bắt đầu thao tác đến khi có kết quả nhìn thấy.
- **Server-side logical operation duration:** toàn bộ xử lý nghiệp vụ, gồm async nếu contract yêu cầu.
- **Request latency:** một endpoint hoặc hop.
- **Queue wait / dependency wait / processing time:** dùng để chẩn đoán.

Không thay E2E latency bằng server response latency nếu response chỉ xác nhận enqueue. Khi đo percentile, phải giữ **cùng cohort, outcome semantics và bucket schema**; không lấy trung bình p95 giữa các pods.

### 4.4. Freshness và correctness

Với dữ liệu hiển thị hoặc đồng bộ:

- **Freshness:** tuổi dữ liệu, độ trễ từ source update đến user-visible state.
- **Correctness:** trạng thái/giá/tồn kho/quyền có khớp source of truth và invariant?
- **Completeness:** mọi logical operation đã accepted có final outcome hoặc trạng thái pending được quản lý?
- **Uniqueness:** không tạo duplicate side effects ngoài policy.

Một trang tải nhanh với dữ liệu sai không phải recovery. Một đơn đã commit nhưng không xuất hiện trong lịch sử người dùng cũng có thể là user journey chưa hoàn tất.

## 5. Xây dựng recovery SLI có denominator rõ ràng

Trước khi dùng một biểu đồ để quyết định Resolved, hãy ghi rõ:

1. **Numerator:** điều kiện thành công cụ thể.
2. **Denominator:** requests, attempts, logical operations hay user sessions?
3. **Eligibility:** operation nào được tính, operation nào bị loại và lý do.
4. **Time window:** rolling 5 phút, cohort theo accepted_at hay cả hai?
5. **Outcome finality:** pending/unknown được xử lý thế nào?
6. **Segmentation:** route, region, tenant, client version, method, priority.
7. **Data source:** RUM, synthetic, server events, ledger hay provider report.
8. **Coverage:** sample rate, missing telemetry và no-traffic.

### 5.1. Ví dụ mẫu số sai

Trong 5 phút:

- 10.000 logical operations mới được accepted.
- 8.000 operations từ cửa sổ trước vừa hoàn tất.
- 9.000 requests HTTP trả 2xx, trong đó có retries và polling.

Chia 8.000 completions cho 10.000 new operations trong cùng 5 phút sẽ cho 80%, nhưng **không phải tỷ lệ hoàn tất của cohort 10.000**. Một phần 8.000 completions thuộc cohort cũ; một phần 10.000 mới còn pending.

Muốn đo cohort, liên kết mỗi logical operation với accepted_at, deadline và final outcome. Nếu chưa đủ thời gian để cohort trưởng thành, báo **provisional/pending** thay vì đưa ra một tỷ lệ final sai.

### 5.2. Pending không được biến mất khỏi báo cáo

Một dashboard chỉ đếm final success/failure có thể loại mọi operation pending. Trong incident, pending tăng nhanh có thể là tác động lớn nhất. Bổ sung:

- Pending count và **oldest pending age**.
- Accepted operations đã vượt deadline nhưng chưa có final state.
- Unknown outcomes cần reconciliation.
- Expired/cancelled theo contract.
- Queue/DLQ và công việc đã defer.

### 5.3. Đừng gộp rejected và failed

Request bị admission control từ chối **trước khi được accepted** khác với logical operation đã nhận nhưng xử lý thất bại. Cả hai đều ảnh hưởng người dùng nhưng có semantics và biện pháp khác nhau. Báo riêng **rejected demand**, accepted pending và final failures.

## 6. Nguồn bằng chứng: RUM, synthetic, server và business data

Không có một nguồn telemetry duy nhất đủ tin cậy trong mọi tình huống. Kết hợp nhiều nguồn độc lập giúp tránh “xanh giả”.

| Nguồn | Đo được gì? | Điểm mạnh | Hạn chế |
|---|---|---|---|
| **RUM (Real User Monitoring)** | Trải nghiệm trình duyệt/app thật: load, interaction, errors, navigation. | Phản ánh thiết bị, mạng và cohort thực. | Sampling, ad blockers, offline, privacy và coverage. |
| **Synthetic probes** | Journey giả lập theo lịch/region/device. | Có thể chạy cả khi ít người dùng; so sánh trước/sau. | Kịch bản hạn chế, credentials/test data, không đại diện toàn traffic. |
| **Server metrics/logs** | Endpoint, worker, queue, retries, errors. | Chi tiết vận hành và volume. | Có thể bỏ sót client/network/UI hoặc outcome sau async. |
| **Distributed traces** | Thời gian và dependency qua các spans. | Khoanh vùng bottleneck, retry và critical path. | Sampling, context propagation, async trace links. |
| **Business ledger/events** | Order/payment/job state và tính đúng. | Nguồn xác minh kết quả nghiệp vụ. | Có thể cập nhật trễ, phân quyền và đối soát. |
| **Provider/partner telemetry** | Status/quota/delivery phía ngoài. | Kiểm tra dependency độc lập. | Không phải source of truth duy nhất cho kết quả người dùng. |
| **Support/customer reports** | Lỗi thực tế, nhóm/thiết bị/luồng cụ thể. | Phát hiện blind spots và tác động hiếm. | Thiên lệch mẫu, báo cáo chậm và mô tả không chuẩn. |

### 6.1. RUM: quan sát hành vi thật

RUM có thể ghi:

- Navigation/page load, largest contentful paint hoặc metric giao diện phù hợp.
- Interaction latency, form submit, client-side exception.
- API call outcomes và thời gian chờ.
- Kết quả của một **business interaction** sau khi UI nhận được final state.
- Region, browser/app version, device class, network type ở mức được phép.

RUM cần **privacy-by-design**: không thu password, payment token, nội dung form nhạy cảm hoặc raw personal identifiers không cần thiết. Dùng pseudonymous/session references có retention và access control phù hợp. Không gắn raw session IDs vào metric labels.

### 6.2. Synthetic: kiểm tra journey chủ động

Synthetic probe có thể chạy:

1. Đăng nhập bằng tài khoản test được quản lý.
2. Mở trang/route quan trọng.
3. Tìm một đối tượng test.
4. Tạo giao dịch sandbox hoặc thực hiện thao tác không gây side effect.
5. Kiểm tra trạng thái cuối ở API/UI/ledger.
6. Dọn test data nếu cần theo policy.

Một probe chỉ kiểm tra GET /healthz sẽ không chứng minh checkout hoàn tất. Synthetic cần **đại diện cho hành trình và quyền truy cập**, nhưng phải an toàn, không tạo đơn/charge thật ngoài kế hoạch.

### 6.3. Server-side traces và logical correlation

Trace cần liên kết:

- User journey/request reference.
- Logical operation ID.
- Attempt ID cho mỗi retry.
- Span của gateway, service, DB, queue, vendor.
- Final outcome và deadline.

Không phải mọi span cần raw user ID. Dùng reference có phân quyền, sampling và retention. Một trace sampled thành công không đủ để chứng minh toàn bộ traffic healthy; cần metric aggregate và coverage.

### 6.4. Business ledger và đối soát

Với thanh toán/đơn hàng, xác minh:

- Mỗi logical order có một trạng thái hợp lệ.
- Payment provider reference khớp order reference.
- Không có charge trùng hoặc giao dịch unknown ngoài ngưỡng đã quản lý.
- Inventory/reservation state đúng theo invariant.
- User-visible history/notification phản ánh kết quả đúng.

Nếu provider có độ trễ cập nhật, phải dùng **reconciliation protocol** và mốc freshness rõ. Không tuyên bố “không có duplicate” chỉ vì chưa có alert duplicate.

## 7. Kiểm tra theo cohort: aggregate có thể che nhóm vẫn lỗi

Một hệ thống có thể đạt 99,9% success tổng trong khi **một region, tenant hoặc client version có tỷ lệ thất bại 40%**. Nếu nhóm đó chiếm 0,1% traffic, aggregate vẫn rất đẹp.

### 7.1. Các chiều phân đoạn nên xem

| Chiều | Ví dụ | Vì sao cần |
|---|---|---|
| **Region/availability zone/POP** | Vùng A phục hồi, vùng B còn DNS/network lỗi. | Routing/failover có thể làm các vùng khác nhau. |
| **Tenant/customer segment** | Tenant enterprise hoặc một nhóm quota riêng. | Fairness và business criticality khác nhau. |
| **Client version/device** | Mobile v5.2 bị lỗi nhưng web đã phục hồi. | Client cache, SDK, feature flags và network stack khác nhau. |
| **Route/operation type** | Checkout thành công nhưng refund hoặc order history còn lỗi. | Endpoint khác nhau có dependency và semantics riêng. |
| **Payment method/provider** | Card hoạt động, bank redirect còn pending. | Provider/quota và callback path khác nhau. |
| **Priority class** | Core transaction tốt, background reports còn backlog. | Degraded mode có thể cố ý trì hoãn một số nhóm. |
| **New vs returning user** | Session cũ còn cache, user mới không đăng nhập được. | Cache/session warm state có thể che lỗi. |
| **Data cohort** | Đơn tạo trong khoảng incident chưa có final status. | Dữ liệu cũ và mới có thể có khác biệt. |

Không cần tạo mọi tổ hợp nhãn trên mọi metric; cardinality có thể bùng nổ. Dùng **các chiều có ý nghĩa nghiệp vụ**, dashboard theo hierarchy, sampled logs/traces có quyền và phân tích cohort trong kho dữ liệu.

### 7.2. So sánh before/during/after theo cùng nhóm

Ví dụ:

| Client cohort | Trước incident | Trong incident | Sau mitigation |
|---|---:|---:|---:|
| Web, region A | 99,95% | 99,2% | 99,94% |
| Mobile v5.2, region A | 99,9% | 72% | 73% |
| Mobile v5.1, region A | 99,9% | 99,4% | 99,9% |
| Web, region B | 99,9% | 98,8% | 99,8% |

Aggregate có thể vượt ngưỡng trong khi **mobile v5.2 chưa hồi phục**. Điều tra cần biết cohort đó có đang tiếp tục phát sinh traffic hay đã bị route đi nơi khác. Nếu không có mẫu, ghi **no-data/insufficient coverage**, không hiển thị 100%.

### 7.3. Chọn nhóm kiểm chứng theo risk

Ưu tiên các nhóm:

1. Từng có impact rõ hoặc vẫn còn alert.
2. Có business criticality cao hoặc rủi ro dữ liệu/bảo mật.
3. Có thay đổi riêng (deploy, client version, region failover, feature flag).
4. Có số mẫu nhỏ nhưng giá trị/ảnh hưởng lớn.
5. Có đường đi khác với synthetic journey mặc định.

Nếu một tenant có ít requests nhưng là khách hàng thiết yếu, **tỷ trọng traffic không quyết định mức ưu tiên duy nhất**. Severity và recovery criteria phải xét giá trị/rủi ro theo impact policy.

## 8. Coverage, sampling và “no data” không phải success

### 8.1. Bốn trạng thái của một tín hiệu

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| **Healthy with sufficient samples** | Có đủ traffic/probes và outcome đạt ngưỡng. | Xanh theo định nghĩa SLI. |
| **Unhealthy** | Có mẫu đủ hoặc bằng chứng cụ thể cho thấy SLI không đạt. | Đỏ/ảnh hưởng, giữ incident scope. |
| **Insufficient samples** | Có dữ liệu nhưng không đủ kết luận thống kê/đại diện. | Vàng/unknown; cần synthetic hoặc chờ cohort. |
| **No data / telemetry unavailable** | Không có mẫu hoặc exporter/collection lỗi. | Unknown/gray, không tự chuyển green. |

### 8.2. Sampling có thể làm mất dấu lỗi hiếm

Nếu RUM chỉ thu 1% sessions, một cohort nhỏ có thể không xuất hiện trong mẫu. Nếu sampling ưu tiên trace thành công, traces lỗi có thể bị thiếu. Cần biết:

- Sampling rate và cách chọn mẫu (head-based/tail-based).
- Có giữ error/slow traces ưu tiên không.
- Có counter aggregate không sampling để đếm total events.
- Collector/agent có mất dữ liệu trong incident không.
- Client ad blockers/offline có làm thiếu RUM không.

Không dùng số traces sampled để tính availability tổng nếu không hiệu chỉnh và hiểu sampling semantics.

### 8.3. Synthetic cũng có blind spots

Một synthetic probe ở một region, một tài khoản test và một payment method không đại diện tất cả user journeys. Cần nhiều probe **theo region/critical route** và kết hợp RUM, server, ledger. Nhưng quá nhiều synthetic transaction cũng có thể tạo tải hoặc side effect; dùng sandbox/test data, rate và cleanup có kiểm soát.

### 8.4. Kiểm tra đường telemetry độc lập

Khi mọi dashboard đều xanh, hỏi:

- Có còn user traffic hoặc synthetic probes thực sự chạy?
- Collector có scrape/ingest bình thường không?
- Alert có bị silence hoặc rule bị sửa trong incident?
- Traffic có bị route sang vùng khác?
- Counter có reset do restart?
- Dashboard đang dùng metric từ cùng service bị lỗi hay có nguồn độc lập?

**Không có alert không đồng nghĩa không có lỗi.** Đặc biệt khi chính telemetry pipeline phụ thuộc vào cùng database/cache/network đang quá tải.

## 9. Monitoring window: bao lâu mới đủ để nói ổn định?

Một snapshot xanh sau rollback chưa đủ. Cần **cửa sổ quan sát có ý nghĩa** với loại traffic và chu kỳ xử lý của dịch vụ.

### 9.1. Các yếu tố quyết định cửa sổ

- **SLO window:** SLI có được đánh giá trong rolling 5 phút, 30 phút, 1 giờ hay theo ngày?
- **Traffic volume:** có đủ requests/transactions đại diện?
- **Business cycle:** có peak, batch, settlement, webhook hoặc expiry theo chu kỳ?
- **Queue drain:** backlog có cần vài phút/giờ để hoàn tất?
- **Cache/refresh TTL:** có phải chờ ít nhất một chu kỳ refresh/expire?
- **Dependency behavior:** provider có quota window hoặc recovery cooldown?
- **Change propagation:** deploy/flag/routing có thời gian lan tới mọi vùng/client?
- **Data reconciliation:** ledger/provider có độ trễ cập nhật?

Không có số phút chung cho mọi dịch vụ. Cửa sổ phải được **định trước theo SLO/runbook** hoặc IC và service owner ghi rõ cơ sở khi sự cố xảy ra.

### 9.2. Cửa sổ liên tục hay nhiều mẫu rời?

Một số SLI dùng rolling window liên tục; một số tác vụ async cần quan sát qua **một chu kỳ xử lý hoàn chỉnh**. Có thể yêu cầu cả:

- Tối thiểu một cửa sổ liên tục đạt SLI.
- Số lượng logical operations tối thiểu hoặc synthetic probes đại diện.
- Một lần chạy batch/refresh/settlement có ý nghĩa.
- Không có cohort critical còn unknown/pending vượt deadline.

Không đợi đủ traffic lớn nếu có bằng chứng chắc chắn về correctness/security risk; cũng không kết luận chỉ vì một synthetic thành công duy nhất.

### 9.3. Khi traffic thấp

Nếu incident xảy ra vào giờ cao điểm nhưng lúc Monitoring traffic giảm:

- Chạy synthetic journey an toàn theo vùng và route.
- Kiểm tra capacity/headroom qua load test hoặc controlled canary đã được duyệt.
- Xem backlog và queue drain, không chỉ traffic mới.
- Chờ một chu kỳ nghiệp vụ đại diện hoặc ghi rõ giới hạn bằng chứng.

Traffic thấp làm p95 ít mẫu và cache/queue có thể đang warm; **không chứng minh hệ thống chịu được peak traffic**. Không tạo load giả trên production nếu chưa có phê duyệt, giới hạn và rollback.

## 10. Tách impact end, recovered decision, public update và close

Các mốc thời gian thường bị gộp làm sai báo cáo:

| Mốc | Định nghĩa |
|---|---|
| **Impact start** | Thời điểm đầu tiên người dùng/SLI bắt đầu bị ảnh hưởng theo evidence. |
| **Detected** | Alert, user report hoặc operator nhận biết sự cố. |
| **Declared** | Incident được chính thức tổ chức theo severity/process. |
| **Mitigation started** | Thay đổi giảm tác động được thực hiện. |
| **Impact end** | Thời điểm cuối cùng có bằng chứng user impact đã kết thúc, theo định nghĩa đã chọn. |
| **Recovered decision** | IC xác nhận các recovery criteria đạt và ghi timestamp/scope. |
| **Public update** | Thông báo được gửi ra ngoài hoặc tới người dùng. |
| **Closed** | Điều phối incident kết thúc, action items được chuyển giao. |

Impact end và recovered decision có thể khác nhau. Ví dụ, last affected operation kết thúc lúc 10:02 nhưng IC chờ thêm cửa sổ ổn định đến 10:20 mới xác nhận. Public update có thể được gửi lúc 10:25. Không tự cộng thời gian truyền thông/hậu kiểm vào downtime nếu user impact đã kết thúc, nhưng cũng không được **đặt impact end sớm hơn evidence**.

### 10.1. Công thức thời gian

\[
\text{Detection delay}=\text{Detected}-\text{Impact start}
\]

\[
\text{Time to mitigation}=\text{Mitigation started}-\text{Detected}
\]

\[
\text{Impact duration}=\text{Impact end}-\text{Impact start}
\]

\[
\text{Time to recovery decision}=\text{Recovered decision}-\text{Impact start}
\]

Các chỉ số này phải dùng cùng timezone và convention. Nếu impact start chỉ ước lượng, ghi rõ **estimated** và nguồn. Không đổi timestamp để đạt MTTR mục tiêu.

## 11. Khi nào chưa được tuyên bố Resolved?

| Dấu hiệu | Vì sao chưa đủ | Việc cần kiểm tra |
|---|---|---|
| CPU, memory, pool đã xanh. | User journey có thể vẫn fail ở một dependency khác. | E2E/RUM/synthetic và business outcomes. |
| HTTP 2xx rate phục hồi. | Có thể là 202, cached response hoặc endpoint trung gian. | Logical operation final state. |
| p95 giảm mạnh. | Có thể requests khó bị từ chối hoặc timeout không vào histogram. | Rejected demand, pending, cohort và deadline. |
| Queue depth về 0. | Có thể công việc bị DLQ/drop hoặc metric không scrape. | Accepted ledger, DLQ, expired, final outcomes. |
| Retry rate về 0. | Client bỏ cuộc, traffic bị route đi hoặc service không nhận request. | Logical demand, coverage và user reports. |
| Synthetic probe pass một lần. | Một route/region/account không đại diện các nhánh khác. | Nhiều journeys/cohorts và RUM. |
| Aggregate success đạt SLO. | Một tenant/region/version có thể vẫn bị ảnh hưởng. | Segment critical và sample counts. |
| Provider báo operational. | Callback/ledger/order state có thể còn pending hoặc sai. | Reconciliation và user-visible status. |
| Feature flag đã bật lại. | Feature có thể vẫn lỗi hoặc tạo overload khi traffic tăng. | Canary, E2E và dependency headroom. |
| Không có alert mới. | Alert bị silence, telemetry thiếu hoặc traffic không có. | Rule state, scrape health, independent probes. |
| User reports giảm. | Người dùng có thể ngừng thử hoặc chưa báo cáo. | RUM, support cohort, synthetic, business events. |
| Chỉ còn backlog “nhỏ”. | Có thể chứa giao dịch quan trọng đã quá deadline. | Age, priority, data owner và SLA. |

**Resolved là quyết định dựa trên evidence**, không phải trạng thái tự động khi một alert hết firing. Nếu còn phần degraded nhưng được chấp nhận theo policy, phải ghi scope, owner, deadline và follow-up rõ ràng.

## 12. Mô hình recovery state và quyết định của IC

Một state model hữu ích:

~~~mermaid
stateDiagram-v2
    [*] --> RESPONDING
    RESPONDING --> MITIGATING: Action được thực hiện
    MITIGATING --> RESPONDING: Tác động tiếp tục / mitigation không đạt
    MITIGATING --> MONITORING: User + data guard bước đầu đạt
    MONITORING --> RESPONDING: Tái phát hoặc cohort mới bị ảnh hưởng
    MONITORING --> RESOLVED: Recovery evidence đủ
    RESOLVED --> RESPONDING: Tái phát / mở lại theo policy
    RESOLVED --> CLOSED: Handoff và action items
    CLOSED --> [*]
~~~

Tên state có thể khác theo tổ chức; điều quan trọng là phân biệt **đang giảm tác động, đang xác minh, đã phục hồi và đã đóng điều phối**.

### 12.1. RESPONDING

- Xác minh impact, declare severity và phân vai.
- Xác định user journeys/cohorts bị ảnh hưởng.
- Thu thập evidence và giả thuyết bottleneck.
- Chọn containment an toàn nếu cần, không chờ RCA hoàn chỉnh.

### 12.2. MITIGATING

- Thực hiện thay đổi đã được phê duyệt.
- Đo user outcomes và resource/dependency signals.
- Xác định tác động phụ: rejected/deferred demand, stale data, backlog.
- Rollback hoặc điều chỉnh nếu guard xấu.

### 12.3. MONITORING

- Các user journeys quan trọng đã cải thiện bước đầu.
- Theo dõi liên tục theo cửa sổ và cohort đại diện.
- Xác minh queue/unknown/data correctness và chu kỳ phụ thuộc.
- Có owner và trigger quay lại RESPONDING.

### 12.4. RESOLVED

IC xác nhận:

- Scope user impact đã kết thúc hoặc phần còn lại có state/owner/follow-up được policy cho phép.
- Core user journeys hoàn tất đúng hạn.
- Cohort từng bị ảnh hưởng có bằng chứng.
- Data correctness/reconciliation đạt guard.
- Dependency và resource headroom ổn định.
- Cửa sổ monitoring/chu kỳ nghiệp vụ đủ đại diện.
- Timestamp, source, approver và residual risk được ghi.

### 12.5. CLOSED

Bridge/incident coordination kết thúc, action items có owner/deadline, communications đã cập nhật và postmortem được lên lịch. **Closed không có nghĩa mọi follow-up đã hoàn tất**, nhưng không được để follow-up mất owner.

## 13. Recovery evidence pack: gom bằng chứng để quyết định

IC không nên hỏi chung chung “dashboard xanh chưa?”. Hãy yêu cầu một evidence pack có **phạm vi, metric definition, time window, cohort, sample count, nguồn và người xác nhận**.

| Nhóm bằng chứng | Nội dung cần có | Owner thường cung cấp |
|---|---|---|
| **User impact** | RUM, synthetic, support reports, journeys/regions/clients từng lỗi. | Product/observability. |
| **Logical outcomes** | Accepted, completed, on-time success, final failure, pending/unknown, rejected. | Application/business owner. |
| **Latency and errors** | E2E p50/p95/p99, deadline misses, client errors, request errors theo route/cohort. | Service/observability. |
| **Dependency path** | Trace spans, DB/vendor/cache/queue health và saturation. | Technical Lead/SMEs. |
| **Data correctness** | Ledger, payment/order reconciliation, duplicates, missing events, freshness. | Data/payment owner. |
| **Backlog** | Oldest age, count/bytes, DLQ, retry/deferred work, drain ETA. | Queue/async owner. |
| **Capacity/headroom** | Resource limits, concurrency, dependency quotas, failover reserve. | SRE/platform/DB. |
| **Coverage** | Samples, sampling rate, probe locations, telemetry availability, no-data cohorts. | Observability owner. |
| **Change history** | Rollbacks, feature flags, routing, config, mitigation actions. | Scribe/Technical Lead. |
| **Decision** | Scope, state, recovered_at, residual risks, approver, next action. | Incident Commander. |

### 13.1. Mẫu recovery evidence record

~~~yaml
incident_id: INC-USER-RECOVERY-042
decision: MONITORING
evaluated_at: '2026-12-01T10:20:00+07:00'
scope:
  journeys:
    - checkout
    - order_confirmation
  regions:
    - region-a
    - region-b
  client_cohorts:
    - web-current
    - mobile-supported
evidence:
  user_e2e:
    source: rum_and_synthetic
    window_minutes: 20
    sample_count: 12400
    status: within_recovery_guard
  logical_outcomes:
    source: business_ledger
    cohort: accepted_during_incident
    pending_over_deadline: 0
    status: verified
  payment_reconciliation:
    source: provider_reference_and_internal_ledger
    unknown_outcomes: 0
    duplicate_suspected: 0
    status: verified
  dependency:
    db_pool_wait: within_guard
    provider_errors: within_guard
  coverage:
    synthetic_regions: 2
    no_data_critical_cohorts: 0
residual:
  degraded_features:
    - recommendation
  owner: product-service-owner
  due_at: '2026-12-01T12:00:00+07:00'
decision_owner: incident_commander
next_review_at: '2026-12-01T10:40:00+07:00'
~~~

Đây là **mẫu minh họa**, không phải schema bắt buộc. Các giá trị within_recovery_guard phải được thay bằng metric/threshold có định nghĩa. Không ghi unknown_outcomes bằng 0 nếu nguồn đối soát chưa đủ coverage hoặc chưa qua ingestion delay.

### 13.2. Cách ghi khi chưa đủ bằng chứng

~~~text
State: MONITORING (provisional)
Đã xác minh:
- Web checkout region A đạt SLO trong cửa sổ 15 phút.
- DB pool wait và payment 5xx về dải nền.

Chưa xác minh:
- Mobile v5.2 region B chưa đủ mẫu.
- 42 accepted operations còn pending, 7 đã vượt deadline.
- Provider ledger ingestion trễ khoảng 10 phút.

Quyết định:
- Chưa Resolved.
- Data owner đối soát 42 operations.
- Mobile owner chạy synthetic an toàn region B.
- IC đánh giá lại lúc 10:40.
~~~

Ghi rõ unknown giúp đội sau tiếp tục đúng chỗ, thay vì một dashboard xanh che mất việc chưa hoàn tất.

## 14. PromQL minh họa cho user recovery

Các metric dưới đây là **tên giả định** để minh họa cách xây dashboard. Trước khi triển khai phải xác minh instrumentation, đơn vị, label, counter semantics và sampling. Không mặc định hệ thống hiện có sẵn các metric này.

### 14.1. Logical operations accepted và final success

~~~promql
# Logical operations mới được chấp nhận:
sum by (service, region, operation_type) (
  rate(logical_operations_accepted_total[5m])
)

# Logical operations final success:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="success"}[5m])
)

# Logical operations final failure:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="failure"}[5m])
)

# Logical operations pending hiện tại:
sum by (service, region, operation_type) (
  logical_operations_pending
)
~~~

Accepted và final outcomes thường thuộc các cohort khác nhau trong cửa sổ ngắn. **Không chia hai rate này rồi gọi là success ratio chính xác** nếu có backlog/cross-window completion. Dùng cohort ledger hoặc SLI đã được định nghĩa.

### 14.2. Deadline misses và pending age

~~~promql
# Số logical operations đã vượt deadline nhưng chưa final:
sum by (service, region, operation_type) (
  logical_operations_overdue_pending
)

# Tuổi lớn nhất của operation pending:
max by (service, region, operation_type) (
  logical_operation_oldest_pending_age_seconds
)

# Tỷ lệ deadline misses trong các logical outcomes có denominator đã thống nhất:
sum by (service, region, operation_type) (
  rate(logical_operations_deadline_missed_total[5m])
)
/
clamp_min(
  sum by (service, region, operation_type) (
    rate(logical_operations_deadline_evaluated_total[5m])
  ),
  0.000001
)
~~~

Gauge pending age và overdue count cần được cập nhật kể cả khi không có request mới. Counter deadline_missed phải định nghĩa **một logical operation chỉ đếm một lần**, không đếm mỗi retry. Nếu denominator 0, kết quả cần hiển thị no-data thay vì 0% misses.

### 14.3. User journey latency theo cohort

~~~promql
histogram_quantile(
  0.95,
  sum by (le, journey, region, client_version) (
    rate(user_journey_duration_seconds_bucket[5m])
  )
)

# Số lượng samples của journey trong cùng cửa sổ:
sum by (journey, region, client_version) (
  increase(user_journey_completed_total[5m])
)
~~~

Histogram này cần ghi đúng **user journey completion**, không chỉ endpoint request. Nếu journey chỉ được instrument ở client và sampling, percentile là thống kê trên sample; hãy hiển thị sample count và RUM coverage. Không lấy trung bình p95 giữa các versions.

### 14.4. Rejected demand và business correctness

~~~promql
# Requests bị từ chối trước acceptance:
sum by (service, region, reason, priority) (
  rate(logical_operations_rejected_total[5m])
)

# Giao dịch đang cần đối soát:
sum by (service, region, outcome_class) (
  business_operations_reconciliation_pending
)

# Duplicate/mismatch được xác nhận bởi business validation:
sum by (service, region, validation_type) (
  rate(business_integrity_violations_total[5m])
)
~~~

Metric correctness phải được instrument theo **sự kiện đã xác nhận**, không tạo false alarm từ nghi ngờ chưa điều tra. Đồng thời, **không có violation event** chỉ có ý nghĩa nếu reconciliation pipeline và telemetry coverage đang hoạt động.

### 14.5. Resource metrics là chẩn đoán, không phải recovery verdict

~~~promql
sum by (service, region) (
  rate(container_cpu_usage_seconds_total[5m])
)

sum by (service, dependency) (
  connection_pool_pending_acquires
)

max by (service, queue) (
  queue_oldest_pending_age_seconds
)
~~~

CPU usage, pool pending và queue age cho biết **điều kiện kỹ thuật**. Chúng là một phần evidence pack, không thay user journey và business ledger.

## 15. SQL phân tích cohort phục hồi theo logical operation

Ví dụ dùng cú pháp PostgreSQL với các bảng giả định:

- logical_operations: operation_id, accepted_at, deadline_at, completed_at, region, client_version, journey, final_status.
- operation_events: operation_id, event_at, event_type, source_reference.

### 15.1. Tính on-time success theo cohort accepted

~~~sql
WITH cohort AS (
    SELECT
        operation_id,
        region,
        client_version,
        journey,
        accepted_at,
        deadline_at,
        completed_at,
        final_status
    FROM logical_operations
    WHERE accepted_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
      AND accepted_at <  TIMESTAMPTZ '2026-12-01 09:15:00+07'
),
classified AS (
    SELECT
        *,
        CASE
          WHEN final_status = 'success'
           AND completed_at <= deadline_at
            THEN 'on_time_success'
          WHEN final_status = 'success'
           AND completed_at > deadline_at
            THEN 'late_success'
          WHEN final_status = 'failure'
            THEN 'final_failure'
          WHEN deadline_at < CURRENT_TIMESTAMP
            THEN 'overdue_pending'
          ELSE 'pending_within_deadline'
        END AS recovery_outcome
    FROM cohort
)
SELECT
    region,
    client_version,
    journey,
    COUNT(*) AS logical_operations,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'on_time_success'
    ) AS on_time_successes,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'late_success'
    ) AS late_successes,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'final_failure'
    ) AS final_failures,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'overdue_pending'
    ) AS overdue_pending,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'pending_within_deadline'
    ) AS pending_within_deadline
FROM classified
GROUP BY region, client_version, journey
ORDER BY region, client_version, journey;
~~~

**Giới hạn diễn giải:**

1. Cohort cần đủ thời gian trưởng thành qua deadline và ingestion delay. Nếu chưa, trạng thái pending là provisional.
2. Nếu một operation có nhiều attempts, bảng logical_operations phải có **một record duy nhất** theo operation_id; không join raw attempts trước khi phân loại.
3. Cancellations hợp lệ và operations không eligible phải được định nghĩa riêng, không tự xóa khỏi denominator.
4. Thời gian phải cùng timezone/convention; completed_at là final business completion, không phải response time của API.
5. Dữ liệu chi tiết cần quyền truy cập; báo cáo dùng aggregate, tránh lộ raw customer/payment identifiers.

### 15.2. Kiểm tra operation accepted nhưng chưa có final outcome

~~~sql
SELECT
    region,
    journey,
    COUNT(*) AS pending_count,
    COUNT(*) FILTER (
      WHERE deadline_at < CURRENT_TIMESTAMP
    ) AS overdue_count,
    MAX(
      EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - accepted_at))
    ) AS oldest_pending_age_seconds
FROM logical_operations
WHERE final_status IN ('pending', 'unknown')
GROUP BY region, journey
ORDER BY overdue_count DESC, oldest_pending_age_seconds DESC;
~~~

Truy vấn cần chạy trên **ledger có tính đầy đủ và trạng thái cập nhật đáng tin**. Nếu bảng chỉ nhận event sau khi worker hoàn tất, nó có thể bỏ sót accepted operations. Cần kiểm tra ingestion delay và durable acceptance record.

### 15.3. Đối chiếu kết quả payment và order

~~~sql
SELECT
    o.region,
    COUNT(*) AS orders_in_cohort,
    COUNT(*) FILTER (
      WHERE p.payment_status = 'confirmed'
        AND o.order_status = 'confirmed'
    ) AS consistent_confirmed,
    COUNT(*) FILTER (
      WHERE p.payment_status = 'confirmed'
        AND o.order_status <> 'confirmed'
    ) AS payment_confirmed_order_not_confirmed,
    COUNT(*) FILTER (
      WHERE p.payment_status IN ('unknown', 'pending')
    ) AS payment_unknown_or_pending
FROM orders o
LEFT JOIN payment_ledger p
  ON p.logical_order_id = o.logical_order_id
WHERE o.created_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 09:15:00+07'
GROUP BY o.region;
~~~

Đây là truy vấn khung, cần xử lý trường hợp một order có **nhiều payment attempts/refunds**, nhiều ledger rows, provider reconciliation delay và các trạng thái hợp lệ khác. Không dùng join này nguyên xi nếu chưa chuẩn hóa cardinality và business rules; join nhiều payment rows có thể đếm order trùng.

## 16. Cách đọc latency, percentiles và tail khi xác nhận phục hồi

### 16.1. p50 có thể khỏe trong khi một nhóm user vẫn lỗi

Giả sử 90% journeys hoàn tất trong 300 ms, 8% trong 2 giây và 2% timeout sau 10 giây. p50 đẹp nhưng **2% timeout** có thể đại diện hàng nghìn người dùng mỗi phút. Cần xem:

- p50/p90/p95/p99 cùng error/timeout/deadline misses.
- Histogram và sample counts theo cohort.
- In-flight requests, pending operations và client cancellations.
- User impact ở critical journeys, không chỉ endpoint trung bình.

### 16.2. Percentile không phải average

Không tính p95 tổng bằng cách lấy trung bình p95 của từng region hoặc pod. Cần gộp histogram buckets tương thích rồi tính quantile, hoặc dùng dữ liệu phân phối đủ chính xác. Nếu các histogram có schema khác nhau, phải chuẩn hóa trước.

### 16.3. Timeout censoring và survivor bias

Một request bị timeout có thể không ghi vào histogram completed. Nếu chỉ những requests thành công được tính latency, khi nhiều requests chậm bị drop, p95 có thể **giảm giả**. Ghi timeout/deadline events và đo **time-to-final-outcome** ở logical operation.

### 16.4. Client-side latency khác server latency

Server xử lý 100 ms nhưng người dùng chờ 2 giây vì DNS, TLS, mobile network, JavaScript startup hoặc render. Nếu incident là trải nghiệm web/mobile, chỉ xem server spans là chưa đủ. RUM giúp đo **từ thiết bị người dùng**, synthetic kiểm tra các đường mạng/region đại diện.

### 16.5. Cẩn thận với clock skew

Client clock và server clock có thể lệch. Để đo duration, ưu tiên **monotonic clock** trong cùng process/session hoặc trace timing có semantics rõ. Khi liên kết event giữa các hệ thống, giữ timestamp UTC/offset-aware, event ingestion time và clock uncertainty nếu cần. Không trừ timestamp client/server tùy tiện để kết luận duration.

## 17. Các bẫy tạo cảm giác phục hồi giả

| Dấu hiệu bề ngoài | Vì sao có thể sai | Kiểm chứng bổ sung |
|---|---|---|
| **CPU và memory giảm.** | Traffic bị route đi, bị từ chối hoặc người dùng bỏ cuộc. | Logical demand, rejected requests, RUM và goodput. |
| **HTTP 2xx đạt 99,99%.** | 202 enqueue, health endpoint hoặc cache response không chứng minh final journey. | Business ledger và user-visible completion. |
| **p95 thấp hơn trước.** | Timeout/rejected requests bị loại khỏi histogram. | Deadline misses, errors, pending và in-flight. |
| **Queue depth về 0.** | Job có thể bị drop, chuyển DLQ hoặc metric không scrape. | Accepted ledger, DLQ, expired, completed outcomes. |
| **Retry rate về 0.** | Client không còn thử, traffic giảm hoặc endpoint không nhận requests. | New logical demand, coverage và synthetic. |
| **Provider status xanh.** | Callback, settlement hoặc reconciliation chưa cập nhật. | Provider references và internal ledger. |
| **Một synthetic probe pass.** | Chỉ một route, account, region hoặc payment method. | Probe matrix và RUM theo cohort. |
| **Aggregate SLI đạt mục tiêu.** | Một cohort nhỏ critical còn lỗi. | Segment, sample count và impact policy. |
| **Không có alert.** | Alert bị silence, telemetry down hoặc threshold sai. | Rule state, scrape health, independent probe. |
| **User reports giảm.** | Người dùng ngừng thử, support backlog hoặc report delay. | RUM, logical demand, support trends và business data. |
| **Feature flag đã bật lại.** | Feature chưa nhận traffic đủ hoặc lỗi tái xuất hiện khi peak. | Canary, E2E và dependency headroom. |
| **Resource utilization thấp.** | Service có thể bị network, quota hoặc permission block. | Full journey và external dependency. |
| **Không có duplicate alert.** | Reconciliation chưa chạy hoặc event ingestion trễ. | Coverage, source ledger, pending/unknown count. |
| **Không còn traffic vùng lỗi.** | Routing đã chuyển đi, không phải vùng đó đã khỏe. | Routing state và synthetic probe có kiểm soát. |

### 17.1. Kiểm tra “đã hết người dùng bị ảnh hưởng” bằng evidence

Không phải lúc nào cũng đo được từng người dùng. Có thể kết hợp:

- RUM và client errors theo cohort.
- Synthetic theo vùng/route quan trọng.
- Logical operations accepted và final outcomes.
- Support/customer reports với khoảng thời gian cập nhật.
- Error/latency metrics và routing/traffic distribution.
- Data ledger, reconciliation và pending operations.

Khi không thể chứng minh coverage đầy đủ, ghi **scope đã xác minh và giới hạn chưa xác minh**. Không tự mở rộng kết luận từ một cohort sang toàn bộ user base.

## 18. Tình huống xuyên suốt: tài nguyên xanh nhưng người dùng chưa phục hồi

**Bối cảnh giả định:** Một phiên bản checkout mới làm tăng thời gian xử lý payment. Database và payment provider có lúc quá tải; nhiều clients thấy timeout. Đội rollback, CPU và DB pool trở về dải bình thường. Tuy nhiên một số logical operations đã accepted vẫn pending, mobile v5.2 có lỗi hiển thị trạng thái đơn và một vùng chưa nhận đủ callback.

Các số liệu dưới đây là **case study minh họa**, không phải ngưỡng chung hay dữ liệu production thật.

### 18.1. Trước, trong và sau rollback

| Chỉ số | Baseline | Trong incident | Sau rollback 09:20 | Sau xử lý user/data 10:00 |
|---|---:|---:|---:|---:|
| **New logical checkout operations/s** | 300 | 320 | 300 | 300 |
| **HTTP request success** | 99,9% | 94% | 99,95% | 99,95% |
| **Logical on-time success** | 99,7% | 72% | 83% | 99,6% |
| **Pending/unknown operations** | 12 | 2.400 | 1.850 | 18 (trong deadline) |
| **Mobile v5.2 journey success** | 99,8% | 61% | 61% | 99,4% |
| **Web journey success** | 99,8% | 78% | 99,6% | 99,7% |
| **DB pool pending** | 2 | 0 | 0 | 0 |
| **CPU app** | 48% | 95% | 35% | 42% |
| **Payment reconciliation** | Bình thường | Có unknown outcomes | Đang xử lý | Đạt guard, 18 pending còn trong deadline |
| **Synthetic checkout vùng A** | Pass | Fail | Pass | Pass |
| **Synthetic mobile journey vùng B** | Pass | Fail | Fail | Pass |

**Cách đọc:**

- Sau rollback, DB pool pending về 0, CPU 35% và HTTP success 99,95%. Nhưng **logical on-time success chỉ 83%**, pending/unknown còn 1.850 và mobile v5.2 vẫn có journey success 61%.
- Vì vậy rollback đã giúp **resource/service path** phục hồi bước đầu, nhưng user journey và data outcomes chưa phục hồi.
- Sau khi xử lý callback/pending, sửa client state và kiểm tra reconciliation, cohort mobile và vùng B mới đạt guard; lúc đó mới xem xét Monitoring/Resolved.
- 18 operations pending trong cột cuối còn **trong deadline** theo case; chúng vẫn phải theo dõi, không được tính final success trước khi hoàn tất.

### 18.2. Timeline

| Thời gian (UTC+07:00) | Sự kiện | Bằng chứng/nhận định tại thời điểm đó |
|---|---|---|
| **08:55** | Baseline ổn định. | RUM web/mobile, logical ledger, payment reconciliation và synthetic đều đạt. |
| **09:00** | Rollout checkout version mới cho một cohort. | Change marker; chưa có bằng chứng incident. |
| **09:02** | Client timeout và payment latency tăng. | Impact start ước lượng theo RUM/traces. |
| **09:05** | Alert logical success và payment errors phát. | Detected, on-call xác minh cohort. |
| **09:08** | IC declare SEV2 tạm, mở bridge. | App, payment, mobile, data, communications, scribe được phân vai. |
| **09:12** | Trace chỉ ra payment call chậm và client retry; unknown outcomes bắt đầu tăng. | Có rủi ro dữ liệu, không hướng dẫn người dùng thanh toán lại. |
| **09:16** | Rollback phiên bản checkout được duyệt và thực hiện. | App CPU/DB pool giảm, nhưng pending operations còn. |
| **09:20** | Resource xanh, HTTP success 99,95%; IC giữ RESPONDING/MITIGATING. | Mobile v5.2 và pending ledger chưa đạt. |
| **09:25** | Data owner bắt đầu reconciliation theo stable references; mobile owner tái hiện UI state bug. | Tách workstreams data và client. |
| **09:35** | Một số unknown được xác định; callback vùng B vẫn chậm. | Chưa đủ coverage, không chuyển Monitoring. |
| **09:42** | Fix client state được phát hành qua canary; callback backlog giảm. | Kiểm tra từng cohort, không mở rộng ngay. |
| **09:50** | Web/mobile synthetic pass ở vùng A/B; reconciliation gần hoàn tất. | Candidate Monitoring, pending còn trong deadline được ghi riêng. |
| **09:55** | IC vào MONITORING với cửa sổ 20 phút. | Theo dõi user E2E, logical outcomes, provider callbacks và data. |
| **10:15** | Các cohort đạt SLI, không có unknown quá deadline; 18 pending vẫn trong deadline. | Evidence bước đầu tốt; tiếp tục theo dõi đến cửa sổ đủ điều kiện. |
| **10:15–10:35** | Không tái phát; các pending hoàn tất trong deadline, ledger nhất quán. | Data/payment owner xác nhận. |
| **10:35** | IC xác nhận RESOLVED theo scope đã kiểm chứng. | Recovered decision có evidence và timestamp. |
| **10:40** | Communications Lead cập nhật người dùng. | Public update tách recovered_at. |
| **10:50** | Đóng bridge, action items chuyển giao. | Closed; postmortem tiếp tục. |

### 18.3. Tại sao không Resolved lúc 09:20?

Rollback đã giải quyết một phần **nguyên nhân kỹ thuật** nhưng không tự hoàn thành:

- 1.850 logical operations đang pending/unknown.
- Mobile v5.2 không hiển thị trạng thái đơn đúng.
- Callback vùng B còn trễ.
- Reconciliation chưa chứng minh giao dịch đúng/không trùng.

Nếu IC chỉ nhìn CPU và pool, quyết định Resolved sẽ che **tác động tồn dư**. Cần tiếp tục incident hoặc workstreams liên kết cho đến khi phạm vi user/data được xác minh theo policy.

### 18.4. Tính các mốc thời gian

- Impact start 09:02; detected 09:05 → **detection delay 3 phút**.
- Declare 09:08 → detected đến declare **3 phút**.
- Rollback 09:16; resource cải thiện được quan sát 09:20.
- Monitoring bắt đầu 09:55; Resolved 10:35 → **40 phút**.
- Impact start đến recovered decision: 09:02–10:35 = **93 phút** theo convention case.
- Public update 10:40 và Closed 10:50 là các mốc riêng.

**Resource recovery time** trong ví dụ sớm hơn **user/business recovery time**. Nếu báo cáo MTTR, cần định nghĩa rõ metric nào dùng impact end hay recovered decision; không trộn các mốc.

## 19. Truyền thông khi tài nguyên đã ổn nhưng trải nghiệm còn lỗi

Thông báo cần phân biệt **đã giảm tác động kỹ thuật** với **đã xác nhận toàn bộ hành trình**. Không nói “đã khôi phục” chỉ vì rollback hoàn tất.

### 19.1. Thông báo ban đầu

> **09:10 — Đang điều tra.** Một phần người dùng đang gặp lỗi hoặc chậm khi hoàn tất thanh toán và xem trạng thái đơn hàng. Đội ngũ đang kiểm tra cả quá trình xử lý giao dịch và việc cập nhật kết quả tới ứng dụng. Nếu giao dịch chưa có trạng thái cuối, vui lòng kiểm tra đơn hiện tại trước khi gửi lại yêu cầu. Cập nhật tiếp lúc 09:25.

### 19.2. Thông báo sau rollback

> **09:22 — Đã giảm tác động, đang xác minh.** Chúng tôi đã khôi phục phiên bản xử lý trước đó và các chỉ số tài nguyên chính đã ổn định hơn. Một số giao dịch đã gửi trước thời điểm này vẫn cần được xác minh, đồng thời chúng tôi đang kiểm tra trạng thái hiển thị trên ứng dụng. Chưa có xác nhận phục hồi đầy đủ. Cập nhật tiếp lúc 09:40.

### 19.3. Thông báo Monitoring

> **09:58 — Đang theo dõi phục hồi.** Các hành trình đặt hàng và thanh toán đang hoạt động ổn định hơn trên những nhóm đã kiểm tra. Đội ngũ tiếp tục đối soát giao dịch phát sinh trong thời gian ảnh hưởng và xác minh trạng thái trên các phiên bản ứng dụng liên quan.

### 19.4. Thông báo Resolved

> **10:40 — Đã xác nhận phục hồi.** Các hành trình đặt hàng và thanh toán trong phạm vi ảnh hưởng đã được kiểm tra đầu-cuối và hoạt động ổn định trở lại lúc 10:35. Những giao dịch phát sinh trong thời gian sự cố đã được đối soát theo quy trình. Chúng tôi tiếp tục triển khai các cải tiến để tăng khả năng phát hiện sớm và phục hồi.

Không công bố raw transaction IDs, payment references, user details hoặc nguyên nhân chưa xác nhận. Nếu vẫn còn một cohort chưa kiểm tra, thông báo rõ **phạm vi đã xác minh** và kế hoạch tiếp theo thay vì mở rộng kết luận.

## 20. Postmortem không đổ lỗi: vì sao đội ngũ tưởng đã phục hồi?

Postmortem tốt không dừng ở “dashboard sai” hoặc “on-call kết luận quá sớm”. Cần hiểu **hệ thống đo gì, định nghĩa recovery ra sao, dữ liệu nào bị thiếu, quyết định dựa vào bằng chứng nào và guard nào cần được cải thiện**.

### 20.1. Câu hỏi hậu kiểm

1. **User impact:** journey nào, ai, region/tenant/client version nào bị ảnh hưởng?
2. **Impact timeline:** impact start/end được xác định từ nguồn nào; có cohort bị ảnh hưởng muộn hơn?
3. **Resource vs user:** tại sao resource health được xem là proxy cho user recovery?
4. **SLI definition:** numerator, denominator, eligibility, deadline và pending semantics có rõ không?
5. **Async outcomes:** 202, queue, webhook, callback, payment ledger có được theo dõi tới final state?
6. **Coverage:** RUM/synthetic/traces có thiếu region/client/route hoặc sampling bias?
7. **Correctness:** duplicate/missing/stale/authorization có được kiểm tra bằng source of truth?
8. **Monitoring window:** có đủ sample và chu kỳ nghiệp vụ đại diện không?
9. **Communication:** thông báo có phân biệt mitigation, monitoring và resolved không?
10. **Decision ownership:** ai xác nhận data, technical, business và IC state?
11. **Tooling:** dashboard có no-data/unknown state hay tự coi là xanh?
12. **Prevention:** action items có owner, deadline, acceptance tests và game day?

### 20.2. Viết nguyên nhân theo điều kiện hệ thống

Kết luận yếu:

> “IC đã đóng incident quá sớm vì không kiểm tra dashboard mobile.”

Kết luận hữu ích hơn:

> “Recovery dashboard tổng hợp resource health và HTTP 2xx nhưng không có logical operation outcomes, mobile client journey hoặc trạng thái reconciliation. Sau rollback, CPU và DB pool trở lại nền nên tín hiệu tổng chuyển xanh. Pending payment operations và mobile v5.2 vẫn bị lỗi nhưng không xuất hiện trong recovery gate. Runbook không yêu cầu kiểm tra cohort hoặc xác nhận business ledger trước khi Resolved.”

Cách viết này mô tả **điều kiện khiến quyết định hợp lý tại thời điểm đó nhưng thiếu thông tin**, từ đó có thể sửa hệ thống đo và quy trình.

### 20.3. Action items có nghiệm thu

| Khoảng trống | Hành động | Owner minh họa | Tiêu chí nghiệm thu |
|---|---|---|---|
| Chỉ có resource health. | Recovery dashboard có user journey, logical outcomes và pending. | Observability owner | Game day resource xanh nhưng user journey fail: dashboard không cho Resolved. |
| HTTP 2xx được dùng làm success. | Định nghĩa SLI theo logical completion/on-time outcome. | Service owner | Test 202 Accepted nhưng worker fail: business SLI ghi đúng. |
| Cohort mobile bị che. | RUM/synthetic theo client version và region quan trọng. | Mobile/observability | Inject lỗi một version, alert phát dù aggregate xanh. |
| Payment unknown không có guard. | Ledger reconciliation và overdue-pending alert. | Payment/data owner | Timeout sau charge không được tính fail/success tùy tiện. |
| No-data hiển thị green. | Dashboard phân biệt healthy, unhealthy, insufficient, no-data. | Monitoring owner | Tắt telemetry trong test: trạng thái chuyển unknown. |
| Cửa sổ Monitoring tùy hứng. | Định nghĩa recovery window theo SLO, volume và business cycle. | SRE/service owner | Runbook có tiêu chí duration/sample/coverage rõ. |
| Synthetic chỉ kiểm tra health endpoint. | Thêm journey an toàn cho checkout/order status theo vùng. | Reliability owner | Synthetic phát hiện lỗi callback/UI sau API 200. |
| Public update tuyên bố sớm. | Template tách mitigating, monitoring và resolved. | Communications Lead | Diễn tập có residual impact, thông báo không nói toàn dịch vụ đã khỏe. |
| Không có impact end evidence. | Ghi impact start/end, recovered decision và public update riêng. | Scribe/IC | Timeline audit được, timestamp có source/timezone. |
| Data owner tham gia muộn. | Thêm data/payment sign-off vào recovery evidence pack. | Incident program owner | Case payment unknown không Resolved trước reconciliation. |

Mỗi action item trong hệ thống thật cần **ticket, owner cụ thể, deadline, mức ưu tiên, acceptance test và bằng chứng hoàn thành**. Không đánh dấu hoàn tất khi chỉ thêm biểu đồ mà chưa diễn tập quyết định dựa trên biểu đồ đó.

## 21. Game day: chứng minh user recovery chứ không chỉ resource recovery

### 21.1. Kịch bản diễn tập

| Vòng | Fault injection an toàn | Điều cần chứng minh |
|---|---|---|
| **HTTP 200, UI fail** | Mock API trả 200 nhưng response thiếu field cần thiết cho client. | RUM/synthetic journey phát hiện user-facing failure. |
| **202 accepted, worker stuck** | Sandbox nhận job nhưng không xử lý. | Pending/oldest age và logical SLI không coi 202 là final success. |
| **Payment timeout after commit** | Payment mock commit rồi làm mất response. | Unknown outcome, idempotency và reconciliation không tạo charge trùng. |
| **Mobile cohort regression** | Chỉ client test version gặp lỗi render/state. | Segment alert phát dù aggregate success cao. |
| **Region failover** | Chuyển synthetic traffic sang vùng test có cache/session lạnh. | Region-specific journey và data freshness được kiểm tra. |
| **Telemetry outage** | Dừng collector hoặc làm mất scrape ở sandbox. | No-data hiển thị unknown, không green. |
| **Slow dependency** | Tăng latency một dependency trong môi trường cô lập. | Resource và user E2E khác nhau; recovery gate không chỉ nhìn CPU. |
| **Queue backlog** | Worker throughput thấp hơn arrivals trong test. | Oldest age, accepted pending và drain plan. |
| **Provider callback delay** | Mock callback tới trễ sau payment success. | Ledger và user-visible status được đối soát. |
| **False recovery** | Rollback làm CPU xanh nhưng giữ lỗi UI/async ở một cohort. | IC giữ RESPONDING/MONITORING, không Resolved. |
| **Recovery window** | Phục hồi rồi inject tái phát trong cửa sổ. | State quay lại RESPONDING và cửa sổ được reset theo policy. |
| **Final verification** | Khôi phục tất cả nhánh test. | Evidence pack, communications, postmortem và handoff đầy đủ. |

### 21.2. Trình tự game day

1. **Chọn journey và impact contract:** định nghĩa logical operation, deadline, success/failure/pending và cohort.
2. **Ghi baseline:** resource metrics, RUM, synthetic, business ledger, queue và dependency health.
3. **Inject fault có giới hạn:** một nhánh lỗi mỗi lần để giữ khả năng phân tích.
4. **Quan sát detection:** alert nào phát, nguồn nào phát trước, cohort nào bị bỏ sót?
5. **Declare và phân vai:** IC, Technical Lead, data/payment owner, mobile/web owner, Comms và Scribe.
6. **Mitigate:** thực hiện rollback/feature flag/traffic control theo action card.
7. **Tạo false green có chủ đích:** resource ổn nhưng user/data còn lỗi; xem recovery gate có chặn Resolved.
8. **Monitoring:** xác minh đủ sample, regions, clients, logical outcomes và chu kỳ async.
9. **Resolve:** IC ghi scope, timestamp, source và residual risk.
10. **Postmortem:** chuyển gap thành action items có acceptance test.

### 21.3. Tiêu chí đạt

- Đội phân biệt được **resource, service, user journey và business/data recovery**.
- SLI có numerator/denominator/deadline/pending semantics rõ.
- RUM, synthetic, traces và ledger được dùng đúng mục đích.
- No-data và insufficient sample không bị coi là healthy.
- Cohort/region/client version critical được kiểm tra.
- Payment/order unknown được đối soát trước khi tuyên bố đúng.
- Recovery window có sample và business-cycle coverage.
- IC quyết định Resolved dựa trên evidence pack, Communications dùng đúng state.

Không gây charge thật, mất dữ liệu production, tạo tải lớn hoặc tắt telemetry production khi chưa có phê duyệt, phạm vi cô lập và phương án khôi phục.

## 22. Runbook xác nhận phục hồi từ góc nhìn người dùng

~~~text
1. DEFINE SCOPE
   Impacted journeys, users, regions, tenants, clients, operations.

2. DEFINE SUCCESS
   Logical operation final state, deadline, freshness and correctness.

3. CHECK RESOURCE / SERVICE
   CPU, memory, DB, queue, dependency, endpoint errors and latency.

4. CHECK USER EVIDENCE
   RUM, synthetic journey, client errors, support reports.

5. CHECK BUSINESS OUTCOMES
   Accepted/completed/rejected/pending/unknown and ledger reconciliation.

6. SEGMENT
   Region, client version, route, tenant, payment method, priority.

7. CHECK COVERAGE
   Sample counts, sampling rate, scrape health, no-data and traffic routing.

8. CHECK BACKLOG
   Oldest age, DLQ, deferred jobs, callback/webhook and deadline misses.

9. DECIDE STATE
   RESPONDING / MITIGATING / MONITORING / RESOLVED with IC evidence.

10. MONITOR
    Window, business cycle, cohort owner, recurrence trigger and next update.

11. COMMUNICATE
    State, impacted journey, safe workaround and update time.

12. CLOSE / LEARN
    Impact end, recovered decision, public update, action owners and postmortem.
~~~

### Checklist cho Incident Commander

- [ ] Đã ghi rõ **journey và logical operation** nào bị ảnh hưởng?
- [ ] Định nghĩa success là **final business outcome** hay chỉ request response?
- [ ] Có deadline và cách phân loại **late, pending, unknown, rejected**?
- [ ] Resource/service metrics đã ổn nhưng **RUM/synthetic** có xác nhận trải nghiệm?
- [ ] Đã kiểm tra **mọi region, client version, route, tenant và payment method quan trọng**?
- [ ] Có sample count, sampling rate và telemetry coverage đủ?
- [ ] No-data/insufficient sample được đánh dấu unknown, không green?
- [ ] Async queue, callback, webhook, ledger và reconciliation đã được kiểm tra?
- [ ] Pending/unknown quá deadline có owner và kế hoạch?
- [ ] Có kiểm tra duplicate/missing/stale/authorization và data correctness?
- [ ] Monitoring window dựa trên SLO, traffic, TTL/batch/provider cycle?
- [ ] Nếu traffic thấp, synthetic/canary nào có thể đại diện an toàn?
- [ ] Tác động của feature degraded/rejected/deferred demand có được công khai đúng?
- [ ] Impact end, recovered decision, public update và close được ghi riêng?
- [ ] IC đã có Technical/Data/Business confirmation và evidence source?
- [ ] Communications tránh tuyên bố phục hồi vượt quá scope đã xác minh?
- [ ] Action items có owner, deadline và acceptance test?

## 23. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| **CPU xanh nghĩa là user đã khỏe.** | Hành trình có thể vẫn lỗi ở client, queue, callback hoặc provider. | E2E, logical outcome, ledger. |
| **HTTP 2xx là business success.** | 202 chỉ accepted; 200 có thể là endpoint trung gian. | Final operation state và deadline. |
| **p95 request giảm nghĩa là recovery.** | Timeout/reject bị loại khỏi histogram. | Deadline misses, rejected demand, pending và RUM. |
| **Aggregate SLI đủ đại diện.** | Cohort nhỏ critical bị che. | Segment theo region/client/tenant/route. |
| **Một synthetic probe pass là đủ.** | Một path/account/region không đại diện mọi nhánh. | Probe matrix và RUM. |
| **Không có alert nghĩa là không có lỗi.** | Telemetry có thể down hoặc rule bị silence. | No-data state và independent checks. |
| **Queue depth bằng 0 là hoàn tất.** | Job có thể DLQ/drop hoặc accepted ledger không đầy đủ. | Final business outcomes và reconciliation. |
| **Retry rate về 0 là tốt.** | Người dùng có thể bỏ cuộc hoặc traffic không đến. | Logical demand và coverage. |
| **Provider operational là mọi giao dịch đã xong.** | Callback/settlement/ledger có thể pending. | Reconciliation và user-visible state. |
| **Chờ 5 phút là đủ Monitoring.** | Có thể chưa qua TTL, batch, settlement hoặc đủ sample. | Window dựa business cycle và SLO. |
| **Không còn traffic vùng lỗi là vùng đã phục hồi.** | Routing có thể đã chuyển traffic đi. | Synthetic/route verification và coverage. |
| **Pending chưa quá nhiều nên bỏ qua.** | Một giao dịch quan trọng có thể đã vượt deadline hoặc unknown. | Priority/age/deadline và owner. |
| **Tuyên bố Resolved rồi mới đối soát.** | Có thể che duplicate/missing outcomes. | Data guard trước decision hoặc scope follow-up rõ. |
| **Gộp impact end với public update.** | Truyền thông trễ không phải downtime; impact end phải có evidence. | Timestamp riêng và convention rõ. |
| **Postmortem trách IC kết luận sớm.** | Bỏ qua thiếu SLI, dashboard và recovery contract. | Cải thiện system guard, test và ownership. |

## 24. Bài tập tự kiểm tra và đáp án

### Bài 1 — Resource hay user recovery?

CPU giảm từ 95% xuống 30%, DB pool hết pending. Nhưng RUM checkout success chỉ 80% và 1.000 đơn còn pending. Có thể Resolved không?

**Đáp án:** **Chưa.** Resource recovery mới là một phần. Cần kiểm tra logical outcomes, user journey, pending/unknown, deadline và reconciliation.

### Bài 2 — HTTP 202

API trả 202 cho 10.000 jobs, worker mới hoàn tất 8.000. Có thể báo business availability 100% không?

**Đáp án:** **Không.** 202 chứng minh accepted theo contract, không chứng minh final completion. Cần đo completed/on-time/pending và backlog.

### Bài 3 — Cohort completion

Trong cửa sổ 5 phút có 1.000 new operations và 900 completions, nhưng 300 completions thuộc cohort trước. Có thể nói cohort mới đạt 90% không?

**Đáp án:** **Không.** Cần join completions với đúng logical operation cohort accepted trong 5 phút; 300 completion cũ không thuộc mẫu số mới.

### Bài 4 — Pending qua deadline

Có 500 operations pending, trong đó 40 đã vượt deadline. Recovery gate nên ghi gì?

**Đáp án:** 500 pending, **40 overdue pending**, oldest age và owner/plan; không coi pending là success. Phân loại unknown nếu outcome bên ngoài chưa xác định.

### Bài 5 — Một cohort mobile bị lỗi

Aggregate success 99,95%, nhưng mobile v5.2 success 61% và client version này vẫn nhận traffic. Đã Resolved chưa?

**Đáp án:** **Chưa** nếu cohort nằm trong scope/impact policy. Cần fix/mitigate, xác minh user journey và ghi rõ scope.

### Bài 6 — No data

Dashboard vùng B không có samples sau failover và hiển thị error rate 0%. Có thể coi vùng B khỏe?

**Đáp án:** **Không.** Đó là no-data/unknown. Kiểm tra routing, telemetry và chạy synthetic probe có kiểm soát.

### Bài 7 — Synthetic health check

Một probe GET /healthz trả 200 nhưng checkout payment journey fail. Probe hiện tại chứng minh điều gì?

**Đáp án:** Chỉ chứng minh health endpoint đó trả lời theo contract; không chứng minh checkout. Cần synthetic journey an toàn gồm các bước nghiệp vụ và kiểm tra final state.

### Bài 8 — Provider timeout

Client payment timeout, provider có thể đã capture. Người dùng được khuyên bấm thanh toán lại ngay có đúng không?

**Đáp án:** **Không.** Cần kiểm tra trạng thái bằng stable reference/idempotency và reconciliation, tránh charge trùng.

### Bài 9 — p95 thấp sau rate limit

Rate limit làm p95 của requests được nhận giảm 70%, nhưng 30% logical demand bị từ chối. Có thể báo dịch vụ phục hồi 70%?

**Đáp án:** **Không.** Phải báo accepted/rejected, goodput, deadline và user impact. Đây là mitigation/containment, không phải tỷ lệ recovery suy ra từ p95.

### Bài 10 — Pending và final failure

Một operation accepted, worker chưa hoàn tất, deadline còn 2 phút. Có nên tính final failure?

**Đáp án:** **Không.** Nó là pending trong deadline. Nếu qua deadline mà chưa final, phân loại overdue pending theo SLI, không tự biến thành confirmed failure.

### Bài 11 — Monitoring window

Một cache TTL là 10 phút; sau warm-up dashboard xanh 3 phút. Có đủ để xác minh không tái phát stampede không?

**Đáp án:** **Chưa đủ** để kiểm tra chu kỳ expire 10 phút. Cần qua chu kỳ đại diện hoặc controlled test/synthetic được phê duyệt, đồng thời kiểm tra correctness.

### Bài 12 — Percentile

Region A p95 = 100 ms, region B p95 = 2 giây. Có thể lấy trung bình 1,05 giây để gọi p95 toàn hệ thống?

**Đáp án:** **Không.** Percentile không cộng/trung bình như average. Cần gộp histogram buckets tương thích hoặc dữ liệu phân phối toàn bộ.

### Bài 13 — Sampling

RUM sample 1% và không ghi lỗi mobile v5.2 trong 5 phút. Có thể kết luận không còn lỗi?

**Đáp án:** **Không.** Có thể không có sample hoặc sampling bỏ sót. Xem sample count, sampling policy, client telemetry và synthetic probe.

### Bài 14 — Queue depth bằng 0

Queue chính bằng 0 nhưng DLQ có 2.000 jobs và order ledger có 500 đơn chưa final. Đã phục hồi chưa?

**Đáp án:** **Chưa.** Phải quản lý DLQ và logical outcomes; queue chính rỗng không chứng minh công việc đã hoàn tất.

### Bài 15 — Resource recovery time

CPU trở lại nền lúc 09:20, user journey chỉ phục hồi lúc 10:35. Nên ghi recovered decision lúc nào?

**Đáp án:** Theo evidence user/business recovery và recovery policy, **10:35** trong tình huống. Ghi resource recovery lúc 09:20 riêng, không đánh đồng.

### Bài 16 — Impact duration

Impact start 09:02, recovered decision 10:35. Khoảng thời gian là bao lâu?

**Đáp án:** **93 phút**. Nếu impact end được xác minh sớm hơn, ghi riêng actual impact end và recovered decision theo convention, không chỉnh timestamp tùy tiện.

### Bài 17 — Provider operational

Payment provider báo operational nhưng internal ledger còn 75 unknown outcomes do callback delay. Có thể đóng incident không?

**Đáp án:** **Chưa** nếu các outcomes thuộc scope và chưa được quản lý. Cần reconciliation, owner, deadline và user-visible status.

### Bài 18 — Một probe pass, một region fail

Synthetic checkout pass ở region A nhưng fail ở region B. Aggregate success vẫn đạt SLO. Recovery gate nên xử lý thế nào?

**Đáp án:** Segment theo region, xác định B có thuộc scope/impact policy, tiếp tục xử lý hoặc ghi residual impact rõ. Không dùng aggregate che vùng B.

### Bài 19 — Feature degraded

Checkout ổn nhưng recommendation vẫn tắt theo policy trong 2 giờ tới. Có thể Resolved không?

**Đáp án:** Có thể **theo scope checkout** nếu policy cho phép và residual degraded feature có owner/deadline/communications. Nếu incident definition yêu cầu recommendation phục hồi mới đóng, phải giữ state hoặc follow-up liên kết.

### Bài 20 — Recovery evidence

Nêu tối thiểu năm loại bằng chứng trước khi IC xác nhận Resolved cho incident thanh toán.

**Đáp án mẫu:** (1) RUM/synthetic checkout và order confirmation theo region/client; (2) logical operations on-time/final outcomes; (3) payment-provider/internal-ledger reconciliation, unknown/duplicate; (4) pending queue/oldest age/DLQ; (5) dependency/resource headroom; (6) sample coverage/no-data; (7) monitoring window đủ đại diện; (8) data/business owner và Technical Lead xác nhận, IC ghi scope/timestamp.

## 25. Kết luận

**Phục hồi chỉ có ý nghĩa khi người dùng có thể hoàn tất hành trình cần thiết, trong thời hạn và với kết quả đúng.** CPU, memory, DB pool, queue và replica count là bằng chứng kỹ thuật quan trọng, nhưng chúng không thay logical business outcomes, RUM, synthetic journey, cohort coverage và data reconciliation. Một endpoint trả 2xx có thể chỉ mới nhận việc; một giao dịch timeout có thể đã commit; một dashboard xanh có thể chỉ phản ánh nhóm traffic còn lại.

Muốn xác nhận đúng, hãy định nghĩa **user journey, SLI/SLO, numerator/denominator, deadline, pending semantics, freshness/correctness và monitoring window** trước khi sự cố xảy ra. Trong incident, kết hợp RUM, synthetic, traces, server events và business ledger; phân đoạn theo region, tenant, client version, route và loại giao dịch; phân biệt healthy, unhealthy, insufficient samples và no-data. IC dùng recovery evidence pack để quyết định Monitoring/Resolved, ghi impact end và recovered decision riêng, phối hợp data/business owner và truyền thông đúng phạm vi.

Postmortem không đổ lỗi, runbook và game day cần biến những khoảng trống thành **user-centered SLI, journey probes, reconciliation guards, cohort dashboards, no-data alerts và recovery acceptance tests**. Nhờ vậy, đội ngũ không chỉ làm tài nguyên trở lại bình thường mà còn chứng minh được rằng người dùng đã thực sự được phục vụ trở lại.
