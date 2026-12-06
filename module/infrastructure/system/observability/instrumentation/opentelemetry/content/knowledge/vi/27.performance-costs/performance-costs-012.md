# Ngân sách dữ liệu và tiêu chí giảm chi tiết có kiểm soát

OpenTelemetry có thể thu thập nhiều traces, metrics và logs, nhưng khả năng thu thập không đồng nghĩa mọi dữ liệu đều cần được giữ với cùng độ chi tiết và thời gian. Nếu mỗi service gửi toàn bộ span, log debug, metric dimension và event đến backend trong thời gian dài, chi phí ingest, network, storage, indexing và truy vấn sẽ tăng theo lưu lượng. Ngược lại, giảm dữ liệu thiếu kế hoạch có thể làm mất trace lỗi hiếm, che khuất sự cố ngắn hoặc khiến nhóm vận hành không đủ bằng chứng để phân tích.

Ngân sách telemetry là giới hạn và mục tiêu được thống nhất cho lượng dữ liệu, chi phí và chất lượng quan sát của một service, môi trường hoặc hệ thống. Ngân sách cần nêu rõ dữ liệu nào có giá trị cao, dữ liệu nào có thể lấy mẫu/tổng hợp, dữ liệu nào chỉ cần giữ ngắn hạn và điều kiện nào cho phép giảm chi tiết. Quyết định phải dựa trên mục tiêu vận hành, rủi ro và số liệu thực tế, không chỉ dựa trên mong muốn giảm bytes.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Hiệu năng và chi phí. Nội dung hướng dẫn lập ngân sách theo signal và service, ước lượng ingest/storage, đặt tiêu chí giảm chi tiết, chọn sampling/aggregation/retention, phân bổ ngân sách theo mức độ quan trọng và đo tác động đến khả năng chẩn đoán.

## 1. Ngân sách telemetry là gì?

Ngân sách telemetry mô tả lượng dữ liệu mà hệ thống chấp nhận tạo, truyền, lưu và truy vấn trong một khoảng thời gian, cùng với chất lượng quan sát tối thiểu phải giữ.

Một ngân sách có thể bao gồm:
- Bytes ingest mỗi ngày theo traces, metrics và logs.
- Số spans/second và tỷ lệ trace được giữ.
- Số log records/second và tỷ lệ log theo severity.
- Số metric series đang hoạt động và số data points mỗi phút.
- Retention theo loại dữ liệu.
- Chi phí lưu trữ, indexing, query hoặc export.
- Mục tiêu phát hiện lỗi và điều tra incident.
- Giới hạn CPU, heap, network và disk dành cho telemetry.

Ngân sách không chỉ là con số tiền. Một hệ thống có thể có chi phí backend thấp nhưng làm ứng dụng tốn CPU hoặc làm mất dữ liệu cần thiết. Ngược lại, một lượng telemetry lớn có thể hợp lý nếu phục vụ hệ thống thanh toán hoặc xử lý giao dịch quan trọng.

### 1.1 Phân biệt budget, quota và limit

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Budget | Mục tiêu chi phí/chất lượng được thống nhất | Tối đa 80 GB ingest/ngày cho production |
| Quota | Hạn mức được backend hoặc nền tảng áp dụng | Tenant được ingest 5.000 spans/s |
| Limit | Giới hạn kỹ thuật của component | SDK tối đa 64 attributes/span |
| SLO | Mục tiêu chất lượng dịch vụ | 99,9% request thành công |
| Retention | Thời gian dữ liệu được giữ | Logs debug 3 ngày, traces 14 ngày |

Quota/limit có thể từ chối hoặc drop dữ liệu khi vượt ngưỡng. Budget là cơ sở để chủ động thiết kế trước khi chạm giới hạn. SLO giúp xác định dữ liệu nào phải giữ để đánh giá chất lượng dịch vụ.

### 1.2 Ngân sách phải bảo vệ mục đích quan sát

Mỗi loại telemetry cần gắn với một câu hỏi vận hành:
- Metrics: hệ thống có chậm hoặc lỗi hơn không?
- Traces: request cụ thể bị chậm ở service/dependency nào?
- Logs: sự kiện nào giải thích lỗi hoặc trạng thái bất thường?
- Exemplars: trace mẫu nào minh họa một điểm đo latency/error?
- Resource metadata: dữ liệu thuộc service, version, environment và instance nào?

Nếu một trường hoặc signal không giúp trả lời câu hỏi nào, hãy đánh giá có cần thu thập hay không. Nếu một dữ liệu hiếm nhưng cần khi xảy ra incident, không nên loại chỉ vì volume trung bình thấp.

## 2. Bắt đầu từ mục tiêu vận hành và rủi ro

Trước khi đặt số liệu budget, phân loại service theo vai trò và tác động khi xảy ra lỗi.

Ví dụ:

