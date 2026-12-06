# Triển khai thử trên một phần dịch vụ và so sánh dữ liệu

Khi đưa OpenTelemetry vào một hệ thống đang chạy, bật instrumentation đồng loạt có thể làm thay đổi latency, CPU, memory, network, lượng telemetry và chi phí backend trên diện rộng. Canary rollout giới hạn thay đổi vào một nhóm instance hoặc một phần dịch vụ trước khi mở rộng. Nhóm này được so sánh với nhóm đối chứng trong cùng điều kiện tải để xác định liệu thay đổi có cải thiện khả năng quan sát mà vẫn giữ SLO và ngân sách vận hành hay không.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, cách triển khai cần xét cả Java/Spring Boot, OpenTelemetry SDK hoặc Java Agent, Collector và backend. Một canary thành công không chỉ có nghĩa exporter gửi được dữ liệu. Trace phải giữ đúng quan hệ giữa service, metrics phải có thể so sánh, logs phải có ngữ cảnh, và overhead phải nằm trong giới hạn đã thống nhất.

## 1. Mục tiêu của canary rollout

Canary trả lời ba nhóm câu hỏi:

- **Ứng dụng có an toàn không?** Latency, throughput, error rate, saturation và các SLO có thay đổi bất lợi không?
- **Telemetry có đúng và hữu ích không?** Span được tạo, context được truyền, logs có trace correlation, metrics có Resource nhất quán và Collector không drop dữ liệu không?
- **Chi phí có chấp nhận được không?** CPU, memory, network, queue, ingest volume và retention tăng bao nhiêu?

Không lấy riêng việc Collector nhận được OTLP làm tiêu chí thành công. Dữ liệu có thể đến Collector nhưng bị drop ở processor, exporter hoặc backend; hoặc có thể export thành công nhưng không có đủ span để chẩn đoán request xuyên dịch vụ.

## 2. Xác định chính xác thay đổi đang thử nghiệm

Trước khi chia cohort, xác định canary đang kiểm tra thay đổi nào:

| Thay đổi | Ví dụ | Biến cần giữ ổn định |
|---|---|---|
| Bật instrumentation lần đầu | Gắn OpenTelemetry Java Agent vào Spring Boot | Application artifact, JDK, workload |
| Nâng Java Agent | Agent version mới | Application artifact, SDK config, Collector |
| Nâng SDK | Thay OpenTelemetry SDK dependency | Application code và agent nếu không thuộc thử nghiệm |
| Đổi sampling | Điều chỉnh head sampler hoặc ratio | Instrumentation và workload |
| Đổi export path | Chuyển OTLP đến Collector gateway | Agent/SDK và sampling |
| Đổi Collector | Nâng Collector hoặc processor | Application và telemetry generation |
| Bật thêm signal | Thêm logs hoặc metrics exporter | Các signal còn lại và request mix |

Mỗi đợt nên có một giả thuyết chính. Nếu cùng lúc nâng Java Agent, thay sampling, đổi Collector và sửa application code, kết quả không cho biết yếu tố nào tạo ra chênh lệch.

Nếu mục tiêu là đo overhead của instrumentation, giữ cùng application artifact và JVM settings ở cả control lẫn canary. Nếu cần phát hành application version mới cùng lúc, phải ghi nhận đó là biến thay đổi riêng và không quy toàn bộ kết quả cho OpenTelemetry.

## 3. Chọn dịch vụ và cohort canary

Chọn một dịch vụ có traffic đại diện, có owner theo dõi và có thể rollback nhanh. Tránh bắt đầu bằng service có blast radius lớn, critical path không có dự phòng hoặc phụ thuộc quá nhiều vào hệ thống chưa có dashboard.

Có thể tạo cohort theo hai cách:

- **Một phần instance của cùng service:** một số replica chạy cấu hình instrumentation mới, phần còn lại giữ cấu hình hiện tại.
- **Một deployment canary riêng:** tạo workload canary cùng logical service và điều phối một phần traffic đến deployment đó.

Cohort phải đủ lớn để thu thập dữ liệu có ý nghĩa nhưng đủ nhỏ để giới hạn rủi ro. Với traffic thấp, một replica canary có thể chưa đủ request để so sánh p95/p99 đáng tin cậy; cần tăng thời gian quan sát hoặc dùng load test bổ sung.

