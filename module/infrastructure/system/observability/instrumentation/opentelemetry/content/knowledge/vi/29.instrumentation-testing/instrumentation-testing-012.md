# Đối chiếu kết quả ứng dụng trước và sau khi gắn đo lường

## Mục tiêu học tập

Sau bài này, người học có thể:

- Thiết kế phép đo baseline và treatment để đánh giá tác động của OpenTelemetry lên ứng dụng Java/Spring Boot.
- Giữ workload, dữ liệu, môi trường chạy và cấu hình JVM tương đương giữa hai lần đo.
- Đánh giá đồng thời tính đúng đắn chức năng, latency, throughput, lỗi, CPU, memory, GC và network.
- Tách overhead do instrumentation trong process khỏi chi phí export, Collector và backend.
- Chọn cách warm-up, lặp phép đo và tổng hợp thống kê phù hợp.
- Nhận biết observer effect, sampling, cardinality và queue/backpressure làm sai lệch kết quả.
- Đọc kết quả theo percentile và mức thay đổi tương đối thay vì chỉ so sánh một con số trung bình.
- Lập báo cáo trước/sau có bằng chứng, giới hạn và tiêu chí quyết định rõ ràng.

## Bối cảnh

Bài thuộc chương **Kiểm thử đo lường** trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Gắn đo lường có thể giúp nhóm phát triển nhìn thấy luồng request, thời gian ở từng dependency, lỗi và tài nguyên sử dụng. Tuy nhiên, agent, SDK, context propagation, span creation, log correlation và export đều có chi phí. Một thay đổi quan sát được có thể đến từ instrumentation trong JVM, từ việc gửi dữ liệu qua mạng, từ Collector hoặc từ backend nhận và lập chỉ mục telemetry.

Muốn biết tác động thực sự, cần đối chiếu cùng một ứng dụng trong hai điều kiện có thể so sánh: **baseline** trước khi gắn đo lường và **treatment** sau khi bật OpenTelemetry. Phép đo phải trả lời hai câu hỏi riêng:

1. Ứng dụng có tiếp tục xử lý đúng nghiệp vụ và đáp ứng yêu cầu hiệu năng không?
2. Hệ thống đo lường có tạo và chuyển telemetry đúng, đủ và an toàn không?

Một trace xuất hiện trong backend chưa chứng minh ứng dụng không bị ảnh hưởng hiệu năng. Ngược lại, latency không đổi cũng chưa chứng minh traces, metrics và logs đã được thu thập đúng.

## 1. Xác định chính xác điều cần so sánh

Trước khi chạy thử, viết rõ giả thuyết và phạm vi. Ví dụ:

> Khi bật OpenTelemetry Java Agent cho orders-api, p95 latency và throughput của luồng tạo đơn hàng không suy giảm vượt mức chấp nhận; tỷ lệ lỗi và kết quả nghiệp vụ giữ nguyên; trace có parent-child relationship đúng và telemetry được export đầy đủ đến Collector.

Giả thuyết cần có:

- Ứng dụng/service và luồng nghiệp vụ được đo.
- Các signal được bật: traces, metrics, logs hoặc tổ hợp.
- Agent/SDK version, sampling policy và exporter protocol.
- Workload và môi trường thực nghiệm.
- Chỉ số chính và mức thay đổi tối đa chấp nhận được.
- Điều kiện dừng nếu lỗi hoặc tài nguyên tăng bất thường.

### 1.1. Phân biệt các nhóm chi phí

| Nhóm | Thành phần | Ví dụ tác động cần quan sát |
|---|---|---|
| Instrumentation trong process | Bytecode instrumentation, span creation, context propagation, attributes/events | CPU, allocation rate, latency, startup time |
| SDK và xử lý signal | Sampler, metric aggregation, log bridge, batch processors | Heap, GC, CPU, số lượng record |
| Export từ ứng dụng | Serialization, batching, network, retry, queue | Network bytes, exporter queue, dropped data, request latency |
| Collector | Receiver, processors, batching, sampling, exporter | CPU/memory Collector, queue backlog, export failures |
| Backend | Ingestion, indexing, storage, query | Ingestion lag, indexing load, quota, rejected telemetry |

Không gộp toàn bộ thành một chỉ số “overhead OpenTelemetry”. Khi kết quả xấu, cần biết phần nào tạo ra chi phí để chọn biện pháp phù hợp.

### 1.2. Ma trận các cấu hình thử nghiệm

