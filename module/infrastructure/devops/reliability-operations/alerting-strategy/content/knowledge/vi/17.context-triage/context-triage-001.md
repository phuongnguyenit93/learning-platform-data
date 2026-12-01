# Xây dựng hướng dẫn xử lý gắn với từng tình huống cảnh báo

Một cảnh báo chỉ hữu ích khi người nhận biết cần xác minh điều gì và hành động tiếp theo phụ thuộc vào kết quả ra sao. Một runbook chung kiểu “mở dashboard, xem log, liên hệ đội phụ trách” không giúp nhiều khi người trực phải xử lý các tình huống khác nhau như tỷ lệ lỗi tăng, latency cao, queue backlog, dependency timeout hoặc thiếu telemetry. Mỗi tình huống có dấu hiệu, dữ liệu cần đối chiếu, nguyên nhân có thể xảy ra và cách giảm thiểu khác nhau.

Hướng dẫn xử lý nên gắn với ý nghĩa của alert và cách nó được tạo. Khi alert firing, người trực cần có một lộ trình ngắn để xác nhận tín hiệu, khoanh vùng, kiểm tra giả thuyết, chọn hành động an toàn và xác nhận phục hồi. Hướng dẫn phải nói rõ điều gì đã biết từ metric, điều gì vẫn là giả thuyết, khi nào cần chuyển cấp và tiêu chí nào cho phép kết thúc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển một alert rule thành hướng dẫn xử lý cụ thể theo triệu chứng và phạm vi.
- Thiết kế cấu trúc triage có bước xác minh, nhánh quyết định, bằng chứng và hành động tương ứng.
- Phân biệt tín hiệu quan sát được với nguyên nhân giả định.
- Xây dựng hướng dẫn riêng cho lỗi tỷ lệ, latency, queue, dependency, saturation và telemetry.
- Xác định owner, quyền thực hiện, điều kiện dừng và tiêu chí escalation.
- Kiểm thử hướng dẫn bằng các tình huống bình thường, bất thường, thiếu dữ liệu và phục hồi.

## 1. Bắt đầu từ hợp đồng của alert

Trước khi viết hướng dẫn, hãy đọc alert như một hợp đồng giữa hệ thống giám sát và người trực. Cần biết chính xác rule đo gì, phạm vi nào, điều kiện nào làm nó firing và điều kiện nào làm nó resolved.

Với mỗi alert, thu thập tối thiểu:

| Trường | Câu hỏi cần trả lời |
|---|---|
| `alertname` | Tình huống nào được phát hiện? |
| `service` / `team` | Dịch vụ và đội sở hữu là ai? |
| `environment` / `region` / `cluster` | Phạm vi đang bị cảnh báo ở đâu? |
| `severity` | Kênh phản ứng và thời gian phản hồi mong đợi là gì? |
| Biểu thức và metric | Tín hiệu nào đang được đo, đơn vị và cửa sổ bao lâu? |
| Ngưỡng và `for` | Điều kiện nào kích hoạt alert và cần duy trì bao lâu? |
| Traffic hoặc mẫu số | Có đủ mẫu để diễn giải tỷ lệ không? |
| Runbook / dashboard | Người trực mở đúng tài liệu và dữ liệu ở đâu? |
| Điều kiện resolve | Tín hiệu nào cho biết alert không còn firing? |

Không viết hướng dẫn chỉ từ tên alert. Ví dụ `CheckoutHighErrorRatio` chưa cho biết rule đang đếm HTTP 5xx hay lỗi nghiệp vụ, cửa sổ năm phút hay một giờ, có yêu cầu traffic tối thiểu hay không, và có gộp nhiều region hay không. Các chi tiết đó quyết định bước xác minh và cách diễn giải.

### 1.1. Phân biệt triệu chứng với nguyên nhân

Alert thường phát hiện triệu chứng, không trực tiếp chứng minh nguyên nhân. `ApiLatencyP95High` cho biết phân vị latency vượt ngưỡng; nó chưa chứng minh database chậm. `QueueBacklogHigh` cho biết backlog lớn; nó chưa chứng minh worker bị lỗi. Hướng dẫn phải bắt đầu từ bằng chứng đang có rồi mới đưa ra giả thuyết cần kiểm tra.

