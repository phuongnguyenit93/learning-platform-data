# Xử lý chỉ báo mâu thuẫn hoặc thiếu dữ liệu trong một giai đoạn

## 1. Vì sao progressive delivery cần quy tắc xử lý tín hiệu không rõ ràng?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Với progressive delivery, phiên bản mới được mở rộng dần qua nhiều giai đoạn. Ở mỗi giai đoạn, nhóm vận hành phải quyết định tiếp tục tăng traffic, giữ nguyên mức tiếp xúc để quan sát, hay dừng và rollback.

Quyết định này dựa trên các chỉ báo như tỷ lệ lỗi, latency, throughput, tài nguyên, kết quả nghiệp vụ, database, cache và queue. Tuy nhiên, tín hiệu không phải lúc nào cũng đồng thuận hoặc đầy đủ. Ví dụ:

- HTTP 5xx giảm nhưng tỷ lệ thanh toán thành công cũng giảm.
- CPU và memory ổn định nhưng p99 latency tăng mạnh.
- Dashboard báo không có lỗi vì telemetry bị mất dữ liệu.
- Canary chỉ nhận vài chục request nên chưa đủ mẫu để kết luận.
- Metric tổng hợp tốt, nhưng một tenant hoặc một vùng đang gặp lỗi nghiêm trọng.

Nếu tự động tăng traffic khi gặp tình huống như vậy, nhóm có thể mở rộng một release chưa an toàn. Nếu rollback ngay khi một metric nhiễu, nhóm có thể dừng nhầm một release tốt. Vì vậy, cần một quy trình có thể phân biệt **tín hiệu xấu**, **tín hiệu tốt**, **tín hiệu mâu thuẫn** và **không đủ dữ liệu để kết luận**.

Sau bài học, bạn có thể kiểm tra chất lượng dữ liệu quan sát, phân loại chỉ báo theo mức độ ưu tiên, xử lý metric mâu thuẫn hoặc thiếu mẫu, thiết kế cổng quyết định cho từng giai đoạn và lưu bằng chứng cho quyết định promote, hold hoặc rollback.

## 2. Bốn trạng thái đánh giá tín hiệu

Không ép mọi kết quả về hai trạng thái PASS/FAIL. Với progressive delivery, nên phân loại từng nhóm tín hiệu thành bốn trạng thái:

| Trạng thái | Ý nghĩa | Hành động thông thường |
| --- | --- | --- |
| **Healthy** | Dữ liệu hợp lệ, đủ mẫu và các điều kiện nằm trong ngưỡng | Có thể xem xét promote nếu mọi cổng bắt buộc đều đạt |
| **Unhealthy** | Có bằng chứng đáng tin cậy về vi phạm guardrail hoặc lỗi nghiêm trọng | Dừng tăng traffic; rollback hoặc giảm traffic theo runbook |
| **Inconclusive** | Dữ liệu hợp lệ nhưng chưa đủ mẫu, cửa sổ quan sát hoặc độ tin cậy để kết luận | Giữ nguyên giai đoạn, tiếp tục thu thập dữ liệu có giới hạn |
| **Invalid / Missing** | Dữ liệu không có, stale, sai nhãn, lỗi truy vấn hoặc pipeline telemetry không đáng tin cậy | Không promote; khôi phục quan sát hoặc chuyển sang quyết định vận hành an toàn |

Hai trạng thái cuối không đồng nghĩa với Healthy. **Không có dữ liệu lỗi không có nghĩa là không có lỗi.** Nếu dashboard không nhận được metric, kết quả hiển thị bằng 0 hoặc trống không thể được coi là bằng chứng an toàn.

Một release chỉ được promote khi các guardrail bắt buộc đều Healthy, dữ liệu hợp lệ và đủ mẫu, đồng thời không có tín hiệu Unhealthy chưa được xử lý. Inconclusive hoặc Invalid/Missing phải chặn việc tăng traffic theo mặc định. Ngoại lệ chỉ được chấp nhận khi người có thẩm quyền ghi rõ phạm vi, lý do, thời hạn và biện pháp giảm thiểu theo quy trình của tổ chức.

## 3. Phân loại chỉ báo trước khi đọc dashboard

Không phải metric nào cũng có vai trò giống nhau. Hãy xác định metric đang trả lời câu hỏi gì và mức độ nghiêm trọng nếu nó xấu.

### 3.1. Guardrail và chỉ báo mục tiêu