## 4. Thiết kế control và canary

Một thiết kế đơn giản có hai nhóm chạy đồng thời:

~~~mermaid
flowchart TD
    U["Incoming requests"] --> R["Traffic router"]
    R --> C["Control cohort"]
    R --> K["Canary cohort"]
    C --> M1["Application metrics + telemetry"]
    K --> M2["Application metrics + telemetry"]
    M1 --> D["Comparison dashboard"]
    M2 --> D
    D --> G["Go / Hold / Rollback"]
~~~

Control tiếp tục dùng cấu hình đã biết ổn định. Canary nhận cấu hình OpenTelemetry mới. Hai nhóm cần dùng cùng application build, cùng loại node/container resource và cùng downstream dependencies nếu mục tiêu là cô lập tác động của instrumentation.

Nếu traffic được chia theo replica, kiểm tra load balancer có phân phối đều không. Session affinity, routing rule, cache locality và khác biệt về node có thể làm hai cohort nhận workload khác nhau.

## 5. Tăng tỷ lệ canary theo từng giai đoạn

Không mở rộng ngay lên toàn bộ dịch vụ. Có thể dùng các bước như sau:

| Giai đoạn | Phạm vi minh họa | Mục tiêu |
|---|---:|---|
| Smoke | 1 instance hoặc traffic nội bộ | Xác nhận startup, export và dashboard |
| Canary nhỏ | 1–5% traffic | Phát hiện lỗi rõ ràng với blast radius thấp |
| Canary vừa | 10–25% traffic | Đánh giá latency, resource và telemetry quality |
| Canary lớn | 50% traffic | So sánh hai nhóm với lượng mẫu gần nhau |
| Full rollout | 100% | Hoàn tất triển khai sau khi đạt guardrails |

Các tỷ lệ trên là ví dụ, không phải chuẩn bắt buộc. Quy mô thực tế phụ thuộc số replica, request volume, khả năng phân luồng và độ nhạy của dịch vụ.

Mỗi bước cần có thời gian quan sát đủ để bao phủ traffic pattern phù hợp, bao gồm giờ cao điểm nếu thay đổi ảnh hưởng đến throughput hoặc queue. Chỉ tăng giai đoạn khi các tiêu chí đã định trước đều đạt.

## 6. Gắn nhãn cohort để so sánh

Các telemetry record cần cho biết chúng đến từ control hay canary. Dùng Resource attribute có số giá trị nhỏ và ổn định, ví dụ:

~~~text
service.name=orders-service
service.version=2026.12.05
deployment.environment.name=production
service.instance.id=orders-7c8f9d6b7-x2k4m
rollout.cohort=canary
instrumentation.agent.version=2.x
~~~

Trong đó:

- service.name giữ nguyên cho cùng logical service.
- service.version mô tả phiên bản ứng dụng, không dùng để thay thế phiên bản Java Agent.
- service.instance.id phân biệt từng instance.
- deployment.environment.name xác định môi trường.
- rollout.cohort là custom Resource attribute để phân biệt control/canary.
- instrumentation.agent.version là custom attribute nếu cần phân tích theo phiên bản agent.

Không thay service.name thành orders-service-canary nếu canary vẫn là cùng logical service; việc đổi tên có thể làm dashboard và service graph hiểu thành hai service khác nhau. Nếu triển khai một service logic hoàn toàn riêng, hãy dùng service.name riêng theo mô hình kiến trúc.

Không đưa request ID, user ID hoặc trace ID vào Resource attribute. Resource được gắn với nhiều telemetry record; chỉ dùng các thuộc tính nhận diện workload và cohort có cardinality giới hạn.

## 7. Ví dụ cấu hình Resource cho canary

Với Java Agent, có thể cấu hình Resource attribute bằng biến môi trường theo hỗ trợ của phiên bản:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=production,rollout.cohort=canary,instrumentation.agent.version=2.x
~~~

Ở control, giữ cùng service identity và đặt cohort tương ứng:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=production,rollout.cohort=control,instrumentation.agent.version=1.x
~~~

