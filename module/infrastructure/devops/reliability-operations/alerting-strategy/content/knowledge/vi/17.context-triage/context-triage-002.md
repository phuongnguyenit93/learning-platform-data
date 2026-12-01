# Liệt kê bước xác minh ảnh hưởng trước khi can thiệp

Khi một cảnh báo kích hoạt, phản ứng đầu tiên không nên là lập tức restart dịch vụ, rollback bản phát hành hoặc tăng tài nguyên. Những hành động đó có thể cần thiết, nhưng nếu chưa hiểu phạm vi và tác động, đội trực có thể làm gián đoạn thêm một vùng đang khỏe, xóa mất bằng chứng, tạo lỗi dây chuyền hoặc xử lý sai nguyên nhân. Trước khi can thiệp, cần xác minh cảnh báo có phản ánh sự cố thật hay không, người dùng nào đang bị ảnh hưởng, mức độ ảnh hưởng ra sao và dịch vụ nào liên quan.

Trong `DEVOPS_ALERTING_STRATEGY`, triage là quá trình biến một tín hiệu cảnh báo thành nhận định có căn cứ và một quyết định phản ứng phù hợp. Bài học này đưa ra trình tự xác minh từ alert, telemetry, SLI/SLO, hành trình người dùng, phạm vi theo vùng và tenant, dependency, thay đổi gần đây đến rủi ro của hành động dự kiến. Mục tiêu là để người trực biết **điều gì đang hỏng, ai bị ảnh hưởng, bằng chứng nào xác nhận điều đó và can thiệp nào có rủi ro thấp nhất**.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Xác nhận alert và dữ liệu nền trước khi thay đổi hệ thống.
- Đánh giá tác động tới người dùng bằng SLI, RUM, synthetic check và dữ liệu nghiệp vụ.
- Khoanh vùng theo dịch vụ, region, tenant, operation, phiên bản và thời gian.
- Phân biệt lỗi dịch vụ với lỗi telemetry, thiếu dữ liệu hoặc cảnh báo sai.
- Kiểm tra dependency và thay đổi gần đây để hình thành giả thuyết có thể kiểm chứng.
- Xác định mức độ, xu hướng và phạm vi ảnh hưởng trước khi chọn hành động.
- Đánh giá rủi ro, blast radius, khả năng rollback và điều kiện dừng của biện pháp can thiệp.
- Ghi lại bằng chứng, giả thuyết, người chịu trách nhiệm và bước tiếp theo trong incident timeline.

## 1. Triage trước can thiệp là gì?

Triage là bước xác minh có cấu trúc sau khi nhận alert. Nó giúp trả lời bốn câu hỏi trước khi thực hiện thay đổi có thể ảnh hưởng tới hệ thống:

1. **Tín hiệu có đáng tin không?** Alert có được tạo từ dữ liệu mới, đúng service và đúng điều kiện không?
2. **Tác động là gì?** Người dùng có gặp lỗi, chậm, mất dữ liệu hoặc không hoàn thành được hành trình không?
3. **Phạm vi ở đâu?** Một instance, một operation, một tenant, một region hay nhiều dịch vụ?
4. **Hành động nào phù hợp?** Cần can thiệp ngay, thu thập thêm bằng chứng, chuyển cấp hay chỉ theo dõi?

Triage không phải là trì hoãn phản ứng. Nếu đã có bằng chứng về nguy cơ nghiêm trọng như mất dữ liệu đang diễn ra, hành trình cốt lõi ngừng hoạt động diện rộng hoặc rủi ro bảo mật cấp bách, hãy kích hoạt quy trình khẩn cấp và biện pháp giảm thiểu đã được phê duyệt ngay. Việc xác minh phạm vi và tác động có thể tiếp tục song song với hành động bảo vệ người dùng.

### Phân biệt tín hiệu, triệu chứng, tác động và nguyên nhân

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Tín hiệu (signal) | Hệ thống quan sát được điều gì? | Tỷ lệ HTTP 5xx tăng lên 8% |
| Triệu chứng (symptom) | Dịch vụ biểu hiện bất thường nào? | API checkout trả lỗi cho một phần request |
| Tác động (impact) | Người dùng hoặc nghiệp vụ chịu hậu quả gì? | Giao dịch không được xác nhận, người dùng phải thử lại |
| Nguyên nhân (cause) | Vì sao triệu chứng xảy ra? | Connection pool cạn sau khi triển khai phiên bản mới |