**Guardrail** là điều kiện bảo vệ hệ thống hoặc người dùng. Ví dụ: tỷ lệ 5xx không vượt ngưỡng, p99 không tăng quá mức cho phép, không có sai lệch số tiền, không tăng dead-letter queue hoặc không vi phạm SLO. Khi guardrail nghiêm trọng bị vi phạm, release cần dừng ngay cả khi các metric khác tốt.

**Chỉ báo mục tiêu** đo lợi ích hoặc hành vi mà release muốn cải thiện, ví dụ tỷ lệ thanh toán thành công, thời gian hoàn tất đơn, tỷ lệ người dùng hoàn thành quy trình hoặc chi phí xử lý trên mỗi giao dịch. Chỉ báo mục tiêu giúp xác định release có đem lại kết quả mong muốn hay không, nhưng không thay thế guardrail an toàn.

### 3.2. Leading và lagging indicators

- **Leading indicators** có thể xuất hiện sớm: startup failure, readiness, restart, CPU throttling, connection pool wait, 5xx, timeout, queue lag.
- **Lagging indicators** thường xuất hiện sau một khoảng trễ: hoàn tiền, chargeback, đơn bị hủy, đối soát sai, lỗi batch, ticket hỗ trợ hoặc churn.

Một Canary có thể có metric hạ tầng tốt trong 5 phút đầu nhưng lỗi nghiệp vụ chỉ xuất hiện khi worker xử lý queue sau 20 phút. Cần chọn cửa sổ quan sát đủ dài để bao phủ chu kỳ nghiệp vụ và độ trễ của dependency.

### 3.3. Chỉ báo trực tiếp và chỉ báo dùng chung

Tách metric của v2 khỏi metric của toàn dịch vụ:

- Metric theo version/release: request, lỗi, latency, restart và kết quả nghiệp vụ của v2.
- Metric theo cohort/tenant/region/route: nhóm người dùng thực sự tiếp xúc với Canary.
- Metric dùng chung: database, cache, queue, payment provider, node, network và quota.
- Metric của v1: phát hiện tác động lan từ v2 sang phiên bản đang phục vụ phần traffic còn lại.

Nếu chỉ nhìn dashboard v2, bạn có thể bỏ sót trường hợp v2 làm database quá tải khiến v1 tăng timeout. Nếu chỉ nhìn tổng dịch vụ, lỗi riêng của nhóm Canary có thể bị phần traffic lớn của v1 che khuất.

## 4. Kiểm tra chất lượng dữ liệu trước khi kết luận

Trước khi diễn giải giá trị metric, xác nhận dữ liệu có đáng tin cậy không. Đây là bước bắt buộc khi một chỉ báo bằng 0 bất thường, đột ngột biến mất hoặc mâu thuẫn với log/trace.

### 4.1. Kiểm tra freshness và khoảng thời gian

- Metric có timestamp mới nhất nằm trong giới hạn độ trễ đã chấp nhận không?
- Dashboard đang dùng đúng cửa sổ thời gian của giai đoạn Canary hiện tại không?
- Query có bị cache, downsample hoặc làm trễ so với dữ liệu gốc không?
- Log, trace và metric có đồng bộ thời gian để đối chiếu không?
- Cửa sổ quan sát đã bao phủ giờ cao điểm, tác vụ nền hoặc chu kỳ nghiệp vụ cần thiết chưa?

Metric stale có thể khiến dashboard trông ổn định dù ứng dụng đã gặp sự cố. Ghi lại timestamp dữ liệu cuối cùng và độ trễ pipeline, không chỉ chụp con số hiện tại.

### 4.2. Kiểm tra denominator và nhãn phân loại

Tỷ lệ lỗi cần có mẫu số đúng. Ví dụ `5xx / tổng request` có thể sai nếu tổng request bị đếm thiếu, retry được tính không nhất quán hoặc metric v2 thiếu label `release`. Kiểm tra:

- Số request thành công + lỗi có gần khớp tổng request được gateway ghi nhận không?
- Tất cả Pod v2 có phát metric với cùng tên và label không?
- Query có vô tình gộp v1 và v2, bỏ một region hoặc bỏ một route không?
- Retry, timeout, canceled request và client disconnect được tính thế nào?
- Traffic thực tế có đúng tỷ lệ hoặc cohort đã cấu hình không?

Nếu tỷ lệ 5xx là 0 nhưng tổng request của v2 cũng bằng 0 trong khi gateway ghi nhận có traffic, nhiều khả năng vấn đề nằm ở telemetry hoặc query. Không được xem đó là Healthy.