Các custom attribute cần thống nhất tên, kiểu và cách viết ở mọi replica. Tránh đặt giá trị ngẫu nhiên hoặc thay đổi theo request. Xác minh Resource thực tế trong span/metric/log trước khi bắt đầu so sánh.

Nếu cấu hình bằng SDK code thay vì Java Agent, thiết lập Resource tại SDK/provider theo API và version đang dùng. Không tạo hai Resource schema khác nhau giữa control và canary ngoài những thuộc tính cần phân nhóm.

## 8. Giữ nguyên service identity và phân biệt agent version

Khi thử nghiệm agent upgrade, application artifact có thể không đổi. Khi đó service.version nên tiếp tục phản ánh application release; agent version cần được ghi riêng để so sánh.

Nếu gán agent version vào service.version, dashboard có thể hiểu đây là hai bản phát hành ứng dụng khác nhau dù code nghiệp vụ giống nhau. Điều đó gây nhầm khi đối chiếu release, error rate và ownership.

Đối với custom Resource attribute như instrumentation.agent.version, ghi rõ đây là convention nội bộ của module. Nếu tổ chức đã có schema attribute chuẩn, dùng đúng schema đó để tránh nhiều tên tương đương.

## 9. Bảo đảm trace propagation giữa control và canary

Một request có thể đi qua nhiều service, trong đó một số instance thuộc canary và số khác thuộc control. W3C Trace Context cần tiếp tục được inject/extract qua HTTP hoặc messaging boundary để các span có cùng Trace ID và quan hệ parent-child đúng.

Các điểm cần kiểm tra:

- Outbound instrumentation inject traceparent.
- Inbound instrumentation extract traceparent.
- Parent-based sampling không tạo quyết định trái ngược với parent đã sampled.
- Resource của mỗi span phản ánh đúng service và cohort tạo span đó.
- Span từ service chưa được instrument có thể không xuất hiện, dù request vẫn đi qua service đó.

Nếu chỉ instrument một service trong chuỗi, trace có thể có khoảng trống. Không kết luận propagation hỏng chỉ vì thiếu span ở downstream chưa bật instrumentation. Ghi rõ phạm vi instrumented services trong báo cáo canary.

## 10. Giữ sampling có thể so sánh

Control và canary cần sampling policy tương đương nếu muốn so sánh lượng trace và telemetry volume. Nếu control sample 10% nhưng canary sample 100%, số span ở canary tăng mạnh không nhất thiết do instrumentation tạo nhiều span hơn; đó có thể chỉ là khác biệt sampling.

Ghi lại:

- Sampler type và ratio.
- Parent-based behavior.
- Quyết định sampling tại từng service.
- Tail sampling policy ở Collector nếu có.
- Số request sampled và unsampled nếu đo được.
- Tỷ lệ trace hoàn chỉnh trong cohort.

Head sampling tại SDK có thể giảm lượng span được export từ sớm. Tail sampling tại Collector cần nhận span để quyết định giữ trace; vì vậy nó giảm ingest backend nhưng không loại bỏ toàn bộ network và Collector processing cost.

Không thay sampling trong cùng đợt thử nghiệm agent upgrade nếu mục tiêu là so sánh agent. Nếu sampling cũng là mục tiêu thử nghiệm, hãy tạo một cohort/phase riêng.

## 11. Kiểm tra trace completeness và context quality

Ngoài số lượng span, cần xác minh quan hệ của chúng:

- Trace ID giữ nguyên qua các hop được instrument.
- Parent Span ID trỏ đến span upstream hợp lệ.
- Span kind phù hợp với vai trò SERVER, CLIENT, PRODUCER hoặc CONSUMER.
- Span status và exception event phản ánh lỗi thực tế.
- Resource attribute đúng service/cohort.
- Không tạo duplicate span do hai instrumentation cùng instrument một thư viện.
- Không thiếu span do instrumentation bị tắt hoặc không tương thích.

Có thể chọn một tập request thử nghiệm có correlation ID nghiệp vụ để đối chiếu log, trace và kết quả request. Không dùng correlation ID đó làm metric label có cardinality cao.

## 12. So sánh application SLO

SLO của ứng dụng phải là tiêu chí chính để bảo vệ người dùng. Theo dõi cùng định nghĩa ở control và canary:

| Nhóm | Chỉ số |
|---|---|
| Latency | p50, p95, p99 theo route hoặc operation |
| Reliability | Error rate, timeout rate, retry rate |
| Throughput | Request/second và completed operations |
| Saturation | CPU, memory, thread pool, connection pool |
| JVM | Heap, allocation rate, GC pause và CPU time |
| Dependency | Database latency, downstream HTTP latency |
| Availability | Health check, restart, crash và OOM |

Dùng metrics từ application hoặc load balancer làm nguồn SLO chính. Trace sampling có thể khiến phân phối latency trong trace backend không đại diện toàn bộ traffic; không dùng riêng sampled spans để tính SLO nếu không hiệu chỉnh phương pháp.

## 13. So sánh telemetry quality

Một canary có thể không ảnh hưởng SLO nhưng vẫn không đạt mục tiêu nếu dữ liệu thiếu hoặc sai. Theo dõi:

- Span/request trên cùng loại request và cùng sampling ratio.
- Tỷ lệ span có trace context hợp lệ.
- Tỷ lệ log có trace_id/span_id khi đang ở trong active span.
- Tỷ lệ metric có service.name và environment đúng.
- Collector received, refused, dropped và exporter failure.
- Queue utilization, retry duration và batch export latency.
- Duplicate spans hoặc duplicate log records.
- Tỷ lệ trace có đủ các service đã instrument trong luồng thử nghiệm.

Đếm span/request cần xét sampling. Nếu chỉ đếm span đã export, hãy chuẩn hóa theo tỷ lệ sampled request và request volume của cohort. Nếu không biết số request được sample, ghi rõ giới hạn so sánh.

## 14. So sánh tài nguyên và chi phí

Đo chi phí ở cả ứng dụng, Collector và backend:

| Lớp | Chỉ số |
|---|---|
| JVM | CPU/request, heap, allocation, GC, thread |
| Network | Bytes/request, OTLP bytes/second, số batch |
| Collector | CPU, memory, queue, retry, dropped data |
| Backend | Ingest GB/day, active metric series, index/storage, retention |
| Vận hành | Số replica, dung lượng volume, log volume, alert noise |

Chuẩn hóa theo request hoặc operation hoàn tất để tránh nhầm tăng traffic với tăng overhead. Ví dụ CPU time/request có thể được tính bằng process CPU seconds chia cho completed requests.

Ước lượng ingest theo ngày:

~~~text
ingest_per_day = average_ingest_bytes_per_second x 86,400
~~~

Đây là ước lượng sơ bộ; chi phí thực tế còn phụ thuộc compression, indexing, replication, cardinality và retention policy của backend.

## 15. So sánh đồng thời và difference-in-differences

Nếu canary và control chạy đồng thời, có thể so sánh trực tiếp trong cùng cửa sổ thời gian. Nếu traffic hoặc node condition khác nhau, ghi nhận biến gây nhiễu.

Khi có số liệu trước và sau ở cả hai nhóm, difference-in-differences giúp ước lượng thay đổi gắn với canary:

~~~text
estimated_effect =
    (canary_after - canary_before)
    - (control_after - control_before)
~~~

Ví dụ với CPU/request:

| Nhóm | Trước | Sau |
|---|---:|---:|
| Control | 2,0 ms | 2,1 ms |
| Canary | 2,0 ms | 2,3 ms |

Hiệu ứng ước lượng là (2,3 - 2,0) - (2,1 - 2,0) = 0,2 ms CPU/request. Phần tăng 0,1 ms ở control có thể phản ánh biến động chung; phần chênh lệch thêm ở canary là ước lượng liên quan đến thay đổi thử nghiệm nếu các giả định so sánh hợp lý.

Difference-in-differences không tự loại bỏ mọi sai lệch. Hai nhóm cần có xu hướng trước thử nghiệm tương đối tương đồng và không có thay đổi riêng chỉ tác động một nhóm.

## 16. Chọn cửa sổ thời gian so sánh

Cửa sổ đo phải bao phủ đủ request để thống kê có ý nghĩa và tránh gộp các giai đoạn vận hành khác nhau.

Ghi rõ:

- Thời điểm bắt đầu/kết thúc rollout.
- Thời gian warm-up sau khi JVM hoặc Pod khởi động.
- Thời gian loại bỏ dữ liệu startup nếu có lý do.
- Cửa sổ steady-state.
- Peak window và off-peak window.
- Thời điểm deploy, autoscaling, backend maintenance hoặc incident.
- Số request và số instance trong mỗi cohort.

Không so sánh canary vào giờ cao điểm với control vào giờ thấp điểm. Nếu không thể chạy đồng thời, luân phiên cohort hoặc dùng nhiều lần thử ở các khung thời gian tương đương.

## 17. Dashboard cho canary

Dashboard cần cho phép lọc control/canary và xem cùng một nhóm chỉ số.

Một dashboard có thể có các khu vực:

1. **Rollout status:** số replica, tỷ lệ traffic, agent/SDK version và thời điểm rollout.
2. **Application SLO:** latency percentiles, error rate, throughput và saturation.
3. **JVM:** CPU/request, heap, allocation, GC và thread count.
4. **Telemetry quality:** span/request, trace completeness, log correlation và Resource consistency.
5. **Collector:** received/refused/dropped, queue utilization, retry và exporter latency.
6. **Backend cost:** ingest rate, metric cardinality, storage growth và retention.
7. **Alerts:** ngưỡng guardrail, số lần vi phạm và trạng thái xử lý.

Mọi panel cần dùng cùng cohort filter và cùng time range. Ghi rõ đơn vị, aggregation, sampling ratio và nguồn dữ liệu để người đọc không so sánh hai metric có semantics khác nhau.

## 18. Đặt guardrail trước khi rollout

Guardrail là điều kiện quyết định tiếp tục, giữ nguyên hoặc rollback. Đặt ngưỡng trước khi nhìn kết quả để tránh thay đổi tiêu chí nhằm hợp thức hóa rollout.

Ví dụ các loại guardrail:

- p95/p99 latency không vượt ngân sách SLO đã định.
- Error rate và timeout không tăng quá ngưỡng cho phép.
- CPU/request và memory không làm workload chạm resource limit.
- GC pause không tăng đến mức ảnh hưởng tail latency.
- Collector queue không tăng liên tục hoặc tiến gần capacity.
- Dropped telemetry và exporter failures nằm trong giới hạn.
- Ingest volume và storage growth không vượt ngân sách.
- Trace propagation và Resource attributes đạt tiêu chí chất lượng.

Không có một con số phần trăm đúng cho mọi service. Dùng SLO, error budget, baseline variance, capacity và ngân sách của tổ chức để đặt threshold. Với metric có biến động lớn, cần kết hợp ngưỡng tuyệt đối, mức tăng tương đối và thời gian vi phạm liên tục.

## 19. Quyết định Go, Hold hoặc Rollback

| Quyết định | Điều kiện điển hình | Hành động |
|---|---|---|
| Go | SLO ổn định, telemetry quality đạt, chi phí trong budget | Tăng tỷ lệ canary theo kế hoạch |
| Hold | Chưa đủ mẫu, dữ liệu thiếu, một chỉ số dao động chưa rõ nguyên nhân | Giữ tỷ lệ hiện tại và thu thập thêm |
| Rollback | SLO vi phạm, lỗi nghiêm trọng, queue/drop tăng hoặc credential/export hỏng | Trả về cấu hình đã biết ổn định |

Không tăng rollout chỉ vì không có alert. Cần xác nhận dashboard có dữ liệu đầy đủ và alert đang hoạt động. Nếu canary mất telemetry, sự vắng mặt của lỗi trên dashboard không phải bằng chứng an toàn.

## 20. Rollback Java Agent hoặc SDK

Rollback phải được chuẩn bị trước khi bật canary:

- Giữ artifact/image hoặc agent JAR phiên bản trước.
- Lưu cấu hình OTEL_* đã biết ổn định.
- Ghi lại JVM flags và cách gắn agent.
- Có cách rollout lại deployment control.
- Xác nhận SDK/agent có thể thay đổi độc lập với application artifact hay không.
- Có quy trình restart hoặc rolling update để loại bỏ process dùng cấu hình lỗi.
- Kiểm tra queue telemetry còn tồn đọng trước khi xóa Pod nếu cần bảo toàn dữ liệu.

