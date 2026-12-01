# Đặt thời hạn lưu giữ, tỷ lệ lấy mẫu và quyền truy cập dữ liệu

Dữ liệu quan sát giúp đội vận hành hiểu điều gì đã xảy ra trong hệ thống, xác định nguyên nhân sự cố và chứng minh dịch vụ có đáp ứng mục tiêu hay không. Tuy nhiên, log, metric, trace và sự kiện có thể tăng rất nhanh. Nếu giữ mọi dữ liệu vô thời hạn, chi phí lưu trữ và truy vấn tăng, phạm vi dữ liệu nhạy cảm mở rộng và việc tìm tín hiệu quan trọng trở nên khó khăn. Nếu xóa quá sớm hoặc lấy mẫu không đúng cách, đội trực có thể mất bằng chứng cần để điều tra sự cố hiếm, xác định xu hướng dài hạn hoặc đối chiếu một giao dịch cụ thể. Nếu quyền truy cập quá rộng, dữ liệu quan sát có thể trở thành nơi rò rỉ thông tin cá nhân, token, định danh khách hàng hoặc chi tiết hạ tầng.

**Retention policy** quy định dữ liệu quan sát được giữ trong bao lâu, ở tầng lưu trữ nào và khi nào được xóa hoặc chuyển cấp. **Sampling strategy** xác định dữ liệu nào được thu thập hoặc giữ lại với độ chi tiết nào để cân bằng khả năng quan sát, chi phí và tải xử lý. **Access control** xác định ai được xem, tìm kiếm, truy vấn, tải xuống, chia sẻ hoặc thay đổi dữ liệu và chính sách liên quan.

Trong module DevOps Reliability Operations, ba quyết định này phải hỗ trợ khả năng phát hiện, điều tra và khôi phục sự cố, đồng thời đáp ứng yêu cầu bảo mật, quyền riêng tư, tuân thủ và ngân sách. Chúng cần được thiết kế theo loại telemetry, mục đích sử dụng, mức độ nhạy cảm và criticality của dịch vụ. Operational Readiness Review (ORR) cần có bằng chứng rằng dữ liệu quan trọng được giữ đủ lâu, sampling không làm mất tín hiệu thiết yếu và quyền truy cập được cấp đúng người, đúng mục đích, có audit.

## 1. Phân loại dữ liệu quan sát trước khi đặt chính sách

Không nên áp dụng một thời hạn lưu giữ hoặc một cách lấy mẫu cho mọi dữ liệu. Log, metric, trace, event và audit record có cấu trúc, giá trị điều tra, mức độ nhạy cảm và chi phí khác nhau.

### Các loại telemetry

| Loại dữ liệu | Nội dung thường có | Giá trị vận hành | Rủi ro cần quản lý |
|---|---|---|---|
| Logs | Sự kiện, lỗi, thông điệp ứng dụng, context | Điều tra lỗi, xác định chuỗi hành động | Có thể chứa PII, token, payload hoặc dữ liệu bí mật |
| Metrics | Giá trị số theo thời gian, counter, gauge, histogram | Dashboard, alert, SLI/SLO và xu hướng | Cardinality cao, nhãn chứa định danh nhạy cảm |
| Traces | Span và quan hệ giữa các service trong một request | Tìm bottleneck và dependency failure | Có thể chứa request attributes, IDs và nội dung nhạy cảm |
| Events | Sự kiện nghiệp vụ hoặc hạ tầng có cấu trúc | Đối soát, audit, correlation và workflow | Cần bảo đảm thứ tự, đầy đủ và khả năng truy vết |
| Audit records | Ai đã làm gì, lúc nào, trên đối tượng nào | Điều tra bảo mật và chứng minh trách nhiệm | Cần chống sửa/xóa, phân quyền chặt và retention theo chính sách |
| Profiles | CPU, heap, allocation, lock hoặc call stack | Phân tích hiệu năng chuyên sâu | Có thể làm lộ cấu trúc mã, tên hàm hoặc dữ liệu trong bộ nhớ |
| Dumps / snapshots | Heap dump, core dump, packet capture | Phân tích lỗi khó tái hiện | Có nguy cơ chứa secret, dữ liệu cá nhân và payload đầy đủ |

Cùng một bản ghi có thể được dùng cho nhiều mục đích. Ví dụ, log thanh toán có thể hỗ trợ debug, đối soát giao dịch và điều tra bảo mật. Các mục đích này có yêu cầu retention và quyền truy cập khác nhau. Cần xác định bản ghi nào là operational log, bản ghi nào là audit hoặc financial record theo quy định nội bộ; không mặc định log ứng dụng thay thế được sổ cái hay hệ thống audit chuyên dụng.

### Phân loại theo độ nhạy cảm

Có thể dùng các nhóm phân loại nội bộ như:

- **Public / low sensitivity:** thông tin không gây rủi ro đáng kể nếu bị lộ, ví dụ metric tổng hợp đã loại bỏ định danh.
- **Internal:** thông tin vận hành chỉ dành cho nhân sự được phép, như tên service, topology hoặc deployment version.
- **Confidential:** dữ liệu có thể tiết lộ hoạt động khách hàng, tenant, giao dịch hoặc cấu trúc hạ tầng chi tiết.
- **Restricted:** dữ liệu có thể chứa thông tin cá nhân nhạy cảm, bí mật xác thực, payload đặc biệt hoặc bằng chứng điều tra cần bảo vệ nghiêm ngặt.

Tên cấp độ cần phù hợp với chính sách phân loại dữ liệu của tổ chức. Mỗi loại telemetry nên có owner, mục đích, mức nhạy cảm, vùng lưu trữ, retention và nhóm được phép truy cập.

### Data inventory cho observability

Một inventory hữu ích nên ghi:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Dataset / signal | Đây là log, metric, trace, event hay audit record nào? |
| Producer | Service, agent, collector hoặc platform nào tạo dữ liệu? |
| Owner | Đội nào chịu trách nhiệm về nội dung và chính sách? |
| Purpose | Dùng cho alert, debugging, SLO, audit, security hay analytics? |
| Sensitivity | Có PII, customer identifier, credential hoặc confidential topology không? |
| Location | Lưu ở region, account, project hoặc nền tảng nào? |
| Retention | Giữ online, archive và tổng cộng bao lâu? |
| Sampling | Thu thập đầy đủ hay lấy mẫu; quy tắc nào được dùng? |
| Access groups | Ai được đọc, truy vấn, export hoặc quản trị? |
| Deletion | Cách xóa khỏi index, archive, replica và bản sao phụ? |
| Evidence | Policy, audit log, test và approval nằm ở đâu? |

Không nên tạo inventory chỉ để hoàn thành biểu mẫu. Nó cần giúp đội vận hành biết dữ liệu nào có thể dùng trong incident, dữ liệu nào đã hết hạn và ai có quyền cấp quyền truy cập.