| Nhóm service | Rủi ro vận hành | Ưu tiên telemetry |
|---|---|---|
| Authentication / identity | Mất khả năng đăng nhập, truy cập trái phép | Error traces, security-relevant logs đã làm sạch, latency metrics |
| Payment / order | Giao dịch lỗi hoặc trùng | Error/slow traces, outcome metrics, audit events theo policy |
| Search / recommendation | Chất lượng giảm, latency tăng | Latency/throughput metrics, sampled traces |
| Background worker | Queue backlog, retry, stuck job | Queue metrics, failure logs, traces cho job lỗi |
| Health / internal probe | Volume lớn nhưng giá trị điều tra thấp | Metrics tổng hợp, sampling/drop có kiểm soát |

Không dùng một tỷ lệ sampling hoặc retention giống nhau cho mọi service. Payment và health-check endpoint có giá trị quan sát khác nhau; môi trường production và development cũng có nhu cầu khác nhau.

### 2.1 Xác định câu hỏi cần trả lời

Một cách thực tế là lập danh sách câu hỏi trước khi chọn dữ liệu:

- Có phát hiện được tỷ lệ lỗi tăng trong 5 phút không?
- Có nhận biết latency p95/p99 vượt SLO không?
- Có xác định được dependency chậm không?
- Có giữ trace của request lỗi hiếm không?
- Có điều tra được một job retry nhiều lần không?
- Có phân biệt lỗi ứng dụng và lỗi downstream không?
- Có theo dõi được rollout theo service version không?

Sau đó ánh xạ mỗi câu hỏi đến metric, trace hoặc log cần thiết. Tránh thu thập cùng một thông tin ở nhiều signal nếu không có lý do rõ.

### 2.2 Phân loại dữ liệu theo giá trị điều tra

| Mức giá trị | Ví dụ | Chính sách gợi ý |
|---|---|---|
| Critical | Error spans, security event đã làm sạch, payment failure | Giữ tỷ lệ cao hoặc giữ toàn bộ theo policy |
| High | Slow traces, dependency errors, logs cảnh báo | Sampling có điều kiện, retention vừa phải |
| Standard | Request thành công bình thường, service metrics | Sampling/aggregation theo mục tiêu |
| Low | Health-check lặp lại, debug detail không dùng | Drop hoặc retention ngắn |
| Temporary | Dữ liệu debug khi điều tra incident | Bật có thời hạn, có owner và tự tắt |

Mức giá trị phải được review theo service. Một log debug có thể là Low trong hoạt động bình thường nhưng trở thành High trong một đợt điều tra được phê duyệt.

## 3. Xây dựng inventory và baseline

Không thể lập ngân sách chính xác nếu chưa biết telemetry hiện tại đang tạo ra bao nhiêu dữ liệu.

Thu thập baseline theo service, environment và signal:
- Request rate và span rate.
- Số spans trung bình trên mỗi request.
- Tỷ lệ trace được sample.
- Log volume theo severity.
- Metric active series và cardinality.
- Bytes ingest theo ngày.
- Bytes lưu trữ sau compression/indexing.
- Retention và số bản sao.
- Collector CPU/memory/network/queue.
- Backend ingest rejection và query latency.

Ví dụ bảng baseline:

| Service | Signal | Volume hiện tại | Retention | Điểm cần xem xét |
|---|---|---:|---:|---|
| orders-api | Traces | 12 GB/ngày | 14 ngày | Nhiều trace thành công tương tự |
| orders-api | Logs | 8 GB/ngày | 7 ngày | Log INFO lặp lại |
| orders-api | Metrics | 2 GB/ngày | 30 ngày | Một số dimension thay đổi liên tục |
| inventory-api | Traces | 5 GB/ngày | 14 ngày | Dependency spans hữu ích |
| worker-jobs | Logs | 6 GB/ngày | 14 ngày | Retry log chi tiết |

Số liệu trên chỉ là ví dụ minh họa. Baseline thực tế cần đo từ SDK, Collector và backend; không dùng ước lượng này làm quota production.

### 3.1 Phân tách theo môi trường

Development, staging và production có profile khác nhau:
- Development có thể cần trace chi tiết cho request test, nhưng nên giới hạn retention.
- Staging cần đủ dữ liệu để kiểm thử release và tải.
- Production ưu tiên lỗi, latency, dependency và hành vi ảnh hưởng người dùng.
- Ephemeral test environment có thể dùng backend ngắn hạn hoặc exporter debug trong môi trường cô lập.

Không để debug logging ở production vô thời hạn chỉ vì đã bật trong một lần điều tra.

## 4. Mô hình ước lượng ingest và storage

Ước lượng sơ bộ giúp phát hiện budget thiếu thực tế. Với mỗi signal, tính:

[
	ext{Daily ingest} approx
	ext{records per second}
	imes
	ext{average serialized bytes}
	imes
86{,}400
]

Nếu có sampling rate (p), có thể ước lượng:

[
	ext{Sampled ingest} approx
	ext{Full ingest} 	imes p
]