### 4.3. Kiểm tra mất mẫu và sampling

Metric có thể bị mất do scrape failure, exporter crash, label mismatch, cardinality vượt giới hạn, remote write lỗi hoặc dashboard query sai. Trace thường được sampling nên không phải lúc nào số trace cũng bằng số request. Log có thể bị sampling hoặc drop khi buffer đầy.

Đối chiếu nhiều nguồn độc lập:

| Nguồn | Cần kiểm tra |
| --- | --- |
| Gateway/load balancer | Tổng request và tỷ lệ route thực tế |
| Application metrics | Request count, error count, latency theo release |
| Pod/container | Restart, readiness, CPU/memory và events |
| Logs/traces | Mẫu lỗi, request ID, route, version và thời điểm |
| Dependency | DB, cache, queue và API ngoài có cùng dấu hiệu không |

Không yêu cầu mọi nguồn có con số tuyệt đối giống nhau vì cách đếm khác nhau. Điều cần xác minh là xu hướng, phạm vi và sự khác biệt có giải thích được.

### 4.4. Kiểm tra cardinality và cohort

Thêm label `user_id` hoặc `order_id` vào metric có thể tạo cardinality quá lớn và làm hỏng pipeline telemetry. Thông thường nên dùng label có miền giá trị giới hạn như `service`, `version`, `route`, `region` hoặc cohort được kiểm soát; dùng trace/log có quyền truy cập phù hợp cho điều tra chi tiết.

Nếu một tenant lớn chiếm phần lớn traffic, metric tổng hợp có thể che lỗi của tenant nhỏ hoặc ngược lại. Chọn cohort đại diện theo rủi ro nghiệp vụ, không chỉ theo tỷ lệ request. Đối với thay đổi có tác động theo loại tài khoản, khu vực hoặc client version, phải theo dõi riêng các nhóm đó.

## 5. Xử lý chỉ báo mâu thuẫn

Khi hai hoặc nhiều metric đưa ra kết luận khác nhau, đừng lấy trung bình cảm tính hoặc chọn metric đẹp nhất. Thực hiện theo thứ tự:

1. Xác minh timestamp, query, denominator, nhãn release và chất lượng dữ liệu.
2. Xác định các metric đang đo cùng phạm vi hay khác cohort/route/version.
3. Phân biệt guardrail với chỉ báo mục tiêu; xác định có metric nào đại diện cho lỗi nghiêm trọng không thể đánh đổi.
4. Tìm mối liên hệ nhân quả qua log, trace, dependency và dữ liệu nghiệp vụ.
5. Giữ nguyên traffic trong khi điều tra nếu chưa có bằng chứng cần rollback ngay; không promote trong trạng thái chưa giải thích được.
6. Ghi giả thuyết, dữ liệu hỗ trợ, dữ liệu phản bác, người phụ trách và thời hạn đánh giá lại.

### 5.1. HTTP 5xx tốt hơn nhưng tỷ lệ thanh toán thành công giảm

Có thể v2 đã bắt lỗi và trả HTTP 200 với trạng thái nghiệp vụ thất bại, hoặc thay đổi luồng thanh toán khiến giao dịch bị từ chối mà không tạo 5xx. Trong trường hợp này, metric nghiệp vụ là guardrail quan trọng. Không promote chỉ vì HTTP 5xx giảm.

Kiểm tra transaction ID, payment provider response, trạng thái đơn, retry và đối soát. Nếu tỷ lệ thành công giảm vượt ngưỡng hoặc có nguy cơ tính phí sai, dừng Canary và xử lý theo runbook.

### 5.2. p50 ổn định nhưng p99 tăng

Median latency có thể che nhóm request chậm. p99 tăng có thể ảnh hưởng một route ít dùng, một vùng xa, tenant lớn hoặc request gọi dependency chậm. So sánh phân vị theo route, region, version và loại giao dịch; xem timeout, queueing, connection pool và trace mẫu.

Nếu p99 vượt SLO hoặc gây timeout nghiêm trọng, xem đó là vi phạm guardrail dù p50 tốt. Nếu p99 dao động do số mẫu nhỏ, phân loại Inconclusive và thu thập thêm dữ liệu trước khi promote.

### 5.3. CPU/memory tốt nhưng database lỗi