Nếu Java Agent được mount từ image layer hoặc build artifact, rollback có thể yêu cầu đổi image. Nếu agent JAR được cung cấp qua volume, cần bảo đảm mỗi Pod dùng đúng version và checksum đã xác minh.

Không xóa telemetry queue persistent chỉ để hoàn tất rollback. Xác định dữ liệu nào còn cần gửi và cách xử lý queue trước khi thay Collector hoặc storage.

## 21. Rollback Collector và pipeline

Nếu thay đổi ở Collector, cần version hóa config cùng binary/image và giữ cấu hình trước đó.

Các bước rollback điển hình:

1. Ngừng tăng tỷ lệ application canary.
2. Khôi phục Collector config hoặc image đã biết ổn định.
3. Xác nhận receiver và exporter hoạt động.
4. Kiểm tra queue, retry và dropped telemetry.
5. Xác nhận OTLP traffic từ application tiếp tục được nhận.
6. Kiểm tra backend ingest và dashboard.
7. Chỉ sau khi pipeline ổn định mới tiếp tục rollout application.

Collector config mới có thể thay đổi processor order, routing, filtering hoặc Resource attributes. Rollback binary mà không rollback config tương ứng có thể không phục hồi hành vi cũ.

## 22. Lưu ý khi canary chỉ bao phủ một phần service graph

Distributed trace có thể đi qua nhiều service. Nếu chỉ bật instrumentation cho một phần service:

- Span ở service canary có thể có parent từ service control đã instrument.
- Downstream service chưa instrument sẽ không tạo span. Trace context chỉ tiếp tục qua service đó nếu HTTP/messaging forwarding giữ và chuyển tiếp traceparent hoặc có cơ chế propagation độc lập.
- Nếu downstream đã instrument, trace có thể chứa span của cả control và canary.
- Resource cohort phải gắn theo service instance tạo span, không gán một cohort toàn trace.
- Sampling decision cần nhất quán để không làm trace bị chia cắt ngoài dự kiến.

Không yêu cầu mọi span trong trace có cùng rollout.cohort. Một trace xuyên nhiều service có thể hợp lệ khi chứa nhiều cohort; phân tích theo Resource của từng span để biết service nào đang chạy canary.

## 23. Tránh sai lệch do metric cardinality

Cohort attribute nên có số giá trị nhỏ, ví dụ control và canary. Không tạo label theo Pod UID, request ID hoặc user ID nếu backend metric dùng chúng làm dimension tạo time series riêng.

service.instance.id có thể hữu ích ở Resource hoặc trace để nhận diện instance, nhưng cần cân nhắc cách backend chuyển Resource attribute thành metric label. Một số hệ thống có thể tạo cardinality cao nếu giữ instance ID trong metric dimensions.

Đối với dashboard so sánh, ưu tiên nhóm theo service.name, rollout.cohort, environment và route template có tập giá trị giới hạn. Dùng instance-level diagnostics ở nơi cần điều tra riêng.

## 24. Quản lý thay đổi và bằng chứng rollout

Mỗi đợt canary nên có change record gồm:

- Mục tiêu và giả thuyết.
- Service, owner và cohort được chọn.
- Application build, JDK, agent/SDK version.
- Collector version và pipeline config.
- Sampling, exporter, endpoint và Resource attributes.
- Tỷ lệ traffic theo từng giai đoạn.
- Thời gian warm-up và cửa sổ đo.
- Baseline/control/canary data.
- Guardrail và kết quả Go/Hold/Rollback.
- Sự cố, nguyên nhân và hành động khắc phục.
- Quyết định rollout tiếp theo và người phê duyệt.

Lưu cấu hình có thể tái lập cùng dashboard snapshot hoặc query định nghĩa. Không đưa token, private key hoặc dữ liệu nhạy cảm vào change record.

## 25. Ví dụ báo cáo so sánh

Bảng dưới đây dùng số giả định để minh họa cách trình bày. Các ngưỡng thực tế phải lấy từ SLO và baseline của service.