Một metric bất thường chưa tự chứng minh tác động người dùng; một triệu chứng cũng chưa chứng minh nguyên nhân. Ghi rõ điều đã xác minh và điều mới là giả thuyết để tránh quyết định dựa trên suy đoán.

## 2. Trình tự xác minh trước khi can thiệp

Thứ tự dưới đây phù hợp với phần lớn cảnh báo vận hành. Với sự cố khẩn cấp, có thể thực hiện một số bước song song hoặc kích hoạt playbook đã duyệt trước khi hoàn tất toàn bộ kiểm tra.

```mermaid
flowchart TD
    A[Nhận alert và xác nhận đúng service] --> B[Kiểm tra trạng thái rule và độ mới dữ liệu]
    B --> C[Xác minh SLI và hành trình người dùng]
    C --> D[Khoanh vùng theo thời gian, region, tenant, operation]
    D --> E[Kiểm tra dependency và thay đổi gần đây]
    E --> F[Đánh giá severity, xu hướng và blast radius]
    F --> G[Đánh giá rủi ro của hành động dự kiến]
    G --> H{Đã đủ bằng chứng và thẩm quyền?}
    H -->|Có| I[Chọn can thiệp có kiểm soát]
    H -->|Chưa| J[Thu thập thêm dữ liệu hoặc chuyển cấp]
    I --> K[Theo dõi kết quả và xác minh phục hồi]
    J --> K
```

### Bước 1 — Xác nhận đúng cảnh báo và đúng dịch vụ

Mở alert gốc trong Alertmanager hoặc nền tảng quản lý cảnh báo. Kiểm tra:

- Tên alert, trạng thái hiện tại và fingerprint.
- `service`, `environment`, `region`, `operation`, `team` và các label liên quan.
- Thời điểm bắt đầu Pending/Firing và thời gian `for`.
- Giá trị quan sát, ngưỡng, toán tử so sánh và cửa sổ truy vấn.
- Dashboard, runbook và owner được liên kết.
- Alert có bị grouping, inhibition hoặc silence hay không.

Đảm bảo đang điều tra đúng môi trường. Một alert staging không được nhầm với production; một alert của region thử nghiệm không được diễn giải thành sự cố toàn cầu. Nếu alert được grouping, mở danh sách instance để xem từng region hoặc operation thay vì chỉ đọc summary của nhóm.

### Bước 2 — Kiểm tra chất lượng và độ mới của telemetry

Trước khi kết luận dịch vụ đang lỗi, xác nhận dữ liệu dùng cho cảnh báo còn đáng tin:

- Sample mới nhất được thu thập lúc nào? Có chậm so với scrape/evaluation interval không?
- Exporter, collector, probe và pipeline ingest có hoạt động không?
- Target có biến mất khỏi service discovery không?
- Có lỗi scrape, query evaluation hoặc recording rule không?
- Metric có stale, thiếu series hoặc chỉ được phát khi có request không?
- Mẫu số có bằng 0 hoặc không đủ mẫu để tính tỷ lệ không?

Phân biệt các trạng thái: giá trị bằng 0, không có request, không có series, scrape thất bại, dữ liệu stale và query lỗi. No-data không đồng nghĩa dịch vụ khỏe hoặc tỷ lệ lỗi bằng 0. Nếu telemetry không đáng tin, ghi rõ giới hạn và kiểm tra bằng nguồn độc lập như synthetic probe, log gateway hoặc số liệu nghiệp vụ.

### Bước 3 — Xác minh tác động tới người dùng

Đây là bước trọng tâm. Kiểm tra xem người dùng có thực sự không hoàn thành được công việc hay không:

- SLI thành công, latency, availability hoặc correctness có suy giảm không?
- Synthetic check có tái hiện được lỗi qua hành trình đầu cuối không?
- RUM hoặc dữ liệu client có cho thấy lỗi, timeout hay thời gian chờ tăng không?
- Số request/giao dịch hợp lệ bị lỗi là bao nhiêu và chiếm tỷ lệ nào?
- Có giao dịch bị tạo trùng, ghi thiếu, sai trạng thái hoặc chưa xác nhận không?
- Người dùng có workaround an toàn hay phải dừng thao tác?
- Bộ phận hỗ trợ có nhận phản ánh trùng khớp với thời điểm alert không?

Không chỉ nhìn HTTP status. Một API trả 200 nhưng nội dung sai hoặc giao dịch chưa được ghi bền vững vẫn có thể là lỗi nghiêm trọng. Ngược lại, một metric nội bộ tăng chưa chắc làm người dùng bị ảnh hưởng nếu có retry hoặc fallback hoạt động tốt; cần xác minh kết quả cuối cùng.