## 2. Xác định mục đích và thời hạn lưu giữ

Retention cần bắt đầu từ mục đích sử dụng và yêu cầu của nghiệp vụ. Một log phục vụ debug request có thể chỉ cần giữ ngắn hạn; audit record cho thay đổi quyền hoặc giao dịch quan trọng có thể cần thời gian dài hơn theo chính sách pháp lý, hợp đồng hoặc nội bộ.

### Những câu hỏi xác định retention

1. Dữ liệu được dùng để phát hiện, điều tra, đối soát hay chứng minh điều gì?
2. Sự cố thường được phát hiện sau bao lâu?
3. Cần bao nhiêu lịch sử để xác định baseline và xu hướng?
4. Incident có thể được mở lại hoặc điều tra sau bao lâu?
5. Có yêu cầu pháp lý, hợp đồng hoặc audit về thời gian lưu không?
6. Dữ liệu có thể được tái tạo từ nguồn khác không?
7. Dữ liệu có chứa PII, secret hoặc payload nhạy cảm không?
8. Chi phí lưu trữ, index và truy vấn là bao nhiêu?
9. Có cần archive để giữ lâu nhưng ít truy cập không?
10. Khi hết hạn, dữ liệu được xóa khỏi mọi bản sao như thế nào?

Retention cần đủ dài để hỗ trợ mục đích đã xác định, nhưng không nên kéo dài chỉ vì storage còn chỗ. Giữ dữ liệu lâu hơn cũng kéo dài thời gian phơi nhiễm khi tài khoản bị xâm nhập và làm tăng phạm vi phải xử lý khi có yêu cầu xóa.

### Phân biệt retention vận hành và retention theo nghĩa vụ lưu trữ

Dữ liệu quan sát không tự động trở thành hồ sơ lưu trữ chính thức. Ví dụ, log thể hiện một request thanh toán thành công không thay thế transaction ledger. Nếu có yêu cầu lưu hồ sơ tài chính hoặc audit, cần xác định hệ thống record-of-authority và chính sách lưu trữ của hệ thống đó.

Không nên giữ mọi application log trong nhiều năm chỉ để đáp ứng yêu cầu audit nếu có thể lưu audit record chuyên dụng với schema, integrity và access control phù hợp. Điều này giảm chi phí và giúp phân biệt mục đích rõ ràng.

### Thời hạn theo loại tín hiệu

Bảng sau là ví dụ định hướng, không phải thời hạn mặc định cho production:

| Loại dữ liệu | Online / searchable | Archive hoặc tổng thời hạn | Lý do cần cân nhắc |
|---|---:|---:|---|
| Debug logs thông thường | 7–14 ngày | 30 ngày nếu cần | Điều tra lỗi gần đây, chi phí index |
| Error / warning logs | 14–30 ngày | Theo incident policy | Tìm xu hướng lỗi và so sánh sau release |
| Security events | Theo SOC policy | Theo yêu cầu điều tra/tuân thủ | Điều tra truy cập và hoạt động bất thường |
| Application metrics chi tiết | 15–30 ngày | Tổng hợp dài hơn | Debug và so sánh biến động ngắn hạn |
| Aggregated metrics | 90 ngày hoặc hơn | 6–13 tháng hoặc theo nhu cầu | Phân tích mùa vụ và capacity trend |
| Traces | 3–14 ngày | Chỉ archive có chọn lọc | Truy vết request và dependency |
| Audit records | Theo chính sách audit | Theo nghĩa vụ lưu trữ | Chứng minh thay đổi và trách nhiệm |
| Heap/core dumps | Theo ticket hoặc incident | Xóa sau khi kết thúc mục đích | Có thể chứa dữ liệu nhạy cảm |
| Packet captures | Rất ngắn, có kiểm soát | Chỉ giữ theo incident được duyệt | Có thể chứa payload hoặc credential |

Thời hạn thực tế cần được xác nhận bởi data owner, security/privacy và compliance khi liên quan. Cần xem cả online retention, archive retention, backup retention và thời gian dữ liệu còn tồn tại trong hệ thống phụ.

## 3. Thiết kế vòng đời lưu trữ nhiều tầng

Không phải dữ liệu nào cũng cần được giữ trong hệ thống có khả năng tìm kiếm tức thời. Có thể chia vòng đời thành các tầng dựa trên tần suất truy cập, chi phí và yêu cầu phục hồi.

### Các tầng lưu trữ

- **Hot / searchable:** dữ liệu mới, thường dùng cho alert, dashboard và điều tra incident đang diễn ra. Cần index và truy vấn nhanh, nhưng chi phí cao hơn.
- **Warm:** dữ liệu ít truy cập hơn nhưng vẫn cần tìm trong thời gian hợp lý. Có thể giảm replica, shard hoặc index detail.
- **Cold / archive:** dữ liệu hiếm khi truy cập, chi phí lưu thấp hơn nhưng thời gian khôi phục và query có thể dài.
- **Deleted / expired:** dữ liệu đã hết mục đích hoặc thời hạn, cần được xóa theo quy trình và xác minh.

### Lifecycle flow

~~~mermaid
flowchart TD
    A["Telemetry được tạo"] --> B["Classify, redact và validate"]
    B --> C["Hot searchable storage"]
    C -->|"Hết hot retention"| D["Aggregate hoặc chuyển warm"]
    D -->|"Hết warm retention"| E["Archive nếu còn mục đích"]
    E -->|"Hết retention / không còn legal hold"| F["Delete theo policy"]
    C --> G["Incident hold có phê duyệt"]
    D --> G
    E --> G
    G --> H["Review và release hold"]
    H --> F
~~~

Chuyển tầng cần giữ metadata đủ để tìm và giải thích dữ liệu: thời gian, dataset, schema version, service, region, retention class và checksum hoặc integrity metadata nếu cần. Nếu archive không thể tìm kiếm trực tiếp, runbook phải mô tả cách yêu cầu restore và thời gian dự kiến.

### Tổng retention không chỉ là thời gian ở hot tier

Nếu log ở hot tier 14 ngày, warm 30 ngày và archive 180 ngày, tổng thời gian lưu có thể là 224 ngày tùy cách tính lifecycle. Cần ghi rõ retention được tính từ thời điểm event xảy ra, lúc ingest hay lúc archive.

Dữ liệu đến muộn có thể làm sai cách tính nếu retention bắt đầu từ ingest time. Với audit hoặc event có timestamp nguồn, cần phân biệt event time và ingestion time, đồng thời xử lý clock skew và dữ liệu replay.

### Deletion phải bao phủ mọi bản sao

Khi hết hạn, dữ liệu có thể còn ở:

