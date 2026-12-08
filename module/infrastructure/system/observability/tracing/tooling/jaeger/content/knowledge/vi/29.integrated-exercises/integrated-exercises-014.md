# Hoàn thiện hồ sơ điều tra gồm giả thuyết, trace ID, bằng chứng và kết quả xác minh

Một cuộc điều tra tracing chỉ hoàn tất khi người khác có thể đọc lại hồ sơ, mở đúng trace, kiểm tra bằng chứng và hiểu vì sao nhóm đã chấp nhận hoặc bác bỏ từng giả thuyết. Kết luận như “payment chậm do database” chưa đủ nếu thiếu Trace ID, span liên quan, mốc thời gian, dữ liệu đối chiếu và phép thử xác minh.

Với Jaeger v2, hồ sơ điều tra cần nối ba lớp thông tin: **câu hỏi vận hành**, **bằng chứng quan sát được trong trace/span**, và **kết quả xác minh bằng dữ liệu hoặc phép thử độc lập**. Trace ID định vị một lần thực thi; Span ID và Parent Span ID xác định đoạn xử lý; attributes, events, status và timestamps cung cấp dữ kiện. Log, metric, deployment history và dữ liệu dependency có thể bổ sung ngữ cảnh, nhưng phải ghi rõ nguồn và thời điểm.

Bài thực hành này hướng dẫn tạo hồ sơ có thể kiểm chứng từ lúc nhận cảnh báo tới lúc kết luận: chọn trace đại diện, lập giả thuyết có thể bác bỏ, thu thập bằng chứng, phân tích timeline, ghi dữ liệu trái chiều, đánh giá độ tin cậy và bàn giao kết quả.

## 1. Mục tiêu và tiêu chí của hồ sơ điều tra

Hồ sơ điều tra là bản ghi có cấu trúc về một sự cố hoặc câu hỏi hiệu năng. Nó không chỉ lưu kết luận mà còn lưu đường đi từ quan sát ban đầu tới quyết định cuối cùng.

Một hồ sơ đạt yêu cầu cần trả lời:

- **Điều gì đã xảy ra?** Mô tả triệu chứng, phạm vi ảnh hưởng và khoảng thời gian.
- **Đã kiểm tra trường hợp nào?** Ghi Trace ID, service, operation, môi trường và thời điểm.
- **Nhóm đang kiểm tra giả thuyết nào?** Mỗi giả thuyết phải có dự đoán có thể kiểm chứng.
- **Bằng chứng nào ủng hộ hoặc bác bỏ?** Chỉ ra span, attributes, events, logs, metrics hoặc phép thử cụ thể.
- **Điều gì đã được xác minh?** Tách kết quả quan sát khỏi suy luận.
- **Điều gì vẫn chưa biết?** Nêu giới hạn do sampling, trace thiếu span, clock skew hoặc dữ liệu không đủ.
- **Bước tiếp theo là gì?** Ghi hành động, owner và điều kiện đóng điều tra.

Hồ sơ tốt có thể được tái hiện bởi một kỹ sư khác mà không cần dựa vào trí nhớ của người điều tra. Người đọc phải biết cách tìm lại trace, hiểu dữ liệu đến từ đâu và nhận ra phần nào là kết luận có bằng chứng, phần nào chỉ là giả thuyết.

### 1.1. Phân biệt observation, hypothesis và conclusion

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Observation | Dữ kiện đã quan sát trực tiếp | Span POST /charge có duration 1,8 giây trong trace đã ghi |
| Hypothesis | Giải thích đang được kiểm tra | Payment API chờ database nên kéo dài request |
| Conclusion | Kết quả sau khi kiểm tra | Database client span chiếm 1,4 giây và log cùng thời điểm ghi nhận pool wait; giả thuyết được ủng hộ |

Không viết giả thuyết thành sự thật trước khi có phép thử. Cũng không nâng một tương quan thành quan hệ nhân quả nếu trace chỉ cho thấy hai sự kiện xảy ra gần nhau.

## 2. Xác định phạm vi điều tra

Bắt đầu bằng câu hỏi vận hành cụ thể:

- Vì sao p95 latency của checkout-api tăng sau lần triển khai gần nhất?
- Vì sao một tỷ lệ request tới payment-api trả lỗi timeout?
- Vì sao trace có client span nhưng không có server span downstream?
- Vì sao thời gian xử lý consumer tăng dù producer vẫn publish đều?
- Vì sao cùng operation có thời gian khác nhau giữa các request?

Ghi rõ phạm vi để tránh mở rộng điều tra quá sớm.

### 2.1. Thông tin đầu vào