| Alert phát hiện | Có thể kết luận | Chưa thể kết luận nếu chưa có bằng chứng |
|---|---|---|
| Tỷ lệ HTTP 5xx tăng | Một phần request trả về lỗi 5xx | Database hỏng, deploy lỗi hoặc provider ngừng hoạt động |
| p95 latency tăng | Nhóm request ở đuôi phân phối chậm hơn | Tất cả request đều chậm hoặc một dependency cụ thể là nguyên nhân |
| Queue age tăng | Công việc chờ lâu hơn | Worker đã dừng hoàn toàn |
| Connection pool gần đầy | Headroom kết nối thấp | Database không khả dụng |
| Heartbeat cũ | Dữ liệu nghiệp vụ không được cập nhật đúng hạn | Ứng dụng chính đã dừng nếu nguồn heartbeat độc lập vẫn hoạt động |

Hướng dẫn tốt dùng ngôn ngữ như “kiểm tra xem lỗi có tập trung sau release không” thay vì “rollback release lỗi” khi chưa xác nhận quan hệ.

## 2. Cấu trúc chuẩn cho hướng dẫn theo tình huống

Mỗi alert nên liên kết tới một hướng dẫn ngắn, có thể điều hướng trong lúc trực. Các tình huống phức tạp có thể dùng chung phần điều tra nền tảng nhưng vẫn cần nhánh riêng theo triệu chứng.

Một cấu trúc thực dụng gồm:

1. **Mục đích và phạm vi:** alert nào dùng hướng dẫn này, service và môi trường nào áp dụng.
2. **Ý nghĩa tín hiệu:** metric, đơn vị, cửa sổ, ngưỡng và giới hạn của phép đo.
3. **Mức phản ứng:** severity, thời gian phản hồi, owner và điều kiện mở incident.
4. **Xác minh nhanh:** bước đầu tiên để xác nhận alert còn đúng và dữ liệu còn mới.
5. **Khoanh vùng:** chia theo region, endpoint, tenant, release, dependency hoặc worker.
6. **Nhánh chẩn đoán:** giả thuyết, bằng chứng cần tìm và cách loại trừ.
7. **Hành động an toàn:** thao tác được phép, điều kiện tiên quyết và rủi ro.
8. **Escalation:** khi nào gọi đội khác, incident commander hoặc nhà cung cấp.
9. **Xác nhận phục hồi:** metric, SLI, backlog và kiểm tra nghiệp vụ cần đạt.
10. **Kết thúc và follow-up:** thông tin cần ghi lại, công việc còn lại và người sở hữu.

Không cần lặp lại toàn bộ thông tin chung của service trong mọi hướng dẫn. Hãy tham chiếu service catalog, dependency map hoặc runbook nền tảng, nhưng giữ các bước quyết định của tình huống ngay trong tài liệu mà alert mở tới.

## 3. Viết từng bước theo mẫu “mục đích — thao tác — bằng chứng — nhánh tiếp theo”

Một câu như “kiểm tra log” không đủ cụ thể. Người trực cần biết log nào, filter nào, khoảng thời gian nào và kết quả sẽ dẫn tới bước gì.

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục đích | Câu hỏi cần trả lời ở bước này |
| Thao tác | Dashboard, truy vấn hoặc lệnh đọc dữ liệu cần dùng |
| Phạm vi | Service, region, endpoint, release và khoảng thời gian |
| Bằng chứng bình thường | Kết quả nào làm giảm mức nghi ngờ |
| Bằng chứng bất thường | Kết quả nào xác nhận hoặc tăng độ tin cậy của giả thuyết |
| Nhánh tiếp theo | Nếu A thì đi đâu; nếu B thì đi đâu; nếu thiếu dữ liệu thì xử lý thế nào |

Ví dụ:

**Mục đích:** Xác định tỷ lệ 5xx tăng có còn xảy ra ở thời điểm hiện tại không.

**Thao tác:** Mở dashboard API theo đúng `service`, `environment` và `region` từ alert; xem error ratio, tổng request và số 5xx trong cửa sổ 5 phút và 30 phút.

**Bằng chứng bình thường:** Error ratio đã xuống dưới ngưỡng, traffic đủ mẫu và các cửa sổ gần đây đều ổn định.

**Bằng chứng bất thường:** Error ratio vẫn vượt ngưỡng và số lỗi tuyệt đối đủ lớn; một hoặc nhiều endpoint có lỗi tăng rõ rệt.

**Nhánh tiếp theo:** Nếu còn lỗi, chia theo endpoint và release. Nếu đã hồi phục, kiểm tra thời điểm phục hồi, backlog và giao dịch thất bại trước khi kết thúc incident. Nếu thiếu dữ liệu, chuyển sang hướng dẫn telemetry thay vì coi kết quả rỗng là 0 lỗi.