- Primary storage và index.
- Replica hoặc shard copy.
- Object archive.
- Backup hoặc snapshot của nền tảng observability.
- Export đã tải về.
- Cache, search result cache hoặc materialized view.
- Data lake hoặc hệ thống analytics downstream.
- Ticket, attachment hoặc incident evidence được tạo từ dữ liệu đó.

Không phải mọi bản sao đều có thể xóa ngay nếu có legal hold hoặc retention backup riêng. Cần tài liệu hóa thời gian xóa thực tế, ngoại lệ và người phê duyệt. Nếu dữ liệu được lưu trong immutable backup, chính sách phải giải thích khi nào bản sao hết hạn và cách ngăn truy cập trong thời gian chờ.

## 4. Tính chi phí và dung lượng lưu trữ

Retention dài làm tăng chi phí không chỉ vì số byte thô. Log và trace thường cần index, replica, metadata, compression và query capacity. Một lượng dữ liệu nhỏ nhưng có cardinality cao có thể tốn nhiều hơn dự kiến do số lượng series hoặc index term.

### Ước tính dung lượng

Một ước tính đơn giản cho log:

\[
V_{\text{raw/day}} =
E_{\text{per second}} \times S_{\text{avg}} \times 86{,}400
\]

Trong đó:

- \(E_{\text{per second}}\) là số event trung bình mỗi giây.
- \(S_{\text{avg}}\) là kích thước trung bình một event sau serialization.
- 86.400 là số giây trong một ngày.

Ví dụ, nếu dịch vụ tạo 500 log event/s, mỗi event trung bình 1 KB:

\[
500 \times 1 \text{ KB} \times 86{,}400
\approx 43.2 \text{ GB/day}
\]

Đây là dung lượng raw xấp xỉ, chưa tính index, replica, metadata, compression, burst và overhead. Nếu giữ 30 ngày, raw data đã khoảng 1,3 TB trước các yếu tố bổ sung.

### Công thức chi phí thực tế

Có thể mô hình hóa:

\[
C_{\text{total}} =
C_{\text{ingest}} +
C_{\text{index}} +
C_{\text{storage}} +
C_{\text{query}} +
C_{\text{egress}} +
C_{\text{archive}} +
C_{\text{operations}}
\]

Mỗi nhà cung cấp có cách tính khác nhau: theo ingest GB, số series, span, index size, query units, retention tier hoặc user. Cần dùng đơn giá và usage thực tế của nền tảng.

### Các yếu tố làm chi phí tăng bất ngờ

- Log debug hoặc request log được bật ở mọi instance.
- Retry tạo nhiều bản ghi cho cùng một lỗi.
- Trace sampling tăng mạnh khi traffic tăng.
- Metric label chứa user ID, request ID hoặc URL động.
- Index toàn bộ payload JSON lớn.
- Giữ nhiều bản sao hoặc replica để tăng availability.
- Dashboard và query quét toàn bộ lịch sử liên tục.
- Archive không có lifecycle hoặc không có budget.
- Dữ liệu được export sang nhiều hệ thống không có owner.

### Cost budget và ngưỡng cảnh báo

Service owner và observability platform owner nên đặt budget theo dịch vụ hoặc tenant. Dashboard có thể theo dõi:

- Ingest volume theo ngày và theo signal type.
- Index size, series count và trace span count.
- Cost per service hoặc cost per 1.000 request.
- Tỷ lệ dữ liệu bị drop hoặc sampled.
- Storage growth so với forecast.
- Archive backlog và deletion lag.
- Top dataset hoặc tenant tiêu thụ chi phí.
- Tỷ lệ query scan lớn và export volume.

Khi vượt budget, không nên tự động tắt telemetry thiết yếu. Cần xác định tín hiệu nào có thể giảm detail, giảm retention hoặc chuyển tier mà không làm mất khả năng phát hiện sự cố quan trọng.

## 5. Chọn sampling strategy theo mục đích

Sampling giảm lượng dữ liệu cần ingest, lưu và xử lý bằng cách chỉ giữ một phần dữ liệu hoặc giảm độ chi tiết. Nó đặc biệt phổ biến với traces và high-volume logs. Sampling cần được thiết kế theo mục tiêu quan sát, không chỉ đặt một tỷ lệ chung cho toàn hệ thống.

### Head-based sampling

Head-based sampling quyết định có thu thập trace ngay khi request bắt đầu, dựa trên thông tin có sẵn ở thời điểm đầu.

Ưu điểm:

- Quyết định sớm, giảm tải trên toàn pipeline.
- Dễ triển khai ở SDK hoặc ingress.
- Tỷ lệ lấy mẫu có thể ổn định và dự báo chi phí.

Giới hạn:

- Chưa biết request cuối cùng có lỗi hoặc chậm hay không.
- Có thể bỏ qua trace của lỗi hiếm nếu quyết định lấy mẫu không trúng.
- Các service downstream cần nhất quán sampling decision để trace không bị đứt.

Head-based sampling phù hợp với traffic lớn và ổn định khi có thể chấp nhận chỉ giữ một tỷ lệ đại diện, đồng thời có cơ chế giữ riêng các tín hiệu quan trọng.

### Tail-based sampling

Tail-based sampling trì hoãn quyết định đến khi đã quan sát một phần hoặc toàn bộ trace, ví dụ sau khi biết status, latency hoặc thuộc tính kết thúc.

Có thể ưu tiên giữ:

- Trace có error hoặc exception.
- Trace vượt latency threshold.
- Trace đi qua dependency quan trọng.
- Trace có retry, timeout hoặc fallback.
- Một tỷ lệ trace bình thường để làm baseline.

Ưu điểm là có thể giữ lỗi và request chậm có giá trị điều tra cao. Giới hạn là collector phải giữ buffer trong bộ nhớ hoặc storage tạm, cần đủ capacity và có thể tạo bottleneck. Tail sampling cũng có thể bỏ lỡ trace bị mất trước khi collector nhận đủ span.

### Sampling theo log

Với log, có thể dùng:

- Giữ toàn bộ error/security/audit events theo policy.
- Sampling request logs thông thường theo tỷ lệ.
- Giảm lặp bằng rate limit hoặc deduplication.
- Giữ một số lượng mẫu mỗi loại lỗi và khoảng thời gian.
- Tăng detail có thời hạn trong incident được phê duyệt.

Không nên sampling audit records bắt buộc, security events quan trọng hoặc log cần để chứng minh giao dịch nếu chính sách yêu cầu đầy đủ. Nếu giảm log lặp, cần giữ counter cho số lần bị gộp để biết mức độ thực tế.

### Metrics không giống traces

Metrics thường đã là dữ liệu tổng hợp theo time series. Thay vì sampling từng điểm tùy tiện, thường cần chọn resolution, scrape interval, aggregation, histogram buckets và label cardinality.