Pod v2 có thể nhẹ CPU nhưng tạo query chậm, lock contention hoặc connection storm. CPU ứng dụng tốt không chứng minh database an toàn. Theo dõi DB connection, query latency, lock wait, deadlock, replication lag và lỗi của cả v1 lẫn v2.

Nếu database là dependency dùng chung và đang vượt ngưỡng, giảm/đưa traffic v2 về 0 theo runbook; bảo vệ dịch vụ hiện tại trước khi điều tra tối ưu query.

### 5.4. Tổng thể tốt nhưng một cohort lỗi

Ví dụ 99% request thành công nhưng toàn bộ request từ một phiên bản mobile cũ bị lỗi. Metric tổng hợp vẫn có thể xanh. Tách metric theo `client_version`, tenant, region và route; đánh giá mức độ quan trọng của cohort. Nếu cohort thuộc nhóm được cam kết hỗ trợ, đây là lỗi thật cần dừng hoặc giới hạn release.

### 5.5. Một metric cảnh báo, log không thấy lỗi

Không kết luận metric sai chỉ vì không tìm thấy log. Log có thể bị sampling, drop hoặc thiếu release label. Kiểm tra pipeline log, trace sampling, request ID và định nghĩa metric. Nếu guardrail đáng tin cậy bị vi phạm, xử lý theo mức nghiêm trọng trong khi tiếp tục điều tra nguồn log.

## 6. Xử lý thiếu dữ liệu và cỡ mẫu nhỏ

Canary nhỏ có thể không tạo đủ request để đánh giá tỷ lệ lỗi. Ví dụ 1% traffic của một dịch vụ ít dùng chỉ tạo 12 request trong 10 phút. Không quan sát thấy lỗi trong 12 request không chứng minh tỷ lệ lỗi thực tế bằng 0.

### 6.1. Phân biệt không có lỗi với không có mẫu

Luôn ghi đồng thời:

- Số request được quan sát (denominator).
- Số request lỗi (numerator) theo định nghĩa rõ ràng.
- Tỷ lệ lỗi và khoảng thời gian đo.
- Tỷ lệ traffic thực tế của Canary.
- Số user/tenant hoặc phiên độc lập nếu đó là đơn vị phù hợp.

Ví dụ `0/12 lỗi` khác rất xa `0/120.000 lỗi`. Cả hai có tỷ lệ quan sát là 0%, nhưng độ bất định khác nhau. Không dùng tỷ lệ phần trăm một mình để quyết định.

### 6.2. Đặt minimum sample size trước khi chạy

Xác định trước số request tối thiểu, số giao dịch nghiệp vụ tối thiểu hoặc số cohort độc lập cần quan sát. Ngưỡng phụ thuộc baseline, mức lỗi cần phát hiện, độ biến động, mức độ nghiêm trọng và khả năng chờ. Không có một con số tối thiểu phù hợp cho mọi dịch vụ.

Với tỷ lệ lỗi hiếm, vài chục request thường không đủ để chứng minh an toàn. Nếu cần phát hiện mức tăng nhỏ, có thể phải quan sát hàng nghìn hoặc nhiều hơn tùy baseline và mức tin cậy mong muốn. Nhóm phân tích nên chọn phương pháp thống kê phù hợp và ghi giả định, không tùy tiện chọn mẫu sau khi đã nhìn kết quả.

### 6.3. Dùng khoảng tin cậy và baseline phù hợp

Tỷ lệ lỗi quan sát là ước lượng từ một mẫu. Với mẫu nhỏ, khoảng tin cậy có thể rộng ngay cả khi không quan sát thấy lỗi. Có thể dùng Wilson interval hoặc phương pháp nhị thức phù hợp để biểu diễn độ bất định của tỷ lệ.

Không chỉ so sánh tỷ lệ Canary với một con số baseline chung. Cần so sánh cùng loại route, thời điểm, region, client version và cohort tương đương. Baseline ngày thường không nhất thiết phù hợp với khung giờ cao điểm hoặc ngày có campaign.

Khi dùng kiểm định thống kê tuần tự hoặc liên tục xem dashboard, phải chọn phương pháp có kiểm soát false positive/false negative phù hợp. Tránh liên tục kiểm tra p-value thông thường rồi dừng đúng lúc kết quả có vẻ thuận lợi.

### 6.4. Kéo dài thời gian quan sát có giới hạn

