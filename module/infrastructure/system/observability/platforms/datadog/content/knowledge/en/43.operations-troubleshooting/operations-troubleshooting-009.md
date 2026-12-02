# Đo overhead của Agent, SDK, profiler và pipeline

Overhead là phần tài nguyên hoặc thời gian tăng thêm khi bật một thành phần quan sát trong điều kiện đã xác định. Với Datadog, tác động có thể nằm trong ứng dụng do SDK và profiler, ngoài ứng dụng do Agent hoặc Worker, và trên đường truyền do buffer, mã hóa, nén, retry hay xử lý dữ liệu.

Không có một phần trăm overhead dùng đúng cho mọi hệ thống. Cùng một cấu hình có thể ít ảnh hưởng ở tải thấp nhưng làm p99 tăng mạnh khi CPU gần bão hòa. Một biểu đồ CPU thấp hơn cũng có thể xuất hiện vì pipeline đang bỏ dữ liệu.

Mục tiêu của phép đo là trả lời: cấu hình nào đáp ứng nhu cầu quan sát, dùng bao nhiêu tài nguyên ở mức tải nào, và ảnh hưởng tới chất lượng dịch vụ ra sao? Bài học trình bày cách thiết kế đối chứng, đo từng lớp và kiểm tra chất lượng dữ liệu cùng kết quả hiệu năng.

## 1. Định nghĩa overhead theo phạm vi

Trước khi đo, chọn câu hỏi cụ thể:

- Bật tracing SDK làm CPU và latency ứng dụng thay đổi thế nào?
- Bật thêm profiler trên cấu hình tracing hiện tại tạo chi phí tăng thêm bao nhiêu?
- Agent cần tài nguyên gì với tập check, logs và DogStatsD hiện tại?
- Một processor mới làm throughput và độ trễ pipeline đổi thế nào?
- Toàn bộ hệ thống quan sát cần thêm bao nhiêu CPU, bộ nhớ và mạng cho cùng tải nghiệp vụ?

Các câu hỏi này có baseline khác nhau. Chênh lệch khi bật profiler trên một ứng dụng đã bật tracing là tác động tăng thêm của cấu hình profiler đó. Nó không bằng toàn bộ chi phí của tracing cộng profiling.

Phân biệt hai góc nhìn:

| Góc nhìn | Đối tượng đo | Ví dụ |
| --- | --- | --- |
| Cục bộ | Một process, container hoặc component | CPU ứng dụng sau khi bật SDK |
| Toàn hệ thống | Ứng dụng và các thành phần quan sát liên quan | CPU ứng dụng, Agent và Worker trong cùng cửa sổ |

Không cộng bộ nhớ của JVM, container chứa JVM và node như ba khoản độc lập. Chúng có thể là các lớp bao nhau. CPU hoặc memory cần một ranh giới tính rõ để không đếm hai lần.

## 2. Lập sơ đồ thành phần và vị trí tài nguyên

Ví dụ kiến trúc:

```text
Ứng dụng + tracing SDK + profiler
  ├─ traces/profiles → Agent → Datadog
  ├─ custom metrics → DogStatsD → Agent hoặc ADP → Datadog
  └─ logs → Agent/collector → pipeline Worker → destination

Các check của Agent → endpoint hạ tầng/ứng dụng → metrics
```

Sơ đồ chỉ minh họa; không phải mọi hệ thống đều có tất cả thành phần.

Ghi cho mỗi thành phần:

- Process/container và host đang chạy.
- CPU/memory request, limit hoặc quota có hiệu lực.
- Phiên bản Agent, SDK, profiler, Worker và runtime.
- Tín hiệu xử lý, nhịp thu thập và số nguồn.
- Điểm buffer, disk persistence, retry và destination.
- Nguồn số liệu dùng để đo nó.

Agent Data Plane xử lý DogStatsD thay main Agent khi được bật; checks vẫn do main Agent xử lý. Tài nguyên DogStatsD có thể chuyển sang process/container ADP, nên cần xem toàn bộ nhóm thành phần liên quan. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/)

Nếu chỉ xem main Agent trước và sau khi đổi kiến trúc, kết quả có thể trông giảm dù công việc đã chuyển sang một process khác.

## 3. Chọn các đại lượng cần quan sát