Đây là mô hình đơn giản. Nó chưa tính compression, Resource grouping, batch overhead, retry duplicate, metadata, index overhead hoặc các record có kích thước khác nhau.

### 4.1 Ví dụ traces

Giả sử:
- 1.000 request/second.
- Trung bình 6 spans/request.
- Giữ 10% traces.
- Trung bình 1,5 KB/span sau serialize.

Số span được giữ mỗi giây:

[
1{,}000 	imes 6 	imes 0.10 = 600 	ext{ spans/s}
]

Ingest ước lượng:

[
600 	imes 1.5 	ext{ KB} = 900 	ext{ KB/s}
]

Theo ngày:

[
900 	imes 86{,}400 approx 77.8 	ext{ GB/day}
]

Con số này là phép tính minh họa theo đơn vị thập phân, trước compression và overhead thực tế. Nó cho thấy chỉ riêng trace volume cũng có thể lớn khi request rate cao.

### 4.2 Ước lượng storage theo retention

[
	ext{Raw retained bytes} approx
	ext{daily ingest} 	imes 	ext{retention days}
]

Nếu ingest 20 GB/ngày và retention 14 ngày:

[
20 	imes 14 = 280 	ext{ GB}
]

Storage thực tế có thể cao hơn hoặc thấp hơn do compression, index, replication, compaction, metadata và backend architecture. Cần dùng hệ số thực tế đo được từ backend.

### 4.3 Tính cả retry và dữ liệu tạm

Ngân sách không chỉ gồm bytes cuối cùng ở backend:
- SDK queues giữ dữ liệu trong heap.
- Collector queues có thể giữ trong memory hoặc disk.
- Retry có thể tạo traffic lặp.
- Persistent queue cần disk headroom.
- Debug output và local files có thể tạo bản sao.
- Backend index/replica có thể làm storage tăng.

Khi tính capacity, phân biệt ingest rate, queue capacity, storage retained và query/index overhead.

## 5. Đặt budget riêng cho traces, metrics và logs

Ba signal có đặc tính tăng trưởng khác nhau. Cần đặt mục tiêu riêng rồi mới tổng hợp thành budget chung.

| Signal | Đơn vị budget | Nguồn tăng chi phí thường gặp | Biện pháp chính |
|---|---|---|---|
| Traces | Spans/s, traces/day, ingest GB/day | Sampling thấp, nhiều spans/request, span payload lớn | Head/tail sampling, bỏ span ít giá trị, giới hạn instrumentation |
| Metrics | Active series, data points/s, ingest GB/day | Cardinality cao, scrape interval ngắn, nhiều instruments | Giảm dimensions, aggregation, views, interval |
| Logs | Records/s, bytes/day, ingest GB/day | INFO/DEBUG lặp, body dài, stack trace | Severity policy, dedup/rate limit, structured logging, retention |
| Resource metadata | Số Resource combinations | Instance churn, attributes không ổn định | Identity chuẩn, tránh dynamic values |

### 5.1 Traces: ưu tiên theo giá trị request

Có thể chia traces thành:
- Error traces: giữ tỷ lệ cao hoặc toàn bộ theo policy.
- Slow traces: giữ khi latency vượt ngưỡng.
- Normal success traces: sampling theo tỷ lệ.
- Health-check/noisy spans: loại theo policy nếu không cần điều tra.
- Synthetic/canary traces: giữ đủ để kiểm tra pipeline.

Head sampling ở SDK giảm chi phí trước khi export. Tail sampling tại Collector có thể giữ trace lỗi/slow sau khi quan sát span, nhưng cần nhận đủ trace và có routing theo Trace ID. Tail sampling vẫn tiêu tốn tài nguyên nhận/đệm span trước quyết định.

Ví dụ policy tail sampling minh họa:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 5s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500
      - name: sample-normal
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

Đây là ví dụ cấu hình minh họa; cần xác minh schema và policy composition của đúng Collector version. Nhiều policy được kết hợp theo semantics của processor, vì vậy phải kiểm tra expected behavior bằng fixture. Không giả định mọi trace lỗi đều được giữ nếu routing hoặc capacity làm thiếu span.

### 5.2 Metrics: ưu tiên series ổn định và aggregation

Metrics nên tập trung vào:
- Request rate, error rate và latency histogram.
- Saturation của CPU, heap, thread pool và connection pool.
- Queue depth, retry và failure.
- Dependency latency và status.
- Business outcome dạng aggregate không nhạy cảm.

Giảm dimensions có cardinality cao trước khi giảm tần suất collection. Ví dụ, loại user ID/order ID khỏi metric labels thường tiết kiệm series hơn giảm scrape interval một cách mù quáng.

Có thể dùng Views trong Java SDK để chọn aggregation và attribute keys cho instrument. Ví dụ:

~~~java
View requestLatencyView = View.builder()
    .setAggregation(Aggregation.explicitBucketHistogram(
        List.of(10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)
    ))
    .build();