| Nhóm | Cấu hình | Mục đích |
|---|---|---|
| A — Baseline | Cùng ứng dụng, không nạp Java Agent và không bật SDK instrumentation | Đo hành vi gốc |
| B — Agent local | Nạp agent, gửi telemetry đến Collector local hoặc test receiver được cô lập | Quan sát chi phí instrumentation và serialization/export ở phạm vi gần |
| C — Agent + Collector | Nạp agent, gửi đến Collector với pipeline production-like | Đo thêm chi phí network và xử lý Collector |
| D — Full pipeline | Agent, Collector và backend đích đầy đủ | Đo tác động end-to-end và xác nhận telemetry đến nơi |

Không phải dự án nào cũng cần đủ bốn nhóm. Ít nhất phải có A và cấu hình thực tế dự định triển khai. Nhóm B hữu ích khi cần tách chi phí trong process khỏi chi phí backend; phải ghi rõ receiver/exporter được dùng và không coi test receiver là backend production.

Nếu muốn đánh giá từng signal, chạy thêm các treatment riêng:

- Chỉ traces.
- Traces và metrics.
- Traces, metrics và logs.
- Sampling hoặc attribute policy khác nhau.

Chỉ thay một yếu tố giữa hai treatment liền kề. Nếu cùng lúc thay agent version, sampling, exporter, JVM heap và logging level thì không thể quy kết thay đổi cho một nguyên nhân.

## 2. Thiết lập baseline công bằng

Baseline là kết quả của ứng dụng khi chưa bật instrumentation cần đánh giá. Baseline không phải một lần chạy bất kỳ trên máy phát triển.

### 2.1. Giữ nguyên artifact và runtime

Giữa baseline và treatment, cố định:

- Cùng commit, application artifact và dependency graph.
- Cùng Java runtime/vendor/version.
- Cùng JVM flags, heap size, GC, container limits và CPU limits.
- Cùng Spring profiles và application properties.
- Cùng database, cache, message broker và phiên bản dependency.
- Cùng dataset, schema, index và trạng thái cache ban đầu.
- Cùng host class, network path và resource quota nếu có thể.

Khác biệt dự kiến là agent/SDK instrumentation và cấu hình telemetry cần thử. Ghi lại mọi khác biệt bắt buộc, ví dụ -javaagent, endpoint Collector và các OTEL_* variables.

### 2.2. Cố định workload

Workload cần đại diện cho hành vi thật:

- Tỷ lệ từng endpoint hoặc use case.
- Request rate và concurrency.
- Kích thước payload và response.
- Tỷ lệ request thành công, lỗi, timeout và retry.
- Tỷ lệ đọc/ghi và loại truy vấn database.
- Cache hit/miss và dữ liệu nóng/lạnh.
- Kết nối HTTP, JDBC, message broker và external dependency.
- Thời gian giữ tải và thời gian ramp-up.

Một test chỉ gọi health endpoint không đại diện cho chi phí instrumentation của luồng tạo đơn, thanh toán hoặc truy vấn database. Hãy chọn workload có đủ các thư viện mà agent sẽ instrument.

### 2.3. Cố định dữ liệu và trạng thái hệ thống

Trước mỗi lần chạy:

1. Khôi phục dataset hoặc snapshot có cùng kích thước và phân bố.
2. Xác nhận schema/index và migration giống nhau.
3. Quy định rõ cache warm hay cold; không để baseline cold còn treatment warm.
4. Dọn queue/message backlog hoặc đặt cùng mức backlog.
5. Đưa database connection pool và các dependency về trạng thái tương đương.
6. Chờ hệ thống ổn định sau restart trước khi đo.

Nếu không thể reset cache hoặc dữ liệu, dùng một kịch bản lặp lại và ghi nhận trạng thái. Không so sánh hai lần chạy có cache hit ratio khác nhau mà không giải thích.

## 3. Chọn chỉ số cần đo

Đánh giá hiệu năng không chỉ nhìn latency. Một cấu hình có thể giảm latency ở một endpoint nhưng làm CPU tăng, throughput giảm hoặc tạo lỗi export.

### 3.1. Chỉ số ứng dụng

| Chỉ số | Ý nghĩa | Cách so sánh |
|---|---|---|
| Request throughput | Số request hoàn tất trong một đơn vị thời gian | So sánh ở cùng mức tải và cùng tỷ lệ request mix |
| Request rate offered | Số request load generator gửi vào | Xác nhận treatment không được cấp tải thấp hơn |
| Error rate | Tỷ lệ HTTP/business errors, timeout và failed requests | Phải giữ nguyên hoặc nằm trong ngưỡng chấp nhận |
| p50 latency | Độ trễ điển hình | Cho biết thay đổi ở phần lớn request |
| p95 latency | Độ trễ của nhóm request chậm hơn | Quan trọng với trải nghiệm phần lớn người dùng |
| p99 latency | Độ trễ tail | Phát hiện contention, GC và backpressure |
| Startup time | Thời gian từ lúc process bắt đầu đến khi sẵn sàng | Đánh giá chi phí nạp agent và khởi tạo SDK |
| Business success | Kết quả nghiệp vụ đúng | Đối chiếu số đơn, số giao dịch, side effects và dữ liệu lưu |

