# Diễn tập sự cố backend, mất kết nối và phục hồi dịch vụ

Jaeger v2 là một mắt xích trong hệ thống observability: ứng dụng gửi span qua OpenTelemetry/OTLP, pipeline tiếp nhận và xử lý dữ liệu, exporter ghi vào storage, còn Query service đọc dữ liệu để người vận hành tìm trace. Sự cố ở một tầng có thể làm mất trace mới, khiến trace cũ không truy vấn được hoặc chỉ làm chậm một phần chức năng. Diễn tập sự cố giúp nhóm vận hành hiểu ranh giới lỗi, biết dữ liệu đang nằm ở đâu và phục hồi theo thứ tự có kiểm soát.

Một buổi diễn tập tốt không chỉ dừng backend rồi kiểm tra Pod có lên lại hay không. Cần xác định trước tác động được phép, dữ liệu thử nghiệm, tín hiệu phát hiện, người chịu trách nhiệm, điều kiện dừng, kế hoạch khôi phục và cách xác minh trace sau phục hồi. Bài viết này hướng dẫn xây dựng các kịch bản backend unavailable, network partition, Query service failure và OTLP interruption cho Jaeger v2, đồng thời đo RTO/RPO và kiểm tra tính toàn vẹn dữ liệu.

## 1. Mục tiêu của diễn tập sự cố

Diễn tập nhằm trả lời bốn câu hỏi:

1. Hệ thống phát hiện sự cố ở tầng nào và sau bao lâu?
2. Ứng dụng, Collector/Jaeger và storage phản ứng ra sao khi kết nối bị gián đoạn?
3. Dữ liệu trace nào được giữ, đang chờ, bị retry hoặc có nguy cơ mất?
4. Sau khi backend phục hồi, hệ thống có tiếp tục ingest và query được trace mà không tạo backlog vô hạn hay không?

Mục tiêu không phải chứng minh mọi thành phần luôn sẵn sàng. Mục tiêu là xác nhận failure mode đã biết, giới hạn tác động, phục hồi có thể lặp lại và runbook đủ rõ để người trực thực hiện dưới áp lực.

Các kết quả cần đo:

- Thời gian từ lúc tạo lỗi đến khi alert phát ra.
- Thời gian phát hiện đến khi người trực bắt đầu xử lý.
- Thời gian khôi phục chức năng ingest.
- Thời gian khôi phục chức năng query.
- Số span bị refused hoặc dropped.
- Queue depth và thời gian backlog được drain.
- Số trace test còn truy vấn được sau phục hồi.
- Duplicate hoặc trace thiếu span do retry/replay.

## 2. Hiểu các failure domain của Jaeger v2

Một triển khai có thể gồm ứng dụng/SDK, OTLP receiver, processor, exporter, storage backend và Query service. Một số hệ thống đặt Collector riêng trước Jaeger; một số pipeline có Kafka làm buffer. Xác định topology thực tế trước khi diễn tập.

~~~text
Application SDK
     |
     | OTLP/gRPC hoặc OTLP/HTTP
     v
Collector hoặc Jaeger v2 receiver
     |
     v
Processor pipeline
     |
     +------> Exporter / Kafka producer
     |                 |
     |                 v
     |              Kafka
     |                 |
     |                 v
     |          Jaeger consumer pipeline
     |                 |
     v                 v
                  Storage backend
                       |
                       v
                 Jaeger Query
                       |
                       v
                    Jaeger UI
~~~

Các failure domain chính:

| Thành phần | Sự cố điển hình | Tác động có thể thấy |
|---|---|---|
| SDK/ứng dụng | Exporter timeout, process crash | Span chưa rời ứng dụng hoặc bị mất trong buffer |
| OTLP receiver | Port không nghe, TLS/auth lỗi, Pod down | Request bị từ chối hoặc timeout |
| Processor | Memory pressure, filter sai, batch backlog | Span bị drop hoặc xử lý chậm |
| Exporter | Backend timeout, queue đầy, credential sai | Retry tăng, span chưa được ghi |
| Network | DNS, route, firewall, packet loss | Kết nối chập chờn hoặc timeout |
| Kafka (nếu dùng) | Broker unavailable, partition leader lỗi | Producer không ghi được hoặc consumer lag tăng |
| Storage | Backend unavailable, disk full, write reject | Trace mới không lưu được |
| Query service | Pod down, lỗi kết nối storage | Người dùng không tìm được trace dù ingest có thể vẫn chạy |
| Kubernetes/host | Node mất, OOM, volume attach lỗi | Một hoặc nhiều component không sẵn sàng |