### Bước 4 — Xác định phạm vi theo nhiều chiều

Khoanh vùng bằng các chiều có ý nghĩa vận hành:

| Chiều | Câu hỏi xác minh | Ví dụ |
|---|---|---|
| Thời gian | Bắt đầu lúc nào, có liên tục hay theo đợt? | Lỗi bắt đầu sau deploy lúc 10:14 UTC |
| Region / zone | Vùng nào bị ảnh hưởng, vùng nào vẫn khỏe? | Chỉ `ap-southeast-1` |
| Tenant / customer | Tất cả khách hàng hay một nhóm cụ thể? | Tenant có cấu hình routing mới |
| Operation / endpoint | Hành trình nào lỗi? | `place-order` lỗi, `browse-catalog` bình thường |
| Phiên bản | Bắt đầu ở bản phát hành nào? | v4.18 lỗi, v4.17 không có triệu chứng |
| Dependency | Thành phần downstream nào có dấu hiệu liên quan? | Database connection timeout tăng |
| Traffic | Số request và tỷ lệ lỗi thay đổi thế nào? | 12% lỗi trên 4.000 request/phút |

So sánh nhóm bị ảnh hưởng với nhóm đối chứng đang khỏe. Nếu tất cả region cùng lỗi, giả thuyết khác với trường hợp chỉ một region hoặc một tenant bị ảnh hưởng. Tránh gom dữ liệu thành một tỷ lệ tổng khiến một nhóm nhỏ nhưng quan trọng bị che khuất.

### Bước 5 — Kiểm tra dependency và các thay đổi gần đây

Đối chiếu thời điểm bắt đầu lỗi với:

- Deployment, rollback, feature flag và thay đổi cấu hình.
- Database, cache, message broker, DNS, gateway và dịch vụ xác thực.
- Nhà cung cấp bên ngoài, API đối tác và quota/rate limit.
- Autoscaling, node replacement, network change và certificate rotation.
- Job định kỳ, batch, backup, migration hoặc maintenance window.
- Thay đổi lưu lượng, chiến dịch, mùa vụ hoặc hành vi client.

Tìm tương quan thời gian nhưng không mặc định tương quan là nguyên nhân. Ví dụ, lỗi bắt đầu sau deploy là bằng chứng để điều tra phiên bản mới, chưa đủ để kết luận deploy là nguyên nhân. Hãy tìm thêm khác biệt giữa phiên bản, trace lỗi và kết quả canary hoặc rollback trước đó.

### Bước 6 — Đánh giá mức độ, xu hướng và khả năng lan rộng

Tổng hợp các bằng chứng để trả lời:

- Bao nhiêu người dùng hoặc giao dịch bị ảnh hưởng?
- Hành trình có phải chức năng cốt lõi không?
- Tỷ lệ lỗi, latency hoặc backlog đang tăng, ổn định hay giảm?
- SLO burn rate và error budget thay đổi ra sao?
- Sự cố có lan sang region hoặc dependency khác không?
- Nếu không hành động trong 5, 15 hoặc 30 phút, hậu quả sẽ thế nào?
- Có nguy cơ mất dữ liệu, sai dữ liệu hoặc mất khả năng phục hồi không?

Đề xuất severity theo chính sách tổ chức và chuyển cấp nếu tiêu chí nghiêm trọng được đáp ứng. Đừng chỉ dựa vào số lượng alert hoặc một ngưỡng metric đơn lẻ.

### Bước 7 — Đánh giá hành động dự kiến trước khi thực hiện

Trước khi restart, rollback, failover, scale hoặc tắt tính năng, xác định:

- Hành động có tác động đến instance, region, tenant hoặc toàn bộ dịch vụ?
- Có làm mất kết nối, hủy request đang chạy hoặc tạo gián đoạn mới không?
- Có ảnh hưởng dữ liệu, thứ tự xử lý, idempotency hoặc tính nhất quán không?
- Có đủ capacity ở vùng đích nếu chuyển traffic không?
- Có thể rollback hành động không? Điều kiện rollback là gì?
- Ai có thẩm quyền phê duyệt và ai giám sát kết quả?
- Metric nào phải cải thiện và trong bao lâu để coi là thành công?
- Điều kiện nào khiến phải dừng hoặc chuyển cấp?