Giảm độ phân giải có thể làm mất spike ngắn hoặc che giấu lỗi. Giảm label cardinality có thể tiết kiệm đáng kể nhưng phải giữ các dimension cần thiết như service, environment, region hoặc outcome. Tránh label có giá trị không giới hạn như request ID, user ID hoặc raw URL.

### So sánh sampling strategy

| Strategy | Thời điểm quyết định | Điểm mạnh | Rủi ro / giới hạn |
|---|---|---|---|
| Head-based | Khi request bắt đầu | Rẻ, đơn giản, giảm tải sớm | Không biết kết quả cuối cùng |
| Tail-based | Sau khi thu thập trace | Giữ lỗi và trace chậm có chủ đích | Cần buffer, collector capacity và đủ span |
| Probabilistic | Theo xác suất | Tỷ lệ có thể dự báo | Có thể bỏ qua sự kiện hiếm |
| Rate-limited | Theo quota mỗi khoảng thời gian | Giới hạn ingest và chống burst | Có thể bỏ lỡ tín hiệu sau khi quota đầy |
| Adaptive | Điều chỉnh theo tải hoặc tín hiệu | Cân bằng chi phí và mức độ quan sát | Cần guardrail, hysteresis và audit |
| Content / rule-based | Theo loại sự kiện hoặc thuộc tính | Bảo vệ tín hiệu quan trọng | Rule phức tạp và dễ sai nếu thiếu review |

### Giữ trace nhất quán qua nhiều service

Nếu ingress quyết định lấy trace nhưng downstream service tự quyết định độc lập, trace có thể bị thiếu span ở giữa. Nên truyền sampling decision hoặc trace context theo chuẩn được sử dụng. Với tail sampling, collector cần nhận được đủ span từ các service liên quan và giữ cùng trace ID trong cùng một policy domain.

Không nên để sampling rule làm mất toàn bộ trace của một request chỉ vì một service có tỷ lệ riêng khác. Cần kiểm thử propagation, sampling flags và trường hợp retry hoặc async boundary.

## 6. Bảo vệ tín hiệu quan trọng khi sampling

Tỷ lệ sampling trung bình không nói lên dữ liệu nào đã bị bỏ. Một chiến lược tốt cần phân biệt tín hiệu quan trọng với traffic bình thường.

### Luôn giữ những dữ liệu nào?

Tùy chính sách, có thể cần giữ đầy đủ:

- Audit event cho hành động đặc quyền hoặc thay đổi cấu hình.
- Security event liên quan đến xác thực, phân quyền và phát hiện xâm nhập.
- Error event có mức độ nghiêm trọng cao.
- Giao dịch hoặc sự kiện cần đối soát theo yêu cầu nghiệp vụ.
- Sự kiện thể hiện mất dữ liệu, vi phạm invariant hoặc trạng thái không xác định.
- Telemetry cho health check, SLI/SLO và alerting quan trọng.

Giữ đầy đủ không có nghĩa lưu mọi payload. Có thể giữ event với schema tối thiểu, correlation ID, outcome, timestamp và metadata cần thiết, đồng thời loại bỏ nội dung nhạy cảm.

### Giữ mẫu đại diện của traffic bình thường

Nếu chỉ giữ lỗi, đội sẽ khó biết baseline của hệ thống và khó so sánh request bình thường với request lỗi. Cần giữ một tỷ lệ trace hoặc log bình thường có tính đại diện, phân tầng theo route, region, tenant tier hoặc loại workload khi cần.

Nếu sampling theo xác suất, cần ghi sampling rate hoặc weight để phân tích thống kê. Một dashboard đếm số trace được giữ mà không biết tỷ lệ lấy mẫu có thể đánh giá sai tỷ lệ lỗi hoặc phân bố latency.

### Sampling có ưu tiên

Một policy minh họa:

| Loại request | Quy tắc giữ | Lý do |
|---|---|---|
| Request lỗi 5xx | Giữ trace theo chính sách tail sampling | Điều tra lỗi |
| Request vượt latency threshold | Giữ trace | Phân tích tail latency |
| Request bình thường | Lấy mẫu xác suất nhỏ | Baseline và xu hướng |
| Health check nội bộ lặp dày | Giữ metric tổng hợp, sampling log | Tránh làm đầy ingest |
| Security event quan trọng | Giữ đầy đủ theo policy | Điều tra và audit |
| Audit thay đổi quyền | Giữ đầy đủ, chống sửa/xóa | Truy vết trách nhiệm |
| Request có dữ liệu nhạy cảm | Redact trước khi lưu; sampling không thay thế redaction | Giảm rủi ro dữ liệu |

Sampling không phải biện pháp bảo vệ quyền riêng tư thay cho data minimization và redaction. Một trace được lấy mẫu vẫn có thể chứa secret; cần loại bỏ hoặc che dữ liệu nhạy cảm trước khi ghi vào backend.

### Ghi nhận sampling metadata

Nên lưu hoặc truyền metadata như:

- Sampling decision và sampling rate.
- Policy/version đã quyết định.
- Lý do giữ hoặc loại.
- Collector hoặc SDK áp dụng rule.
- Thời điểm policy thay đổi.
- Tỷ lệ dữ liệu bị drop do quota hoặc overload.

Metadata này giúp phân biệt “không có lỗi” với “không có trace vì đã bị sampling hoặc drop”.

## 7. Đặt quyền truy cập theo vai trò và mục đích

Dữ liệu observability thường tiết lộ nhiều hơn một dashboard công khai. Log có thể chứa email, địa chỉ, token hoặc nội dung request; trace có thể thể hiện customer ID, route nội bộ và dependency topology; metric label có thể tiết lộ tenant hoặc định danh.

Access control cần dựa trên least privilege, separation of duties và mục đích sử dụng. Quyền xem dashboard không nhất thiết đồng nghĩa quyền xem raw payload hoặc tải toàn bộ dữ liệu.

### Các nhóm vai trò

| Vai trò | Quyền phù hợp | Giới hạn cần có |
|---|---|---|
| Service developer | Xem telemetry của service phụ trách | Không mặc định xem dữ liệu nhạy cảm của tenant khác |
| On-call / SRE | Truy vấn dữ liệu cần để xử lý incident | Quyền theo phạm vi dịch vụ và thời gian |
| Observability platform operator | Quản lý collector, backend và pipeline | Không mặc định có quyền xem mọi payload |
| Security analyst | Truy cập security event theo nhiệm vụ | Có audit và phạm vi điều tra |
| Auditor / compliance | Đọc audit evidence được phân quyền | Không sửa hoặc xóa dữ liệu |
| Service owner | Xem dashboard và dữ liệu phục vụ vận hành | Quyền export raw data cần tách riêng |
| Tenant support | Xem dữ liệu của tenant được giao | Row-level hoặc tenant-level isolation |
| Administrator | Quản lý cấu hình nền tảng | Quyền đọc payload nhạy cảm không tự động đi kèm |