Không gộp ingest và query thành một chỉ số duy nhất. Jaeger có thể tiếp tục nhận và ghi trace trong khi Query service bị lỗi; ngược lại Query service có thể phục vụ trace cũ trong lúc ingestion bị gián đoạn.

## 3. Phân biệt ingest failure và query failure

Đây là bước đầu tiên khi nhận alert:

| Quan sát | Khả năng cao | Việc cần xác minh |
|---|---|---|
| OTLP request lỗi, exporter queue tăng, trace mới không xuất hiện | Ingestion hoặc storage write failure | Receiver, processor, exporter, backend |
| OTLP accepted/sent bình thường, trace cũ và mới đều không truy vấn được | Query service hoặc storage read failure | Query logs, storage read path, index |
| Trace cũ truy vấn được, trace mới thiếu | Ingestion/write path hoặc sampling | Accepted/refused spans, exporter và sampling |
| Trace mới được ghi nhưng UI báo lỗi | Query/UI/ingress | Query endpoint, proxy, auth và browser |
| Một số service thiếu trace | Instrumentation, routing, filter hoặc tenant | Resource attributes, sampling và pipeline route |
| Trace xuất hiện muộn | Queue backlog hoặc index visibility delay | Queue depth, consumer lag, storage refresh |

Khi diễn tập, tạo trace test có ID đã biết và ghi thời điểm gửi. Dùng trace ID đó để kiểm tra độc lập việc gửi, ghi và truy vấn. Một trang UI trả HTTP 200 không chứng minh trace đã được lưu; tương tự, exporter báo nhận request không nhất thiết đồng nghĩa storage đã ghi bền vững nếu có queue bất đồng bộ.

## 4. Thiết lập phạm vi an toàn trước khi fault injection

Chỉ thực hiện fault injection trong môi trường được phê duyệt, với workload và dữ liệu thử nghiệm. Không dừng storage production hoặc chặn mạng dùng chung chỉ để minh họa.

Trước buổi diễn tập:

- Chọn staging hoặc một namespace/canary cô lập.
- Xác định chính xác Pod, Service, namespace, backend và network policy liên quan.
- Tạo trace test có ID, service name và timestamp đã biết.
- Ghi baseline về ingest rate, query latency, queue depth và error rate.
- Xác nhận backup/restore và người có quyền khôi phục.
- Đặt giới hạn thời gian và mức lỗi tối đa.
- Thống nhất người điều phối, người thực hiện, người quan sát và người có quyền dừng bài tập.
- Chuẩn bị lệnh rollback hoặc khôi phục kết nối.
- Kiểm tra alert và dashboard trước khi tạo lỗi.

Không dùng lệnh kill, xóa PVC, xóa index hoặc thay đổi firewall diện rộng khi chưa xác nhận đúng đích. Nếu công cụ fault injection không hỗ trợ giới hạn phạm vi rõ ràng, không chạy thử nghiệm đó.

## 5. Xây dựng baseline và dữ liệu đối chứng

Trước khi gây lỗi, gửi một tập trace mẫu gồm:

- Trace thành công qua một service.
- Trace có lỗi ở một downstream dependency.
- Trace có nhiều span và quan hệ cha-con.
- Trace từ ít nhất hai service nếu cần kiểm tra routing.

Ghi lại:

| Dữ liệu | Giá trị cần lưu |
|---|---|
| Trace ID | ID của từng trace test |
| Thời điểm gửi | UTC timestamp hoặc timezone thống nhất |
| Service/operation | Nguồn tạo span |
| Span count dự kiến | Số span được tạo |
| OTLP result | Response hoặc exporter result |
| Storage/query result | Có tìm thấy trace và span không |
| Queue baseline | Depth/lag trước thử nghiệm |
| Latency baseline | Ingest và query p50/p95 nếu có |

Đối chứng giúp phân biệt trace bị mất trong bài tập với trace vốn đã bị sampling hoặc không được instrument. Không dùng số lượng request từ ứng dụng làm số span kỳ vọng nếu mỗi request tạo nhiều span hoặc sampling được bật.

## 6. Kịch bản A: Storage backend unavailable

Mục tiêu: xác nhận Jaeger/Collector phản ứng khi storage không thể nhận write hoặc không thể phục vụ read.