Ưu tiên biện pháp nhỏ, có thể đảo ngược và giới hạn blast radius. Không chạy nhiều thay đổi lớn cùng lúc nếu điều đó làm mất khả năng xác định tác động của từng hành động.

## 3. Xác minh bằng nhiều nguồn bằng chứng

Không có một dashboard nào trả lời mọi câu hỏi. Kết hợp nguồn quan sát để giảm khả năng kết luận sai.

| Nguồn | Xác minh được gì? | Giới hạn cần nhớ |
|---|---|---|
| Alert rule / Alertmanager | Điều kiện, labels, trạng thái, thời điểm firing, suppression | Rule có thể sai, metric có thể stale hoặc thiếu |
| Metrics / SLI | Tỷ lệ, độ trễ, traffic, saturation, burn rate | Aggregation có thể che một nhóm bị ảnh hưởng nhỏ |
| Synthetic monitoring | Hành trình kiểm tra từ điểm quan sát độc lập | Probe có thể không đại diện mọi vùng hoặc mọi loại người dùng |
| RUM / client telemetry | Trải nghiệm thực tế, lỗi client, phân khúc người dùng | Có thể bị sampling, ad blocker hoặc mất telemetry |
| Logs | Mã lỗi, thông điệp và thời điểm sự kiện | Log có thể thiếu, trễ hoặc bị sampling |
| Distributed traces | Đường đi request và dependency gây chậm/lỗi | Không phải request nào cũng được trace |
| Dữ liệu nghiệp vụ | Đơn hàng, giao dịch, job hoàn tất và tính đúng đắn | Có thể cập nhật trễ hoặc cần đối soát |
| Support / customer reports | Phản ánh trực tiếp từ người dùng | Không đại diện toàn bộ traffic; cần xác minh phạm vi |

### Tìm sự đồng thuận giữa các tín hiệu

Ví dụ, alert latency tăng có độ tin cậy cao hơn khi đồng thời thấy p95 tăng ở metrics, RUM ghi nhận thời gian chờ cao và trace chỉ ra database span kéo dài. Nếu chỉ có một probe lỗi nhưng metrics, RUM và giao dịch thật đều bình thường, cần kiểm tra probe hoặc đường mạng của điểm đo.

Không yêu cầu mọi nguồn phải đồng thuận tuyệt đối. Với lỗi correctness hoặc bảo mật, một bằng chứng xác thực có thể đủ để kích hoạt phản ứng khẩn cấp. Ghi rõ nguồn nào có độ tin cậy cao và nguồn nào đang thiếu dữ liệu.

## 4. Tính mức ảnh hưởng thay vì chỉ đọc số alert

### Tỷ lệ lỗi và số lượng tuyệt đối

Luôn xem cả tỷ lệ và số lượng. Ví dụ:

- 100 request lỗi trên 1.000 request là 10%.
- 100 request lỗi trên 1.000.000 request là 0,01%.

Hai tình huống có cùng số lỗi nhưng mức phơi nhiễm khác nhau. Ngược lại, một tỷ lệ nhỏ vẫn có thể là vấn đề nghiêm trọng nếu request đó đại diện cho giao dịch quan trọng hoặc dữ liệu có giá trị cao.

### Phạm vi theo người dùng và hành trình

Ước tính:

- Số người dùng duy nhất bị ảnh hưởng, nếu có dữ liệu đáng tin.
- Số giao dịch hợp lệ thất bại và tổng số giao dịch.
- Tỷ lệ tenant hoặc khách hàng bị ảnh hưởng.
- Tỷ lệ traffic qua operation gặp lỗi.
- Số công việc trễ và thời gian trễ so với deadline.

Tránh cộng trùng cùng một người dùng hoặc giao dịch qua nhiều retry. Nếu chỉ có số request, ghi rõ đây là số request chứ không phải số người dùng.

### SLO và error budget

Với SLO-based alert, xem target, cửa sổ SLO và burn rate trên từng cửa sổ. Ví dụ, burn rate 12x trên cửa sổ ngắn nhưng 1,2x trên cửa sổ dài có thể cho thấy một đợt suy giảm vừa xảy ra; burn rate cao liên tục trên cả hai cửa sổ có thể cho thấy ngân sách đang bị tiêu thụ nhanh và cần chuyển cấp.

Không kết luận chỉ từ burn rate. Cần liên hệ với số request xấu, số người dùng, operation và hậu quả. Một request lỗi có thể có ý nghĩa rất khác tùy loại giao dịch.