## 4. Quy trình triage chung trong những phút đầu

Trước khi đi vào nhánh chuyên biệt, người trực nên thực hiện một số bước chung:

1. **Đọc alert:** xác nhận `alertname`, severity, service, environment, region/cluster, thời điểm bắt đầu và runbook được gắn.
2. **Kiểm tra dữ liệu:** xác nhận metric còn mới, truy vấn có đủ mẫu và target/datasource đang hoạt động.
3. **Xác nhận triệu chứng:** so sánh giá trị hiện tại với ngưỡng, mức nền và cửa sổ dài hơn; kiểm tra alert có đang firing thật hay đã resolve.
4. **Đánh giá tác động:** xem SLI/SLO, request hoặc giao dịch bị ảnh hưởng, phạm vi người dùng và các region liên quan.
5. **Khoanh vùng:** tìm xem vấn đề tập trung ở endpoint, release, dependency, node, queue hay một khu vực.
6. **Kiểm tra thay đổi gần đây:** deploy, config, feature flag, thay đổi hạ tầng hoặc sự kiện từ nhà cung cấp.
7. **Chọn nhánh và gọi hỗ trợ:** thực hiện các bước đọc dữ liệu; chuyển cấp khi phạm vi vượt quyền hoặc thời gian xử lý.
8. **Ghi nhận:** cập nhật incident/ticket với thời điểm, bằng chứng, giả thuyết và quyết định.

Nếu cảnh báo có severity cao hoặc phạm vi tác động lớn, mở incident và thông báo người điều phối theo quy trình ngay khi xác nhận điều kiện cần thiết. Không trì hoãn việc huy động đội hỗ trợ chỉ để hoàn tất mọi bước chẩn đoán.

## 5. Hướng dẫn theo tình huống: tỷ lệ lỗi tăng

**Ví dụ alert:** `CheckoutHighErrorRatio` — tỷ lệ HTTP 5xx vượt 2% trong 5 phút.

### Xác minh ban đầu

- Kiểm tra tổng request và số request 5xx; bảo đảm tỷ lệ không bị chi phối bởi vài mẫu khi traffic thấp.
- Xem cả cửa sổ 5 phút và 30 phút để nhận biết lỗi mới xuất hiện hay đã kéo dài.
- Xác nhận lỗi có xảy ra ở production và đúng region/endpoint trong labels.
- Đối chiếu checkout success rate hoặc SLI liên quan để đánh giá tác động người dùng.

### Khoanh vùng và nhánh chẩn đoán

| Dấu hiệu | Điều cần kiểm tra | Hướng xử lý tiếp theo |
|---|---|---|
| Lỗi tập trung ở một endpoint | Request path, thay đổi handler, dependency mà endpoint gọi | Chuyển tới owner endpoint hoặc dependency tương ứng |
| Lỗi bắt đầu ngay sau release | Release version, change log, canary và khác biệt cấu hình | Thu thập bằng chứng, phối hợp release owner; rollback chỉ theo quy trình được phê duyệt |
| Lỗi tập trung ở một provider | Timeout, status code, latency và trang trạng thái provider | Liên hệ đội tích hợp/provider; kiểm tra fallback đã được kiểm thử |
| Lỗi ở nhiều endpoint và region | Dependency dùng chung, auth, database, network hoặc thay đổi nền tảng | Mở rộng incident và phối hợp các đội liên quan |
| Traffic thấp hoặc metric thiếu | Số mẫu, scrape, instrumentation và synthetic check | Chuyển sang nhánh xác minh telemetry; không kết luận tỷ lệ bằng 0 |

### Xác nhận phục hồi

- Error ratio và số lỗi tuyệt đối trở về vùng bình thường trong khoảng xác nhận.
- Checkout success rate phục hồi theo mục tiêu.
- Không còn backlog hoặc giao dịch thất bại cần xử lý lại.
- Kiểm tra theo region và endpoint cho thấy phạm vi đã phục hồi.

## 6. Hướng dẫn theo tình huống: latency cao

**Ví dụ alert:** `SearchLatencyP95High` — p95 latency vượt 800 ms trong 10 phút.

### Xác minh ban đầu