### Chuẩn bị

1. Ghi nhận backend endpoint, health, write latency và disk/capacity.
2. Gửi trace test và xác nhận query được.
3. Xác định exporter retry policy và queue capacity.
4. Xác định storage có thể phục hồi bằng failover hay cần operator can thiệp.
5. Chọn phương pháp làm backend từ chối kết nối trong staging, có giới hạn thời gian.

### Tạo lỗi

Ngắt kết nối từ Jaeger exporter tới backend hoặc làm backend test chuyển sang trạng thái unavailable. Không xóa dữ liệu, volume hay schema. Giữ nguyên đường Query nếu muốn kiểm tra riêng write path; nếu backend dùng chung cho read/write, ghi nhận rằng cả hai chức năng cùng bị ảnh hưởng.

### Quan sát

- Exporter send failures và retry có tăng không?
- Queue depth có tăng và có chạm giới hạn không?
- OTLP client nhận lỗi ngay hay Collector đã xác nhận enqueue?
- Receiver có bắt đầu refuse spans khi queue đầy không?
- Query service còn đọc được trace cũ không?
- Memory/disk có tăng bất thường khi backlog tích lũy không?

### Phục hồi

1. Khôi phục backend hoặc endpoint kết nối.
2. Xác nhận backend health và write readiness.
3. Theo dõi exporter retry giảm và queue bắt đầu drain.
4. Gửi một trace mới để xác nhận ingestion.
5. Query các trace được gửi trước, trong và sau sự cố.
6. Đối chiếu span count và duplicate.

Không tăng queue hoặc retry duration vô hạn để che lỗi backend. Nếu backend phục hồi chậm hơn outage budget, cần quyết định có giảm ingest, chuyển sang buffer khác hay chấp nhận một phần telemetry bị từ chối.

## 7. Kịch bản B: Mất kết nối mạng giữa Collector và storage

Mục tiêu: phân biệt backend thực sự down với đường mạng tới backend bị lỗi.

Các tình huống có thể mô phỏng trong staging:

- DNS không phân giải được hostname backend.
- Network policy chặn egress từ namespace Collector.
- Firewall hoặc security group từ chối port.
- Packet loss hoặc latency tăng.
- Connection reset hoặc idle connection bị đóng.

Chỉ áp dụng network fault cho workload/namespace thử nghiệm. Không chặn cả node hoặc subnet dùng chung.

### Quan sát

- DNS resolution có thất bại không?
- TCP connect có timeout hoặc refused không?
- TLS handshake và certificate validation có lỗi không?
- Exporter báo lỗi connection hay authentication?
- Retry có tạo connection storm không?
- Queue tăng nhanh đến mức nào?
- Query path có bị ảnh hưởng cùng lúc không?

### Phục hồi

Khôi phục DNS/network policy/route, sau đó kiểm tra connection mới được thiết lập. Không chỉ kiểm tra ping hoặc DNS; cần xác nhận exporter gửi thành công và trace test xuất hiện trong storage. Nếu connection pool giữ connection lỗi, kiểm tra exporter có reconnect theo retry policy hay cần restart có kiểm soát.

## 8. Kịch bản C: Query service mất kết nối storage

Mục tiêu: xác nhận ảnh hưởng tới người dùng khi ingestion có thể vẫn hoạt động nhưng truy vấn không đọc được dữ liệu.

Trong staging, ngắt riêng đường Query service tới storage nếu kiến trúc cho phép. Giữ đường exporter/write hoạt động để quan sát liệu trace mới có tiếp tục được ghi.

Kiểm tra:

- UI có tải được trang nhưng search/trace lookup thất bại không?
- Query API trả status nào?
- Query logs có lỗi connection, timeout hoặc auth không?
- Storage read latency có tăng không?
- Trace mới có được ghi trong thời gian Query outage không?
- Sau phục hồi, các trace gửi trong thời gian đó có truy vấn được không?

Đây là kịch bản quan trọng để chứng minh ingest và query là hai đường độc lập. Nếu Query service lỗi, không nên kết luận toàn bộ telemetry đã mất. Xác minh storage bằng một Query instance hoặc công cụ kiểm tra được phê duyệt sau khi kết nối phục hồi.

## 9. Kịch bản D: OTLP receiver hoặc ingress không sẵn sàng