## 5. Xác định thời điểm bắt đầu và diễn biến

Một timeline chính xác giúp phân biệt nguyên nhân, tác động và độ trễ phát hiện.

Ghi ít nhất các mốc:

1. Thời điểm metric hoặc hành trình bắt đầu bất thường.
2. Thời điểm alert chuyển Pending và Firing.
3. Thời điểm notification được gửi và được acknowledge.
4. Thời điểm người dùng hoặc bộ phận hỗ trợ bắt đầu ghi nhận tác động.
5. Thời điểm deployment/change/maintenance liên quan.
6. Thời điểm từng biện pháp giảm thiểu bắt đầu và kết thúc.
7. Thời điểm tín hiệu và kết quả người dùng phục hồi.

Chuẩn hóa timestamp về UTC hoặc ghi rõ múi giờ. Không nhầm thời điểm alert firing với thời điểm sự cố bắt đầu; `for`, evaluation interval, scrape interval và ingest delay có thể làm alert xuất hiện muộn hơn.

## 6. Kiểm tra giả thuyết trước khi chọn biện pháp

### Viết giả thuyết có thể kiểm chứng

Một giả thuyết tốt gồm:

- Hiện tượng quan sát được.
- Phạm vi ảnh hưởng.
- Nguyên nhân nghi ngờ.
- Bằng chứng ủng hộ và bằng chứng chưa phù hợp.
- Kiểm tra tiếp theo có thể xác nhận hoặc bác bỏ giả thuyết.

Ví dụ:

```text
Observation: checkout 5xx ratio is 8.2% in ap-southeast-1.
Scope: place-order operation; other regions remain near baseline.
Hypothesis: database connection pool exhaustion after release v4.18.
Supporting evidence: connection timeout count increased 2 minutes after deploy.
Missing evidence: trace sample for successful requests; pool saturation by pod.
Next check: compare v4.17 and v4.18 pool metrics and inspect failed traces.
Decision gate: consider rollback if impact continues to grow and rollback is approved.
```

Đây là giả thuyết, không phải kết luận. Nếu bằng chứng mới mâu thuẫn, cập nhật hoặc loại bỏ giả thuyết thay vì tiếp tục tìm dữ liệu để bảo vệ nhận định ban đầu.

### Dùng nhóm đối chứng

So sánh:

- Region bị ảnh hưởng với region khỏe.
- Phiên bản mới với phiên bản trước.
- Operation lỗi với operation khác trên cùng service.
- Tenant có lỗi với tenant không có lỗi.
- Request qua dependency nghi ngờ với request đi qua đường xử lý khác.

Nhóm đối chứng giúp nhận biết thay đổi nào có liên quan và giảm nguy cơ can thiệp vào thành phần không phải nguyên nhân.

## 7. Quyết định khi nào đã đủ bằng chứng để can thiệp

Không cần biết toàn bộ root cause mới được giảm thiểu sự cố. Nhưng trước khi thực hiện một thay đổi có rủi ro, cần đủ bằng chứng về tác động, phạm vi và tính phù hợp của hành động.

### Có thể can thiệp theo playbook khi

- Tác động người dùng đã được xác nhận hoặc có dấu hiệu nghiêm trọng đáng tin.
- Phạm vi và thành phần liên quan đã được khoanh vùng đủ để chọn biện pháp.
- Playbook đã được phê duyệt cho tình huống đó.
- Người thực hiện có thẩm quyền và có người theo dõi.
- Có tiêu chí thành công, rollback và dừng hành động.

### Cần thu thập thêm bằng chứng hoặc chuyển cấp khi

- Alert có thể do no-data, scrape failure hoặc lỗi query.
- Chưa xác định được region/tenant/operation bị ảnh hưởng.
- Hành động dự kiến có blast radius lớn hơn phạm vi sự cố đã biết.
- Có nguy cơ mất dữ liệu hoặc thay đổi trạng thái giao dịch không thể đảo ngược.
- Các nguồn bằng chứng mâu thuẫn và chưa có người điều phối quyết định.
- Cần quyền hoặc phê duyệt vượt thẩm quyền người trực.

### Những trường hợp không nên chờ hoàn tất triage

Nếu có dấu hiệu đáng tin về mất dữ liệu đang diễn ra, xâm nhập bảo mật, rủi ro quyền riêng tư nghiêm trọng hoặc hành trình cốt lõi ngừng hoạt động trên diện rộng, hãy kích hoạt quy trình khẩn cấp đã được phê duyệt. Thực hiện biện pháp bảo vệ người dùng và dữ liệu trong phạm vi thẩm quyền, đồng thời ghi lại bằng chứng và tiếp tục xác minh.