Nếu thiếu mẫu nhưng không có guardrail xấu, có thể giữ nguyên tỷ lệ Canary để thu thập thêm dữ liệu. Trước đó cần xác định thời gian quan sát tối đa, số mẫu tối thiểu cần đạt, điều kiện dừng ngay, thời điểm đánh giá lại, người chịu trách nhiệm và chi phí khi giữ hai phiên bản cùng chạy.

Nếu hết thời hạn mà vẫn không đủ dữ liệu, kết quả vẫn là Inconclusive. Không tự động promote chỉ vì đã hết giờ. Có thể cần tăng có kiểm soát số người tham gia thử nghiệm, chọn cohort đại diện hơn hoặc thực hiện test bổ sung trong staging.

### 6.5. Không tăng traffic chỉ để tạo thêm mẫu nếu rủi ro chưa rõ

Tăng tỷ lệ Canary sẽ làm tăng exposure và có thể tạo thêm side effect. Chỉ tăng để có thêm mẫu khi guardrail an toàn đã đạt, dữ liệu telemetry đáng tin cậy và mức tăng được phê duyệt trong kế hoạch. Nếu đang thiếu dữ liệu do exporter lỗi, tăng traffic không sửa được vấn đề telemetry.

## 7. Quyết định theo từng giai đoạn progressive delivery

Mỗi giai đoạn có mục tiêu và độ tiếp xúc khác nhau. Điều kiện promote phải được định nghĩa trước release; các tỷ lệ dưới đây chỉ là ví dụ.

| Giai đoạn | Mục tiêu | Kiểm tra trước khi đi tiếp | Khi thiếu dữ liệu |
| --- | --- | --- | --- |
| Internal / smoke | Xác nhận ứng dụng khởi động và luồng cơ bản hoạt động | Startup/readiness, auth, smoke test, không có lỗi nghiêm trọng | Giữ trong môi trường thử; sửa telemetry hoặc test trước khi mở traffic thật |
| 1% | Phát hiện lỗi thô với exposure nhỏ | 5xx, crash, latency, nghiệp vụ quan trọng, dependency | Hold ở 1% trong thời hạn đã đặt; không promote chỉ vì chưa thấy lỗi |
| 5% | Thu thập mẫu lớn hơn và quan sát cohort | Tỷ lệ thực tế, đủ request/giao dịch, v1 không bị ảnh hưởng | Giữ 5%; mở rộng cohort có kiểm soát nếu cần thêm mẫu |
| 20% | Xác nhận hành vi ở tải và dữ liệu đa dạng hơn | SLO, p95/p99, DB/cache/queue, metric theo route/tenant | Điều tra sự thiếu mẫu theo cohort; không lấy metric tổng để thay thế |
| 50% | Xác nhận gần mức tải bình thường | Capacity, dependency, nghiệp vụ, lỗi v1/v2 và khả năng rollback | Hold; kiểm tra sự khác biệt do traffic mix và tải thực |
| 100% / hoàn tất | Kết thúc chuyển traffic và xác nhận ổn định | Không còn guardrail vi phạm; tác vụ trễ và dữ liệu đã kiểm tra | Không kết thúc release khi còn metric quan trọng chưa có dữ liệu |

Không phải hệ thống nào cũng cần các mốc 1/5/20/50/100%. Chọn số giai đoạn dựa trên traffic, rủi ro, năng lực routing và khả năng phản ứng. Một release nội bộ có thể dùng cohort; một API có lượng request lớn có thể dùng weighted routing; một nghiệp vụ batch cần chờ ít nhất một chu kỳ xử lý hoàn chỉnh.

## 8. Ma trận quyết định: promote, hold hay rollback

Sử dụng ma trận sau như quy tắc vận hành ban đầu:

| Chất lượng dữ liệu | Guardrail | Chỉ báo mục tiêu | Quyết định |
| --- | --- | --- | --- |
| Hợp lệ, đủ mẫu | Healthy | Tốt hoặc không suy giảm đáng kể | Có thể promote nếu mọi cổng bắt buộc khác đạt |
| Hợp lệ, đủ mẫu | Unhealthy | Bất kỳ | Dừng tăng traffic; rollback/giảm traffic theo mức độ |
| Hợp lệ, đủ mẫu | Healthy | Xấu hoặc mâu thuẫn | Hold; điều tra hành vi nghiệp vụ và không promote khi chưa giải thích |
| Hợp lệ nhưng thiếu mẫu | Chưa thấy vi phạm | Chưa rõ | Inconclusive; giữ giai đoạn và thu thập thêm trong giới hạn |
| Invalid/Missing hoặc stale | Không thể xác nhận | Bất kỳ | Không promote; khôi phục telemetry hoặc chuyển sang trạng thái an toàn |
| Có tín hiệu nghiêm trọng đáng tin cậy | Vi phạm guardrail critical | Có thể vẫn tốt | Dừng ngay theo runbook; không chờ đủ mẫu để xác nhận lỗi đã rõ |