Mục tiêu: kiểm tra ứng dụng phản ứng thế nào khi không thể gửi span tới Jaeger.

Các cách tạo lỗi trong môi trường test:

- Scale receiver test về 0 trong thời gian giới hạn.
- Chặn route từ một client test tới OTLP endpoint.
- Dùng endpoint test sai port để xác minh client timeout/error behavior.
- Làm TLS/authentication test thất bại có chủ đích.

Quan sát:

- SDK exporter retry hay drop batch?
- ForceFlush/Shutdown có báo lỗi không?
- Ứng dụng có tăng latency request do export đồng bộ không?
- Collector/Jaeger có nhận lại dữ liệu sau khi endpoint phục hồi không?
- Có duplicate do request cũ thành công nhưng response bị mất không?

Phục hồi bằng cách đưa receiver/route trở lại, kiểm tra exporter reconnect và gửi trace test mới. Nếu SDK đã drop batch khi retry hết hạn, trace đó không thể được khôi phục chỉ bằng việc receiver hoạt động lại.

## 10. Kịch bản E: Kafka broker hoặc consumer bị gián đoạn

Chỉ áp dụng nếu pipeline thực tế dùng Kafka. Kafka tạo ranh giới bất đồng bộ nên cần kiểm tra producer acknowledgement, consumer lag và storage write riêng.

### Producer/broker outage

- Ghi nhận producer error và broker health.
- Làm broker test unavailable hoặc từ chối produce.
- Quan sát exporter retry và queue.
- Khôi phục broker, xác nhận producer gửi lại record.

### Consumer outage

- Dừng consumer test hoặc giảm consumer capacity.
- Quan sát consumer lag, partition assignment và retention.
- Khôi phục consumer.
- Xác nhận record được đọc, ghi storage và offset commit theo semantics đã thiết kế.

Không coi producer acknowledgement là storage acknowledgement. Record đã được Kafka xác nhận vẫn có thể chưa được Jaeger consumer ghi vào storage. Kiểm tra cả offset lẫn trace query sau phục hồi.

## 11. Kịch bản F: Storage disk đầy hoặc gần hết dung lượng

Mục tiêu: kiểm tra cảnh báo capacity và hành vi khi backend không thể tiếp tục ghi.

Không làm đầy disk thật bằng cách ghi file tùy tiện trên node hoặc volume dùng chung. Dùng volume test có quota thấp hoặc môi trường mô phỏng lỗi write.

Quan sát:

- Disk usage và available bytes.
- Backend write errors.
- Compaction/WAL/journal behavior nếu có.
- Exporter retry và queue depth.
- Query trace cũ có còn hoạt động không.
- Retention cleanup có chạy đúng không.

Phục hồi bằng cách xử lý nguyên nhân theo backend: tăng volume nếu hỗ trợ, giải phóng dữ liệu bằng retention/API được hỗ trợ hoặc khôi phục capacity. Không xóa file dữ liệu nội bộ thủ công khi backend đang chạy. Sau khi dung lượng trở lại, xác nhận write và query bằng trace ID mới cùng trace cũ.

## 12. Kịch bản G: Pod restart, OOM hoặc node failure

Mục tiêu: hiểu buffer nào sống qua restart và buffer nào mất.

Phân biệt:

- Restart process trong cùng container.
- Container restart trong Pod.
- Pod bị thay thế trên node khác.
- Node mất hoàn toàn.
- Persistent volume detach/attach thất bại.

Các câu hỏi:

- Batch processor và in-memory exporter queue có mất không?
- Persistent queue có được mount lại và đọc tiếp không?
- PVC còn Bound và volume có attach được không?
- Local PV có node affinity khiến Pod Pending không?
- Kafka record chưa commit có được replay không?
- Query service có tiếp tục phục vụ sau khi Pod mới Ready không?

Không cố tình OOM kill hoặc xóa PVC trên môi trường có dữ liệu cần giữ. Mô phỏng bằng workload và volume test riêng, sau đó so sánh trace ID đã gửi trước và trong lúc restart.

## 13. Thiết kế ma trận diễn tập

Một ma trận cơ bản giúp nhóm lặp lại thử nghiệm:

| Kịch bản | Fault được tạo | Tín hiệu phát hiện | Bằng chứng phục hồi |
|---|---|---|---|
| Storage unavailable | Backend không nhận write | Exporter errors, queue tăng | Trace test mới được ghi và query |
| Network partition | Chặn kết nối exporter | Connection timeout/reset | Kết nối được thiết lập lại, backlog drain |
| Query outage | Query không đọc được storage | Query errors/latency | Trace cũ và mới truy vấn được |
| OTLP receiver outage | Client không tới receiver | SDK export failures | Exporter gửi lại hoặc ghi nhận drop |
| Kafka broker outage | Producer không produce | Produce errors | Record được ack và consumer xử lý |
| Kafka consumer outage | Consumer dừng | Lag tăng | Lag giảm, offset và storage đối soát |
| Disk pressure | Backend write bị từ chối | Disk usage/write errors | Capacity phục hồi, write thành công |
| Pod/node failure | Process hoặc node dừng | Restart, readiness, volume events | Pod Ready, trace đối chứng còn |

Mỗi kịch bản cần ghi rõ owner, người quan sát, thời gian fault, thời gian phục hồi, giới hạn tác động và điều kiện dừng.

## 14. Đo RTO và RPO cho tracing

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục chức năng. Với Jaeger, có thể cần hai RTO riêng:

- RTO ingest: thời gian để ứng dụng/Collector gửi trace thành công trở lại.
- RTO query: thời gian để người vận hành tìm và đọc trace trở lại.

RPO (Recovery Point Objective) là lượng dữ liệu có thể mất tính theo thời gian hoặc phạm vi dữ liệu. Với tracing, nên diễn đạt rõ:

- Số span/trace test được gửi nhưng không thể truy vấn sau phục hồi.
- Khoảng thời gian telemetry bị thiếu.
- Số record mất hoặc chưa xử lý trong queue.
- Có duplicate/replay hay không.

Ví dụ:

~~~text
Fault start:       10:00:00
Ingest restored:   10:04:00  -> ingest RTO = 4 minutes
Query restored:    10:07:00  -> query RTO = 7 minutes
Trace gap:         10:01-10:03
Lost test spans:   12 of 1,000
~~~

Các con số chỉ minh họa. RPO của trace không nên chỉ ghi “0” nếu chưa đối soát span test, queue và storage. Một request OTLP được xác nhận khi enqueue không chứng minh trace đã được lưu bền vững.

## 15. Backpressure, retry và queue trong lúc backend lỗi

Khi backend unavailable, exporter có thể retry và queue dữ liệu. Cần quan sát:

- Queue capacity và queue utilization.
- Tốc độ enqueue so với tốc độ drain.
- Retry count, retry duration và lỗi cuối cùng.
- Memory/disk của Collector.
- Backpressure hoặc refused spans ở receiver.
- Thời gian backlog được xử lý sau phục hồi.

Nếu tốc độ ingest là I span/giây và tốc độ export khi backend phục hồi là E span/giây, backlog chỉ giảm khi E lớn hơn I. Nếu E chỉ vừa bằng I, queue không bao giờ drain hết khi traffic tiếp tục. Trong thời gian drain, có thể cần tăng capacity có kiểm soát, scale backend hoặc giảm tải nguồn.

Không tăng retry vô hạn. Retry kéo dài có thể giữ dữ liệu quá lâu, tiêu thụ tài nguyên và che giấu permanent error như schema mismatch hoặc permission denied. Hết retry budget cần có alert và quy trình xử lý.

## 16. Phục hồi theo thứ tự

Một thứ tự phục hồi tổng quát:

1. Khôi phục network, DNS, TLS hoặc credential cần thiết.
2. Xác nhận storage/Kafka backend healthy và có capacity.
3. Khôi phục exporter/consumer và kiểm tra kết nối mới.
4. Theo dõi queue/lag bắt đầu drain.
5. Khôi phục receiver và route OTLP nếu đang gián đoạn.
6. Gửi trace test mới.
7. Khôi phục Query service và xác nhận đọc được storage.
8. Query các trace đã gửi trước, trong và sau sự cố.
9. Kiểm tra duplicate, missing spans và backlog.
10. Ghi lại RTO/RPO thực tế và cập nhật runbook.

Thứ tự cụ thể phụ thuộc topology. Nếu Query service lỗi nhưng storage và ingestion vẫn tốt, có thể phục hồi Query độc lập. Nếu backend dùng chung read/write, cần phục hồi backend trước rồi mới đánh giá cả hai luồng.

## 17. Kiểm chứng dữ liệu sau phục hồi