- Kiểm tra p50, p95 và p99 để biết chỉ một nhóm request chậm hay toàn bộ traffic bị ảnh hưởng.
- Kiểm tra request rate và số mẫu; phân vị từ ít mẫu có thể dao động mạnh.
- Chia theo endpoint, region, response class và phiên bản release.
- Đối chiếu error ratio, timeout và saturation của tài nguyên.

### Khoanh vùng và nhánh chẩn đoán

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng |
|---|---|---|
| Chỉ p99 tăng | Một nhóm request đặc biệt chậm, dữ liệu lớn hoặc retry | Trace mẫu chậm, kích thước request, endpoint |
| p50 và p95 cùng tăng | Năng lực chung hoặc dependency chậm | CPU, memory, queue, connection wait và dependency latency |
| Một region chậm | Network, node, cache hoặc dependency theo vùng | So sánh cùng endpoint ở region khác |
| Latency tăng cùng timeout | Request chờ dependency hoặc pool | Timeout breakdown, pool wait, upstream latency |
| Chỉ sau release | Thay đổi query, code path, cache hoặc config | So sánh release và trace trước/sau |

### Xác nhận phục hồi

Kiểm tra phân vị latency theo cùng phạm vi và cửa sổ, đồng thời xác nhận error ratio và timeout không tăng. Nếu p95 đã phục hồi nhưng p99 hoặc một endpoint quan trọng vẫn xấu, ghi nhận phần tác động còn lại và chưa đóng incident chỉ dựa vào một chuỗi metric.

## 7. Hướng dẫn theo tình huống: queue backlog hoặc tác vụ trễ

**Ví dụ alert:** `OrderQueueBacklogHigh` — queue depth hoặc queue age vượt giới hạn.

### Xác minh ban đầu

- Xem queue depth, tuổi phần tử cũ nhất, tốc độ enqueue và tốc độ dequeue.
- Kiểm tra consumer/worker đang hoạt động, số worker, lỗi xử lý và retry rate.
- Xác định queue hoặc partition nào có backlog; không chỉ nhìn tổng toàn hệ thống.
- Đối chiếu deadline nghiệp vụ và tỷ lệ tác vụ hoàn tất đúng hạn.

### Khoanh vùng và nhánh chẩn đoán

| Dấu hiệu | Điều cần kiểm tra | Hướng xử lý tiếp theo |
|---|---|---|
| Enqueue tăng đột biến | Campaign, batch, producer retry hoặc traffic bất thường | Xác nhận tải có hợp lệ; đánh giá khả năng hấp thụ |
| Dequeue giảm | Worker crash, concurrency, CPU/memory hoặc lỗi khởi tạo | Kiểm tra worker health và log xử lý |
| Retry tăng cao | Một loại message lỗi lặp hoặc dependency không ổn định | Xác định poison message; dùng DLQ/retry policy đã phê duyệt |
| Chỉ một partition bị kẹt | Key skew, hot partition hoặc consumer assignment | Khoanh vùng partition và owner queue platform |
| Queue depth giảm nhưng queue age vẫn cao | Một số message cũ bị kẹt hoặc thứ tự xử lý | Kiểm tra age distribution và tác vụ lâu nhất |

### Hành động và xác nhận phục hồi

Chỉ tăng worker capacity khi đã kiểm tra giới hạn downstream và khả năng xử lý đồng thời. Tăng consumer có thể làm database hoặc provider quá tải hơn. Không xóa queue hoặc bỏ message để làm số liệu đẹp. Xác nhận throughput vượt tốc độ đầu vào đủ lâu, backlog giảm, queue age về mục tiêu và tác vụ quan trọng hoàn tất đúng hạn.

## 8. Hướng dẫn theo tình huống: dependency timeout hoặc unavailable

**Ví dụ alert:** `PaymentProviderTimeoutRateHigh` hoặc `DatabaseConnectionFailuresHigh`.

### Xác minh ban đầu

- Xác định dependency cụ thể, service gọi, endpoint và vùng bị ảnh hưởng.
- Đối chiếu timeout rate, latency, lỗi kết nối và số request tới dependency.
- Kiểm tra dependency health từ góc nhìn của ứng dụng và từ nguồn độc lập nếu có.
- Xem circuit breaker, retry, connection pool và fallback state.

### Khoanh vùng và nhánh chẩn đoán