| Nhóm | Đại lượng | Câu hỏi |
| --- | --- | --- |
| Dịch vụ | Throughput thực đạt, lỗi, timeout, p50/p95/p99 | Người dùng có bị ảnh hưởng không? |
| CPU | CPU time, core trung bình, throttling | Có thêm công việc hay bị giới hạn CPU? |
| Bộ nhớ | RSS/working set, heap, native memory, peak | Dùng thêm bao nhiêu, có tăng không dừng không? |
| Runtime | Allocation, GC, thread, lock | Tác động nằm ở đâu? |
| Mạng/I/O | Byte gửi nhận, packet, disk write | Có tăng chi phí truyền hoặc buffer không? |
| Pipeline | Accepted/sent, queue, retry, drop, lag | Có xử lý đủ và đúng thời gian không? |
| Chất lượng | Coverage, context, trường/tag cần thiết | Có còn trả lời được câu hỏi vận hành không? |

Ghi đơn vị và cách tổng hợp ngay cạnh mỗi số. “CPU 20%” thiếu mẫu số; “memory 500 MB” chưa biết là heap, RSS, working set hay limit.

Với latency, giữ cả phân bố và số request của từng lượt. Không lấy average p99 của các instance rồi gọi là p99 toàn hệ thống. Nếu không có dữ liệu/histogram để gộp đúng, báo p99 theo instance hoặc theo lượt đo.

## 4. Chuẩn hóa CPU theo core và công việc

Với CPU time tích lũy của một process:

```text
CPU_seconds = CPU_time_end - CPU_time_start
Elapsed_seconds = thời gian thực đã trôi qua
Average_cores = CPU_seconds / Elapsed_seconds
Percent_of_one_core = 100 × Average_cores
Percent_of_allocated_CPU = 100 × Average_cores / Allocated_cores
```

Ví dụ process dùng 30 CPU-seconds trong 10 giây thực:

```text
Average_cores = 30 / 10 = 3 core
Percent_of_one_core = 300%
Nếu quota là 4 core: 75% quota
```

Không coi CPU process lớn hơn 100% là lỗi nếu công cụ chuẩn hóa theo một core. Cũng không chia cho toàn bộ logical CPU của node khi container thực tế chỉ có quota nhỏ hơn.

Để so cùng công việc:

```text
CPU_ms_per_request =
  CPU_seconds × 1.000 / completed_requests
```

Giữ số request thất bại và lượng công việc được nhận ở cạnh kết quả. Một cấu hình từ chối sớm nhiều request có thể làm CPU/request thành công gây hiểu nhầm. Với batch hoặc job, chọn đơn vị nghiệp vụ phù hợp như CPU-ms/job hoàn tất và báo cả số job thử.

Nếu process restart trong cửa sổ, bộ đếm có thể reset hoặc PID bị tái sử dụng. Tách cửa sổ hoặc dùng nguồn metric xử lý vòng đời đúng; không lấy chênh lệch âm rồi coi là tiết kiệm CPU.

## 5. Phân biệt các loại bộ nhớ

| Đại lượng | Ý nghĩa khi đo |
| --- | --- |
| Heap sử dụng | Phần đối tượng runtime đang quản lý theo cách đo cụ thể |
| Allocation rate | Tốc độ tạo đối tượng; không phải lượng đang sống |
| RSS/working set | Trang bộ nhớ process đang resident theo ngữ nghĩa hệ điều hành |
| Native/off-heap | Bộ nhớ ngoài heap cần điều tra bằng công cụ phù hợp |
| Container memory | Phạm vi cgroup/container theo nguồn đo |
| Limit | Giới hạn cấu hình, không phải lượng đã dùng |

Profiler, SDK, queue, compression và runtime có thể ảnh hưởng các phần khác nhau. Heap ổn nhưng RSS tăng chưa đủ để kết luận memory leak; cần xem native allocation, cache, buffer, thread và vòng đời.

Đo ba giai đoạn:

1. Khởi động và nạp instrumentation.
2. Ổn định sau warm-up.
3. Chạy đủ lâu và hồi phục sau burst.

Một bước tăng rồi đạt plateau khác với tăng đều không trở lại sau nhiều chu kỳ tải. So cùng trạng thái warm-up và GC; không dùng một snapshot ngay sau restart đối chiếu với process đã chạy nhiều giờ.

Không ép GC ở riêng một nhánh rồi gọi đó là so sánh công bằng. Nếu cần một phép đo chẩn đoán đặc biệt, ghi rõ nó khác phép đo vận hành thông thường.

## 6. Tạo baseline có thể lặp lại

Baseline cần giữ nguyên:

- Bản ứng dụng, runtime, cấu hình nghiệp vụ và dữ liệu đầu vào.
- Loại máy, CPU/memory quota và topology.
- Dependency, cache và trạng thái dữ liệu có ảnh hưởng.
- Load generator, tần suất, concurrency và phân bố request.
- Công cụ đo ngoài biến đang thử.
- Thời gian warm-up và cửa sổ ghi kết quả.