## 8. Đánh giá rủi ro của hành động can thiệp

Trước khi restart, rollback, failover, scale hoặc disable feature, hãy dùng bảng đánh giá sau:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Hành động tác động tới đâu? | Danh sách instance, region, tenant, operation hoặc traffic bị ảnh hưởng |
| Có thể làm gián đoạn thêm không? | Kết nối đang chạy, capacity còn lại, dependency và kế hoạch chuyển tải |
| Có ảnh hưởng dữ liệu không? | Trạng thái ghi, queue, retry, idempotency, replication và backup |
| Có thể đảo ngược không? | Rollback command/plan, phiên bản trước và điều kiện an toàn |
| Ai phê duyệt? | Owner, incident commander hoặc change authority |
| Đo thành công bằng gì? | SLI, error ratio, latency, backlog, synthetic và nghiệp vụ |
| Khi nào dừng? | Ngưỡng xấu hơn, lỗi mới hoặc blast radius tăng |
| Ai giám sát? | Người thực hiện và người quan sát độc lập nếu cần |

Một hành động có thể làm metric cảnh báo giảm nhưng tạo hậu quả khác. Ví dụ, tắt một endpoint có thể giảm 5xx nhưng khiến người dùng không thể thực hiện chức năng; chuyển traffic sang vùng khác có thể làm vùng đích quá tải. Đánh giá cả kết quả người dùng và hệ thống trước/sau can thiệp.

## 9. Ví dụ triage: tỷ lệ lỗi checkout tăng sau deploy

Giả sử alert `CheckoutHighErrorRatio` firing khi tỷ lệ 5xx vượt 5% trong 5 phút và duy trì 3 phút.

### Tín hiệu ban đầu

- Giá trị hiện tại: 8,2% trong cửa sổ 5 phút.
- Môi trường: production.
- Region: `ap-southeast-1`.
- Operation: `place-order`.
- Các region khác gần baseline.
- Alert đã firing và page được primary on-call acknowledge.

### Xác minh ảnh hưởng

1. Mở alert và xác nhận đúng service, labels, threshold và timestamp.
2. Kiểm tra scrape health và sample mới nhất; telemetry đang cập nhật bình thường.
3. So sánh tổng request, request lỗi và số giao dịch checkout hợp lệ; xác định 8,2% tương ứng số giao dịch nào.
4. Chạy synthetic checkout tại region bị ảnh hưởng và region đối chứng.
5. Kiểm tra RUM/support report để xác định người dùng có không hoàn thành được thanh toán không.
6. Phân đoạn theo version; lỗi chủ yếu xuất hiện trên v4.18 sau thời điểm deploy.
7. Kiểm tra trace và database metrics; connection timeout tăng nhưng chưa xác nhận là nguyên nhân duy nhất.
8. Đánh giá capacity region khác trước khi cân nhắc chuyển traffic.

### Nhận định trước can thiệp

```text
Impact confirmed: checkout order placement fails for a subset of users
in ap-southeast-1. Other regions remain healthy.

Scope: production / place-order / v4.18
Observed: 8.2% 5xx over 5m; threshold 5%; alert firing.
User evidence: synthetic checkout fails intermittently; transaction failures
confirmed in business event data.
Hypothesis: connection pool exhaustion after v4.18 deployment.
Evidence: database connection timeouts increased after rollout.
Unknown: whether all failures share the same dependency path.

Proposed action: prepare rollback of v4.18 for the affected region.
Risk check: verify rollback compatibility and database migration state.
Success criteria: transaction success returns to baseline, 5xx < 1%,
synthetic checkout passes, and queue/backlog remains stable.
Stop condition: rollback increases failures or causes data inconsistency.
```

Sau khi xác minh rủi ro và thẩm quyền, đội có thể thực hiện rollback có kiểm soát. Trong quá trình đó tiếp tục theo dõi giao dịch, backlog và các vùng khác. Không coi việc tỷ lệ 5xx giảm là phục hồi hoàn tất nếu giao dịch timeout vẫn cần đối soát.

## 10. Mẫu ghi nhận triage

Mẫu sau có thể dùng trong incident record hoặc ticket. Đây là cấu trúc tham khảo, không phải schema bắt buộc của một công cụ cụ thể.