- Nếu nhiều service cùng lỗi một dependency, kiểm tra hệ thống dependency và kênh thông báo nhà cung cấp.
- Nếu chỉ một service bị lỗi, kiểm tra cấu hình client, DNS, credential, network policy và connection pool của service đó.
- Nếu lỗi chỉ ở một region, so sánh DNS/network route và endpoint provider theo vùng.
- Nếu retry tăng cùng timeout, kiểm tra nguy cơ retry storm; không tăng retry hoặc timeout một cách tùy tiện.
- Nếu circuit breaker mở, xác minh điều kiện đóng lại và cách phục hồi theo thiết kế trước khi can thiệp.

### Hành động và xác nhận phục hồi

Sử dụng fallback, failover hoặc chuyển provider chỉ khi quy trình đã được kiểm thử và người thực hiện có thẩm quyền. Xác nhận dependency response ổn định, retry giảm, circuit breaker trở lại trạng thái mong đợi và giao dịch nghiệp vụ thành công. Với thanh toán, kiểm tra idempotency và đối soát để tránh giao dịch trùng hoặc thất lạc.

## 9. Hướng dẫn theo tình huống: tài nguyên sắp cạn hoặc saturation

**Ví dụ alert:** `FilesystemSpaceLow`, `MemoryAvailableLow` hoặc `ConnectionPoolSaturationHigh`.

### Xác minh ban đầu

- Xác định tài nguyên, instance/volume/pool và giới hạn thực tế.
- Xem giá trị tuyệt đối, phần trăm sử dụng và tốc độ thay đổi.
- Ước lượng time-to-impact từ xu hướng, ghi rõ cửa sổ và giả định.
- Đối chiếu SLI, restart, OOM, GC pause, request wait hoặc lỗi ghi dữ liệu.

### Khoanh vùng và nhánh chẩn đoán

| Tín hiệu | Nhánh kiểm tra | Hành động cần cân nhắc |
|---|---|---|
| Disk giảm nhanh | Log, dữ liệu tạm, batch, retention và growth trend | Dọn dữ liệu theo retention đã duyệt hoặc mở rộng volume |
| Memory giảm dần | Working set, heap, GC, cache và leak indicators | Phối hợp owner ứng dụng; không restart diện rộng khi chưa hiểu tác động |
| Connection pool gần đầy | Active/idle, waiters, DB latency và leak | Kiểm tra connection lifecycle và giới hạn downstream |
| CPU cao kéo dài | Throughput, queue, throttling và latency | Xác định tải hợp lệ hay bất thường; đánh giá capacity |

Không xóa log hoặc dữ liệu nghiệp vụ để giải phóng dung lượng nếu chưa xác nhận retention và chính sách lưu trữ. Không tăng pool limit nếu database không có capacity tương ứng. Xác nhận headroom được phục hồi và SLI không xấu đi sau hành động.

## 10. Hướng dẫn theo tình huống: thiếu dữ liệu hoặc lỗi đánh giá

**Ví dụ alert:** `TargetScrapeFailed`, `ServiceHeartbeatStale`, `ApplicationMetricMissing` hoặc rule evaluation error.

### Xác minh ban đầu

- Phân biệt giá trị 0 với vector rỗng, dữ liệu cũ và query error.
- Kiểm tra `up`, target discovery, scrape timestamp, exporter và datasource.
- Xác định metric có được kỳ vọng luôn tồn tại hay chỉ xuất hiện khi có sự kiện.
- Đối chiếu nguồn đo độc lập như synthetic probe, log hoặc giao dịch thử.

### Khoanh vùng và nhánh chẩn đoán

- Nếu `up=0`, kiểm tra endpoint, network, exporter và scrape configuration.
- Nếu `up` biến mất, kiểm tra service discovery hoặc inventory kỳ vọng.
- Nếu scrape thành công nhưng heartbeat nghiệp vụ cũ, kiểm tra pipeline xử lý và watermark.
- Nếu query error, kiểm tra cú pháp, datasource, timeout, cardinality và quyền truy cập.
- Nếu không có traffic hợp lệ, đối chiếu lịch vận hành và synthetic check trước khi xem No Data là bình thường.

Không thay dữ liệu thiếu bằng 0 nếu chưa có bằng chứng. Khi SLI không đo được, ghi nhận khoảng không quan sát được và áp dụng chính sách dữ liệu thiếu đã thống nhất.

## 11. Dùng bảng quyết định để người trực không phải tự đoán

Một hướng dẫn theo tình huống nên có bảng quyết định ngắn ở đầu phần chẩn đoán. Ví dụ cho alert tỷ lệ lỗi:

| Kết quả xác minh | Kết luận tạm thời | Việc tiếp theo |
|---|---|---|
| Tỷ lệ lỗi còn cao, traffic đủ mẫu | Triệu chứng còn tồn tại | Mở incident theo severity và khoanh vùng endpoint/release |
| Tỷ lệ lỗi cao nhưng traffic rất thấp | Chưa đủ mẫu để kết luận quy mô | Kiểm tra số lỗi tuyệt đối và synthetic probe |
| Metric biến mất hoặc cũ | Không đủ dữ liệu để kết luận sức khỏe | Chuyển sang nhánh telemetry/data quality |
| Chỉ một region bị lỗi | Phạm vi có thể cô lập theo vùng | Kiểm tra region dependency và failover policy |
| Nhiều service cùng lỗi dependency | Có thể là sự cố dùng chung | Gọi owner dependency và điều phối incident |
| Metric đã bình thường nhưng backlog còn | Alert chính có thể đã resolve, tác động chưa hết | Tiếp tục theo dõi backlog và nghiệp vụ trước khi đóng incident |

Không nên có nhánh “không rõ thì thử restart”. Nếu dữ liệu không đủ hoặc bước xử lý vượt quyền, hướng dẫn phải chỉ rõ cách chuyển cấp và thông tin cần bàn giao.

## 12. Phân biệt bước xác minh, giảm thiểu và khắc phục lâu dài

Trong tình huống áp lực, người trực dễ nhầm việc xác minh nguyên nhân với việc khắc phục ngay. Hướng dẫn nên đánh dấu rõ ba loại hành động:

- **Xác minh:** đọc dashboard, log, trace, trạng thái dependency hoặc lịch sử deploy. Mục tiêu là xác nhận phạm vi và giả thuyết.
- **Giảm thiểu:** hành động tạm thời đã được phê duyệt để hạn chế tác động, như chuyển traffic, bật fallback hoặc giảm tải có kiểm soát.
- **Khắc phục lâu dài:** sửa code, cấu hình, capacity, instrumentation hoặc kiến trúc để loại bỏ nguyên nhân gốc.

Một runbook triage không nên biến mọi giả thuyết thành lệnh thay đổi production. Với hành động có rủi ro, cần ghi rõ điều kiện tiên quyết, người phê duyệt, phạm vi tác động, cách rollback và tiêu chí dừng. Nếu chưa có quy trình được kiểm thử, escalation tới owner có thẩm quyền là bước đúng.

## 13. Thông tin bàn giao khi chuyển cấp

Khi chuyển alert cho đội khác, gửi một gói thông tin có cấu trúc để tránh điều tra lại từ đầu:

- Alertname, severity, service, environment, region/cluster và incident ID.
- Thời điểm bắt đầu, thời gian kéo dài và trạng thái hiện tại.
- Metric, ngưỡng, cửa sổ, traffic/mẫu số và dashboard liên quan.
- Phạm vi đã xác nhận: endpoint, tenant, release, dependency hoặc node.
- Những bước đã thực hiện và kết quả cụ thể.
- Giả thuyết còn mở và bằng chứng ủng hộ/phản bác.
- Hành động đã thực hiện, người phê duyệt và tác động quan sát được.
- Việc cần đội nhận tiếp tục làm, thời hạn và kênh phản hồi.

Không chỉ ghi “đã kiểm tra, vẫn lỗi”. Nêu truy vấn hoặc dashboard, khoảng thời gian, giá trị và kết quả để đội tiếp nhận có thể tiếp tục từ đúng điểm.

## 14. Tiêu chí phục hồi và kết thúc hướng dẫn

Mỗi hướng dẫn cần xác định rõ điều kiện để dừng triage. Một alert resolved không phải lúc nào cũng đủ để kết thúc incident.

Ví dụ tiêu chí phục hồi theo tình huống:

| Tình huống | Bằng chứng phục hồi cần có |
|---|---|
| Tỷ lệ lỗi tăng | Error ratio và số lỗi tuyệt đối ổn định; SLI thành công phục hồi |
| Latency cao | p95/p99 và timeout trở lại mục tiêu trên phạm vi bị ảnh hưởng |
| Queue backlog | Queue depth giảm, queue age đạt mục tiêu và tác vụ hoàn tất đúng hạn |
| Dependency timeout | Response ổn định, retry giảm, circuit breaker và giao dịch hoạt động đúng |
| Saturation | Headroom đủ, tốc độ suy giảm dừng và không phát sinh lỗi do tài nguyên |
| Telemetry thiếu | Dữ liệu mới trở lại, scrape/heartbeat ổn định và khoảng thiếu dữ liệu được ghi nhận |