~~~

Đây là ví dụ minh họa cấu hình histogram aggregation; đăng ký View vào MeterProvider và đối chiếu API với SDK version đang dùng. Views có thể giới hạn attribute keys/aggregation theo instrument để kiểm soát series và dữ liệu export.

### 5.3 Logs: phân tầng theo severity và mục đích

Một policy log có thể quy định:
- ERROR: giữ với nội dung đã sanitize, có correlation.
- WARN: giữ theo mục đích cảnh báo.
- INFO: giữ sự kiện quan trọng, tránh log mọi request thành công nếu metrics/traces đã đủ.
- DEBUG/TRACE: tắt ở production mặc định; bật theo service/operation trong thời gian giới hạn.

Không loại mọi log INFO chỉ để giảm volume. Một số sự kiện nghiệp vụ hoặc lifecycle có thể cần giữ. Không ghi payload/secret; giảm dữ liệu bằng message chuẩn hóa và event category.

## 6. Chọn mức chi tiết theo tier

Một cách quản lý budget là định nghĩa tier telemetry:

| Tier | Mục tiêu | Traces | Metrics | Logs |
|---|---|---|---|---|
| Critical | Điều tra lỗi ảnh hưởng cao | Giữ error/slow traces, tỷ lệ cao | Golden signals chi tiết | ERROR/WARN đã làm sạch |
| Standard | Vận hành thường ngày | Sampling success | Aggregated service metrics | INFO có chọn lọc |
| Economy | Workload ít quan trọng | Sampling thấp hơn | Metrics tổng hợp | WARN/ERROR |
| Diagnostic window | Điều tra có thời hạn | Tăng sampling cho phạm vi chọn | Tạm tăng chi tiết cần thiết | DEBUG có TTL |

Tier phải có owner, thời hạn và tiêu chí chuyển tier. Diagnostic window không nên trở thành cấu hình vĩnh viễn. Khi kết thúc incident, tự động hoặc theo runbook khôi phục profile chuẩn.

### 6.1 Không áp tier chỉ theo tên môi trường

Một service production quan trọng và một worker production ít ảnh hưởng có thể cần ngân sách khác nhau. Ngược lại, staging của một hệ thống thanh toán có thể cần telemetry chi tiết cho release test. Phân loại theo rủi ro và mục đích, không chỉ theo `production` hay `staging`.

## 7. Tiêu chí quyết định khi giảm chi tiết

Trước khi giảm một trường, signal hoặc tỷ lệ sampling, đánh giá theo các tiêu chí:

1. **Giá trị chẩn đoán:** dữ liệu có giúp tìm nguyên nhân sự cố không?
2. **Tần suất sử dụng:** truy vấn/dashboard/incident có dùng trường đó không?
3. **Độ hiếm của sự kiện:** dữ liệu có cần để bắt lỗi hiếm không?
4. **Mức độ nhạy cảm:** có thể loại hoặc tổng hợp để giảm rủi ro không?
5. **Chi phí biên:** trường/signal đó làm tăng bao nhiêu bytes, series hoặc index?
6. **Khả năng thay thế:** metric aggregate hoặc log category có trả lời cùng câu hỏi không?
7. **Tác động SLO/incident:** giảm chi tiết có làm tăng thời gian phát hiện/khắc phục không?
8. **Khả năng rollback:** có thể khôi phục policy nhanh khi incident xảy ra không?

### 7.1 Ma trận quyết định

| Tình huống | Quyết định có thể phù hợp | Điều kiện |
|---|---|---|
| Attribute không được truy vấn và không phục vụ incident | Loại bỏ | Xác nhận không có consumer cần nó |
| URL chứa dữ liệu nhạy cảm | Sanitize/route template | Thực hiện trước export |
| Metric label có hàng triệu giá trị | Loại dimension hoặc aggregate | Giữ chiều phân tích cần thiết |
| Success traces lặp lại với volume cao | Sampling | Vẫn giữ error/slow trace theo policy |
| Error logs có payload dài | Chuẩn hóa/redact | Giữ error type và context cần thiết |
| Debug logs chỉ dùng khi điều tra | Tắt mặc định, bật theo TTL | Có owner, scope và rollback |
| Metric series ít thay đổi nhưng cần trend | Giữ metric, giảm label/interval hợp lý | Không làm mất cảnh báo ngắn hạn |

Không dùng một ngưỡng volume duy nhất để tự động loại mọi dữ liệu vượt ngưỡng. Một trường hiếm có thể rất quan trọng; một metric volume lớn có thể là golden signal cần giữ.

## 8. Giảm chi tiết theo thứ tự ít rủi ro

Một thứ tự xử lý thường hiệu quả:

1. Ngăn dữ liệu nhạy cảm hoặc payload không cần được tạo.
2. Loại fields trùng lặp và metadata không có mục đích.
3. Giảm cardinality và chuẩn hóa giá trị.
4. Dùng aggregation thay vì ghi từng sự kiện chi tiết.
5. Điều chỉnh log severity và loại log lặp.
6. Áp dụng sampling cho success traces theo policy.
7. Điều chỉnh retention theo signal và tier.
8. Sau cùng mới giảm tần suất/coverage của dữ liệu cần cho phát hiện sự cố.

Thứ tự này không tuyệt đối. Với một sự cố backend đang quá tải, cần có biện pháp giảm volume khẩn cấp. Nhưng thay đổi khẩn cấp cần được giới hạn phạm vi, có thời hạn và được review sau incident.

### 8.1 Giảm dữ liệu tại nguồn trước khi truyền

Giảm tại Java/Spring Boot giúp tiết kiệm CPU, heap, network và Collector. Ví dụ:
- Không tạo event lặp trong hot path.
- Dùng route template.
- Không ghi request body.
- Không thêm metric dimensions động.
- Cấu hình sampler cho success traffic.
- Dùng metric aggregation thay log mỗi request.

Collector filtering/sampling vẫn hữu ích để áp dụng policy tập trung, nhưng dữ liệu đã phải đi qua network và được nhận trước khi processor thực thi.

## 9. Sampling có kiểm soát

Sampling giảm số trace được giữ. Quyết định cần dựa trên:
- Traffic volume và trace size.
- Tỷ lệ lỗi/slow request.
- Mục tiêu điều tra.
- Khả năng tail sampling.
- Backend ingest quota.
- Chi phí và tác động đến SLO.

Head sampling quyết định tại SDK, giảm bytes gửi đến Collector. Tail sampling quyết định tại Collector dựa trên trace đã nhận, có thể giữ trace lỗi/slow tốt hơn nhưng cần buffer và trace-aware routing.

### 9.1 Không để sampling làm mất trace lỗi hiếm

Nếu chỉ dùng probabilistic head sampling, một lỗi hiếm có thể rơi vào phần không được chọn. Có thể kết hợp:
- Giữ trace có error status.
- Giữ trace vượt latency threshold ở tail sampling.
- Giữ một tỷ lệ success trace.
- Duy trì synthetic/canary trace để kiểm tra pipeline.
- Theo dõi sampling decision và số trace incomplete.

Tail sampling cần xem xét memory, decision wait, trace size và số trace đồng thời. Không tăng sampling policy mà không tính capacity Collector.

### 9.2 Sampling ổn định và nhất quán giữa service

Parent-based sampling giúp service downstream tôn trọng quyết định của parent khi Context được propagate đúng. Nếu mỗi service tự quyết định độc lập, trace có thể bị thiếu span. Với tail sampling, route theo Trace ID giúp các span cùng trace đến cùng decision point.

Ghi rõ sampling policy và version trong cấu hình vận hành để có thể giải thích tại sao một trace được giữ hoặc loại.

## 10. Aggregation và giảm cardinality cho metrics

Metrics thường là nơi chi phí tăng mạnh khi dimension có giá trị duy nhất lớn. Thay vì ghi từng entity, hãy tổng hợp theo dimensions phục vụ quyết định.

Ví dụ không nên:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"), userId,
        AttributeKey.stringKey("order.id"), orderId
    )
);
~~~

Thay bằng dimensions có tập giá trị kiểm soát:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("http.route"), "/orders/{orderId}",
        AttributeKey.stringKey("http.request.method"), "POST",
        AttributeKey.stringKey("result"), "accepted"
    )
);
~~~

Nếu cần điều tra theo order ID, dùng trace/log attributes theo policy thay vì metric labels. Không chuyển định danh nhạy cảm sang một metric dimension khác chỉ để tránh tên field cũ.

### 10.1 Chọn histogram buckets theo câu hỏi

Histogram có nhiều buckets giúp phân tích phân phối latency nhưng cũng tăng số data points/series. Chọn bucket boundaries quanh ngưỡng SLO và vùng latency cần phân biệt. Không dùng hàng trăm buckets nếu dashboard chỉ cần phân biệt nhanh, bình thường, chậm và timeout.

Giữ bucket boundaries nhất quán giữa service/version nếu cần so sánh. Thay đổi aggregation cần xem tác động đến dashboard và alert.

### 10.2 Collection interval

Metric collection interval ngắn tăng độ phân giải thời gian nhưng cũng tăng export requests và data points. Interval dài giảm volume nhưng có thể bỏ lỡ spike ngắn.

Chọn interval theo:
- Thời gian phản ứng cần thiết của alert.
- Độ dài sự cố thường gặp.
- Backend resolution.
- Số instruments và active series.
- Chi phí ingest và query.

Không tăng interval để giải quyết cardinality; hai vấn đề có nguyên nhân khác nhau.

## 11. Logs: giảm volume nhưng giữ ngữ cảnh

Logs thường tăng nhanh khi ứng dụng ghi một record cho mọi request hoặc lặp lại cùng lỗi trong vòng retry.