Thứ tự ưu tiên:

1. Bảo vệ người dùng, dữ liệu và tính toàn vẹn giao dịch.
2. Bảo vệ SLO/guardrail của dịch vụ và dependency dùng chung.
3. Đảm bảo dữ liệu quan sát hợp lệ và đủ mẫu.
4. Đánh giá mục tiêu cải thiện của release.
5. Chỉ promote khi tất cả cổng bắt buộc đạt.

Một chỉ báo critical có bằng chứng rõ ràng không cần chờ đủ mẫu tối thiểu mới được hành động. Ví dụ phát hiện giao dịch bị tính tiền hai lần hoặc dữ liệu bị ghi sai là đủ để dừng, ngay cả khi chỉ có một trường hợp đã xác minh.

## 9. Quy trình xử lý trong một giai đoạn

Khi dashboard cho kết quả mâu thuẫn hoặc thiếu dữ liệu, thực hiện theo trình tự:

1. **Đóng băng bước tăng traffic:** giữ nguyên tỷ lệ hiện tại; nếu có tín hiệu nghiêm trọng, đưa traffic về mức an toàn theo runbook.
2. **Xác minh telemetry:** kiểm tra freshness, scrape, denominator, labels, query, sampling và tỷ lệ routing thực tế.
3. **Phân loại chỉ báo:** guardrail hay mục tiêu; leading hay lagging; metric theo v2, v1, cohort hay dependency chung.
4. **Đối chiếu độc lập:** so sánh gateway, application metric, log/trace, Pod events và dependency.
5. **Lập giả thuyết:** ghi điều gì có thể giải thích mâu thuẫn và dữ liệu nào xác nhận/bác bỏ.
6. **Đặt giới hạn điều tra:** thời gian, số mẫu, người phụ trách và điều kiện dừng ngay.
7. **Ra quyết định:** promote, hold, reduce exposure hoặc rollback; ghi rõ bằng chứng và người xác nhận.
8. **Đánh giá lại:** chỉ tiếp tục khi dữ liệu hợp lệ, guardrail đạt và blocker đã được giải quyết.

```mermaid
flowchart TD
    A[Đến thời điểm đánh giá stage] --> B[Đóng băng bước tăng traffic]
    B --> C[Kiểm tra freshness, sample, labels và routing]
    C --> D{Dữ liệu hợp lệ?}
    D -->|Không| E[Invalid/Missing: giữ hoặc giảm exposure]
    E --> F[Khôi phục telemetry và đánh giá lại]
    D -->|Có| G{Guardrail critical vi phạm?}
    G -->|Có| H[Unhealthy: dừng và rollback theo runbook]
    G -->|Không| I{Đủ mẫu và cửa sổ quan sát?}
    I -->|Không| J[Inconclusive: hold có thời hạn]
    J --> F
    I -->|Có| K{Chỉ báo mâu thuẫn?}
    K -->|Có| L[Đối chiếu cohort, nghiệp vụ và dependency]
    L --> M{Đã giải thích và mọi cổng đạt?}
    M -->|Không| J
    M -->|Có| N[Promote stage tiếp theo]
    K -->|Không| O{Mọi cổng bắt buộc Healthy?}
    O -->|Có| N
    O -->|Không| J
```

## 10. Ví dụ kiểm tra trên Kubernetes

Các lệnh dưới đây minh họa cách kiểm tra rollout và telemetry. Thay namespace, tên workload và metric theo môi trường. Xác nhận đúng context trước khi chạy lệnh trong cluster thật.

```bash
# Xác nhận cluster và tiến trình rollout.
kubectl config current-context
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo get deployments,replicasets,pods -l app=checkout -L version

# Kiểm tra trạng thái Pod và sự kiện gần đây.
kubectl -n demo describe deployment checkout
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# Kiểm tra Service và endpoint.
kubectl -n demo get service checkout -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# Xem log của Pod cụ thể; chọn đúng container và khoảng thời gian.
kubectl -n demo logs <pod-name> --since=15m
```