Nếu một tiêu chí chưa đạt, tiếp tục theo dõi hoặc chuyển công việc còn lại thành ticket có owner và hạn xử lý. Ghi nhận rõ ai xác nhận phục hồi và thời điểm kết thúc.

## 15. Mẫu tài liệu gắn với một alert

Có thể dùng mẫu sau khi tạo hướng dẫn mới:

```markdown
# [Alertname] — [triệu chứng và service]

## Phạm vi
- Service:
- Owner/team:
- Environment/region:
- Severity và thời gian phản hồi:

## Ý nghĩa alert
- Metric/SLI:
- Đơn vị và cửa sổ:
- Ngưỡng và thời gian duy trì:
- Giới hạn của tín hiệu:

## Xác minh nhanh
1. Thao tác:
   - Bằng chứng cần xem:
   - Bình thường nếu:
   - Bất thường nếu:
   - Tiếp theo:

## Nhánh chẩn đoán
- Dấu hiệu:
- Giả thuyết:
- Bằng chứng xác nhận/phản bác:
- Owner cần phối hợp:

## Hành động
- Xác minh chỉ đọc:
- Giảm thiểu được phê duyệt:
- Điều kiện tiên quyết và rollback:

## Escalation
- Gọi ai, khi nào:
- Thông tin bàn giao:

## Xác nhận phục hồi
- Metric/SLI:
- Thời gian ổn định:
- Công việc tồn đọng:
- Người xác nhận:
```

Mẫu này là điểm khởi đầu; điều chỉnh theo loại alert. Không giữ các mục rỗng chỉ để đủ hình thức. Nếu một trường không áp dụng, ghi rõ lý do hoặc bỏ trường theo quy ước tài liệu của đội.

## 16. Kiểm thử hướng dẫn trước khi phát hành

Hướng dẫn chỉ đáng tin khi một người khác có thể làm theo và đạt kết quả tương tự. Kiểm thử bằng các tình huống đại diện:

1. **Tình huống bình thường:** alert được kích hoạt do dữ liệu thử nhưng dịch vụ không có tác động; người trực có thể xác minh và kết thúc đúng không?
2. **Tình huống thật:** tín hiệu và SLI cùng xấu; nhánh xử lý có đưa tới đúng owner và escalation không?
3. **Tình huống phạm vi hẹp:** chỉ một region hoặc endpoint bị ảnh hưởng; hướng dẫn có khoanh vùng được không?
4. **Tình huống thiếu dữ liệu:** metric rỗng, cũ hoặc query error; hướng dẫn có tránh kết luận sai không?
5. **Tình huống dependency:** nhiều service cùng bị ảnh hưởng; có nhận ra failure domain dùng chung không?
6. **Tình huống phục hồi một phần:** alert chính resolved nhưng queue hoặc giao dịch còn tồn; hướng dẫn có giữ incident mở không?
7. **Tình huống ngoài quyền:** người trực không được phép thay đổi production; có đường escalation rõ không?

Nhờ người chưa viết tài liệu thực hiện một lần diễn tập. Ghi lại bước nào khó hiểu, dashboard nào thiếu quyền, truy vấn nào không chạy và nhánh nào không có kết quả mong đợi. Sửa tài liệu dựa trên quan sát thực tế.

## 17. Những lỗi thường gặp

- **Một runbook chung cho mọi alert:** người trực phải tự suy luận từ triệu chứng. Tạo nhánh hoặc tài liệu theo từng alertname/tình huống.
- **Chỉ lặp lại nội dung notification:** người nhận vẫn không biết bước tiếp theo. Bổ sung thao tác, bằng chứng và nhánh quyết định.
- **Giả định nguyên nhân từ tên alert:** dễ dẫn tới hành động sai. Bắt đầu bằng tín hiệu quan sát được.
- **Không nêu đơn vị và cửa sổ:** người trực không biết giá trị có ý nghĩa ra sao. Ghi metric, đơn vị, cửa sổ và mẫu số.
- **Bỏ qua traffic thấp hoặc No Data:** tỷ lệ có thể gây hiểu nhầm hoặc không đủ dữ liệu. Có nhánh kiểm tra mẫu và telemetry.
- **Không có nhánh theo region/release/dependency:** điều tra lan man. Chia phạm vi theo các chiều có thể hành động.
- **Đưa lệnh thay đổi vào bước đầu:** có thể làm sự cố nặng hơn. Bắt đầu bằng xác minh chỉ đọc và nêu điều kiện phê duyệt.
- **Không có tiêu chí phục hồi:** alert resolve bị nhầm với incident closed. Kiểm tra SLI, backlog và nghiệp vụ.
- **Không gán owner cho bước tiếp theo:** công việc bị bỏ quên sau khi chuyển cấp. Ghi rõ người/đội và hạn xử lý.
- **Không diễn tập tài liệu:** liên kết, quyền truy cập hoặc lệnh có thể lỗi khi cần dùng. Kiểm thử với người trực thực tế.