| Trường | Nội dung cần ghi |
| --- | --- |
| Incident/question ID | Mã sự cố hoặc mã yêu cầu điều tra |
| Môi trường | Production, staging, development hoặc cluster cụ thể |
| Service và operation | Thành phần được cảnh báo hoặc người dùng báo lỗi |
| Thời gian | Khoảng bắt đầu/kết thúc, luôn ghi timezone hoặc UTC |
| Triệu chứng | Latency, error rate, missing spans, throughput hoặc kết quả sai |
| Phạm vi ảnh hưởng | Tất cả request, một tenant, một region hay một nhóm operation |
| Nguồn phát hiện | Alert, dashboard, support ticket, log hoặc phản ánh người dùng |
| Baseline | Giá trị bình thường và khoảng thời gian đối chiếu |
| Phiên bản | Jaeger image/release, ứng dụng, SDK và deployment revision nếu biết |

Dùng UTC trong hồ sơ để đối chiếu log và metric từ nhiều hệ thống. Nếu dashboard hiển thị local time, ghi rõ timezone và chuyển đổi mốc thời gian khi lập timeline. Sai lệch timezone có thể khiến người điều tra ghép nhầm span với log của request khác.

### 2.2. Chuyển câu hỏi rộng thành câu hỏi có thể trả lời

Câu hỏi “hệ thống chậm vì sao?” quá rộng. Hãy chuyển thành:

> Trong khoảng 10:05–10:20 UTC, p95 của request POST /checkout trên checkout-api tăng. Thành phần nào đóng góp phần thời gian tăng thêm: xử lý nội bộ, payment-api, database hay hàng đợi?

Câu hỏi này xác định service, operation, thời gian và nhóm nguyên nhân cần phân biệt. Trace giúp tìm đường thực thi cụ thể; metric cung cấp bức tranh tổng thể để xác định trường hợp có tính đại diện.

## 3. Chọn trace đại diện và lưu định danh

Không nên chọn trace đầu tiên tìm thấy rồi coi nó đại diện cho toàn bộ sự cố. Một trace đơn lẻ mô tả một lần thực thi; nó có thể bất thường, thiếu span hoặc bị ảnh hưởng bởi sampling.

Trong Jaeger UI:

1. Chọn đúng service và operation.
2. Đặt time range khớp khoảng cảnh báo, có xét timezone.
3. Lọc theo error, duration hoặc tag nếu phù hợp.
4. Mở một trace chậm và một trace bình thường trong cùng khoảng hoặc baseline gần nhất.
5. Nếu có thể, lấy nhiều trace thuộc cùng nhóm request để xác định mẫu lặp lại.
6. Lưu Trace ID đầy đủ của từng trace, không chỉ tên service hoặc URL tìm kiếm.

Một hồ sơ nên có ít nhất một trace lỗi/chậm và một trace đối chứng khi dữ liệu cho phép. Với sự cố theo tỷ lệ, ghi số lượng trace đã xem và cách chọn mẫu. Không chỉ chọn những trace phù hợp giả thuyết ban đầu.

### 3.1. Ghi Trace ID, Span ID và Parent Span ID

| Định danh | Dùng để làm gì | Cách ghi |
| --- | --- | --- |
| Trace ID | Định danh toàn bộ trace | Ghi đầy đủ, giữ nguyên chữ số/hex |
| Span ID | Định danh một span trong trace | Ghi span gây lỗi hoặc chiếm thời gian |
| Parent Span ID | Xác định span cha | Dùng kiểm tra quan hệ và đường gọi |
| Service name | Xác định service tạo span | Đối chiếu Resource attributes |
| Span name | Operation được instrument | Ghi nguyên văn tên span |
| Span kind | Internal, client, server, producer, consumer | Giúp hiểu vai trò span |
| Start/end time | Xác định thời gian và thứ tự | Ghi timestamp và duration |

Ví dụ định danh giả lập:

~~~text
Incident: OBS-2026-041
Slow trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Normal trace ID: 8a3c1d9e7b6f4a2c9d0e1f23456789ab
Service: checkout-api
Operation: POST /checkout
Suspect span ID: 00f067aa0ba902b7
Parent span ID: 9c7a1b2d3e4f5061
Environment: production-eu
Window: 2026-12-09 10:05–10:20 UTC
~~~

Các ID trên chỉ là dữ liệu minh họa. Trong hồ sơ thật, copy Trace ID từ Jaeger thay vì tự tạo hoặc rút gọn. Trace ID không phải bằng chứng về danh tính người dùng; không dùng nó thay cho user ID hay mã đơn hàng.

### 3.2. Lưu đường dẫn truy cập trace

Ngoài Trace ID, ghi cách mở lại trace:

- Jaeger base URL và môi trường.
- Trace ID đầy đủ.
- Query filters đã dùng.
- Time range và timezone.
- Link trực tiếp nếu UI cung cấp URL ổn định.
- Tenant context hoặc quyền truy cập cần thiết để người nhận mở được trace.

Không chỉ lưu URL có query tạm thời hoặc session token. Nếu URL phụ thuộc login/session, ghi thêm Trace ID và các bước tìm lại.

## 4. Đọc trace từ tổng quan tới chi tiết

Sau khi mở trace, không vội kết luận từ span dài nhất. Đọc theo thứ tự:

1. Kiểm tra Trace ID và tổng thời lượng.
2. Xác định root span và các service tham gia.
3. Xem cây parent-child hoặc trace graph.
4. Tìm span error, timeout hoặc status bất thường.
5. Xác định critical path và các nhánh chạy song song.
6. Mở span chi tiết để xem attributes, events, links và status.
7. So sánh với trace bình thường cùng operation.

### 4.1. Phân biệt duration và self time

Duration của một span là khoảng thời gian từ start tới end. Nó có thể bao gồm thời gian chờ các lời gọi con. Không cộng duration của mọi span trong trace để suy ra tổng request time, vì span lồng nhau hoặc chạy song song có thể chồng thời gian.

Self time là phần thời gian của span không được giải thích bởi các span con theo cách tính của công cụ phân tích. Khi đọc Jaeger, kiểm tra cách UI hiển thị duration, critical path và thời gian đóng góp. Một span dài chưa chắc chính nó tiêu thụ CPU; nó có thể đang chờ network, lock, queue hoặc dependency.

Ví dụ:

~~~text
checkout-api POST /checkout       2,000 ms
├── validate-cart                   80 ms
├── payment-api POST /charge      1,650 ms
│   ├── auth-provider call          120 ms
│   └── database query            1,380 ms
└── publish-order                   90 ms
~~~

Đây là sơ đồ minh họa đơn giản. Span con có thể chồng thời gian; số liệu thực tế cần được đọc từ timestamps và quan hệ span. Không cộng duration của các span nếu chúng không chạy tuần tự.

### 4.2. Xem attributes, events và status

Với span nghi vấn, lưu các trường liên quan:

- service.name, service.namespace, deployment.environment hoặc Resource attributes tương ứng.
- Span name, Span kind, status code và status description.
- HTTP method, route, response status hoặc các HTTP attributes theo semantic conventions đang dùng.
- RPC system, service/method và status nếu là RPC.
- Database system, operation và thuộc tính không nhạy cảm.
- Events tại thời điểm retry, exception, timeout hoặc queue transition.
- Links nếu span liên kết với trace khác hoặc công việc bất đồng bộ.

Semantic conventions có thể thay đổi theo phiên bản instrumentation. Ghi tên attribute thực tế trong trace; không tự đổi tên rồi làm mất bằng chứng gốc.

## 5. Xây dựng giả thuyết có thể kiểm chứng

Một giả thuyết hữu ích có ba phần:

1. Cơ chế được cho là gây ra triệu chứng.
2. Dấu hiệu cụ thể dự kiến thấy nếu giả thuyết đúng.
3. Dấu hiệu sẽ bác bỏ hoặc làm giả thuyết yếu đi.

| Mã | Giả thuyết | Dự đoán nếu đúng | Dấu hiệu bác bỏ |
| --- | --- | --- | --- |
| H1 | Database chậm làm payment API kéo dài | DB client span dài; log/metric DB cùng thời điểm tăng latency | DB span ngắn, backend latency bình thường |
| H2 | Payment API retry nhiều | Có nhiều attempt/event hoặc span lặp, tổng duration tăng | Chỉ một attempt và không có retry signal |
| H3 | Connection pool cạn | Span chờ lấy connection hoặc metric pool wait tăng | Pool utilization thấp và không có wait |
| H4 | Network giữa checkout và payment có vấn đề | Client span dài nhưng server span ngắn hoặc request đến muộn | Server span và network timing không cho thấy khoảng trễ |
| H5 | Trace bị thiếu do sampling/export | Metric drop/export error hoặc sampled flag không nhất quán | Span đầy đủ ở SDK/collector và không có dấu hiệu drop |

Không tạo quá nhiều giả thuyết giống nhau. Bắt đầu với những nguyên nhân có khả năng phân biệt bằng dữ liệu hiện có. Nếu hai giả thuyết cùng dự đoán một dấu hiệu, bổ sung phép thử giúp tách chúng.

### 5.1. Viết giả thuyết dưới dạng câu có thể bác bỏ

Tránh câu chung chung như “database có vấn đề”. Viết:

> H1: Trong các request POST /checkout chậm, span gọi database của payment-api chiếm ít nhất một nửa phần thời gian tăng thêm so với trace đối chứng. Nếu span database ngắn hoặc không tăng so với baseline, H1 không được ủng hộ.

Câu này có điều kiện quan sát và tiêu chí bác bỏ. Nhóm điều tra nên thống nhất trước thế nào là “chiếm phần lớn” để tránh thay đổi tiêu chí sau khi xem kết quả.

## 6. Lập sổ bằng chứng (evidence ledger)

Mỗi bằng chứng cần một mã riêng để người đọc có thể tham chiếu từ giả thuyết và kết luận. Bằng chứng phải chứa nguồn, thời gian, phạm vi, dữ liệu quan sát và ý nghĩa giới hạn.

| Evidence ID | Nguồn | Định danh/phạm vi | Quan sát | Hỗ trợ hoặc bác bỏ |
| --- | --- | --- | --- | --- |
| E1 | Jaeger trace | Trace ID đầy đủ, Span ID | DB client span duration 1,38 s | Ủng hộ H1 |
| E2 | Jaeger trace đối chứng | Trace ID đối chứng, cùng operation | DB span 90 ms | Ủng hộ so sánh H1 |
| E3 | DB metrics | Dashboard, time window UTC | Connection wait tăng trong cùng khoảng | Ủng hộ H1/H3 |
| E4 | Payment logs | Query/filter và log timestamp | Retry count bằng 1 | Làm H2 yếu đi |
| E5 | Deployment history | Revision và rollout time | Payment image thay đổi trước cảnh báo | Gợi ý điều tra thay đổi, chưa chứng minh nguyên nhân |

Một bằng chứng không nên chỉ ghi “xem Jaeger” hoặc “metric tăng”. Hãy ghi Trace ID, Span ID, query, dashboard panel, log filter hoặc tên metric và time range. Nếu dữ liệu không thể chia sẻ, ghi vị trí lưu, quyền truy cập và cách người có quyền mở lại.

### 6.1. Ghi nguồn gốc của bằng chứng

Ghi tối thiểu:

- Nguồn dữ liệu: Jaeger, application log, database metric, Kubernetes event, deployment record hoặc synthetic test.
- Môi trường/cluster/namespace.
- Thời điểm lấy và timezone.
- Query/filter đã dùng.
- Định danh liên quan: Trace ID, Span ID, Pod, Deployment revision hoặc request ID đã được làm sạch.
- Người hoặc hệ thống thu thập.
- Ảnh chụp/export có được che dữ liệu nhạy cảm hay không.

Không sửa nội dung gốc của log/span khi trích dẫn. Nếu cần rút gọn, giữ bản gốc ở nơi có kiểm soát và ghi rõ đoạn trích đã lược bỏ gì.

## 7. Đối chiếu trace với log, metric và thay đổi hệ thống

Trace cho thấy đường đi của một request; log giải thích sự kiện trong từng thành phần; metric cho thấy xu hướng và phạm vi; deployment history cho biết thay đổi nào xảy ra gần thời điểm sự cố. Kết hợp các nguồn để kiểm tra giả thuyết, nhưng không coi sự trùng thời gian là bằng chứng nhân quả.

### 7.1. Trace với log

Nếu ứng dụng ghi trace_id và span_id trong structured log, có thể tìm log của đúng span. Đối chiếu:

- Exception hoặc timeout có cùng Trace ID/Span ID không?
- Log xuất hiện trong khoảng start/end của span hay ngoài khoảng đó?
- Có retry, fallback hoặc circuit breaker event không?
- Log có chỉ ra thời gian chờ connection, DNS, TLS hoặc downstream không?

Nếu log không chứa trace context, dùng timestamp, service, operation và request correlation ID để thu hẹp phạm vi, nhưng ghi rõ mức độ ghép nối yếu hơn. Không gán log cho trace chỉ vì timestamp gần nhau nếu có nhiều request đồng thời.

### 7.2. Trace với metric

Metric trả lời câu hỏi “hiện tượng có phổ biến không?”. Một DB span dài có thể là request cá biệt; DB p95 tăng trên toàn service cùng lúc là bằng chứng rộng hơn.

Đối chiếu cùng time window:

- Request rate và error rate.
- p50/p95/p99 latency theo service/route.
- Database query latency và connection pool utilization.
- Queue depth, consumer lag và retry.
- CPU, memory, throttling và network saturation.
- Collector accepted/rejected spans, exporter errors và queue utilization nếu nghi ngờ mất dữ liệu tracing.