Một người có thể giữ nhiều vai trò nhưng cần ghi rõ quyền hiệu lực và tránh quyền rộng hơn nhiệm vụ. Quyền quản trị hệ thống lưu trữ không nhất thiết cần quyền đọc nội dung log; quyền xem dữ liệu cũng không nên tự động cho phép thay retention hoặc sampling policy.

### RBAC và ABAC

**RBAC (Role-Based Access Control)** cấp quyền dựa trên vai trò như on-call, developer hoặc auditor. Nó đơn giản và dễ kiểm toán khi vai trò ổn định.

**ABAC (Attribute-Based Access Control)** quyết định quyền dựa trên thuộc tính như service, environment, tenant, incident ID, data classification, location hoặc thời hạn. Nó hữu ích khi cần giới hạn quyền theo nhiều chiều.

Một policy có thể yêu cầu:

- Người dùng thuộc nhóm on-call.
- Incident đang ở trạng thái active.
- Service nằm trong ownership scope của người dùng.
- Dataset được phân loại internal hoặc confidential.
- Quyền truy cập chỉ có hiệu lực trong một khoảng thời gian.
- Raw payload restricted cần approval bổ sung.

Cần kiểm thử quyền ở cả đường UI, API, query endpoint, export và direct storage access. Ẩn menu trên giao diện không phải authorization.

### Tenant isolation

Nếu nền tảng observability dùng chung cho nhiều tenant hoặc nhiều đội, cần kiểm soát truy vấn theo tenant/service scope. Không nên dựa vào việc người dùng tự thêm filter vào query. Backend phải thực thi giới hạn truy cập, tránh query có thể bỏ qua filter hoặc truy cập index khác.

Cần kiểm tra:

- User thuộc tenant nào.
- Service nào nằm trong scope.
- Dashboard được chia sẻ có chứa dữ liệu vượt scope không.
- Alert notification có gửi raw payload cho người không được phép không.
- Export và API token có giữ cùng giới hạn tenant không.
- Correlation hoặc join giữa dataset có thể làm lộ dữ liệu tenant khác không.

## 8. Quản lý quyền truy cập tạm thời và khẩn cấp

Trong incident, on-call có thể cần truy cập dữ liệu nhạy cảm để xác định nguyên nhân. Quy trình cấp quyền không được chậm đến mức cản trở xử lý, nhưng cũng không nên mở quyền rộng vô thời hạn.

### Just-in-time access

Một quy trình JIT có thể gồm:

1. Người trực yêu cầu quyền với incident ID, mục đích và dataset cụ thể.
2. Hệ thống kiểm tra role, ownership và mức phân loại dữ liệu.
3. Người có thẩm quyền phê duyệt nếu cần.
4. Quyền được cấp trong thời gian giới hạn.
5. Mọi query, export và thay đổi policy được audit.
6. Quyền tự hết hạn hoặc bị thu hồi khi incident kết thúc.
7. Owner rà soát truy cập sau incident.

### Break-glass access

Break-glass dành cho tình huống khẩn cấp khi cơ chế cấp quyền thông thường không hoạt động hoặc cần phản ứng nhanh. Cần:

- Danh tính riêng, MFA và kiểm soát bảo mật mạnh.
- Phạm vi quyền tối thiểu cần thiết.
- Ghi lý do, incident reference và thời điểm.
- Alert khi tài khoản được sử dụng.
- Session recording hoặc audit query nếu nền tảng hỗ trợ và chính sách cho phép.
- Tự động thu hồi hoặc bắt buộc review sau sử dụng.
- Kiểm thử định kỳ để bảo đảm tài khoản không bị vô hiệu hoặc credential hết hạn.

Không nên dùng tài khoản chia sẻ giữa đội hoặc lưu mật khẩu break-glass trong runbook thông thường. Quy trình khẩn cấp cần được kiểm soát và có owner.

### Separation of duties

Người có quyền thay đổi retention hoặc xóa dữ liệu không nhất thiết được tự phê duyệt yêu cầu xóa. Người phát triển rule sampling không nên tự ý loại bỏ security/audit event bắt buộc. Với hành động có tác động lớn, cần approval độc lập hoặc policy gate theo mức rủi ro.

## 9. Bảo vệ quyền riêng tư và bí mật trong telemetry

Log và trace thường được thêm thuộc tính để hỗ trợ debug. Nếu không có kiểm soát, chúng có thể ghi cả nội dung request, access token, cookie, email, phone, địa chỉ hoặc dữ liệu thanh toán.

### Data minimization

Chỉ ghi những thuộc tính cần cho mục đích vận hành. Thay vì lưu toàn bộ request body, có thể lưu:

- Route template thay cho raw URL.
- HTTP status và error category.
- Correlation ID không mang ý nghĩa nhận dạng trực tiếp.
- Tenant tier hoặc nhóm đã phân loại thay cho tenant identifier nếu không cần định danh.
- Payload size thay cho nội dung payload.
- Kết quả validation thay cho giá trị dữ liệu nhạy cảm.

### Redaction và tokenization

Redaction loại bỏ hoặc che trường nhạy cảm trước khi lưu. Tokenization thay giá trị bằng token có thể liên kết qua một hệ thống kiểm soát riêng nếu cần.

Cần đặt redaction ở vị trí sớm trong pipeline, trước khi dữ liệu được gửi đến collector hoặc backend nếu có thể. Nếu chỉ redaction trong dashboard, raw value vẫn có thể tồn tại ở storage, index hoặc export.

Các trường cần kiểm soát thường gồm:

- Authorization header, access token, refresh token và cookie.
- Password, API key, private key và secret.
- Email, phone, địa chỉ, tên và định danh cá nhân.
- Payment card data hoặc thông tin tài khoản.
- Request/response body và query parameter có dữ liệu nhạy cảm.
- Session ID và các định danh có thể liên kết người dùng.

Không nên dùng regex đơn giản làm biện pháp duy nhất nếu cấu trúc payload phức tạp. Cần schema-aware redaction, test bằng dữ liệu mẫu và phát hiện trường nhạy cảm ngoài dự kiến.

### Không để secret xuất hiện trong trace attributes

Trace attribute như db.statement, http.url hoặc exception message có thể vô tình chứa giá trị nhạy cảm. Nên chuẩn hóa URL, loại query string nhạy cảm, giới hạn độ dài attribute và tránh ghi raw SQL parameter. Nếu cần điều tra, dùng correlation ID để truy vấn hệ thống có quyền truy cập phù hợp.

### Privacy review

Trước khi thêm trường mới vào telemetry, cần đánh giá:

- Mục đích thu thập.
- Có thể đạt mục đích bằng dữ liệu ít nhạy cảm hơn không.
- Ai cần xem.
- Retention cần thiết.
- Có chia sẻ với provider hoặc region khác không.
- Có cần thông báo, consent hoặc cơ sở xử lý theo chính sách không.
- Có cách xóa hoặc đáp ứng yêu cầu của chủ thể dữ liệu không.

## 10. Kiểm soát query, export và chia sẻ dữ liệu

Quyền đọc dữ liệu trong dashboard có thể khác quyền tải dữ liệu thô. Export thường làm mất một phần kiểm soát tập trung vì file có thể được lưu ở máy cá nhân, ticket hoặc hệ thống khác.

Cần phân biệt:

- Xem dashboard tổng hợp.
- Truy vấn log hoặc trace theo scope.
- Xem raw payload.
- Tải xuống file hoặc snapshot.
- Tạo dashboard và alert chia sẻ.
- Tạo API token hoặc service account.
- Thay retention, sampling hoặc access policy.
- Xóa dữ liệu hoặc áp dụng legal hold.

### Guardrails cho query

Có thể áp dụng:

- Giới hạn khoảng thời gian mặc định.
- Giới hạn số dòng và kích thước kết quả.
- Timeout và concurrency limit.
- Chặn query không có filter cần thiết trên dataset lớn.
- Giới hạn query theo tenant và service scope.
- Cảnh báo khi truy vấn hoặc export vượt ngưỡng.
- Audit truy vấn raw payload và dữ liệu restricted.
- Rate limit API token.

Các guardrail bảo vệ cả chi phí và tính sẵn sàng của observability platform. Một query không giới hạn có thể tiêu thụ tài nguyên, làm dashboard của đội khác chậm và tăng chi phí.

### Export và chia sẻ

Trước khi export cần xác định mục đích, người nhận, classification và thời hạn file được phép tồn tại. Có thể cần masking, mã hóa, watermark hoặc link có thời hạn. Không gửi raw logs hoặc trace qua kênh chat/email không được phê duyệt.

Dashboard chia sẻ cần kiểm tra quyền kế thừa và filter scope. Một dashboard có thể chứa query cố định nhưng người xem có thể thay biến hoặc drill down sang dữ liệu khác nếu backend không thực thi authorization.

## 11. Audit và quản lý thay đổi policy

Retention, sampling và access policy ảnh hưởng trực tiếp đến khả năng điều tra. Mọi thay đổi production cần có người chịu trách nhiệm và lịch sử truy vết.

Audit record nên ghi:

- Policy hoặc dataset được thay đổi.
- Giá trị trước và sau.
- Người hoặc service account thực hiện.
- Thời điểm, environment và revision.
- Lý do, incident/change reference.
- Người phê duyệt nếu yêu cầu.
- Phạm vi dịch vụ, tenant hoặc signal bị ảnh hưởng.
- Kết quả rollout và thời điểm có hiệu lực.
- Lỗi hoặc instance chưa nhận policy.

### Quy trình thay đổi retention

1. Owner xác định mục đích và thời hạn mới.
2. Security/privacy/compliance review nếu ảnh hưởng dữ liệu nhạy cảm hoặc nghĩa vụ lưu trữ.
3. Tính tác động đến dung lượng, chi phí và điều tra incident.
4. Kiểm thử lifecycle trên dataset mẫu.
5. Phê duyệt và triển khai theo môi trường.
6. Xác nhận policy có hiệu lực ở mọi storage tier.
7. Theo dõi deletion lag và dung lượng thực tế.
8. Lưu audit và cập nhật inventory.

### Quy trình thay đổi sampling

Cần đánh giá khả năng bỏ sót tín hiệu trước khi tăng mức sampling hoặc giảm retention. Thử nghiệm có thể so sánh một khoảng thời gian giữ đầy đủ ở phạm vi nhỏ với policy mới, kiểm tra error capture, trace completeness và khả năng tính SLI. Không nên áp dụng thay đổi toàn cục chỉ vì chi phí tăng trong một ngày bất thường.

### Quy trình thay đổi quyền

- Xác định requester, approver và mục đích.
- Kiểm tra role và scope.
- Cấp quyền tối thiểu.
- Kiểm tra positive và negative access.
- Audit thay đổi.
- Đặt thời hạn và tự động thu hồi nếu là quyền tạm.
- Rà soát định kỳ quyền không còn cần.

## 12. Liên kết retention và sampling với SLI/SLO

Dữ liệu quan sát cũng là một dịch vụ cần có mục tiêu chất lượng. Nếu telemetry bị trễ, mất hoặc sampling không phù hợp, đội có thể không phát hiện vi phạm SLO hoặc tính sai kết quả.

Các SLI có thể theo dõi:

- **Ingestion availability:** tỷ lệ telemetry được tiếp nhận thành công.
- **Ingestion lag:** thời gian từ lúc tạo đến lúc có thể truy vấn.
- **Dropped data rate:** tỷ lệ dữ liệu bị loại do sampling, quota hoặc lỗi.
- **Trace completeness:** tỷ lệ trace có đủ span quan trọng.
- **Metric freshness:** độ mới của metric trên dashboard.
- **Alert delivery latency:** thời gian từ khi điều kiện xảy ra đến khi alert tới người trực.
- **Retention compliance:** tỷ lệ dataset tuân thủ retention policy.
- **Access review coverage:** tỷ lệ quyền được rà soát đúng hạn.
- **Unauthorized access attempts:** số lần truy cập bị từ chối hoặc bất thường.

### Sampling phải minh bạch trong phân tích

Nếu chỉ giữ 10% request bình thường nhưng giữ toàn bộ lỗi, tỷ lệ lỗi tính trực tiếp trên tập trace đã lưu sẽ bị thiên lệch. Cần ghi sampling decision và sử dụng phương pháp thống kê phù hợp. Với SLI quan trọng, nên đo ở nguồn bằng counter/histogram hoặc pipeline metric không phụ thuộc trace sampling.

Không dùng sampled traces làm mẫu số duy nhất để tính availability hoặc error rate nếu sampling không bảo đảm đại diện và không có trọng số phù hợp.

### Cảnh báo khi telemetry bị suy giảm

Cần có alert cho:

- Ingestion lag vượt ngưỡng.
- Collector queue đầy hoặc drop tăng.
- Trace sampling rate thay đổi bất thường.
- Metric series count hoặc cardinality tăng đột biến.
- Storage gần hết dung lượng.
- Retention job không chạy hoặc deletion backlog tăng.
- Alert pipeline không gửi được notification.
- Policy propagation chưa hoàn tất.
- Access control service hoặc audit pipeline không hoạt động.

Observability platform cần có monitoring độc lập ở mức tối thiểu để phát hiện chính nó đang mất dữ liệu hoặc không gửi cảnh báo.

## 13. Quy trình thiết kế retention, sampling và access control