Định nghĩa latency nhất quán: từ lúc load generator gửi request đến khi nhận response hoàn chỉnh, hoặc từ server nhận request đến khi hoàn tất. Không trộn hai loại latency trong cùng bảng.

### 3.2. Chỉ số tài nguyên JVM và host

- Process CPU và container CPU usage.
- Heap used/committed, allocation rate và live set sau GC.
- Non-heap/metaspace và direct memory nếu có liên quan.
- GC frequency, pause duration, concurrent GC time và promotion.
- Thread count, runnable/blocked threads và thread pool queue.
- File descriptors, sockets và connection pool usage.
- Container memory working set, CPU throttling và OOM events.

Agent có thể làm tăng allocation do tạo spans, attributes và context objects. Heap usage tại một thời điểm không đủ để kết luận; cần xem allocation rate, GC behavior và memory sau các chu kỳ ổn định.

### 3.3. Chỉ số đường telemetry

| Thành phần | Chỉ số |
|---|---|
| SDK/exporter | Spans/log records/metric points created, exported, failed hoặc dropped; batch size; queue occupancy |
| Network | Bytes sent/received, connection count, TLS handshake và retry |
| Collector | Accepted/refused/failed items, exporter send failures, queue size, CPU, memory và processing latency |
| Backend | Ingestion rate, rejected records, indexing lag, throttling và quota |

Tên metric nội bộ phụ thuộc phiên bản SDK, agent, Collector và exporter. Trước khi viết dashboard hoặc alert, kiểm tra schema và tên metric của phiên bản đang chạy.

### 3.4. Chỉ số chất lượng instrumentation

Hiệu năng tốt nhưng trace thiếu hoặc sai quan hệ cũng là kết quả không đạt. Kiểm tra:

- Tỷ lệ request test có trace tương ứng.
- Trace ID được giữ qua service boundaries.
- Parent-child relationship và span kind hợp lý.
- Span names và semantic attributes đúng.
- Error status, exception events và status code được ghi nhận.
- Logs liên kết với active span khi logging bridge được cấu hình.
- Metrics có đúng instrument, unit, temporality và dimensions.
- Không có duplicate spans/records ngoài dự kiến.
- Không có dữ liệu nhạy cảm bị phát ra.

## 4. Thiết kế chu kỳ đo

Mỗi run nên có các pha riêng để không trộn warm-up với số liệu đo:

1. **Prepare:** khởi động ứng dụng, database, Collector và load generator.
2. **Warm-up:** gửi workload đến khi JIT, connection pool, cache và hệ thống ổn định.
3. **Steady state:** chạy workload cố định trong khoảng thời gian đã định và thu thập số liệu.
4. **Drain:** dừng gửi request mới, chờ request đang xử lý và queue ổn định.
5. **Capture:** lưu kết quả load test, JVM/host metrics, Collector metrics và telemetry.
6. **Reset:** khôi phục trạng thái trước run kế tiếp.

Warm-up không nên được xác định chỉ bằng một số phút cố định. Quan sát throughput, latency, CPU và GC đến khi các chỉ số không còn xu hướng tăng/giảm lớn do JIT hoặc cache.

### 4.1. Chạy lặp lại

Một lần chạy không đủ để kết luận vì hệ thống chịu ảnh hưởng của scheduler, GC, network jitter, database activity và noise từ host. Thực hiện nhiều run độc lập cho từng cấu hình.

Gợi ý thực hành:

- Chạy ít nhất vài lần lặp độc lập cho baseline và treatment.
- Dùng cùng số lần lặp và cùng thời lượng đo.
- Luân phiên thứ tự cấu hình để giảm bias do thời gian, ví dụ A-B-B-A hoặc randomize run order.
- Không chạy đồng thời hai treatment trên cùng host nếu chúng tranh CPU, memory hoặc disk.
- Nếu chỉ có một môi trường, để khoảng nghỉ và xác nhận trạng thái đã ổn định trước run tiếp.

Số lần lặp cần tăng khi kết quả dao động lớn. Ghi lại từng run riêng; không chỉ giữ số trung bình tổng hợp.

### 4.2. Không để load generator trở thành nút thắt

Load generator nên chạy trên máy riêng hoặc có đủ tài nguyên. Theo dõi CPU, memory và network của chính nó. Nếu load generator đạt giới hạn, request rate thực tế có thể thấp hơn cấu hình; kết quả khi đó không phản ánh sức chịu tải của ứng dụng.