Metric aggregation có thể dùng cửa sổ thời gian khác trace timestamps. Ghi rõ resolution và scrape interval để tránh kết luận metric không tăng chỉ vì spike ngắn bị làm mờ.

### 7.3. Trace với deployment/configuration

Ghi deployment revision, image digest, config checksum và thời điểm rollout. So sánh trace trước/sau thay đổi với cùng operation và tải tương đương. Một thay đổi xảy ra trước sự cố là tín hiệu để điều tra, chưa đủ chứng minh thay đổi đó gây lỗi.

Nếu thay đổi sampling, propagator, exporter hoặc storage, đưa nó vào timeline. Những thay đổi này có thể làm thay đổi trace completeness mà không làm thay đổi latency thực của ứng dụng.

## 8. Xây timeline sự cố

Timeline giúp người khác thấy thứ tự sự kiện và phân biệt nguyên nhân có thể với hậu quả.

| Thời điểm UTC | Sự kiện | Nguồn | Evidence ID |
| --- | --- | --- | --- |
| 10:04:52 | Deployment payment-api revision mới hoàn tất | Deployment history | E5 |
| 10:05:10 | p95 POST /checkout vượt ngưỡng | Metrics dashboard | E3 |
| 10:06:21 | Trace chậm đầu tiên được chọn | Jaeger | E1 |
| 10:07:03 | DB client span trong trace chậm dài 1,38 s | Jaeger | E1 |
| 10:08:15 | Connection wait tăng | DB metrics | E3 |
| 10:12:00 | Canary được rollback trong staging theo runbook | Change record | E6 |
| 10:14:30 | Latency trở về gần baseline | Metrics dashboard | E7 |

Thời gian trong bảng chỉ là ví dụ. Trong điều tra thật, không ghi hành động chưa xảy ra như đã hoàn thành. Phân biệt timestamp của sự kiện, timestamp log được ghi và timestamp người điều tra thu thập bằng chứng.

### 8.1. Clock skew và thời gian span

Các service có thể lệch đồng hồ. Nếu span con có start time trước parent hoặc kết thúc sau parent theo cách không hợp lý, kiểm tra clock synchronization, collector timestamps và instrumentation. Không sửa timestamp trong hồ sơ để làm cây span trông hợp lý.

Khi có clock skew, dùng trace structure, parent relationship và log correlation cùng các nguồn thời gian khác. Ghi nhận sai lệch có thể có và giảm độ tin cậy của kết luận về thứ tự tuyệt đối.

## 9. Phân tích tình huống mẫu từ đầu tới cuối

Giả sử alert báo p95 của POST /checkout tăng từ 450 ms lên 2,1 s trong production. Mục tiêu là xác định phần thời gian tăng thêm đến từ payment service, database hay network.

### 9.1. Quan sát ban đầu

- E1: Một trace chậm có tổng duration 2,0 s.
- E2: Trace đối chứng cùng operation có duration 470 ms.
- Trong trace chậm, client span từ checkout-api tới payment-api dài 1,65 s.
- Server span của payment-api cũng dài gần tương đương.
- Trong server span có child DB span dài 1,38 s.
- Metric DB connection wait tăng trong cùng cửa sổ.

Các quan sát khiến H1 (database chậm) và H3 (connection pool wait) đáng kiểm tra. Client span dài và server span dài tương đương làm giả thuyết network-only yếu hơn, nhưng chưa loại bỏ hoàn toàn network delay.

### 9.2. Phép thử xác minh

1. Chọn thêm các trace chậm cùng route trong cùng time window.
2. So sánh DB span duration với trace bình thường.
3. Đối chiếu log database client theo Trace ID/Span ID.
4. Kiểm tra connection pool wait metric và pool saturation.
5. Kiểm tra query latency ở backend để phân biệt thời gian chờ connection với thời gian thực thi query.
6. Đối chiếu deployment/config change của payment service.
7. Nếu có thể, chạy synthetic request trong staging với cùng cấu hình và đo lại sau khi thay đổi giới hạn pool hoặc tải thử.

### 9.3. Kết quả giả định

Giả sử log client xác nhận thời gian chờ lấy connection tăng, trong khi query execution time không tăng đáng kể. Khi đó, kết luận phù hợp là “bằng chứng ủng hộ connection pool contention ở payment-api” chứ không phải “database query chậm”.

Nếu sau khi điều chỉnh pool trong staging, DB client span giảm và p95 checkout trở về gần baseline dưới cùng workload, độ tin cậy tăng thêm. Vẫn cần ghi rõ thay đổi nào được thử, tải thử ra sao và kết quả có thể lặp lại hay không.

### 9.4. Kết luận có giới hạn

Một kết luận tốt nêu:

- Điều đã xác minh.
- Bằng chứng trực tiếp.
- Giả thuyết được ủng hộ/bác bỏ.
- Phần chưa xác minh.
- Hành động tiếp theo và tiêu chí theo dõi.

Không kết luận toàn bộ production đã được khắc phục chỉ từ một lần thử staging. Ghi “đã xác minh trong staging” nếu chưa có quan sát sau rollout production.

## 10. Xử lý trace thiếu span hoặc dữ liệu không đầy đủ

Trace không phải lúc nào cũng chứa toàn bộ span của request. Sampling, instrumentation gap, exporter queue, Collector processor, storage delay và retention đều có thể làm dữ liệu thiếu.

Khi thiếu span:

1. Kiểm tra Trace ID có giống nhau giữa các span còn lại không.
2. Kiểm tra sampled flag và sampling policy ở SDK.
3. Kiểm tra SDK exporter và OTLP receiver metrics.
4. Kiểm tra Collector processor drop, exporter error và queue.
5. Kiểm tra storage indexing/visibility delay.
6. Kiểm tra retention và khoảng thời gian truy vấn.
7. So sánh log/metric để xem request có thực sự đi qua service bị thiếu hay không.

Ghi trạng thái bằng chứng là INCOMPLETE nếu không đủ dữ liệu. Không tự tạo span hoặc suy diễn thời gian cho đoạn bị thiếu. Nếu trace bị chia thành nhiều Trace ID, điều tra context propagation riêng; nếu cùng Trace ID nhưng span vắng mặt, ưu tiên kiểm tra sampling/export/storage.

### 10.1. Bằng chứng âm cần ghi rõ

“Không tìm thấy span” không đồng nghĩa “service không được gọi”. Có thể request không tới service, span không được tạo, span bị sample/drop, export thất bại hoặc dữ liệu chưa hiển thị. Ghi chính xác phạm vi tìm kiếm, time range, query filter và các nguồn độc lập đã kiểm tra.

## 11. Đánh giá giả thuyết và mức độ tin cậy

Sau khi thu thập bằng chứng, cập nhật trạng thái từng giả thuyết:

| Trạng thái | Ý nghĩa | Cách ghi |
| --- | --- | --- |
| CONFIRMED | Có phép thử/bằng chứng trực tiếp xác nhận cơ chế trong phạm vi đã nêu | Ghi bằng chứng và phạm vi xác nhận |
| SUPPORTED | Nhiều bằng chứng phù hợp nhưng chưa chứng minh đầy đủ nhân quả | Nêu bằng chứng còn thiếu |
| REJECTED | Dữ liệu trái với dự đoán của giả thuyết | Ghi bằng chứng bác bỏ |
| INCONCLUSIVE | Dữ liệu thiếu, mâu thuẫn hoặc phép thử chưa phân biệt được | Nêu giới hạn và bước tiếp theo |
| NOT_TESTED | Chưa thực hiện phép thử | Không đưa vào kết luận |

Có thể dùng mức tin cậy High/Medium/Low, nhưng phải giải thích tiêu chí:

- **High**: có trace lặp lại, log/metric độc lập và phép thử tái hiện/khắc phục phù hợp.
- **Medium**: nhiều trace ủng hộ cùng một cơ chế nhưng chưa có phép thử nhân quả.
- **Low**: chỉ có một trace, dữ liệu thiếu hoặc kết luận chủ yếu dựa trên tương quan.

Độ tin cậy không thay thế trạng thái giả thuyết. Một giả thuyết có thể SUPPORTED với độ tin cậy Medium; không nên ghi CONFIRMED nếu chưa có bằng chứng đủ mạnh.

## 12. Ghi nhận dữ liệu trái chiều và giới hạn

Hồ sơ đáng tin cậy phải giữ cả bằng chứng không ủng hộ kết luận. Ví dụ, nếu DB span dài ở một trace nhưng các trace chậm khác không có DB latency, cần ghi nhận và xem xét nhiều nguyên nhân hoặc phân nhóm request.

Các giới hạn thường gặp:

- Sampling rate thấp khiến mẫu trace không đại diện.
- Trace thiếu span ở một số service.
- Attributes bị redact hoặc không được instrument.
- Clock skew làm timeline không chính xác.
- Metric scrape interval quá dài để bắt spike ngắn.
- Log không có Trace ID/Span ID để correlation.
- Storage indexing delay khiến trace xuất hiện muộn.
- Query filters bỏ sót service hoặc operation.
- Deployment history không phản ánh config thay đổi ngoài GitOps.

Không xóa evidence trái chiều khỏi hồ sơ. Ghi cách nó ảnh hưởng tới mức tin cậy và giả thuyết nào cần mở lại.