```yaml
triage_record:
  incident_id: INC-2048
  alert_name: CheckoutHighErrorRatio
  observed_at: "2026-12-01T10:20:00Z"
  responder: commerce-oncall

  alert_context:
    state: firing
    service: checkout
    environment: production
    region: ap-southeast-1
    operation: place-order
    observed_value: "8.2% over 5m"
    condition: "error_ratio > 5% for 3m"
    telemetry_freshness: "sample received at 10:19:45Z"

  user_impact:
    confirmed: true
    affected_journey: place-order
    affected_transactions: 328
    total_valid_transactions: 4000
    affected_regions:
      - ap-southeast-1
    unaffected_comparison:
      - ap-northeast-1
      - eu-west-1

  evidence:
    - source: synthetic-checkout
      result: intermittent_failure
    - source: business-events
      result: transaction_failures_confirmed
    - source: database-metrics
      result: connection_timeouts_increased

  hypothesis:
    statement: "Connection pool exhaustion after v4.18 deployment"
    confidence: medium
    missing_evidence:
      - "trace comparison for successful and failed requests"

  proposed_intervention:
    action: rollback_v4_18_in_affected_region
    owner: commerce-oncall
    approval: incident_commander
    success_criteria:
      - "transaction success returns to baseline"
      - "5xx ratio below 1%"
      - "synthetic checkout passes"
      - "backlog remains stable"
    stop_conditions:
      - "data inconsistency detected"
      - "error ratio increases after rollback"
```

Không ghi thông tin xác thực hoặc dữ liệu cá nhân không cần thiết vào triage record. Dùng số liệu tổng hợp và liên kết tới hệ thống có kiểm soát truy cập khi cần điều tra chi tiết.

## 11. Ghi nhận bằng chứng và quyết định

Một bản ghi triage cần tách ba loại thông tin:

- **Đã xác minh:** có nguồn dữ liệu, timestamp và cách kiểm tra.
- **Giả thuyết:** giải thích có thể đúng nhưng còn cần kiểm chứng.
- **Chưa biết:** dữ liệu thiếu hoặc chưa thể kết luận.

Với mỗi quyết định can thiệp, ghi:

1. Ai đề xuất và ai phê duyệt?
2. Bằng chứng tác động nào hỗ trợ quyết định?
3. Phạm vi thay đổi dự kiến là gì?
4. Kết quả thành công và điều kiện dừng là gì?
5. Khi nào đánh giá lại và ai chịu trách nhiệm?

Ghi timestamp theo UTC hoặc kèm múi giờ. Lưu link tới dashboard, query, trace, deployment và incident record. Nếu một nguồn bằng chứng thay đổi hoặc bị phát hiện sai, cập nhật nhận định và nêu rõ ảnh hưởng tới quyết định trước đó.

## 12. Những lỗi triage thường gặp

- **Restart ngay khi thấy CPU cao:** chưa kiểm tra traffic, saturation, dependency và tác động của restart.
- **Rollback chỉ vì lỗi xuất hiện sau deploy:** tương quan thời gian chưa chứng minh quan hệ nhân quả; cần xác minh phiên bản và rủi ro migration.
- **Nhìn tỷ lệ tổng mà bỏ sót một region:** aggregation có thể che nhóm người dùng bị ảnh hưởng cục bộ.
- **Coi không có alert là dịch vụ khỏe:** rule có thể không chạy hoặc telemetry bị mất.
- **Coi HTTP 200 là giao dịch thành công:** phản hồi có thể không bảo đảm dữ liệu được ghi đúng.
- **Nhầm request với người dùng:** retry và nhiều request từ một người có thể làm sai ước lượng blast radius.
- **Không kiểm tra dependency:** triệu chứng ở service có thể bắt nguồn từ database, broker hoặc nhà cung cấp ngoài.
- **Không kiểm tra thay đổi gần đây:** bỏ qua deploy, feature flag, quota, certificate hoặc maintenance liên quan.
- **Không ghi giả thuyết và mức tin cậy:** người khác có thể hiểu nhận định chưa xác minh là sự thật.
- **Can thiệp nhiều thứ cùng lúc:** khó biết hành động nào giúp hoặc làm sự cố nặng hơn.
- **Không định nghĩa tiêu chí thành công:** hành động kết thúc nhưng không có bằng chứng phục hồi.
- **Đóng incident khi metric vừa giảm:** backlog, giao dịch lỗi hoặc rủi ro dữ liệu có thể còn tồn tại.