Đừng kết thúc diễn tập khi Pod đã Ready. Dùng trace test đã ghi trước đó:

- Trace trước sự cố có còn query được không?
- Trace gửi trong thời gian fault có được lưu không?
- Trace gửi sau phục hồi có xuất hiện trong thời gian mong đợi không?
- Số span có đủ so với tập test không?
- Parent-child relationships và timestamps còn hợp lý không?
- Có trace/span duplicate do retry hoặc replay không?
- Query service trả đúng service/resource attributes không?

Nếu có Kafka, đối chiếu record count, consumer offsets và storage result. Nếu dùng persistent queue, xác nhận backlog tồn tại qua restart và được drain. Nếu chỉ có in-memory buffer, ghi nhận phần dữ liệu mất là giới hạn đã biết.

Không dùng tìm kiếm theo service name duy nhất để chứng minh trace cụ thể còn tồn tại. Query bằng trace ID test và kiểm tra span count/attributes mong đợi.

## 18. Công cụ quan sát trong buổi diễn tập

Chuẩn bị các nguồn:

| Nguồn | Thông tin cần xem |
|---|---|
| Jaeger/Collector metrics | Accepted/refused spans, exporter failures, queue |
| Jaeger/Collector logs | Connection errors, retry, component shutdown |
| Storage metrics/logs | Availability, write/read latency, disk, rejected writes |
| Query metrics/logs | Request rate, latency, errors, timeouts |
| Kubernetes events | Pod restart, OOMKilled, scheduling, PVC attach |
| Network telemetry | DNS, connection, packet loss, TLS |
| Kafka metrics (nếu có) | Produce errors, lag, offsets, partition health |
| Synthetic trace | Trace ID, span count và kết quả query |

Tên metric cụ thể thay đổi theo Jaeger v2 distribution, Collector version và exporter. Xác minh metrics endpoint trước khi dùng dashboard hoặc alert trong bài tập. Không lấy một metric từ bản Collector khác rồi giả định có trong image hiện tại.

## 19. Runbook phản ứng sự cố

Khi nhận cảnh báo:

### Bước 1: Xác định phạm vi

- Ingest, query hay cả hai bị ảnh hưởng?
- Một service, một namespace hay toàn hệ thống?
- Trace cũ có truy vấn được không?
- Trace mới có được nhận không?

### Bước 2: Xác định tầng lỗi

- Kiểm tra receiver và OTLP endpoint.
- Kiểm tra processor drops và memory pressure.
- Kiểm tra exporter errors/retry/queue.
- Kiểm tra network, DNS, TLS và authentication.
- Kiểm tra storage/Kafka health.
- Kiểm tra Query service và ingress.

### Bước 3: Giảm tác động

- Tránh restart hàng loạt khi queue đang có dữ liệu.
- Không xóa PVC hoặc data directory.
- Giảm tải hoặc điều chỉnh concurrency theo runbook.
- Giữ lại logs/metrics cần cho điều tra.
- Thông báo phạm vi thiếu telemetry cho nhóm ứng dụng.

### Bước 4: Phục hồi và xác minh

- Khôi phục dependency bị lỗi.
- Theo dõi retry và queue drain.
- Gửi trace test mới.
- Query trace cũ và mới theo ID.
- Đối soát missing/duplicate spans.

### Bước 5: Đóng sự cố

- Ghi timeline và RTO/RPO.
- Ghi dữ liệu bị mất hoặc chưa xác định.
- Xác định nguyên nhân gốc và yếu tố góp phần.
- Tạo action item cho capacity, alert, retry hoặc architecture.

## 20. Điều kiện dừng diễn tập

Người điều phối phải dừng fault injection nếu:

- Tác động vượt phạm vi namespace/service đã phê duyệt.
- Ứng dụng ngoài phạm vi test bắt đầu bị ảnh hưởng.
- Dữ liệu production có nguy cơ mất hoặc hỏng.
- Queue, disk hoặc memory vượt ngưỡng an toàn.
- Backend không thể phục hồi theo phương án đã chuẩn bị.
- Alert hoặc quyền truy cập quản trị cần thiết không hoạt động.
- Không còn khả năng xác định chính xác đối tượng đang bị fault.

Dừng diễn tập không đồng nghĩa khôi phục đã hoàn tất. Sau khi ngừng fault, tiếp tục xác nhận network, backend, queue và trace test cho tới khi trạng thái an toàn được chứng minh.