Các lựa chọn:
- Chuyển log thành công lặp lại sang metric counter.
- Giữ một log tổng hợp cho batch thay vì log từng item.
- Rate-limit hoặc deduplicate log lặp nếu framework/pipeline hỗ trợ.
- Giữ first occurrence và summary count cho lỗi lặp.
- Dùng severity đúng mức.
- Chuẩn hóa error category.
- Tách debug window khỏi profile mặc định.

Không rate-limit security/audit events hoặc lỗi quan trọng nếu policy yêu cầu giữ đầy đủ. Cần phân biệt log vận hành với audit record có yêu cầu lưu trữ riêng.

### 11.1 Sampling logs

Log sampling có thể phù hợp với debug/verbose logs có volume lớn. Với ERROR/WARN hoặc sự kiện cần audit, cần policy khác. Nếu sampling log, nên ghi metric về số record bị drop/sample để biết mức giảm và không hiểu nhầm hệ thống không phát sinh lỗi.

Không dùng sampling log làm thay đổi bằng chứng audit nếu hệ thống có yêu cầu lưu trữ đầy đủ. Audit trail cần cơ chế riêng và được quản trị theo chính sách của tổ chức.

## 12. Retention theo giá trị và vòng đời điều tra

Retention quyết định dữ liệu tồn tại bao lâu. Không nhất thiết giữ mọi signal cùng số ngày.

Ví dụ policy minh họa:

| Signal/tier | Retention | Mục đích |
|---|---:|---|
| Error traces | 14 ngày | Điều tra incident gần đây |
| Sampled success traces | 7 ngày | Phân tích xu hướng request |
| Service metrics | 30-90 ngày | Theo dõi trend và SLO |
| INFO logs chọn lọc | 7 ngày | Hỗ trợ vận hành |
| DEBUG logs diagnostic | 1-3 ngày | Điều tra có thời hạn |
| Security/audit logs | Theo policy riêng | Tuân thủ và điều tra bảo mật |

Các con số chỉ là ví dụ, không thay thế yêu cầu pháp lý, hợp đồng hoặc retention policy nội bộ. Logs/telemetry chứa dữ liệu nhạy cảm cần thời hạn và quyền truy cập nghiêm ngặt hơn.

### 12.1 Retention không thay thế data minimization

Giữ dữ liệu nhạy cảm 1 ngày vẫn là thu thập dữ liệu nhạy cảm. Hãy ngăn thu thập hoặc sanitize trước, sau đó mới quyết định retention. Queue và archive cũng cần nằm trong vòng đời retention.

### 12.2 Kiểm tra chi phí storage thực tế

Backend có thể lưu:
- Raw payload.
- Index/search structures.
- Replicas.
- Compacted blocks.
- Metadata và manifests.
- Backup/snapshot.

Dùng số liệu storage thực tế để hiệu chỉnh hệ số thay vì giả định ingest bytes bằng retained bytes.

## 13. Phân bổ ngân sách và trách nhiệm

Ngân sách cần có owner. Nếu không, mỗi team có thể bật instrumentation mới mà không đánh giá tác động tổng thể.

Một mô hình phân bổ:
- Platform team: ngân sách hạ tầng Collector, network và backend.
- Service owner: budget theo service, instrumentation và signal volume.
- SRE/operations: mục tiêu chất lượng quan sát và incident readiness.
- Security/privacy: phân loại dữ liệu, access và retention.
- Finance/FinOps: đơn giá, chargeback/showback và forecast.

### 13.1 Cost attribution

Dùng Resource attributes ổn định như:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- Team/cost center nếu được phê duyệt.

Không dùng user ID hoặc request ID làm cost label. Cost attribution phải đủ ổn định để so sánh qua thời gian và không làm tăng cardinality quá mức.

### 13.2 Budget theo service và môi trường

Ví dụ bảng phân bổ:

| Service | Environment | Daily ingest target | Trace policy | Log policy |
|---|---|---:|---|---|
| orders-api | production | 30 GB | Giữ lỗi/slow, sample success | ERROR/WARN + INFO chọn lọc |
| inventory-api | production | 15 GB | Sample theo traffic | ERROR/WARN |
| orders-api | staging | 5 GB | Sampling cao cho release test | INFO/DEBUG có giới hạn |
| dev tools | development | 2 GB | Debug theo thời gian | DEBUG có TTL |

Các số liệu là minh họa. Budget phải dựa trên baseline, forecast và cost model thực tế.

## 14. Theo dõi budget và cảnh báo sớm

Theo dõi cả actual và forecast:
- Ingest GB/day theo service/signal.
- Active metric series và growth rate.
- Span/log records per second.
- Sampling ratio.
- Queue utilization và dropped records.
- Backend rejected bytes/records.
- Storage growth và retention.
- Cost per service/environment.
- Query latency và incident investigation success.