Có thể triển khai theo các bước:

1. **Lập inventory telemetry.** Liệt kê signal, producer, owner, purpose, sensitivity và location.
2. **Phân loại dữ liệu.** Xác định dữ liệu operational, security, audit, personal hoặc restricted.
3. **Xác định mục tiêu và nghĩa vụ.** Ghi nhu cầu incident, SLO, forensic, legal, contract và business.
4. **Đặt retention theo tier.** Xác định hot, warm, archive, deletion và legal hold.
5. **Tính chi phí và capacity.** Dự báo ingest, index, storage, query, export và archive.
6. **Thiết kế sampling.** Chọn head/tail/probabilistic/rate-limited/adaptive theo signal và mục tiêu.
7. **Bảo vệ tín hiệu thiết yếu.** Định nghĩa dữ liệu không được sampling hoặc drop ngoài policy.
8. **Thiết kế access model.** RBAC/ABAC, tenant scope, JIT, break-glass và separation of duties.
9. **Áp dụng privacy controls.** Data minimization, redaction, tokenization và export control.
10. **Kiểm thử policy.** Retention expiry, sampling completeness, positive/negative access và audit.
11. **Theo dõi và rà soát.** Alert cost, dropped data, policy drift, quyền quá hạn và deletion lag.
12. **Ghi bằng chứng vào ORR.** Owner, approval, runbook, rủi ro còn lại và ngày review.

~~~mermaid
flowchart TD
    A["Inventory telemetry và owner"] --> B["Phân loại mục đích, độ nhạy cảm"]
    B --> C["Đặt retention và lifecycle"]
    B --> D["Chọn sampling strategy"]
    B --> E["Thiết kế RBAC / ABAC"]
    C --> F["Ước tính chi phí và kiểm thử deletion"]
    D --> G["Kiểm thử signal completeness và SLI"]
    E --> H["Kiểm thử quyền, audit và export"]
    F --> I["Review privacy, security và compliance"]
    G --> I
    H --> I
    I --> J["Phê duyệt, triển khai và đưa bằng chứng vào ORR"]
~~~

## 14. Mẫu policy cho dữ liệu observability

Mẫu dưới đây minh họa cách mô tả policy cho một dịch vụ. Đây không phải schema chuẩn của nền tảng cụ thể.

~~~yaml
observability_policy:
  service: order-api
  owner: commerce-platform
  review_date: "YYYY-MM-DD"

  datasets:
    - name: application-logs
      classification: confidential
      purpose:
        - troubleshooting
        - service-health
      retention:
        hot_days: 14
        warm_days: 30
        archive_days: 0
      sampling:
        strategy: rule-based
        keep_errors: true
        keep_security_events: true
        normal_request_rate: 0.10
      redaction:
        - authorization_header
        - cookies
        - payment_fields
        - personal_identifiers

    - name: distributed-traces
      classification: internal
      purpose:
        - latency-analysis
        - dependency-debugging
      retention:
        hot_days: 7
        archive_days: 0
      sampling:
        strategy: tail-based
        keep_errors: true
        keep_slow_requests: true
        baseline_rate: 0.05

    - name: service-metrics
      classification: internal
      purpose:
        - alerting
        - sli-slo
        - capacity-planning
      retention:
        raw_days: 30
        aggregated_days: 400
      sampling:
        strategy: resolution-and-aggregation
        preserve_required_dimensions: true

  access:
    roles:
      developer:
        scope: owned-services
        raw_payload: false
      oncall:
        scope: assigned-services
        raw_payload: just-in-time
      security-analyst:
        scope: approved-investigations
        raw_payload: approval-required
      auditor:
        scope: audit-datasets
        read_only: true
    mfa_required: true
    audit_queries: true
    export_requires_approval: true
    break_glass:
      enabled: true
      max_duration_minutes: 60
      post_use_review: required

  lifecycle:
    legal_hold_supported: true
    deletion_audit: true
    verify_all_replicas: true
~~~

Các giá trị trong mẫu chỉ mang tính minh họa. Retention, sampling rate, classification, role và thời hạn break-glass phải được xác nhận theo SLO, chính sách dữ liệu, nhà cung cấp và threat model. Không sao chép nguyên mẫu thành cấu hình production nếu chưa review.

## 15. Kiểm thử chính sách trước production

Policy cần được kiểm thử như một phần của release và readiness, không chỉ xem lại bằng mắt.

### Kiểm thử retention

- Dữ liệu hết hạn được chuyển tier hoặc xóa đúng thời điểm.
- Dữ liệu còn trong retention không bị xóa sớm.
- Legal hold hoặc incident hold được áp dụng đúng và có audit.
- Deletion bao phủ index, replica và archive theo policy.
- Dữ liệu đến muộn được xử lý đúng cách.
- Backup của observability platform có retention riêng và không vô tình kéo dài dữ liệu đã hết mục đích ngoài chính sách.
- Deletion job lỗi có cảnh báo và retry an toàn.

### Kiểm thử sampling

- Error và security signals quan trọng được giữ theo policy.
- Tỷ lệ traffic bình thường gần mục tiêu và có metadata.
- Tail sampling giữ trace lỗi/chậm theo rule.
- Trace context được truyền nhất quán qua nhiều service.
- Sampling không làm sai SLI hoặc dashboard.
- Quota overload được phân biệt với intentional sampling.
- Rule mới không tạo ingest spike hoặc bỏ sót nhóm tenant/route quan trọng.

### Kiểm thử quyền truy cập

- Người trong scope có thể xem dữ liệu cần thiết.
- Người ngoài scope bị từ chối ở UI, API, query và export.
- Developer không xem raw payload restricted nếu không được cấp quyền.
- On-call có thể xin JIT access trong incident.
- Break-glass hoạt động, được audit và thu hồi.
- Người không có quyền không thể thay retention, sampling hoặc access policy.
- Tenant isolation giữ nguyên khi dashboard được chia sẻ hoặc query được sửa.
- Export không bỏ qua redaction hoặc access filter.

### Kiểm thử audit

- Thay đổi policy có before/after, actor, time và reason.
- Query raw data và export được ghi nhận theo mức yêu cầu.
- Audit record không thể bị sửa bởi người bị giám sát.
- Cảnh báo được gửi khi có hành động đặc quyền hoặc bất thường.
- Log audit vẫn truy cập được khi observability backend chính gặp sự cố, nếu đây là yêu cầu của threat model.

## 16. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận rằng dữ liệu observability đủ để vận hành dịch vụ trong thời hạn cần thiết, sampling không che khuất tín hiệu quan trọng và quyền truy cập được kiểm soát.

Các câu hỏi cần trả lời:

- Inventory có owner, purpose và classification cho từng dataset không?
- Retention có căn cứ từ incident needs, SLO, legal và privacy không?
- Hot/warm/archive lifecycle và deletion đã được kiểm thử chưa?
- Dữ liệu hết hạn có bị xóa khỏi index, replica, archive và downstream theo policy không?
- Sampling có phân biệt lỗi, traffic bình thường, security event và audit record không?
- Sampling metadata có cho phép hiểu tỷ lệ dữ liệu được giữ và bị drop không?
- SLI/SLO quan trọng có được tính từ nguồn không bị sampling thiên lệch không?
- Redaction được áp dụng trước khi dữ liệu nhạy cảm vào backend không?
- RBAC/ABAC có scope theo service, environment và tenant không?
- JIT và break-glass có owner, thời hạn, audit và quy trình review không?
- Query, export, dashboard sharing và API token có được kiểm soát không?
- Cost budget, ingest lag, dropped data và storage growth có alert không?
- Runbook nêu cách điều tra khi telemetry thiếu, retention lỗi hoặc quyền truy cập bị chặn không?
- Rủi ro còn lại có người chấp nhận và ngày review không?

Có thể dùng ba trạng thái ORR:

| Trạng thái | Điều kiện liên quan đến observability data |
|---|---|
| **Ready** | Retention, sampling và access policy rõ, được kiểm thử; tín hiệu thiết yếu và quyền điều tra đáp ứng nhu cầu vận hành |
| **Ready with actions** | Còn khoảng trống trong giới hạn chấp nhận; có biện pháp bù, owner, thời hạn và người phê duyệt |
| **Not ready** | Dữ liệu thiết yếu bị xóa hoặc sampling không kiểm soát; raw data truy cập quá rộng; không thể điều tra hoặc chứng minh quyền truy cập |

## 17. Ví dụ: chính sách observability cho API đặt hàng

Một API đặt hàng tạo nhiều request logs và traces, trong đó một phần có lỗi payment hoặc inventory. Đội cần giữ đủ dữ liệu để điều tra incident, nhưng không muốn lưu mọi request payload trong thời gian dài.

Chính sách có thể được thiết kế như sau:

- Application logs giữ 14 ngày ở hot tier; error logs có thể giữ lâu hơn theo incident policy.
- Security và audit events được gửi đến dataset chuyên dụng với access control và retention riêng.
- Trace sampling giữ toàn bộ trace lỗi và vượt latency threshold theo tail sampling, đồng thời giữ một tỷ lệ trace bình thường để làm baseline.
- Metrics giữ raw resolution ngắn hạn và aggregated metrics dài hơn để phân tích SLO/capacity.
- Authorization header, cookie, payment fields và personal identifiers được redact trước khi ingest.
- Developer chỉ xem telemetry của service được giao; on-call có JIT access cho raw trace trong incident.
- Export raw payload cần approval và audit.
- Khi incident được mở, incident hold có thể giữ tập bằng chứng liên quan theo quy trình; khi kết thúc, owner review và release hold.
- Dashboard theo dõi ingest lag, trace completeness, drop rate, storage growth và cost.

Nếu payment error tăng, on-call có thể truy vấn trace lỗi trong scope của service. Nếu cần raw payload restricted, họ yêu cầu JIT access theo incident ID. Sampling rule giữ lỗi để điều tra nhưng không dùng sampled trace làm mẫu số duy nhất cho payment success SLI. SLI được tính từ counter hoặc event pipeline có độ đầy đủ đã xác minh.

ORR xem xét bằng chứng retention expiry, sampling test, redaction test, tenant access test, JIT audit và dashboard cost. Khi tất cả tiêu chí quan trọng đạt và owner xác nhận, dịch vụ có thể bàn giao với chính sách rõ ràng.

## 18. Những sai lầm thường gặp

**Giữ mọi log vô thời hạn.** Chi phí và rủi ro dữ liệu tăng theo thời gian. Cần mục đích, owner, retention và deletion.

**Dùng một retention cho mọi signal.** Audit, metrics, traces và debug logs có giá trị khác nhau. Cần phân loại theo mục đích và nghĩa vụ.

**Chỉ tính dung lượng raw.** Index, replica, metadata, query và archive tạo overhead đáng kể. Cần tính tổng chi phí.

**Sampling đồng đều mọi request.** Cách này có thể bỏ qua lỗi hiếm hoặc request rất chậm. Cần giữ tín hiệu quan trọng theo rule và giữ baseline đại diện.

**Dùng sampled traces để tính SLI trực tiếp.** Sampling thiên lệch có thể làm sai tỷ lệ lỗi. SLI quan trọng nên dựa trên nguồn đo phù hợp và sampling-aware.

**Coi sampling là redaction.** Một bản ghi được lấy mẫu vẫn có thể chứa secret hoặc PII. Cần data minimization và redaction trước ingest.

**Cấp quyền admin cho mọi on-call.** Quyền rộng làm tăng blast radius. Cần scope theo service, JIT và break-glass có audit.

**Chỉ bảo vệ dashboard UI.** API, export, token hoặc direct storage có thể bỏ qua filter. Authorization phải được thực thi ở backend.

**Không kiểm soát export.** File tải xuống có thể tồn tại ngoài retention và access policy. Cần approval, encryption, expiry và audit.

**Không tính dữ liệu ở hệ thống downstream.** Xóa khỏi log backend chưa chắc xóa khỏi data lake, ticket hoặc archive. Cần inventory toàn bộ luồng dữ liệu.

**Không kiểm thử deletion và legal hold.** Policy có thể xóa sớm dữ liệu cần giữ hoặc giữ quá lâu dữ liệu đã hết mục đích. Cần test cả hai chiều.

**Không theo dõi telemetry bị mất.** Khi collector drop dữ liệu, dashboard có thể trông yên tĩnh dù hệ thống đang mất khả năng quan sát. Cần monitor ingestion và drop rate độc lập.

## Kết luận

Đặt thời hạn lưu giữ, tỷ lệ lấy mẫu và quyền truy cập dữ liệu là ba phần liên kết của quản trị observability. Retention cần xuất phát từ mục đích điều tra, SLO, nghĩa vụ lưu trữ, privacy và chi phí; sampling cần giữ tín hiệu lỗi, bảo mật và audit quan trọng trong khi duy trì mẫu bình thường đủ đại diện; access control cần giới hạn theo vai trò, service, tenant, mục đích và thời gian.

Một chính sách có thể vận hành được khi inventory có owner, lifecycle và deletion được kiểm thử, sampling có metadata và không làm sai SLI, redaction xảy ra trước ingest, quyền truy vấn/export được audit và có JIT/break-glass cho incident. Những bằng chứng này giúp ORR xác nhận đội vận hành có đủ dữ liệu để phát hiện và điều tra sự cố mà vẫn kiểm soát được chi phí, quyền riêng tư và rủi ro truy cập.