## 21. Báo cáo sau diễn tập

Báo cáo cần có:

- Mục tiêu và phạm vi.
- Sơ đồ topology và failure domain được thử.
- Phiên bản Jaeger v2, Collector, storage và Kubernetes.
- Thời điểm bắt đầu/kết thúc fault.
- Alert nào phát hiện và độ trễ phát hiện.
- Tác động tới ingest, query và người dùng.
- Queue peak, lag peak và thời gian drain.
- RTO ingest, RTO query và RPO thực tế.
- Trace ID test cùng số span trước/sau.
- Missing spans, duplicate hoặc dữ liệu chưa xác định.
- Các bước phục hồi đã thực hiện.
- Điều gì hoạt động tốt, điều gì cần cải thiện.
- Owner và thời hạn cho action item.

Phân biệt sự kiện quan sát được với giả thuyết. Ví dụ “exporter send failures tăng sau khi DNS không phân giải được” là bằng chứng; “DNS là nguyên nhân duy nhất” cần được xác nhận bằng log và loại trừ lỗi khác.

## 22. Lịch diễn tập và mức độ trưởng thành

Không cần chạy mọi fault mỗi tuần. Xây lịch dựa trên mức độ quan trọng:

- Sau thay đổi storage backend hoặc exporter: diễn tập backend outage và restore.
- Sau thay đổi network policy/ingress: diễn tập connectivity failure.
- Sau thay đổi Kafka topology: diễn tập broker và consumer interruption.
- Sau thay đổi Kubernetes storage class hoặc StatefulSet: diễn tập reschedule/volume recovery.
- Định kỳ: kiểm tra runbook, synthetic trace và quyền truy cập khôi phục.

Bắt đầu với kịch bản đơn giản, phạm vi nhỏ và thời gian ngắn. Chỉ tăng độ phức tạp khi đội đã khôi phục ổn định và có bằng chứng dữ liệu. Mỗi lần diễn tập phải tạo action item có owner; không lặp lại một bài tập mà không xử lý các phát hiện từ lần trước.

## 23. Checklist trước khi diễn tập

- Topology Jaeger v2 và các failure domain đã được ghi nhận.
- Đã phân biệt ingestion path và query path.
- Phạm vi staging/canary và đối tượng fault được xác định chính xác.
- Có trace ID test cùng span count đối chứng.
- Baseline metrics/logs và dashboard sẵn sàng.
- Retry, queue, retention và acknowledgement semantics đã được hiểu.
- Backup/restore và người có quyền khôi phục đã sẵn sàng.
- Có thời gian tối đa, điều kiện dừng và rollback.
- Người điều phối và người quan sát được phân công.
- Fault injection chỉ ảnh hưởng phạm vi được duyệt.

## 24. Checklist sau phục hồi

- Backend, network và endpoint health đã ổn định.
- Receiver nhận OTLP thành công.
- Exporter retry giảm và queue/lag đang drain hoặc đã về baseline.
- Query service đọc được storage.
- Trace trước sự cố vẫn truy vấn được.
- Trace gửi trong thời gian fault được đối soát.
- Trace mới sau phục hồi xuất hiện.
- Missing/duplicate spans được ghi nhận.
- Ingest RTO, query RTO và RPO được tính.
- Alert đã trở về trạng thái bình thường.
- Runbook và action item được cập nhật.

## 25. Kết luận

Diễn tập backend outage và mất kết nối giúp xác định chính xác nơi trace bị chặn: ứng dụng, OTLP receiver, processor, exporter, network, Kafka, storage hay Query service. Ingestion và query là hai chức năng riêng; một chức năng có thể hỏng trong khi chức năng kia vẫn hoạt động. Vì vậy, cần dùng trace ID test, metrics từng tầng và kiểm tra storage/query sau phục hồi để kết luận dữ liệu có được giữ hay không.

Với Jaeger v2, hãy diễn tập trong phạm vi cô lập, đặt giới hạn tác động, đo RTO/RPO, quan sát retry/backpressure/queue và phục hồi theo thứ tự phù hợp topology. Chỉ kết thúc khi trace cũ, trace trong thời gian sự cố và trace mới đã được đối soát. Báo cáo sau diễn tập phải chuyển các phát hiện thành thay đổi cụ thể cho alert, capacity, backup, retry policy hoặc kiến trúc để lần sự cố thật có thể được xử lý nhanh và an toàn hơn.