Lệnh `rollout status` chỉ phản ánh trạng thái Deployment, không xác nhận metric nghiệp vụ. Cần kết hợp dashboard/metrics backend và log có release label.

Ví dụ PromQL khái niệm để tính tỷ lệ 5xx theo release:

```promql
sum by (release) (rate(http_requests_total{service="checkout",status=~"5.."}[5m])) / sum by (release) (rate(http_requests_total{service="checkout"}[5m]))
```

Query chỉ đúng nếu metric có các label tương ứng và counter được instrument nhất quán. Nếu không có series cho release v2, kết quả rỗng có thể bị dashboard biến thành 0 tùy cách cấu hình. Cần hiển thị rõ “no data” và kiểm tra request count, scrape health trước khi đánh giá.

Ví dụ kiểm tra request count theo release:

```promql
sum by (release) (increase(http_requests_total{service="checkout"}[15m]))
```

Nếu v2 có 0 request trong khi Gateway đã định tuyến traffic, kiểm tra route, label, exporter và query. Nếu v2 thực sự chưa nhận request, chưa có cơ sở để đánh giá hiệu năng hoặc tỷ lệ lỗi của phiên bản đó.

## 11. Ghi bằng chứng cho quyết định

Mỗi lần đánh giá stage cần có một record để người khác hiểu vì sao nhóm tiếp tục, giữ nguyên hay dừng release.

| Trường | Nội dung cần ghi |
| --- | --- |
| Release/stage | Release ID, phiên bản, tỷ lệ traffic/cohort hiện tại |
| Cửa sổ quan sát | Bắt đầu/kết thúc, timezone và độ trễ dữ liệu |
| Traffic/sample | Request count, user/tenant count, số lỗi và denominator |
| Guardrail | Giá trị, ngưỡng, baseline và trạng thái |
| Chỉ báo mục tiêu | Kết quả nghiệp vụ và mức thay đổi so với baseline/control |
| Chất lượng dữ liệu | Freshness, missing series, scrape health, label/query validation |
| Mâu thuẫn | Các metric không đồng thuận và giả thuyết giải thích |
| Quyết định | Promote, hold, reduce exposure hoặc rollback |
| Người xác nhận | Release owner, người theo dõi và người có quyền dừng |
| Hành động tiếp theo | Owner, thời hạn, điều kiện đánh giá lại |

Ví dụ record:

```yaml
release: checkout-v42
stage: canary-5-percent
window: "2026-11-30T14:00:00+07:00/2026-11-30T14:20:00+07:00"
traffic:
  observed_requests: 84
  expected_share: "5%"
  observed_share: "4.7%"
signals:
  http_5xx: healthy
  payment_success: inconclusive
  p99_latency: healthy
  database_connections: healthy
  telemetry_freshness: healthy
decision: hold
reason: "Chưa đủ giao dịch thanh toán để đánh giá chỉ báo nghiệp vụ"
next_review: "2026-11-30T14:35:00+07:00"
owner: checkout-release-owner
```

Các con số chỉ là minh họa. Trong ví dụ, HTTP và p99 ổn định nhưng chỉ có 84 request và chưa đủ giao dịch thanh toán. Quyết định phù hợp là hold, không promote. Ghi rõ số mẫu tối thiểu cần đạt theo kế hoạch đã định trước.

Không đưa token, password, thông tin cá nhân hoặc payload nhạy cảm vào record, dashboard screenshot hay log chia sẻ. Dùng ID đã được kiểm soát và liên kết tới nguồn có phân quyền phù hợp.

## 12. Bài thực hành: xử lý dữ liệu mâu thuẫn ở Canary 5%

Một dịch vụ checkout đang phát hành v42. Gateway cấu hình 5% request đến v42, còn 95% đến v41. Sau 15 phút, dashboard ghi nhận:

| Chỉ báo | v41 | v42 | Ngưỡng/ghi chú |
| --- | ---: | ---: | --- |
| HTTP 5xx | 0,4% | 0,2% | Không vượt 1% |
| p99 latency | 420 ms | 780 ms | SLO p99 dưới 700 ms |
| Thanh toán thành công | 98,8% | 94,0% | Không giảm quá 1 điểm phần trăm so với control |
| CPU | 62% | 48% | Không có cảnh báo |
| Database connection wait | 12 ms | 95 ms | Cảnh báo từ 80 ms |
| Request count | 18.000 | 84 | Mẫu v42 còn nhỏ |
| Telemetry freshness | 30 giây | 30 giây | Dữ liệu mới |