Cảnh báo nên có nhiều ngưỡng:
- Warning khi sử dụng 70-80% budget.
- Critical khi forecast vượt budget trước cuối kỳ.
- Immediate khi drop/refusal tăng hoặc dữ liệu critical không đến backend.

Ngưỡng cụ thể phụ thuộc tốc độ biến động và thời gian cần để phản ứng. Cảnh báo volume thấp bất thường cũng quan trọng: sampling/filter có thể bị cấu hình quá mức.

### 14.1 Phân biệt vượt budget và sự cố

Volume tăng có thể là:
- Traffic tăng hợp lệ.
- Loop instrumentation tạo span lặp.
- Log storm do lỗi.
- Cardinality explosion.
- Debug mode bị bật.
- Retry storm.
- Một service mới được deploy.

Không tự động giảm sampling khi volume tăng mà không phân tích nguyên nhân. Nếu tăng volume do incident, giảm dữ liệu sai cách có thể làm mất bằng chứng cần thiết.

## 15. Quy trình giảm chi tiết có kiểm soát

Khi một service vượt budget:

1. Xác định signal và service tạo volume.
2. Kiểm tra ingest, cardinality, payload size và rate theo thời gian.
3. Phân biệt traffic tăng thật với instrumentation/log storm.
4. Xác định trường hoặc record ít giá trị đang tạo chi phí.
5. Kiểm tra dashboards, alerts, queries và incident history có dùng dữ liệu đó không.
6. Đề xuất thay đổi nhỏ, có phạm vi và owner.
7. Dự đoán tác động đến detection, investigation và SLO.
8. Thử trong staging hoặc một canary deployment.
9. So sánh volume, cost và diagnostic coverage trước/sau.
10. Triển khai dần, theo dõi drop và backend acceptance.
11. Có rollback nếu mất dữ liệu cần thiết.
12. Cập nhật budget và policy sau khi xác nhận.

~~~mermaid
flowchart TD
    A["Budget warning / overrun"] --> B["Xác định signal và nguồn"]
    B --> C["Phân tích volume, cardinality, cost"]
    C --> D["Đánh giá giá trị chẩn đoán"]
    D --> E["Chọn reduction policy"]
    E --> F["Test staging / canary"]
    F --> G{"Cost giảm và coverage đạt?"}
    G -->|Có| H["Rollout có kiểm soát"]
    G -->|Không| I["Rollback / điều chỉnh"]
    I --> E
    H --> J["Theo dõi budget và SLO"]
~~~

### 15.1 Thay đổi có thời hạn

Nếu cần bật diagnostic mode:
- Ghi incident/ticket liên quan.
- Xác định service/route/tenant được áp dụng.
- Ghi rõ tỷ lệ sampling/log level mới.
- Đặt thời điểm hết hạn.
- Chỉ định người chịu trách nhiệm tắt.
- Kiểm tra budget sau khi bật.
- Khôi phục profile mặc định sau điều tra.

Không để DEBUG hoặc 100% tracing tồn tại vô thời hạn sau khi incident kết thúc.

## 16. Đánh giá chất lượng sau khi giảm dữ liệu

Một thay đổi chỉ thành công khi giảm được chi phí mà vẫn trả lời được câu hỏi vận hành.

Đo trước/sau:
- Ingest bytes và records.
- CPU/heap ở ứng dụng và Collector.
- Network throughput.
- Active metric series.
- Backend storage/indexing/query cost.
- Dropped/refused telemetry.
- Thời gian phát hiện sự cố.
- Thời gian xác định service/dependency gây lỗi.
- Tỷ lệ incident không đủ bằng chứng telemetry.

### 16.1 Diagnostic coverage matrix

| Câu hỏi | Dữ liệu cần có | Có thể giảm gì? | Không nên mất |
|---|---|---|---|
| Error rate tăng? | Counter theo route/status | Log INFO lặp | Error counter và dimensions chính |
| Request chậm ở đâu? | Histogram + trace mẫu | Success trace trùng lặp | Slow/error traces |
| Dependency nào lỗi? | Client spans và error metrics | Attributes không dùng | Peer identity, status, latency |
| Vì sao request thất bại? | Error span và log correlation | Payload/stack detail dư thừa | Error type, Trace ID, Span ID |
| Queue backlog tăng? | Queue depth/age metrics | Log mỗi lần poll | Backlog metrics và threshold |
| Rollout gây lỗi? | service.version, error/latency by version | Metadata trùng lặp | Version identity |

Không chỉ so sánh bytes. Nếu sau thay đổi không còn trả lời được một câu hỏi quan trọng, cần điều chỉnh policy hoặc khôi phục dữ liệu.