## 18. Checklist trước khi gắn hướng dẫn vào alert

- [ ] Hướng dẫn khớp với metric, biểu thức, ngưỡng và cửa sổ thực tế của alert.
- [ ] Nêu rõ triệu chứng được đo và điều chưa thể kết luận.
- [ ] Có bước xác minh đầu tiên với dashboard/truy vấn và kết quả mong đợi.
- [ ] Có nhánh theo endpoint, region, release, dependency hoặc failure domain khi cần.
- [ ] Có xử lý riêng cho traffic thấp, dữ liệu cũ, No Data và query error.
- [ ] Phân biệt thao tác xác minh, giảm thiểu và khắc phục lâu dài.
- [ ] Hành động rủi ro có điều kiện tiên quyết, quyền, phê duyệt và rollback.
- [ ] Có owner, thời gian phản hồi và điều kiện escalation.
- [ ] Có gói thông tin bàn giao đủ để đội tiếp nhận tiếp tục điều tra.
- [ ] Tiêu chí phục hồi gồm metric và tín hiệu nghiệp vụ liên quan.
- [ ] Đã diễn tập với người không viết tài liệu và cập nhật điểm gây nhầm lẫn.
- [ ] Alert rule trỏ tới đúng phiên bản hướng dẫn và liên kết còn truy cập được.

### Bài tập vận dụng

Một alert `OrderQueueBacklogHigh` firing ở production. Queue depth là 18.000, tăng 10 công việc/giây trong 15 phút; queue age lớn nhất là 12 phút, trong khi deadline nghiệp vụ là 20 phút. Worker health đang xanh nhưng dequeue rate giảm 20%. Người dùng vẫn tạo đơn thành công. Đội trực có quyền xem dashboard và log nhưng không có quyền thay đổi worker capacity.

Hãy xây dựng hướng dẫn xử lý ngắn gồm:

1. Bước xác minh đầu tiên và bằng chứng cần thu thập.
2. Ít nhất ba nhánh chẩn đoán có thể xảy ra.
3. Hành động an toàn người trực có thể thực hiện.
4. Điều kiện cần chuyển cấp cho đội sở hữu worker.
5. Tiêu chí xác nhận phục hồi trước khi đóng incident.

**Gợi ý đáp án:** Xác minh queue depth/age theo partition, enqueue/dequeue rate, worker concurrency, retry và thời điểm thay đổi gần nhất. Nếu enqueue tăng bất thường, xác minh producer/batch; nếu dequeue giảm cùng retry tăng, tìm lỗi xử lý hoặc dependency; nếu chỉ một partition có age cao, kiểm tra key skew và consumer assignment; nếu worker health xanh nhưng throughput thấp, kiểm tra pool wait, downstream latency và throttling. Người trực thu thập dashboard/log, xác định phạm vi và mở incident nếu safety margin tới deadline không đủ. Chuyển đội worker kèm số liệu, khoảng thời gian, partition, retry và thay đổi gần nhất; không tự tăng capacity khi không có quyền và chưa đánh giá downstream. Chỉ kết thúc khi throughput ổn định vượt tốc độ đầu vào, queue age dưới mục tiêu, backlog giảm và tác vụ hoàn tất đúng hạn.

## Kết luận

Hướng dẫn xử lý cần được thiết kế theo tình huống mà alert thực sự phát hiện. Bắt đầu từ hợp đồng metric và phạm vi, viết bước xác minh có bằng chứng, chia nhánh theo dấu hiệu, đánh dấu hành động an toàn và quy định rõ escalation cùng tiêu chí phục hồi. Phân biệt triệu chứng với nguyên nhân để người trực không hành động dựa trên giả định. Cuối cùng, diễn tập với dữ liệu và người trực thực tế để bảo đảm tài liệu có thể được sử dụng khi áp lực cao.