Trong lab, baseline “SDK tắt” có thể vẫn giữ Agent cho các phép đo chung, miễn cấu hình đó được ghi rõ. Không gọi đây là baseline không có toàn bộ observability.

Khi đo tác động Agent lên node, cần nguồn quan sát độc lập và ứng dụng/tải tương đương. Nếu tắt thành phần đang thu số liệu rồi nhìn dữ liệu biến mất, không có cơ sở kết luận tài nguyên giảm.

Ở production, chỉ thử trên phạm vi được tổ chức chấp nhận, có canary, điều kiện dừng và khả năng khôi phục. Không tắt đồng loạt giám sát để tạo baseline cho bài đo.

## 7. Thiết kế các biến thể theo câu hỏi

Ví dụ ma trận khả thi trong một môi trường lab:

| Biến thể | Tracing SDK | Profiler | Mục đích |
| --- | --- | --- | --- |
| A | Tắt | Tắt | Baseline ứng dụng cho phép thử |
| B | Bật cấu hình dự kiến | Tắt | Đo tác động thêm tracing |
| C | Như B | Bật tập profile dự kiến | Đo tác động thêm profiler trên B |
| D | Như C | Như C | Thử đúng một thay đổi pipeline |

Giữ các thành phần khác như Agent và nguồn đo chung theo thiết kế; ghi rõ Agent nhận thêm dữ liệu ở B/C. Chênh lệch tài nguyên ngoài ứng dụng cũng là một kết quả cần báo.

Không phải profiler nào cũng độc lập với SDK hoặc mọi tổ hợp đều được hỗ trợ. Chỉ dùng những biến thể hợp lệ trong runtime thực tế.

B trừ A giúp đo chênh lệch giữa hai cấu hình đã định. C trừ B đo chi phí tăng thêm khi bật profiler trong điều kiện B. C trừ A là chênh lệch tổng của cấu hình C so baseline, không phải phép cộng các phần trăm tùy ý.

Với pipeline, dùng cùng tập dữ liệu vào và destination có hành vi tương đương. Đổi processor đồng thời đổi payload, sampling và destination sẽ không cô lập được tác động processor.

## 8. Giảm sai lệch do thứ tự và môi trường

Chạy A một lần rồi B một lần có thể nhầm tác động instrumentation với JIT, cache, autoscaling hoặc noisy neighbor.

Một lịch minh họa:

```text
Warm-up A → đo A
Warm-up B → đo B
Warm-up B → đo B
Warm-up A → đo A
```

Có thể đảo hoặc phân bổ thứ tự qua nhiều lượt phù hợp. Điều cần giữ là cùng quy trình và có khả năng nhận ra độ biến thiên tự nhiên.

Tách kết quả startup khỏi steady state. Ghi các sự kiện deploy, GC lớn, scale, dependency chậm hoặc load generator quá tải. Đừng xóa điểm xấu mà không nêu lý do.

Nếu biến thiên giữa các lượt lớn hơn chênh lệch cần đo, báo kết quả chưa đủ phân biệt và cải thiện thiết kế. Không kết luận overhead 0% chỉ vì không nhìn thấy khác biệt trên biểu đồ đã làm trơn.

Lặp lại đủ cho câu hỏi và mức nhiễu; không cần mở rộng vô hạn sau khi đã có bằng chứng phù hợp. Một lần nâng phiên bản hoặc đổi cấu hình quan trọng tạo lý do đo lại.

## 9. Đo tại tải tương đương và tại giới hạn năng lực

Hai phép thử trả lời hai câu hỏi:

| Phép thử | Giữ gì cố định? | Cho biết |
| --- | --- | --- |
| Cùng tải đầu vào hợp lý | Tốc độ và mix công việc | Chi phí, latency tại tải vận hành |
| Tìm mức tải bền vững | Tiêu chí latency/lỗi và thời gian ổn định | Năng lực đáp ứng còn lại |

Ở cùng offered load, báo actual throughput, lỗi, timeout và queue. Nếu cấu hình B chỉ xử lý ít request hơn, không diễn giải CPU thấp là nhẹ hơn.

Load generator phải đủ sức phát và đo. Với mô hình chỉ gửi request tiếp theo sau khi request trước xong, hệ thống chậm có thể tự làm giảm tốc độ phát. Cần biết mô hình tải để đọc kết quả.

Tăng tải theo bước trong môi trường thử, chờ ổn định và xác định điểm queue/latency bắt đầu tăng không bền. Gần bão hòa, một phần CPU tăng nhỏ có thể làm tail latency tăng lớn. Không ngoại suy phần trăm đo ở tải thấp sang mức đỉnh.

Ghi mức tải cực đại chỉ khi tiêu chí chất lượng dịch vụ và dữ liệu quan sát vẫn đạt.