Hãy thực hiện:

1. Xác định metric nào là guardrail và metric nào là chỉ báo mục tiêu.
2. Giải thích vì sao 5xx của v42 thấp hơn không đủ để promote.
3. Đánh giá p99 và database wait theo ngưỡng đã cho.
4. Xác định kết quả thanh toán 94% có đủ mẫu hay không; cần thêm thông tin nào về số giao dịch thành công/thất bại?
5. Quyết định hold, giảm traffic hay rollback. Nêu điều kiện cụ thể cho quyết định.
6. Ghi record gồm release, stage, sample size, freshness, các tín hiệu mâu thuẫn, owner và thời điểm đánh giá lại.
7. Nêu các bước điều tra trace, query DB và payment provider trước khi mở lại Canary.

### Hướng xử lý tham khảo

Không promote. p99 v42 là 780 ms, vượt SLO 700 ms; database connection wait là 95 ms, vượt ngưỡng cảnh báo 80 ms. Đây là các tín hiệu hiệu năng cần điều tra và có thể là guardrail theo chính sách dịch vụ. Tỷ lệ thanh toán thành công giảm 4,8 điểm phần trăm so với v41, lớn hơn ngưỡng 1 điểm phần trăm, nhưng chỉ có 84 request nên cần xác minh số giao dịch thực sự và độ bất định. HTTP 5xx thấp không loại trừ lỗi nghiệp vụ.

Giữ nguyên hoặc giảm exposure theo mức độ ảnh hưởng; nếu ngưỡng p99/DB/payment là hard guardrail đã định trước, dừng Canary và rollback theo runbook. Điều tra query/connection pool, trace của giao dịch chậm, retry payment provider, loại route và cohort. Kiểm tra dashboard có đếm đủ giao dịch và có cùng denominator giữa v41/v42 không. Chỉ thử lại khi nguyên nhân đã được xử lý, dữ liệu telemetry đáng tin cậy và guardrail đạt trong một cửa sổ quan sát đủ mẫu.

## 13. Checklist trước khi promote một giai đoạn

- [ ] Đúng release, stage, tỷ lệ traffic và cửa sổ quan sát.
- [ ] Metric còn mới; scrape/exporter/query hoạt động và không có series quan trọng bị mất.
- [ ] Denominator, numerator, label release, route và cohort đã được xác minh.
- [ ] Có đủ request/giao dịch theo minimum sample đã định trước.
- [ ] Cửa sổ quan sát bao phủ độ trễ nghiệp vụ và tác vụ nền liên quan.
- [ ] Guardrail critical không bị vi phạm ở v2, v1 hoặc dependency dùng chung.
- [ ] Không có cohort quan trọng bị lỗi bị che bởi metric tổng hợp.
- [ ] Các chỉ báo mâu thuẫn đã được giải thích bằng bằng chứng hoặc được giữ ở trạng thái Inconclusive.
- [ ] Chỉ báo mục tiêu đạt hoặc mọi suy giảm đã được đánh giá và chấp nhận đúng thẩm quyền.
- [ ] Có quyết định promote/hold/rollback, người xác nhận và thời điểm đánh giá lại.
- [ ] Có cách dừng hoặc giảm traffic nhanh và xử lý side effect nếu cần rollback.

## 14. Nguyên tắc vận hành cần nhớ

Progressive delivery là một chuỗi quyết định dựa trên bằng chứng. Khi chỉ báo mâu thuẫn, hãy xác minh chất lượng dữ liệu, phân loại guardrail và tìm nguyên nhân trước khi promote. Khi thiếu mẫu, hãy giữ giai đoạn trong giới hạn thời gian đã định và thu thập dữ liệu có chủ đích. Khi một guardrail critical bị vi phạm đáng tin cậy, hành động bảo vệ người dùng ngay cả khi tổng mẫu còn nhỏ. Khi telemetry không đáng tin cậy, không diễn giải sự vắng mặt của dữ liệu thành sự an toàn.

Một giai đoạn chỉ nên chuyển tiếp khi dữ liệu hợp lệ, đủ mẫu, các guardrail đạt và những khác biệt quan trọng đã được giải thích. Quy tắc này giúp nhóm tránh cả hai sai lầm: mở rộng release dựa trên tín hiệu đẹp nhưng thiếu bằng chứng, và rollback tùy tiện vì một chỉ báo nhiễu chưa được kiểm chứng.