## 17. Các anti-pattern trong quản lý budget

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Một sampling rate cho mọi service | Service quan trọng thiếu trace | Tier theo rủi ro và mục đích |
| Giảm mọi signal cùng lúc | Khó biết dữ liệu nào bị mất | Thay từng policy, đo riêng |
| Chỉ xem chi phí backend | Bỏ qua CPU/network/queue | Đo toàn pipeline |
| Tắt error traces khi volume tăng | Mất bằng chứng incident | Giữ error/slow theo policy |
| Giảm metric interval để xử lý cardinality | Vẫn còn series explosion | Giảm dimensions trước |
| Giữ DEBUG vô thời hạn | Log volume và chi phí tăng | TTL và tự khôi phục |
| Dùng retention ngắn thay redaction | Dữ liệu nhạy cảm vẫn được thu thập | Data minimization ở nguồn |
| Không đo dropped telemetry | Budget có vẻ đạt nhưng observability hỏng | Alert drop/refusal và coverage |
| Không có rollback | Khó khôi phục khi incident | Versioned config và canary rollout |

## 18. Ví dụ budget policy cho Java/Spring Boot

Một service có thể định nghĩa policy như sau (giá trị minh họa):

~~~yaml
telemetry_budget:
  service:
    name: orders-api
    environment: production
  targets:
    traces:
      daily_ingest_gb: 20
      success_sampling_percent: 10
      keep_errors: true
      keep_slow_threshold_ms: 1500
    metrics:
      active_series_max: 12000
      collection_interval: 30s
    logs:
      daily_ingest_gb: 8
      default_min_severity: INFO
      debug_ttl_hours: 2
  retention_days:
    traces: 14
    metrics: 60
    logs: 7
  safeguards:
    alert_at_budget_percent: 80
    alert_on_dropped_telemetry: true
    require_owner_for_diagnostic_mode: true
~~~

Đây là policy model để thảo luận, không phải schema cấu hình chuẩn của OpenTelemetry Collector. Các trường như `telemetry_budget` cần được chuyển thành config, dashboard, alert và runbook phù hợp với nền tảng nội bộ.

### 18.1 Ánh xạ policy sang công cụ

| Policy | Nơi triển khai |
|---|---|
| Service identity | Java agent/SDK Resource |
| Success sampling | SDK sampler hoặc Collector tail sampling theo kiến trúc |
| Keep errors/slow | Tail sampling policy hoặc source-side policy phù hợp |
| Metric series limit | Instrumentation design, SDK views, backend controls |
| Log severity | Logging framework/appender |
| Debug TTL | Feature flag/config rollout có expiry |
| Retention | Backend policy |
| Budget alerts | Dashboards/alerts/FinOps |
| Dropped telemetry alerts | SDK/Collector internal telemetry |

Không có một field duy nhất trong Collector để thực thi toàn bộ budget model. Cần chia policy cho SDK, Collector, backend và quy trình vận hành.

## 19. Checklist review một ngân sách telemetry

### Mục tiêu và baseline
- [ ] Có câu hỏi vận hành/SLO rõ ràng.
- [ ] Có baseline theo service, environment và signal.
- [ ] Đã đo ingest bytes, record rate, active series và retention.
- [ ] Đã tính Collector queue, storage và backend overhead.
- [ ] Có owner chịu trách nhiệm budget.

### Chính sách theo signal
- [ ] Error/slow traces được bảo vệ theo policy.
- [ ] Success trace sampling phù hợp.
- [ ] Metrics dimensions có cardinality kiểm soát.
- [ ] Aggregation/bucket/collection interval phục vụ alert.
- [ ] Logs có severity và sampling policy rõ.
- [ ] Audit/security events tuân theo policy riêng.
- [ ] Retention khác nhau theo signal và giá trị.

### Giảm chi tiết có kiểm soát
- [ ] Đã đánh giá giá trị chẩn đoán trước khi drop.
- [ ] Thay đổi có phạm vi, owner và lý do.
- [ ] Có staging/canary test.
- [ ] Có diagnostic coverage matrix.
- [ ] Có rollback và thời hạn cho diagnostic mode.
- [ ] Theo dõi dropped/refused telemetry.
- [ ] Đo cost và SLO trước/sau.

### Quản trị và vận hành
- [ ] Budget được phân bổ theo service/environment.
- [ ] Cost attribution dùng Resource ổn định.
- [ ] Có cảnh báo trước khi vượt budget.
- [ ] Có quy trình review khi service/traffic thay đổi.
- [ ] Có lịch kiểm tra và cập nhật budget.
- [ ] Policy được version hóa và có audit.

Ngân sách telemetry giúp nhóm quyết định lượng dữ liệu cần thu thập và thời gian cần giữ dựa trên giá trị chẩn đoán, rủi ro và chi phí. Hãy bắt đầu bằng baseline theo signal, đặt mục tiêu riêng cho traces/metrics/logs, giảm dữ liệu dư thừa và cardinality trước khi hạ coverage, rồi thử nghiệm thay đổi bằng canary cùng diagnostic coverage matrix. Một policy tốt phải giảm ingest, storage và tài nguyên mà vẫn giữ được error/slow traces, golden metrics, log correlation và bằng chứng cần thiết để đáp ứng SLO.