| Chỉ số | Control | Canary | Nhận xét |
|---|---:|---:|---|
| Traffic share | 95% | 5% | Cohort nhỏ |
| p95 latency | 82 ms | 84 ms | Chênh lệch nhỏ, cần xét variance |
| Error rate | 0,30% | 0,31% | Gần tương đương |
| CPU/request | 2,0 ms | 2,2 ms | Canary tăng 10% |
| Heap sau GC | 430 MB | 438 MB | Tăng nhẹ |
| OTLP bytes/request | 0 | 1,8 KB | Telemetry được export |
| Collector dropped | 0,01% | 0,01% | Không tăng |
| Span context valid | 99,8% | 99,7% | Cần điều tra phần thiếu nhỏ |

Trong ví dụ, SLO chưa cho thấy suy giảm rõ nhưng CPU/request tăng 10%. Nếu ngân sách CPU cho phép và số mẫu đủ, có thể giữ canary ở mức hiện tại để phân tích allocation và instrumentation. Không nên tự động mở rộng chỉ từ bảng này; cần xác nhận traffic mix, sampling và độ biến thiên.

## 26. Quy trình triển khai đề xuất

1. Xác định một thay đổi chính và giả thuyết đo lường.
2. Chọn service có owner, dashboard và rollback rõ ràng.
3. Ghi lại baseline và SLO trước rollout.
4. Tạo control/canary cohort với application artifact và workload tương đương.
5. Gắn Resource attribute cohort ổn định, không thay service identity.
6. Đồng bộ sampling, export protocol và telemetry schema.
7. Xác minh trace propagation, log correlation và Resource attributes.
8. Bắt đầu smoke test, sau đó tăng traffic từng giai đoạn.
9. Theo dõi application SLO, telemetry quality và cost guardrails.
10. Dùng cửa sổ thời gian và thống kê có thể so sánh.
11. Quyết định Go, Hold hoặc Rollback theo tiêu chí đã định.
12. Lưu bằng chứng và cập nhật change record.
13. Chỉ mở rộng toàn bộ dịch vụ sau khi cohort cuối đạt guardrails.

## 27. Checklist trước khi mở rộng toàn bộ dịch vụ

- [ ] Mục tiêu thử nghiệm và biến thay đổi đã được xác định.
- [ ] Control và canary dùng workload tương đương.
- [ ] Application build và JVM settings được giữ ổn định nếu đo riêng instrumentation.
- [ ] Cohort được nhận diện bằng Resource attribute ít cardinality.
- [ ] service.name và service.version phản ánh đúng logical service và app release.
- [ ] Agent/SDK version được ghi riêng khi cần.
- [ ] Sampling policy và trace propagation được xác minh.
- [ ] Trace completeness được đánh giá theo phạm vi service đã instrument.
- [ ] Application SLO được đo từ nguồn dữ liệu phù hợp.
- [ ] JVM, Collector và backend cost được theo dõi.
- [ ] Guardrail Go/Hold/Rollback được đặt trước.
- [ ] Dashboard có cùng cohort filter và time window.
- [ ] Rollback agent/SDK/Collector config đã được diễn tập.
- [ ] Change record có đủ cấu hình và bằng chứng.
- [ ] Không có credential hoặc dữ liệu nhạy cảm trong báo cáo.

## 28. Kết luận

Canary rollout giúp giới hạn rủi ro khi đưa hoặc nâng cấp OpenTelemetry instrumentation. Chia control và canary thành các cohort có thể nhận diện, giữ workload và các biến khác tương đương, rồi so sánh application SLO, telemetry quality và chi phí trên cùng cửa sổ thời gian. Resource attribute cohort cần ổn định và ít cardinality; service.name tiếp tục phản ánh logical service, còn agent version được ghi riêng.

Chỉ mở rộng khi trace propagation, dữ liệu logs/metrics/traces, Collector pipeline và backend ingest đều đạt yêu cầu. Đặt guardrail trước, tăng tỷ lệ từng bước và chuẩn bị rollback cho Java Agent/SDK lẫn Collector. Bằng chứng rollout phải cho biết thay đổi nào đã được thử, dữ liệu nào được so sánh, sai lệch nào còn tồn tại và vì sao quyết định Go/Hold/Rollback là hợp lý.