## 10. Thu bằng chứng từ Agent

Agent status cho biết check instances, sample, thời gian chạy và các chỉ báo gửi; nó hỗ trợ tìm thành phần đang tạo công việc. Đây không phải phép đo thay thế cho CPU và memory của process/container. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Datadog liệt kê nhiều metric/check instances, lượng logs hoặc DogStatsD lớn, theo dõi nhiều processes và runtime là các nguồn có thể làm Agent dùng nhiều CPU/memory. Phạm vi collection và interval là các điểm cần xem xét khi tối ưu. [High CPU or Memory Consumption](https://docs.datadoghq.com/agent/troubleshooting/high_memory_usage/)

Bảng đo Agent nên gồm:

```text
Phiên bản và feature đang bật
Process/container thuộc Agent và các thành phần đi kèm
Số check instances, nhịp chạy, thời gian thực thi
Metric samples/giây và số context cần xử lý
Logs events/giây, bytes/giây và kích thước event
DogStatsD packets/giây, parse errors và drops
CPU core, memory, mạng/I/O
Forwarder queue, retry, lỗi và freshness đầu ra
```

Một node có Agent dùng nhiều hơn node khác có thể chỉ vì nhiều workload hoặc logs hơn. Chuẩn hóa theo tải đầu vào trước khi so.

Nếu một check nghi gây tăng, thử thu hẹp đúng check/instance trong môi trường đối chứng. Tăng interval có thể giảm công việc nhưng cũng giảm độ phân giải và kéo dài thời gian nhận ra biến động. Ghi tác động này vào kết quả.

## 11. Đo SDK bên trong ứng dụng

Giữ ứng dụng và mix request như nhau rồi đo:

- CPU process và CPU trên mỗi đơn vị công việc.
- Latency ở phía client, cùng lỗi và timeout.
- Allocation/GC, thread và native memory nếu phù hợp runtime.
- Số span/metric/event tạo trên mỗi request.
- Attribute/tag, kích thước payload và nhịp export.
- Lỗi writer, buffer hoặc drop.

Không mặc định giảm ingestion theo đúng tỷ lệ sẽ giảm tương ứng mọi chi phí tạo spans. Instrumentation, context propagation hoặc một phần xử lý vẫn có thể xảy ra trước điểm dữ liệu bị loại. Cần đo phần công việc thực sự còn chạy.

Datadog có nhiều cơ chế ingestion trong SDK/Agent, cùng ingestion reason để phân tích dữ liệu được gửi theo cơ chế nào. Xác minh cơ chế thực có hiệu lực khi so cấu hình sampling. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Nếu bật SDK làm CPU tăng, tìm các vùng liên quan: tạo span, serialization, tag enrichment, stack capture, custom instrumentation hoặc export. Flame graph có thể gợi ý nơi dùng CPU, nhưng chênh lệch tài nguyên và latency giữa các lượt vẫn cần nguồn đo đối chứng.

Tránh đồng thời bật debug logs cho một nhánh mà không ghi lại. Công việc ghi debug có thể trở thành phần đáng kể của chênh lệch đo được.

## 12. Đo profiler như một cấu hình riêng

“Profiler bật” còn thiếu thông tin. Ghi runtime, phiên bản, engine, các profile types, tần suất/cấu hình được hỗ trợ và chu kỳ thu/upload.

Profile types khác nhau có ý nghĩa khác nhau; CPU time khác wall time, còn allocations khác lượng bộ nhớ đang sống. Danh sách profile có sẵn phụ thuộc ngôn ngữ và phiên bản. [Profile Types](https://docs.datadoghq.com/profiler/profile_types/)

Với Java, engine có thể khác theo hệ điều hành và runtime; tài liệu troubleshooting hướng dẫn xem tăng CPU, memory hoặc latency cùng thông tin môi trường khi điều tra overhead. [Troubleshooting the Java Profiler](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/)

Quy trình đo:

1. Xác minh profiler thực sự hoạt động trong biến thể bật.
2. Ghi rõ tập profile thu được, không chỉ giá trị cờ cấu hình.
3. Chạy đủ nhiều chu kỳ thu và upload.
4. Đối chiếu process CPU, bộ nhớ, GC và latency.
5. Xem các đỉnh định kỳ có trùng thời điểm thu/upload không.
6. Thử một profile type hoặc cấu hình hẹp hơn nếu có giả thuyết cụ thể.
7. Kiểm tra thông tin chẩn đoán còn đủ cho nhu cầu.

Không dùng tỷ trọng frame của profiler trong chính profile làm bằng chứng duy nhất cho tổng overhead. Công cụ profiling có giới hạn bao phủ và cách lấy mẫu; một phần công việc native/kernel hoặc thành phần khác có thể không nằm trong góc nhìn đó.

Đừng chạy thêm một profiler nặng rồi quy toàn bộ chênh lệch cho profiler đang đánh giá. Công cụ chẩn đoán bổ sung là một biến thể cần ghi riêng.

## 13. Đo pipeline theo lưu lượng và độ phức tạp

Với pipeline logs hoặc telemetry, mô tả workload bằng nhiều hơn events/giây:

| Đặc điểm | Vì sao ảnh hưởng phép đo |
| --- | --- |
| Bytes/event và phân bố kích thước | Parsing, nén, mạng và buffer thay đổi |
| Format, độ sâu và số trường | Chi phí xử lý mỗi event khác nhau |
| Pattern/regex và nhánh processor | Có thể có đường xử lý tốn hơn |
| Cardinality và state | Dedupe/aggregate/enrichment có lượng trạng thái khác |
| Số destination | Có thể tăng lượng gửi và retry |
| Tốc độ/độ trễ destination | Ảnh hưởng queue và backpressure |
| Disk buffer | Thêm I/O và hành vi khi đầy |

Health/Workers của Observability Pipelines cho phép xem tài nguyên, traffic, lỗi và dữ liệu bị discard theo component. Dùng các góc nhìn này để nối tài nguyên Worker với luồng dữ liệu thực. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/)

Phép thử processor nên dùng tập dữ liệu đại diện: event nhỏ/lớn, mẫu thường/lỗi và các nhánh cần xử lý. Một tập JSON phẳng nhỏ có thể không đại diện workload có payload lớn hoặc parsing phức tạp.

Nếu processor chủ đích loại dữ liệu, báo lượng vào, lượng ra và phần bị loại. Cấu hình đó có thể tối ưu hợp lý, nhưng không phải so hai pipeline làm đúng cùng lượng công việc đầu ra.

## 14. Đọc metric pipeline theo đúng metadata

Các metric Observability Pipelines có thể giúp đo Worker:

| Metric minh họa | Mục đích |
| --- | --- |
| pipelines.cpu_usage_seconds_total | CPU time để tính core theo tốc độ phù hợp |
| pipelines.cpu_max_cores | Mức CPU được cấp |
| pipelines.resident_memory_used_bytes | RSS Worker |
| pipelines.component_discarded_events_total | Phân loại discard theo intentional tag |

CPU Worker gồm cả sources, destinations và công việc nền, nên không nên kỳ vọng tổng CPU được quy cho processors khớp mọi CPU Worker. Kiểm tra type/đơn vị và phiên bản hỗ trợ trước khi đặt query. [Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Không suy từ hậu tố _total rằng mọi metric đã vào Datadog đều cần derivative lần nữa. Đường nhập và type có thể đã chuyển đổi cách biểu diễn. Xác minh với một cửa sổ ngắn có lượng CPU hoặc event biết trước.

Đồng thời xem input/output, errors, queue, lag và thời gian hồi phục. Một Worker CPU thấp nhưng queue liên tục dài hơn có thể đang chờ destination hoặc bị giới hạn ở lớp khác.

## 15. Với OpenTelemetry Collector, đo cả sức khỏe vận chuyển

Collector có internal telemetry về CPU/memory, accepted/refused, processor input/output, exporter sent/failed và queue. Tên metric có thể khác theo phiên bản và exporter, vì vậy đối chiếu endpoint telemetry thực tế với tài liệu phiên bản đang chạy. [Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)

Tách các trạng thái:

```text
Dữ liệu được nhận
→ dữ liệu qua processor
→ dữ liệu được xếp hàng
→ gửi thành công
→ dữ liệu đủ mới tại đích
```

Queue tăng, refused hoặc enqueue failure là các tín hiệu cần kiểm tra cùng tài nguyên. Tăng số Collector không tự giải quyết destination đang chậm; topology stateful hoặc scraping còn cần phân phối công việc đúng. [Scaling the Collector](https://opentelemetry.io/docs/collector/scaling/)

Nếu thêm replicas khiến cùng endpoint bị scrape nhiều lần, số liệu CPU/replica có thể giảm nhưng tổng công việc tăng và dữ liệu bị trùng. Đo toàn nhóm Collector cùng độ bao phủ, không chỉ một replica.

Với sampling có trạng thái, không thay topology chỉ để đạt CPU thấp hơn rồi bỏ qua việc spans cùng trace có đi tới đúng nơi ra quyết định không.

## 16. Buffer và backpressure là một phần kết quả

Buffer có thể hấp thụ burst nhưng không tạo thêm năng lực xử lý bền vững. Nếu input luôn nhanh hơn output, queue sẽ tiếp tục tăng cho tới giới hạn hoặc nguồn bị chặn.

Observability Pipelines có buffer và lựa chọn hành vi khi destination buffer đầy như block/backpressure hoặc drop, tùy cấu hình. Đọc các lựa chọn này trước khi diễn giải “không lỗi” trên một Worker. [Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

Đo trong ba trạng thái:

1. Tải ổn định, queue không tăng liên tục.
2. Burst có độ dài và cường độ xác định.
3. Sau burst, thời gian xả queue về mức nền.

Ví dụ, CPU không tăng nhưng lag từ vài giây thành nhiều phút là đánh đổi về freshness. Nếu queue đầy và drop bắt đầu, throughput gửi có thể nhìn ổn định ở mức thấp hơn input; đây không phải pipeline nhẹ đi mà vẫn hoàn thành nhiệm vụ.

Báo cả bytes và events. Một buffer giới hạn theo bytes sẽ có sức chứa event khác nhau khi kích thước payload đổi.

## 17. Ví dụ đo CPU process bằng PowerShell

Có thể dùng nguồn hệ điều hành để đối chứng. Get-Process cung cấp thông tin process; các giá trị truy cập trực tiếp như working set dùng byte, khác cách định dạng cột hiển thị. [Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process)

Ví dụ dưới đây đo một process trên máy Windows lab. Thay PID bằng process đã xác minh; đây là code minh họa, không tự tìm hoặc thay đổi cấu hình process:

```powershell
$targetProcessId = 1234
$beforeProcess = Get-Process -Id $targetProcessId -ErrorAction Stop
$processStart = $beforeProcess.StartTime
$cpuBefore = $beforeProcess.TotalProcessorTime.TotalSeconds

$measureClock = [System.Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds 10

$afterProcess = Get-Process -Id $targetProcessId -ErrorAction Stop
$cpuAfter = $afterProcess.TotalProcessorTime.TotalSeconds
$measureClock.Stop()

if ($afterProcess.StartTime -ne $processStart) {
    throw 'Process changed during the measurement window.'
}

$cpuSeconds = $cpuAfter - $cpuBefore
$elapsedSeconds = $measureClock.Elapsed.TotalSeconds

if ($cpuSeconds -lt 0 -or $elapsedSeconds -le 0) {
    throw 'Invalid measurement window.'
}

[pscustomobject]@{
    ProcessId = $targetProcessId
    ElapsedSeconds = $elapsedSeconds
    CpuSeconds = $cpuSeconds
    AverageCores = $cpuSeconds / $elapsedSeconds
    WorkingSetMiBAtEnd = $afterProcess.WorkingSet64 / 1MB
}
```

WorkingSetMiBAtEnd chỉ là snapshot cuối, không phải peak hoặc trung bình. PowerShell 1MB trong phép tính này là hệ số MiB. Muốn đo steady state, cần chuỗi cửa sổ và nguồn memory phù hợp.

Mã đo có một độ trễ thao tác nhỏ; nó là ví dụ nguyên lý, không thay một harness hiệu năng đầy đủ. Với container, cần thêm quota và số liệu đúng cgroup; process Windows riêng không đại diện toàn pod hoặc node.

Nếu process biến mất hoặc không có quyền đọc, báo cửa sổ không hợp lệ. Không thay kết quả thiếu bằng zero.

## 18. Tính chênh lệch và trình bày mẫu số

Với cùng một đại lượng:

```text
Absolute_delta = Value_test - Value_baseline
Relative_delta_percent =
  100 × Absolute_delta / Value_baseline
```

Nếu baseline bằng không hoặc quá nhỏ, phần trăm không phù hợp; báo giá trị tuyệt đối và ngữ cảnh.

Ví dụ CPU từ 0,20 lên 0,25 core:

```text
Tăng tuyệt đối = 0,05 core
Tăng tương đối = 25%
Nếu quota là 2 core: từ 10% lên 12,5% quota
Chênh lệch theo quota = 2,5 điểm phần trăm
```

25% tăng tương đối và 2,5 điểm phần trăm quota mô tả cùng thay đổi bằng hai mẫu số khác nhau. Không gọi chúng cùng là “overhead 2,5%”.

Với latency, báo chênh lệch millisecond cùng phần trăm. Một p99 từ 2 ms lên 3 ms tăng 50% nhưng tác động khác p99 từ 2 giây lên 3 giây. Đánh giá theo SLO và nhu cầu của dịch vụ.

Với bộ nhớ, nêu rõ MiB/MB, peak hay steady state, process hay container và thời điểm so.

## 19. Ví dụ số liệu có đối chứng

Các số sau là giả định cho một lượt đo 600 giây, cùng 600.000 request hoàn tất, cùng mix và không có lỗi/drop ngoài dự kiến:

| Biến thể | CPU app, giây | CPU thành phần quan sát, giây | CPU tổng, giây | p99 client |
| --- | ---: | ---: | ---: | ---: |
| A: baseline đã định | 600 | 120 | 720 | 120 ms |
| B: bật tracing | 660 | 150 | 810 | 124 ms |
| C: B thêm profiler | 672 | 156 | 828 | 125 ms |

Ở B so A:

```text
CPU app: tăng 60 giây = 10%
CPU app/request: 1,00 → 1,10 ms
CPU toàn phạm vi: tăng 90 giây = 12,5%
p99 client: tăng 4 ms
```

Ở C so B:

```text
CPU app tăng thêm: 12 giây ≈ 1,82%
CPU toàn phạm vi tăng thêm: 18 giây ≈ 2,22%
```

Ở C so A, CPU app tăng 12%; CPU toàn phạm vi tăng 15%. Không cộng 10% và 1,82% để gọi là tổng, vì hai tỷ lệ dùng baseline khác nhau.

Các số chỉ có nghĩa trong workload và cấu hình đã mô tả. C có thêm profile data theo mục tiêu, nên cần kiểm tra dữ liệu đó thực sự được thu/upload. Qua nhiều lượt, báo mức trung tâm và khoảng biến thiên; không dùng một bảng giả định làm cam kết overhead cho sản phẩm.

Nếu lượt B chỉ hoàn tất 500.000 request, không thể giữ nguyên cách đọc “cùng công việc” ở trên. Cần báo offered load, backlog, lỗi và kết quả thực đạt rồi thiết kế lại đối chiếu.

## 20. Chẩn đoán khi overhead vượt kỳ vọng

| Dấu hiệu | Giả thuyết cần kiểm tra |
| --- | --- |
| CPU app tăng theo spans/request | Instrumentation quá chi tiết, tag/serialization |
| RSS tăng cùng số context | Cardinality, state hoặc buffer |
| Đỉnh CPU định kỳ | Flush, upload, check hoặc batch |
| Tail latency tăng gần CPU limit | Thiếu headroom hoặc throttling |
| CPU Worker thấp, queue tăng | Destination/network chậm hoặc chờ |
| CPU Agent cao trên một node | Lượng workload/check/logs khác biệt |
| Tài nguyên giảm nhưng dữ liệu thiếu | Drop, sampling hoặc scope đã đổi |
| Chỉ bật debug mới chậm | Chính công cụ chẩn đoán làm thay đổi tải |

APM Agent có giới hạn tài nguyên có thể dẫn tới từ chối payload; xem lỗi và trạng thái giới hạn trước khi coi CPU đã bị chặn ở mức thấp là đủ sức xử lý. [Agent Rate Limits](https://docs.datadoghq.com/tracing/troubleshooting/agent_rate_limits/)

Chọn một giả thuyết và phép thử nhỏ. Ví dụ, nếu custom span quá dày, thu hẹp instrumentation của một operation rồi đo spans/request, CPU app, latency và khả năng điều tra. Không đồng thời giảm sampling, tắt profiler và đổi Worker size rồi quy toàn bộ kết quả cho một yếu tố.

## 21. Tối ưu theo bằng chứng, giữ tiêu chí chất lượng

Một số hướng thử:

- Thu hẹp check/endpoint hoặc tăng interval khi độ phân giải vẫn đủ.
- Loại tuyến thu thập trùng đã được xác minh.
- Giảm tag hoặc attributes không còn phục vụ câu hỏi cụ thể.
- Bỏ custom spans quá chi tiết nhưng giữ các ranh giới cần điều tra.
- Chọn tập profile phù hợp với vấn đề đang theo dõi.
- Tối ưu processor hoặc phạm vi dữ liệu cần qua nhánh tốn tài nguyên.
- Dùng buffering/batching được client hỗ trợ, kiểm tra latency và drop.
- Điều chỉnh nguồn lực khi workload hợp lệ cần thêm năng lực.

DogStatsD throughput guide nêu việc gửi mỗi metric một datagram có thể tăng công việc tại client, OS và Agent; buffering nếu client hỗ trợ là một hướng tối ưu cần đo cùng packet size và lỗi nhận. [Sending Large Volumes of Metrics](https://docs.datadoghq.com/extend/dogstatsd/high_throughput/)

Tăng buffer hoặc batch có thể giảm số lần gửi nhưng tăng thời gian chờ và bộ nhớ. Giảm dữ liệu có thể giảm tài nguyên nhưng mất độ bao phủ. Mỗi thay đổi phải ghi rõ phần đánh đổi và kiểm chứng nó.

Không dùng quota/limit rất thấp để làm biểu đồ đẹp. Nếu giới hạn khiến dữ liệu bị từ chối hoặc ứng dụng chậm hơn, đó là kết quả không đạt chứ không phải tối ưu thành công.

## 22. Đặt ngân sách tài nguyên và điều kiện dừng

Ngân sách là chính sách của đội trong một phạm vi, không phải con số chung cho mọi service.

Ví dụ cần thống nhất:

```text
Tải và mix đại diện:
Mức CPU/memory headroom cần giữ:
Chênh lệch latency/lỗi chấp nhận được:
Coverage và freshness cần đạt:
Drop ngoài chủ đích: ngưỡng/điều kiện cần xử lý
Thời gian hồi phục queue sau burst:
Owner và phạm vi canary:
Điều kiện dừng, khôi phục và thời điểm review:
```

Đặt điều kiện trước khi xem kết quả để tránh chọn ngưỡng theo số đã đo. Nếu overhead vượt ngân sách, quyết định có thể là thu hẹp cấu hình, tăng tài nguyên, sửa lỗi hoặc chấp nhận đánh đổi có căn cứ.

Chi phí dữ liệu gửi vào Datadog và tài nguyên vận hành là hai trục khác nhau. Byte ingestion giảm chưa chắc CPU SDK giảm tương ứng; CPU giảm cũng chưa chứng minh chi phí lưu/index giảm. Báo riêng thay vì quy đổi tùy ý.

Không suy trực tiếp số core tăng thành hóa đơn tiền tệ khi chưa có giá và cách cấp tài nguyên của môi trường đó.

## 23. Mẫu báo cáo phép đo

```text
Câu hỏi:
Phạm vi ứng dụng và thành phần quan sát:
Baseline / biến thể:
Phiên bản, runtime, cấu hình có hiệu lực:
Máy/quota/limit/topology:
Workload: offered/achieved rate, mix, payload, concurrency
Warm-up, cửa sổ đo, số lượt và thứ tự:
Nguồn đo, đơn vị và aggregation:

CPU app / collector / tổng phạm vi:
Memory steady state / peak / xu hướng:
Latency p50/p95/p99, lỗi và timeout:
Input/output bytes và events:
Queue, retry, drops, freshness:
Coverage của metrics/logs/traces/profiles:
Chênh lệch tuyệt đối và tương đối:
Biến thiên giữa các lượt:
Sự kiện gây nhiễu:
Kết luận trong phạm vi thử:
Thay đổi đề xuất, owner, điều kiện dừng:
Hạn chế và trường hợp cần đo lại:
```

Kết luận nên có dạng: “Ở workload X và cấu hình Y, biến thể B tăng Z core, p99 tăng N ms, dữ liệu mục tiêu đạt, queue ổn định; chưa đo startup hoặc burst lớn hơn.” Câu này giúp người khác đánh giá và lặp lại kết quả.

Tránh báo “overhead thấp” mà không có baseline, tải, đơn vị và chất lượng đầu ra.

## 24. Bài thực hành

Chọn một ứng dụng lab và một pipeline giả định hoặc đang được phép thử. Không cần bật/tắt công cụ trên production.

Thực hiện:

1. Vẽ ranh giới ứng dụng, Agent/ADP, profiler, Collector/Worker và destination.
2. Chọn một câu hỏi overhead có thể đo.
3. Tạo baseline và một biến thể chỉ thay yếu tố chính.
4. Ghi workload, warm-up, cửa sổ và nguồn đo độc lập phù hợp.
5. Tính core từ CPU-seconds, rồi tính CPU-ms trên đơn vị công việc.
6. Ghi memory theo loại, latency và throughput thực đạt.
7. Kiểm tra queue/drop/freshness và dữ liệu cần giữ.
8. Báo chênh lệch cùng độ biến thiên, giới hạn và quyết định tiếp theo.

Tình huống suy luận: sau khi giảm buffer, RSS giảm 100 MiB nhưng exporter bắt đầu drop; sau khi tăng batch, CPU giảm nhưng dữ liệu tới chậm hơn 30 giây. Hãy giải thích vì sao không thể chỉ chọn cấu hình có một con số tài nguyên nhỏ nhất.

Phép đo overhead có ích khi nối được tài nguyên với công việc hoàn thành và khả năng quan sát còn lại. Từ đó, đội có thể chọn cấu hình phù hợp, phát hiện giới hạn trước khi xảy ra sự cố và tránh tối ưu bằng cách vô tình làm mất dữ liệu.