## 13. Checklist xác minh trước can thiệp

- [ ] Đã xác nhận đúng alert, service, environment, labels và owner.
- [ ] Đã kiểm tra trạng thái rule, notification, silence và inhibition.
- [ ] Telemetry mới, không có scrape failure hoặc no-data chưa được giải thích.
- [ ] Đã xác minh SLI và hành trình người dùng bằng ít nhất một nguồn phù hợp.
- [ ] Đã xem cả tỷ lệ và số lượng request/giao dịch bị ảnh hưởng.
- [ ] Đã khoanh vùng theo thời gian, region, tenant, operation và version.
- [ ] Đã kiểm tra dependency và thay đổi gần đây.
- [ ] Đã ghi timeline, bằng chứng, giả thuyết và điều chưa biết.
- [ ] Đã đánh giá severity, xu hướng và khả năng lan rộng.
- [ ] Hành động dự kiến có owner, thẩm quyền và blast radius rõ.
- [ ] Có success criteria, stop condition và rollback plan.
- [ ] Đã xác định thời điểm đánh giá lại và người theo dõi kết quả.

Nếu một mục quan trọng chưa thể xác minh, hãy ghi rõ giới hạn và chuyển cấp khi cần. Với tình huống khẩn cấp đã thỏa điều kiện playbook, thực hiện biện pháp bảo vệ đã phê duyệt song song với việc bổ sung bằng chứng.

## 14. Bài tập thực hành

Giả sử alert `ApiLatencyHigh` firing khi p95 vượt 800 ms trong 5 phút. Dashboard tổng thể cho thấy p95 là 1,1 giây, nhưng chỉ một region có lỗi. Một deployment mới diễn ra 10 phút trước; synthetic check thất bại ở region đó, trong khi các region khác bình thường.

Hãy lập kế hoạch triage trước khi can thiệp:

1. Xác nhận alert, query window, `for`, sample freshness và đúng môi trường.
2. Tìm p50, p95, p99, request rate và error ratio theo từng region.
3. Kiểm tra RUM hoặc dữ liệu client và xác định hành trình bị ảnh hưởng.
4. So sánh version mới/cũ, trace và dependency ở region lỗi.
5. Ước tính số người dùng hoặc giao dịch bị ảnh hưởng; nêu rõ mẫu số.
6. Đánh giá khả năng chuyển traffic hoặc rollback, bao gồm capacity và rủi ro dữ liệu.
7. Viết giả thuyết, bằng chứng ủng hộ, bằng chứng còn thiếu và điều kiện quyết định.
8. Đặt success criteria, stop condition, owner và thời điểm đánh giá lại.

Nhờ một người khác xem bản triage mà không đọc trước giả thuyết của bạn. Họ có thể xác định điều gì đã được xác minh, điều gì chưa biết và vì sao hành động được chọn không? Nếu không, bổ sung nguồn dữ liệu và diễn giải rõ hơn.

## Quy trình ngắn để dùng trong ca trực

Khi nhận một alert cần điều tra, người trực có thể dùng trình tự rút gọn sau:

1. **Xác nhận alert:** đúng service, môi trường, trạng thái, ngưỡng và owner.
2. **Xác nhận dữ liệu:** sample mới, collector khỏe, không nhầm no-data với zero.
3. **Xác nhận người dùng:** SLI, synthetic/RUM và kết quả nghiệp vụ có chỉ ra tác động không?
4. **Khoanh vùng:** thời gian, region, tenant, operation, version và dependency.
5. **Đánh giá mức độ:** số lượng, tỷ lệ, xu hướng, burn rate và hậu quả nếu chờ.
6. **Kiểm tra giả thuyết:** deployment, cấu hình, dependency và nhóm đối chứng.
7. **Đánh giá can thiệp:** blast radius, quyền phê duyệt, rollback, success criteria và stop condition.
8. **Ghi nhận và hành động:** cập nhật incident record, thực hiện playbook phù hợp hoặc chuyển cấp.
9. **Xác minh sau hành động:** đo lại SLI và kết quả người dùng; tiếp tục theo dõi hậu quả tồn đọng.

Triage tốt không yêu cầu người trực biết ngay root cause. Nó yêu cầu họ hiểu đủ rõ tác động, phạm vi, độ tin cậy của bằng chứng và rủi ro của hành động tiếp theo. Nhờ vậy, đội vận hành có thể giảm thiểu sự cố nhanh mà vẫn giữ được khả năng kiểm soát và giải thích quyết định.