## 13. Bảo vệ dữ liệu trong hồ sơ điều tra

Trace và log có thể chứa dữ liệu nhạy cảm như URL có token, user ID, email, SQL statement, exception message hoặc baggage. Hồ sơ cần đủ để tái hiện kỹ thuật nhưng không sao chép dữ liệu vượt quá nhu cầu.

Nguyên tắc:

- Chỉ ghi attributes cần thiết để giải thích giả thuyết.
- Redact token, session ID, email và dữ liệu cá nhân.
- Không đưa raw request/response body vào hồ sơ nếu không có phê duyệt và biện pháp bảo vệ.
- Dùng nơi lưu trữ có quyền truy cập và retention phù hợp.
- Ghi Trace ID/Span ID thay vì sao chép toàn bộ span payload.
- Nếu đính kèm screenshot, che thông tin nhạy cảm và ghi thời điểm chụp.
- Không đặt credential trong URL hoặc lệnh curl được lưu trong hồ sơ.
- Không coi Trace ID là bí mật xác thực, nhưng vẫn quản lý link truy cập theo quyền đọc telemetry.

Nếu cần chia sẻ với bên ngoài, tạo bản đã làm sạch và giữ bản đầy đủ trong hệ thống nội bộ có kiểm soát.

## 14. Mẫu hồ sơ điều tra có thể tái sử dụng

Có thể dùng mẫu dưới đây cho incident, performance review hoặc troubleshooting. Thay giá trị ví dụ bằng dữ liệu thực tế; xóa phần không áp dụng nhưng giữ trạng thái NOT_TESTED hoặc N/A để người đọc biết phạm vi đã xét.

~~~markdown
# Hồ sơ điều tra: <incident-id> — <mô tả ngắn>

## 1. Tóm tắt
- Trạng thái: OPEN / INVESTIGATING / VERIFIED / MITIGATED / CLOSED
- Môi trường:
- Service / operation:
- Thời gian UTC:
- Triệu chứng:
- Phạm vi ảnh hưởng:
- Người phụ trách:

## 2. Câu hỏi điều tra
- Câu hỏi chính:
- Baseline:
- Tiêu chí xác minh:

## 3. Trace được chọn
| Loại | Trace ID | Service / operation | Duration | Lý do chọn |
|---|---|---|---:|---|
| Chậm/lỗi | <full-trace-id> | | | |
| Đối chứng | <full-trace-id> | | | |

## 4. Giả thuyết
| ID | Giả thuyết | Dự đoán | Phép thử bác bỏ | Trạng thái |
|---|---|---|---|---|
| H1 | | | | NOT_TESTED |

## 5. Sổ bằng chứng
| Evidence ID | Nguồn | Trace/Span/query/time range | Quan sát | Liên quan giả thuyết |
|---|---|---|---|---|
| E1 | Jaeger | | | |

## 6. Timeline UTC
| Thời điểm | Sự kiện | Nguồn | Evidence ID |
|---|---|---|---|
| | | | |

## 7. Kết quả xác minh
- Giả thuyết được ủng hộ:
- Giả thuyết bị bác bỏ:
- Phép thử đã chạy:
- Kết quả trước/sau:
- Độ tin cậy và lý do:

## 8. Dữ liệu thiếu / giới hạn
- Sampling:
- Missing spans:
- Clock skew:
- Retention/index delay:
- Nguồn chưa kiểm tra:

## 9. Kết luận
- Điều đã xác minh:
- Điều chưa thể kết luận:
- Tác động:
- Hành động tiếp theo:

## 10. Bàn giao
- Owner:
- Due date:
- Runbook / change / incident link:
- Điều kiện đóng:
~~~

Mẫu này tách riêng giả thuyết, bằng chứng và kết quả. Người điều tra có thể bổ sung link Jaeger, dashboard và log search mà không làm lẫn dữ kiện với nhận định.

## 15. Quy trình thực hành từ alert tới hồ sơ hoàn chỉnh

Thực hiện bài tập trên staging hoặc tập trace được phép truy cập:

1. Chọn một alert hoặc câu hỏi hiệu năng có service và time window rõ.
2. Ghi baseline và phạm vi ảnh hưởng.
3. Mở Jaeger, tìm ít nhất một trace chậm/lỗi và một trace đối chứng nếu có.
4. Copy đầy đủ Trace ID; xác định Span ID và Parent Span ID của các span liên quan.
5. Đọc root span, cây span, critical path, duration, attributes, events và status.
6. Viết từ hai tới bốn giả thuyết có dự đoán và tiêu chí bác bỏ.
7. Tạo evidence ledger; mỗi dòng có nguồn, query, time range và Evidence ID.
8. Đối chiếu log theo Trace ID/Span ID và metric cùng khoảng UTC.
9. Ghi deployment/config changes và các sự kiện liên quan.
10. Thực hiện phép thử có thể phân biệt các giả thuyết; không thay đổi production khi chưa có quy trình phê duyệt.
11. Cập nhật trạng thái giả thuyết, bao gồm evidence trái chiều và giới hạn.
12. Viết kết luận theo mức độ đã xác minh, không khẳng định vượt quá bằng chứng.
13. Điền mẫu hồ sơ và nhờ một người khác mở lại trace, kiểm tra các Evidence ID.
14. Đóng hồ sơ khi câu hỏi đã được trả lời hoặc chuyển rõ phần chưa xác minh sang owner tiếp theo.

### 15.1. Tiêu chí hoàn thành bài tập

Bài tập đạt khi:

- Trace ID có thể mở lại trong đúng môi trường.
- Span nghi vấn được định vị bằng Span ID và Parent Span ID.
- Có trace đối chứng hoặc giải thích vì sao không có.
- Mỗi giả thuyết có dự đoán và tiêu chí bác bỏ.
- Evidence ledger có nguồn và mốc thời gian.
- Kết luận phân biệt dữ kiện, suy luận và phần chưa biết.
- Dữ liệu nhạy cảm đã được làm sạch.
- Người khác có thể tái hiện ít nhất các bước kiểm tra chính.

## 16. Lỗi thường gặp khi lập hồ sơ

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ ghi tên service, không ghi Trace ID | Người khác không mở lại đúng trace | Lưu Trace ID đầy đủ và môi trường |
| Chọn một trace rồi suy rộng toàn hệ thống | Mẫu không đại diện | So sánh nhiều trace và metric |
| Ghi giả thuyết như kết luận | Dẫn dắt điều tra sai | Dùng trạng thái và tiêu chí bác bỏ |
| Chỉ lưu screenshot | Thiếu dữ liệu để kiểm tra span/attributes | Ghi ID, query và nguồn gốc |
| Cộng duration của span lồng nhau | Tính sai tổng thời gian | Đọc critical path và overlap |
| Bỏ qua trace đối chứng | Không biết điều gì khác baseline | Chọn request bình thường tương đương |
| Không ghi timezone | Ghép nhầm log và metric | Chuẩn hóa UTC |
| Bỏ qua evidence trái chiều | Kết luận thiên lệch | Ghi dữ liệu phản bác và giới hạn |
| Nhầm missing span với service không được gọi | Xác định sai nguyên nhân | Kiểm tra sampling, exporter và log |
| Đưa raw payload nhạy cảm vào ticket | Rò rỉ dữ liệu | Redact và giới hạn quyền |
| Không ghi phép thử xác minh | Không chứng minh được cơ chế | Lưu input, điều kiện và kết quả trước/sau |

## 17. Checklist rà soát trước khi bàn giao

- [ ] Câu hỏi điều tra và phạm vi ảnh hưởng được mô tả rõ.
- [ ] Môi trường, service, operation và time window có timezone.
- [ ] Baseline hoặc lý do không có baseline đã được ghi.
- [ ] Trace ID đầy đủ của trace chính và trace đối chứng đã được lưu.
- [ ] Span ID, Parent Span ID và Span kind của span liên quan đã được ghi.
- [ ] Attributes, events, status và timestamps cần thiết có Evidence ID.
- [ ] Giả thuyết có dự đoán và điều kiện bác bỏ.
- [ ] Evidence ledger phân biệt observation với interpretation.
- [ ] Log, metric và deployment changes đã được đối chiếu khi phù hợp.
- [ ] Timeline dùng UTC và không che giấu clock skew.
- [ ] Sampling, missing spans và storage visibility đã được xem xét.
- [ ] Bằng chứng trái chiều và giới hạn được ghi lại.
- [ ] Kết luận nêu đúng mức xác minh và độ tin cậy.
- [ ] Secret, token và dữ liệu cá nhân đã được redact.
- [ ] Người nhận có thể mở lại trace và lặp lại các kiểm tra chính.
- [ ] Owner, hành động tiếp theo và điều kiện đóng được ghi rõ.

Một hồ sơ điều tra hoàn chỉnh không cần dài hơn mức cần thiết; nó cần đủ định danh, nguồn dữ liệu và lập luận để người khác kiểm tra được. Khi Trace ID dẫn tới đúng trace, Evidence ID dẫn tới đúng span/log/metric, giả thuyết có phép thử bác bỏ và kết luận nêu rõ giới hạn, kết quả điều tra có thể được bàn giao, xem lại và dùng làm tri thức vận hành cho những sự cố tiếp theo.