Ghi nhận:

- Offered request rate và completed request rate.
- Dropped/failed requests ở load generator.
- Virtual users/concurrency thực tế.
- CPU và network của load generator.
- Connection reuse và timeout configuration.

## 5. Ví dụ workload bằng k6

Ví dụ sau tạo tải ổn định cho endpoint tạo đơn hàng. URL, payload, authentication và ngưỡng phải được thay bằng thông tin của môi trường test. Ngưỡng chỉ là ví dụ để minh họa cách đặt tiêu chí.

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 20 },
    { duration: '5m', target: 50 },
    { duration: '2m', target: 50 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

export default function () {
  const payload = JSON.stringify({
    sku: 'test-item-01',
    quantity: 1,
  });

  const response = http.post(
    'https://orders-test.example/api/orders',
    payload,
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(response, {
    'request accepted': (r) => r.status === 201,
  });
}
```

Chạy cùng một script cho cả baseline và treatment:

```bash
k6 run --summary-export=baseline.json order-load.js
k6 run --summary-export=instrumented.json order-load.js
```

Hai lệnh cần chạy trong các run độc lập với trạng thái dữ liệu và môi trường đã reset tương đương. Nếu script tạo dữ liệu, dùng unique test IDs và quy trình dọn dữ liệu có kiểm soát.

Threshold của k6 có thể làm run thất bại khi vượt ngưỡng; nó không tự chứng minh nguyên nhân. Lưu raw output và các metric bổ trợ để phân tích.

## 6. Cấu hình baseline và treatment cho Java/Spring Boot

### 6.1. Baseline không nạp agent

Ví dụ:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -jar app.jar
```

### 6.2. Treatment nạp Java Agent

Ví dụ dùng OTLP/HTTP đến Collector:

```bash
java \
  -Xms1g -Xmx1g \
  -XX:+UseG1GC \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=none \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar app.jar
```

Ví dụ này chỉ bật traces và metrics qua OTLP; Logs exporter được đặt là none để cô lập hai signal đầu. Nếu cần đánh giá logs, tạo treatment riêng với logging bridge/appender phù hợp. Cấu hình exporter mặc định có thể khác giữa agent versions; khai báo rõ các signal cần thử và kiểm tra cấu hình thực tế.

Không so sánh baseline với treatment có thêm JVM heap, đổi GC hoặc thay application logging level. Các JVM flags trong hai ví dụ phải giống nhau; chỉ thêm agent và cấu hình telemetry cần đánh giá.

### 6.3. Tách instrumentation khỏi export

Khi cần phân tích sâu hơn, có thể thêm một treatment agent không gửi dữ liệu ra backend hoặc dùng test receiver cục bộ nếu phiên bản và cấu hình cho phép. Mục đích là ước lượng phần chi phí do agent/instrumentation so với phần chi phí do export/network/Collector/backend.

Phải ghi rõ cách tạo nhóm này: exporter nào bị tắt, signal nào vẫn được ghi nhận, sampler và processor nào hoạt động. Không mặc định rằng đặt exporter thành none sẽ làm mọi chi phí telemetry biến mất; agent vẫn có thể nạp instrumentation và thực hiện một phần công việc.

## 7. Đo overhead theo từng lớp

### 7.1. Startup và readiness

Đo:

- Thời gian từ process start đến Spring Boot readiness.
- Thời gian đến request đầu tiên thành công.
- Thời gian khởi tạo exporter và kết nối Collector.
- Số lần restart hoặc startup failure.

Không đo readiness bằng thời gian process xuất hiện trong process list. Ứng dụng có thể đã chạy JVM nhưng chưa sẵn sàng nhận request.

### 7.2. Request latency và throughput

Đối chiếu p50, p95, p99 và throughput tại cùng offered load. Nếu treatment nhận ít request hơn, latency thấp hơn không phải bằng chứng nó nhanh hơn; có thể hệ thống chỉ chịu tải thấp hơn.

Đánh giá cả steady state và saturation:

- Ở tải thấp, chi phí instrumentation có thể khó thấy.
- Gần giới hạn CPU hoặc memory, chi phí nhỏ có thể làm p99 tăng mạnh.
- Khi exporter/Collector bị chậm, queue có thể đầy và bắt đầu retry/drop.

### 7.3. CPU và allocation

Ghi process CPU, container CPU, allocation rate và GC. Nếu CPU tăng nhưng throughput không đổi, cần đánh giá phần capacity bị tiêu thụ thêm. Nếu CPU tăng cùng throughput, tính CPU/request để có phép so sánh công bằng.

Một cách chuẩn hóa:

```text
CPU per request = total process CPU time / completed requests
```

Phải dùng cùng cửa sổ thời gian và loại request. Không chia CPU của toàn bộ host cho số request của một service nếu host chạy workload khác.

### 7.4. Memory và GC

So sánh:

- Heap sau warm-up và sau GC.
- Allocation bytes/request.
- GC count và pause time.
- Peak memory/working set.
- Container memory limit và OOM/throttling.

Telemetry batch queue và exporter buffers có thể làm memory tăng theo số signal và batch size. Một lần chụp heap không đại diện cho steady state; quan sát theo thời gian và qua nhiều GC cycles.

### 7.5. Network và export

Đo bytes sent/received, connection count, retry và queue backlog. Telemetry volume tăng theo:

- Số spans trên mỗi request.
- Số attributes/events mỗi span.
- Sampling ratio.
- Metric cardinality và collection interval.
- Log volume và body size.
- Batch size và compression.

Nếu ứng dụng có thêm network traffic đến Collector, xác định liệu traffic đó cạnh tranh với request traffic hay không. Collector ở cùng node, cùng zone hay khác region cũng tạo khác biệt đáng kể.

## 8. Tính mức thay đổi

Với chỉ số có baseline khác 0, mức thay đổi tương đối:

```text
delta_percent = (after - before) / before * 100
```

Ví dụ:

| Chỉ số | Baseline | Instrumented | Thay đổi |
|---|---:|---:|---:|
| p95 latency | 200 ms | 210 ms | +5% |
| p99 latency | 450 ms | 495 ms | +10% |
| Throughput | 1.000 req/s | 990 req/s | -1% |
| CPU/request | 2,0 ms | 2,1 ms | +5% |
| Error rate | 0,2% | 0,2% | Không đổi |

Các số trên chỉ minh họa phép tính, không phải ngưỡng chấp nhận chung.

Với chỉ số thấp hơn là tốt hơn (latency, CPU/request, error rate), delta dương thường là suy giảm. Với chỉ số cao hơn là tốt hơn (throughput), delta âm thường là suy giảm. Luôn ghi chiều tốt/xấu của từng metric.

Nếu baseline bằng 0, không tính phần trăm thay đổi; ghi chênh lệch tuyệt đối hoặc đánh dấu chỉ số mới phát sinh. Với error rate rất nhỏ, cần ghi cả số lượng lỗi và tổng request để tránh tỷ lệ bị hiểu sai.

## 9. Phân tích phân bố và độ tin cậy

### 9.1. Không chỉ dùng average

Average có thể che khuất tail latency. Ví dụ phần lớn request rất nhanh nhưng một nhóm nhỏ bị chậm do GC hoặc queueing. Báo cáo nên có ít nhất:

- p50 để mô tả request điển hình.
- p95 để mô tả phần lớn request.
- p99 để thấy tail behavior.
- Maximum như một dấu hiệu phụ, không dùng một mình để kết luận.

Percentile cần được tính từ histogram hoặc raw observations đủ độ phân giải. Không lấy trung bình các p95 của nhiều run để thay thế p95 tổng hợp nếu chưa xác định đúng phương pháp.

### 9.2. So sánh theo từng run

Giữ kết quả từng run và tính chênh lệch theo cặp baseline/treatment. Nếu run A1 tương ứng B1 trong cùng điều kiện, tính delta của cặp trước rồi tổng hợp các delta. Cách này giảm ảnh hưởng của drift theo thời gian.

Khi số liệu dao động:

- Báo median và range hoặc interquartile range giữa các run.
- Dùng bootstrap confidence interval nếu cần ước lượng độ bất định.
- Kiểm tra phân bố và outliers thay vì tự ý xóa run xấu.
- Chạy thêm run khi confidence interval còn rộng hoặc kết luận thay đổi theo một run.

Không tuyên bố “không có overhead” chỉ vì khác biệt không đạt ngưỡng ý nghĩa thống kê. Có thể phép đo chưa đủ nhạy hoặc số lần lặp chưa đủ. Hãy nói rõ mức thay đổi quan sát được và độ bất định.

### 9.3. Dùng thứ tự run để giảm bias

Nếu luôn chạy baseline trước rồi mới treatment, hệ thống có thể thay đổi theo thời gian do cache, nhiệt độ CPU, noisy neighbor hoặc database activity. Luân phiên thứ tự, ví dụ A-B-B-A, hoặc randomize thứ tự run. Nếu có thể, dùng cùng thời điểm và hạ tầng cô lập.

## 10. Kiểm soát observer effect

Phép đo có thể tự làm thay đổi hệ thống được đo. Đây là observer effect.

Các nguồn thường gặp:

- Load generator và profiler tranh CPU với ứng dụng.
- Debug logging tạo I/O và log volume lớn.
- Backend dashboard query quá nặng trong lúc benchmark.
- Collector chạy cùng node và tranh tài nguyên.
- JFR/profiler hoặc heap dump làm thay đổi thời gian chạy.
- Metric scraping quá dày hoặc cardinality tăng mạnh.
- Trace sampling và span limits thay đổi lượng dữ liệu.

Biện pháp:

1. Chạy load generator ngoài node ứng dụng khi có thể.
2. Không bật agent debug logging trong benchmark hiệu năng thông thường.
3. Dùng cùng profiler/JFR settings cho baseline và treatment, hoặc tách profiling run khỏi run đo chính.
4. Giữ Collector/backend load tương đương và theo dõi tài nguyên riêng.
5. Không chạy dashboard query nặng trong cửa sổ đo.
6. Ghi lại cấu hình sampling, batch, metric interval và span limits.
7. Nếu muốn đo full pipeline, không tắt backend ở treatment nhưng giữ backend hoạt động ở baseline theo cách không tương đương.

## 11. Sampling, cardinality và cấu hình telemetry

Sampling làm thay đổi số trace được ghi nhận/export và có thể thay đổi overhead. So sánh hai lần chạy với sampling ratio khác nhau không cho phép quy kết chênh lệch chỉ cho việc gắn agent.

Ghi rõ:

- Sampler type và ratio.
- Parent-based behavior.
- Tail sampling ở Collector nếu có.
- Span limits và attribute/event limits.
- Metric views, aggregation và collection interval.
- Batch processor size, schedule delay và exporter timeout.
- Log level và log bridge/appender.

Metrics cardinality cao có thể làm tăng memory và backend storage. Một attribute động như request ID hoặc user ID nếu trở thành metric dimension sẽ tạo nhiều time series. Khi so sánh, dùng cùng semantic conventions và attribute policy; kiểm tra số series trước/sau.

Sampling cũng có thể làm trace coverage khác nhau. Để kiểm tra tính đúng đắn của instrumentation, dùng một test run có sampling đủ để giữ các request marker hoặc dùng test exporter; không suy luận trace completeness từ một backend query khi sampler đang loại nhiều trace.

## 12. Xác minh chức năng và chất lượng dữ liệu

### 12.1. Kiểm tra ứng dụng không đổi hành vi

Chạy cùng bộ functional tests cho baseline và treatment:

- HTTP status và response schema.
- Kết quả nghiệp vụ và side effects.
- Số bản ghi database/message được tạo.
- Transaction boundaries và retry behavior.
- Timeout, cancellation và exception handling.
- Idempotency và concurrency behavior.

So sánh số liệu nghiệp vụ độc lập với telemetry. Ví dụ số đơn được lưu trong database cần khớp số đơn thành công do test harness ghi nhận; không chỉ dựa vào metric do chính instrumentation tạo ra.

### 12.2. Kiểm tra traces

Chọn một request test có correlation ID:

1. Xác nhận server span được tạo.
2. Xác nhận client span cho HTTP/database/message dependency theo phạm vi instrumentation.
3. Xác nhận Trace ID và parent-child relationships.
4. Kiểm tra span name, kind, status và semantic attributes.
5. Kiểm tra exception được ghi đúng, không lộ payload nhạy cảm.
6. Xác nhận không có span duplicate hoặc span kết thúc sai lifecycle.

Không yêu cầu mọi internal method đều có span. Span cần mô tả operation có ý nghĩa và tránh tạo quá nhiều span nhỏ gây overhead không cần thiết.

### 12.3. Kiểm tra metrics

- Metric instrument và unit phù hợp.
- Counter tăng đúng theo số thao tác test.
- Histogram phản ánh latency của cùng workload.
- Resource attributes xác định đúng service/version/environment.
- Không có dimension động làm cardinality tăng ngoài dự kiến.
- Collection/export interval được ghi nhận trong báo cáo.

### 12.4. Kiểm tra logs

- Log level và body giữ nguyên ý nghĩa nghiệp vụ.
- Trace ID/Span ID được gắn nếu log bridge hỗ trợ.
- Không có duplicate do nhiều appender.
- Không có secret, token hoặc PII bị ghi thêm.
- Logs exporter và Collector Logs pipeline nhận đúng signal nếu đang bật.

### 12.5. Kiểm tra dữ liệu bị drop

Đối chiếu số spans/records được tạo, gửi, nhận và lưu theo khả năng quan sát của từng thành phần. Xem queue occupancy, send failures, dropped items, retry và backend rejection. Chênh lệch số lượng có thể do sampling, batching, retry, filter hoặc backend rejection; cần giải thích bằng cấu hình và metrics tương ứng.

## 13. Mẫu bảng kết quả

Lưu một hàng cho mỗi run:

| Trường | Ví dụ nội dung |
|---|---|
| Run ID | A-01 hoặc B-01 |
| Commit/artifact | Git SHA và artifact checksum |
| Agent/SDK version | Version chính xác hoặc None |
| Signal config | traces/metrics/logs và sampler |
| Collector/backend | Version, endpoint class và topology |
| Workload | Request mix, VUs, offered rate, duration |
| Dataset/cache | Snapshot ID, cache warm/cold |
| p50/p95/p99 | ms |
| Throughput | completed req/s |
| Error rate | count và % |
| CPU/request | ms CPU trên mỗi request hoàn tất |
| Heap/GC | peak/steady heap, allocation, pause |
| Network | bytes sent/received |
| Telemetry | created/exported/failed/dropped |
| Notes | restart, throttling, noisy neighbor, anomaly |

### 13.1. Mẫu báo cáo tổng hợp

| Nhóm chỉ số | Baseline | Instrumented | Delta | Kết luận |
|---|---:|---:|---:|---|
| p50 latency | — | — | — | — |
| p95 latency | — | — | — | — |
| p99 latency | — | — | — | — |
| Throughput | — | — | — | — |
| Error rate | — | — | — | — |
| CPU/request | — | — | — | — |
| Allocation/request | — | — | — | — |
| Peak memory | — | — | — | — |
| GC pause time | — | — | — | — |
| Network bytes/request | — | — | — | — |
| Telemetry drop rate | — | — | — | — |

Không điền số liệu ước lượng nếu chưa chạy thử. Ghi rõ đơn vị, cửa sổ đo, số run và cách tính delta.

## 14. Diễn giải kết quả và ra quyết định

### 14.1. Latency tăng, CPU không đổi

Có thể có thêm network wait, lock contention, exporter backpressure hoặc tác động ở tail request. Kiểm tra p95/p99, thread states, exporter queue, connection reuse và Collector response.

### 14.2. CPU tăng, latency gần như không đổi

Throughput có thể chưa chạm giới hạn, nhưng capacity headroom đã giảm. Tính CPU/request và xem CPU throttling khi tải tăng. Nếu ứng dụng chạy gần quota, mức tăng CPU nhỏ có thể ảnh hưởng khi production peak.

### 14.3. Heap/GC tăng

Kiểm tra spans/attributes/events mỗi request, batch size, metric cardinality, log body size và queue buffers. Giảm dữ liệu không cần thiết hoặc điều chỉnh batching/limits có kiểm soát; đo lại cùng workload.

### 14.4. Throughput giảm nhưng p95 không đổi

Có thể load generator không đạt offered rate, thread pool bị giới hạn hoặc hệ thống từ chối sớm. Kiểm tra completed request rate, dropped requests, error rate và queueing.

### 14.5. Ứng dụng ổn nhưng telemetry bị drop

Đây là vấn đề reliability của pipeline. Kiểm tra exporter timeout, queue capacity, retry, Collector memory limiter, exporter send failures và backend throttling. Không kết luận instrumentation thành công chỉ vì ứng dụng không có lỗi.

### 14.6. Kết quả tốt hơn sau instrumentation

Instrumentation thường không nhằm tăng tốc ứng dụng. Nếu treatment nhanh hơn đáng kể, kiểm tra run order, cache warmness, JIT, database load, offered rate và noise. Không quy công cải thiện cho OpenTelemetry khi thiết kế thử nghiệm không loại trừ các yếu tố này.

## 15. Tiêu chí chấp nhận

Đặt tiêu chí trước khi chạy, dựa trên SLO và ngân sách tài nguyên của service. Ví dụ:

- Functional tests và business invariants phải pass.
- Error rate không tăng vượt giới hạn đã thống nhất.
- p95/p99 không vượt latency budget hoặc mức regression cho phép.
- Throughput đạt offered load mục tiêu.
- CPU/request và memory vẫn nằm trong resource budget.
- Không có OOM, GC pause bất thường hoặc thread pool saturation.
- Telemetry completeness/drop rate đáp ứng yêu cầu chẩn đoán.
- Không phát sinh attributes/labels nhạy cảm hoặc cardinality không kiểm soát.
- Startup time và readiness vẫn đáp ứng deployment constraints.

Không dùng một ngưỡng phần trăm chung cho mọi service. Một API latency budget thấp, một batch worker và một consumer xử lý nền có yêu cầu khác nhau.

## 16. Quy trình thực hiện end-to-end

1. **Viết giả thuyết:** xác định service, signals, workload và chỉ số chính.
2. **Chốt artifact:** cố định commit, Java runtime, dependencies và JVM flags.
3. **Chuẩn bị môi trường:** database, cache, broker, Collector và backend có trạng thái xác định.
4. **Tạo workload:** dùng cùng request mix, payload, concurrency và duration.
5. **Chạy baseline:** warm-up, steady-state, drain và lưu raw results.
6. **Chạy treatment:** chỉ bật agent/telemetry config cần đánh giá; giữ nguyên phần còn lại.
7. **Lặp và luân phiên:** chạy nhiều lần, đổi thứ tự A/B để giảm drift.
8. **Kiểm tra correctness:** functional outcomes, database side effects và error handling.
9. **Đo tài nguyên:** latency, throughput, CPU, memory, GC, threads và network.
10. **Đo pipeline:** exporter, Collector, queue, drops và backend ingestion.
11. **Phân tích:** tính delta, percentile, run-to-run variability và confidence interval khi cần.
12. **Ra quyết định:** so với tiêu chí đã định; ghi giới hạn và điều kiện chưa kiểm thử.
13. **Lưu cấu hình:** artifact, agent version, sampler, endpoints và kết quả để tái lập.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| So sánh hai artifact khác commit | Code change bị lẫn với instrumentation | Cố định cùng artifact |
| Chạy baseline cold, treatment warm | Cache/JIT tạo lợi thế giả | Warm-up và reset nhất quán |
| Chỉ nhìn average latency | Che tail latency | Báo p50/p95/p99 |
| Không đo offered load | Treatment có thể nhận ít request hơn | Lưu offered và completed rate |
| Chỉ nhìn CPU tổng | Không chuẩn hóa theo công việc | Tính CPU/request |
| Bật debug logs khi benchmark | Observer effect làm tăng I/O và CPU | Tắt debug trong phép đo chính |
| Thay sampling giữa hai run | Khối lượng telemetry khác nhau | Giữ sampler cố định hoặc tách treatment |
| Chạy Collector trên cùng host chỉ ở một nhóm | Resource contention không công bằng | Dùng topology tương đương và đo Collector riêng |
| Không kiểm tra telemetry drops | Ứng dụng có vẻ ổn nhưng dữ liệu quan sát bị mất | Kiểm tra queue, retry, drop và backend rejection |
| Chỉ xác minh trace xuất hiện | Không chứng minh semantic correctness | Kiểm tra parentage, attributes, status và coverage |
| Kết luận từ một run | Noise có thể chi phối kết quả | Lặp lại và báo variability |
| Tối ưu exporter trước khi xác định bottleneck | Có thể xử lý sai tầng | Đo từng lớp và thay một yếu tố mỗi lần |

## 18. Checklist tự đánh giá

- [ ] Tôi có giả thuyết và tiêu chí chấp nhận trước khi chạy.
- [ ] Baseline và treatment dùng cùng artifact, JVM, dataset và dependency.
- [ ] Workload, request mix, concurrency và offered rate tương đương.
- [ ] Tôi có warm-up, steady-state, drain và nhiều run độc lập.
- [ ] Load generator không phải bottleneck.
- [ ] Tôi đo p50, p95, p99, throughput và error rate.
- [ ] Tôi đo CPU/request, memory, allocation, GC và thread pools.
- [ ] Tôi đo network, exporter queue, Collector và backend.
- [ ] Tôi giữ sampler, batch, metric interval và attribute policy cố định.
- [ ] Tôi xác minh kết quả nghiệp vụ và side effects.
- [ ] Tôi kiểm tra trace topology, metrics, logs và telemetry drops.
- [ ] Tôi bảo vệ secrets/PII trong telemetry và diagnostic artifacts.
- [ ] Báo cáo có raw run data, delta, variability và giới hạn.

## Kết luận

Đối chiếu ứng dụng trước và sau khi gắn OpenTelemetry là một phép thử có kiểm soát. Cùng artifact, JVM, dữ liệu và workload giúp cô lập tác động của instrumentation. Đánh giá phải bao gồm correctness, latency percentiles, throughput, error rate, CPU, memory, GC, network và chất lượng telemetry. Cần tách chi phí trong JVM khỏi export, Collector và backend; giữ sampling và các giới hạn telemetry cố định; warm-up, lặp lại và kiểm tra observer effect. Kết luận chỉ có ý nghĩa khi đi kèm raw results, độ dao động, tiêu chí chấp nhận và giới hạn của môi trường thử nghiệm.

## Tài liệu tham khảo

- [OpenTelemetry Java — Zero-code instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java — SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [k6 — Test types and load testing](https://grafana.com/docs/k6/latest/testing-guides/test-types/)
- [k6 — Results and metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/)
