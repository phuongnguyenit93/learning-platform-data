# Bộ đếm dữ liệu tiếp nhận, từ chối, xử lý và xuất thất bại

OpenTelemetry Collector tự phát telemetry để mô tả chính quá trình nhận, xử lý và chuyển tiếp traces, metrics, logs. Các bộ đếm này giúp trả lời những câu hỏi vận hành quan trọng: receiver đã nhận bao nhiêu dữ liệu, từ chối bao nhiêu; processor đưa bao nhiêu item qua pipeline; exporter gửi thành công hay thất bại; queue có đang tiến gần giới hạn hay không.

Cần phân biệt **dữ liệu được tiếp nhận** với **dữ liệu đã được backend lưu trữ**. Receiver counter tăng chỉ cho biết Collector chấp nhận dữ liệu ở đầu vào. Exporter sent counter cho biết exporter hoàn tất lần gửi theo giao thức; nó không tự chứng minh backend đã index, lưu bền vững hoặc hiển thị record. Muốn chẩn đoán đầy đủ, cần đọc các bộ đếm theo từng chặng và đối chiếu với trạng thái queue, lỗi exporter, tài nguyên Collector và backend.

## 1. Nhìn telemetry nội bộ như một pipeline

Một đường đi điển hình:

1. Receiver nhận OTLP hoặc protocol khác.
2. Processor áp dụng batch, enrich, filter hoặc transform.
3. Exporter gửi dữ liệu đến backend.
4. Queue và retry hấp thụ một số lỗi tạm thời nếu được cấu hình.

~~~mermaid
flowchart LR
    A[Application / SDK] --> B[Receiver]
    B --> C[Processor chain]
    C --> D[Exporter queue]
    D --> E[Exporter]
    E --> F[Backend]
    B -. counters .-> G[Collector internal telemetry]
    C -. counters .-> G
    D -. queue metrics .-> G
    E -. counters .-> G
    G --> H[Prometheus / monitoring backend]
~~~

Collector internal telemetry là telemetry do chính tiến trình Collector tạo ra. Nó tách biệt với traces/metrics/logs nghiệp vụ mà ứng dụng gửi đến. Khi Collector có nhiều replica, mỗi replica có các bộ đếm và queue riêng; cần scrape và quan sát từng instance.

## 2. Ba nhóm bộ đếm theo từng chặng

Các metric names phổ biến cho receiver và exporter gồm:

| Chặng | Metric ví dụ | Ý nghĩa |
| --- | --- | --- |
| Receiver | `otelcol_receiver_accepted_spans` | Số spans receiver chấp nhận |
| Receiver | `otelcol_receiver_refused_spans` | Số spans receiver từ chối |
| Receiver | `otelcol_receiver_accepted_metric_points` | Số metric data points được chấp nhận |
| Receiver | `otelcol_receiver_refused_metric_points` | Số metric data points bị từ chối |
| Receiver | `otelcol_receiver_accepted_log_records` | Số log records được chấp nhận |
| Receiver | `otelcol_receiver_refused_log_records` | Số log records bị từ chối |
| Processor | `otelcol_processor_incoming_items` | Item đi vào processor, nếu phiên bản phát metric này |
| Processor | `otelcol_processor_outgoing_items` | Item đi ra processor, nếu phiên bản phát metric này |
| Processor | `otelcol_processor_refused_items` | Item processor từ chối, nếu phiên bản phát metric này |
| Exporter | `otelcol_exporter_sent_spans` | Số spans export thành công |
| Exporter | `otelcol_exporter_send_failed_spans` | Số spans export thất bại |
| Exporter | `otelcol_exporter_sent_metric_points` | Số metric data points export thành công |
| Exporter | `otelcol_exporter_send_failed_metric_points` | Số metric data points export thất bại |
| Exporter | `otelcol_exporter_sent_log_records` | Số log records export thành công |
| Exporter | `otelcol_exporter_send_failed_log_records` | Số log records export thất bại |

Tên và tập metric có thể thay đổi theo Collector version, distribution, component và mức telemetry được bật. Một số phiên bản có metric processor theo signal như accepted/refused spans; phiên bản khác dùng incoming/outgoing/refused items. Hãy kiểm tra metric exposition thực tế của binary đang chạy thay vì giả định tất cả tên trong bảng đều tồn tại.

Đơn vị cũng khác nhau: spans, metric points và log records không thể cộng trực tiếp thành một tổng chung.

## 3. Receiver accepted: dữ liệu đã vào Collector

Receiver accepted counters cho biết số item receiver đã chấp nhận để đưa vào pipeline. Ví dụ:

- `otelcol_receiver_accepted_spans`
- `otelcol_receiver_accepted_metric_points`
- `otelcol_receiver_accepted_log_records`

Nếu counter tăng, có nguồn đang gửi dữ liệu và receiver đang tiếp nhận. Điều đó chưa nói lên dữ liệu có vượt qua tất cả processor hay đến backend thành công hay không.

Các chiều thường hữu ích để phân tích gồm receiver/component, transport hoặc signal type nếu phiên bản cung cấp. Ví dụ, một Collector có thể nhận traces qua OTLP/gRPC và metrics qua OTLP/HTTP; cần phân biệt từng luồng khi kiểm tra.

Không dùng accepted counter như số request nghiệp vụ. Một request có thể tạo nhiều spans, nhiều metric points và nhiều log records; sampling cũng có thể làm số spans thấp hơn số request.

## 4. Receiver refused: dữ liệu bị từ chối ở đầu vào

Receiver refused counters thể hiện lượng dữ liệu receiver không chấp nhận. Các metric thường gặp:

- `otelcol_receiver_refused_spans`
- `otelcol_receiver_refused_metric_points`
- `otelcol_receiver_refused_log_records`

Refused có thể liên quan đến receiver overload, lỗi xử lý request, giới hạn hoặc tình huống protocol/authentication tùy component và phiên bản. Không suy ra nguyên nhân chỉ từ counter; cần đối chiếu receiver logs, response status và network/authentication metrics.

Một số trường hợp client nhận HTTP/gRPC error và retry; trường hợp khác có thể drop dữ liệu ở phía sender. Vì vậy, refused counter là tín hiệu cần điều tra, không phải phép đo đầy đủ số dữ liệu đã mất ở toàn hệ thống.

## 5. Processor incoming, outgoing và refused

Processor có thể nhận item, biến đổi hoặc loại bỏ chúng. Các phiên bản Collector phát metrics processor theo cách khác nhau; ví dụ có thể gặp:

- `otelcol_processor_incoming_items`
- `otelcol_processor_outgoing_items`
- `otelcol_processor_refused_items`

Một số phiên bản hoặc processor phát metric theo signal cụ thể. Kiểm tra labels để biết processor instance và pipeline nào đang được đo.

Không phải mọi chênh lệch incoming/outgoing đều là lỗi:

- Filter processor có thể chủ động loại record theo policy.
- Sampling processor có thể cố ý loại trace.
- Transform có thể thay đổi cấu trúc hoặc số lượng item.
- Một processor có thể phát nhiều item từ một item đầu vào hoặc gộp dữ liệu tùy semantics.

Hãy phân biệt **drop có chủ đích** với **refusal/error**. Nếu filter loại telemetry không cần thiết theo policy, outgoing thấp hơn incoming có thể là hành vi mong muốn. Nếu processor từ chối do lỗi hoặc resource pressure, cần xem logs và refused counters.

## 6. Exporter sent và send_failed

Exporter counters mô tả kết quả gửi dữ liệu đến đích:

- `otelcol_exporter_sent_spans`
- `otelcol_exporter_send_failed_spans`
- `otelcol_exporter_sent_metric_points`
- `otelcol_exporter_send_failed_metric_points`
- `otelcol_exporter_sent_log_records`
- `otelcol_exporter_send_failed_log_records`

Sent cho biết exporter đã hoàn tất việc gửi thành công theo semantics của exporter/protocol. Send failed cho biết dữ liệu gửi thất bại theo cách component ghi nhận. Khi có retry, cần đọc tài liệu/version và log để hiểu counter phản ánh lần thử hay kết quả cuối cùng; không tự giả định mọi lỗi tạm thời đều làm mất dữ liệu.

Nếu send_failed tăng nhưng sent vẫn tiếp tục tăng, exporter có thể đang gặp lỗi tạm thời hoặc một phần batch thất bại. Nếu sent dừng, queue tăng và log báo timeout/unavailable, downstream có thể đang không sẵn sàng.

Exporter có thể có nhiều instance với tên khác nhau, ví dụ `otlp/backend-a` và `otlp/backend-b`. Luôn nhóm theo exporter và pipeline để xác định đích nào đang lỗi.

## 7. Enqueue failed khác send failed

Khi exporter dùng sending queue, có thể có counter như `otelcol_exporter_enqueue_failed_spans` cho item không thể đưa vào queue.

Phân biệt:

| Tình huống | Ý nghĩa |
| --- | --- |
| Enqueue failed | Dữ liệu không vào được queue của exporter |
| Send failed | Lần gửi đến đích thất bại theo cách exporter ghi nhận |
| Sent | Exporter hoàn tất gửi thành công |
| Queue size tăng | Dữ liệu đang chờ được gửi |
| Queue capacity chạm giới hạn | Không còn chỗ cho dữ liệu mới nếu queue không thể tiếp nhận thêm |

Enqueue failure thường là tín hiệu nghiêm trọng vì dữ liệu có thể bị loại trước khi có cơ hội retry qua queue. Tuy nhiên, cần xác nhận exporter có bật queue và metric tương ứng trong phiên bản đang chạy.

## 8. Queue size và queue capacity

Exporter queue metrics thường gặp:

- `otelcol_exporter_queue_size`: số item đang chờ trong queue.
- `otelcol_exporter_queue_capacity`: sức chứa tối đa của queue.

Có thể tính tỷ lệ sử dụng:

~~~promql
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
~~~

Nếu queue occupancy duy trì gần 1, exporter đang không theo kịp tốc độ dữ liệu đến hoặc downstream bị chậm. Một đỉnh ngắn có thể được hấp thụ; queue cao kéo dài cần điều tra.

Queue metrics có thể không xuất hiện khi sending queue bị tắt hoặc component không hỗ trợ. Một số queue được cấu hình theo request/batch thay vì item; hãy đọc mô tả metric và đơn vị của exporter đang dùng trước khi so sánh.

## 9. Bật và scrape Collector internal telemetry

Collector cần expose internal metrics để Prometheus hoặc monitoring backend scrape. Schema cấu hình thay đổi theo phiên bản. Với các phiên bản dùng pull reader, cấu hình có dạng:

~~~yaml
service:
  telemetry:
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
~~~

Một số phiên bản cũ dùng cấu hình `service.telemetry.metrics.address` thay cho `readers`. Không trộn schema của các release khác nhau; dùng ví dụ đúng phiên bản Collector đã ghim và xác nhận cấu hình bằng lệnh validate của binary.

Prometheus scrape endpoint ví dụ:

~~~yaml
scrape_configs:
  - job_name: otel-collector
    scrape_interval: 15s
    static_configs:
      - targets:
          - otel-collector.observability.svc:8888
~~~

Cổng 8888 trong ví dụ là endpoint internal metrics, không phải OTLP receiver port 4317/4318. Giới hạn network access đến endpoint này; không expose metrics nội bộ ra public network nếu không cần thiết.

## 10. Chọn mức telemetry phù hợp

Collector internal telemetry có thể có các mức verbosity/level khác nhau tùy phiên bản, ví dụ basic, normal hoặc detailed. Mức chi tiết cao có thể tạo thêm metric và labels, hữu ích khi chẩn đoán nhưng tăng cardinality và chi phí scrape/storage.

Cách triển khai:

1. Bắt đầu với mức mặc định phù hợp production.
2. Kiểm tra metric cần thiết có được phát không.
3. Chỉ tăng level khi cần thêm processor/exporter detail.
4. Đo số series và scrape payload sau khi thay đổi.
5. Quay về mức phù hợp sau điều tra nếu chi phí quá cao.

Tên level và metric availability phụ thuộc Collector release. Không đặt `detailed` chỉ vì muốn “có đủ mọi metric” mà chưa xem tác động.

## 11. Dùng rate và increase cho counters

Các bộ đếm thường là monotonic counters: giá trị tăng theo thời gian và có thể reset khi Collector restart. Không so sánh raw counter giữa các khoảng thời gian mà không xử lý reset.

Prometheus thường dùng:

- `rate(counter[5m])`: tốc độ trung bình mỗi giây trong cửa sổ.
- `increase(counter[5m])`: tổng lượng tăng trong cửa sổ.

Ví dụ receiver refused spans mỗi giây:

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

Tổng số spans exporter gửi thất bại trong 10 phút:

~~~promql
sum by (exporter) (
  increase(otelcol_exporter_send_failed_spans[10m])
)
~~~

Nếu metric không có label receiver/exporter ở phiên bản hiện tại, bỏ label khỏi `by` hoặc dùng label thực tế được scrape. Luôn xác nhận label set từ Prometheus series explorer.

## 12. Tính tỷ lệ refused ở receiver

Có thể theo dõi refused rate so với tổng số item mà receiver chấp nhận hoặc từ chối. Ví dụ:

~~~promql
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  +
  sum(rate(otelcol_receiver_refused_spans[5m])),
  1
)
~~~

Đây là tỷ lệ theo spans, không phải tỷ lệ request nghiệp vụ. Nếu receiver có nhiều instance, cần tổng hợp đúng labels; nếu có nhiều signal, không cộng spans với metric points hoặc log records.

Tỷ lệ refused bằng 0 là tốt nhưng không chứng minh toàn pipeline khỏe. Exporter vẫn có thể thất bại sau khi receiver đã nhận dữ liệu.

## 13. So sánh accepted với sent cần hiểu khác biệt

Không kỳ vọng receiver accepted luôn bằng exporter sent trong cùng một khoảng thời gian. Có nhiều nguyên nhân hợp lệ:

- Pipeline có filter hoặc sampling chủ động drop.
- Một receiver có thể cấp dữ liệu vào nhiều pipeline/exporter.
- Processor batch làm dữ liệu xuất trễ so với thời điểm nhận.
- Nhiều exporter có thể gửi cùng dữ liệu đến nhiều đích.
- Retry, queue và timeout làm thời điểm counter tăng khác nhau.
- Một số processor có thể thay đổi số lượng item.
- Counter reset khi process restart.

So sánh nên thực hiện theo cùng signal, pipeline, exporter và cửa sổ thời gian. Nếu muốn đối chiếu, xem xu hướng và chênh lệch qua một khoảng đủ dài sau khi queue ổn định, không trừ raw totals giữa hai metric khác phạm vi.

## 14. Dashboard tối thiểu cho Collector

Một dashboard hữu ích nên có các nhóm panel:

| Panel | Metric/measure | Câu hỏi |
| --- | --- | --- |
| Receiver throughput | accepted spans/points/log records rate | Collector nhận bao nhiêu dữ liệu? |
| Receiver refusal | refused rate và refused ratio | Dữ liệu bị từ chối ở đầu vào không? |
| Processor flow | incoming/outgoing/refused items | Processor có đang loại hoặc từ chối dữ liệu? |
| Export success | sent rate theo exporter/signal | Đích nào đang nhận dữ liệu? |
| Export failures | send_failed và enqueue_failed | Gửi hoặc enqueue có lỗi không? |
| Queue pressure | queue_size / queue_capacity | Exporter có sắp đầy queue? |
| Collector resources | CPU, memory, GC, process uptime | Instance có bị quá tải hoặc restart? |
| Backend ingestion | ingest rate, throttling, storage errors | Backend có theo kịp không? |

Theo dõi từng replica trước khi tổng hợp toàn cluster. Một replica có thể lỗi trong khi tổng cluster vẫn trông bình thường do các replica khác hoạt động tốt.

## 15. Alert theo triệu chứng, không chỉ theo một counter

Một alert tốt kết hợp metric, thời gian kéo dài và mức độ ảnh hưởng:

- Receiver refused tăng liên tục trong vài phút.
- Exporter send_failed rate vượt ngưỡng và kéo dài.
- Enqueue failed tăng dù chỉ trong khoảng ngắn.
- Queue occupancy vượt 80–90% và không giảm.
- Queue size tăng liên tục trong khi sent rate giảm.
- Không có accepted telemetry bất thường trong service đang có traffic.
- Collector restart hoặc memory pressure tăng cùng lúc với refused data.

Ngưỡng 80–90% chỉ là ví dụ khởi đầu; cần hiệu chỉnh theo queue capacity, burst profile và thời gian phản ứng vận hành. Không alert “accepted bằng 0” cho Collector vốn không có traffic hoặc ngoài giờ nếu không có traffic expectation.

## 16. Chẩn đoán receiver refused tăng

Khi receiver refused tăng:

1. Xác định signal bị ảnh hưởng: spans, metric points hay logs.
2. Nhóm theo receiver và transport nếu labels có sẵn.
3. Kiểm tra Collector logs cùng timestamp.
4. Kiểm tra CPU, memory và receiver request latency.
5. Kiểm tra network, TLS, authentication và payload size.
6. Kiểm tra giới hạn receiver hoặc downstream pressure.
7. Kiểm tra sender retry và export logs ở Java Agent/SDK.

Không vội tăng receiver limits trước khi biết nguyên nhân. Nếu lỗi do credential sai, payload không hợp lệ hoặc TLS mismatch, tăng tài nguyên không giải quyết được.

## 17. Chẩn đoán processor flow bất thường

Nếu incoming tăng nhưng outgoing thấp:

- Xác định processor nào trong pipeline có chênh lệch.
- Kiểm tra filter/sampling policy có drop theo chủ đích không.
- Kiểm tra refused/error counters và Collector logs.
- Kiểm tra transform có điều kiện không khớp hoặc dữ liệu không đúng schema.
- Kiểm tra processor có giới hạn bộ nhớ hoặc queue riêng không.

Với filter processor, outgoing thấp có thể là kết quả đúng. Cần đối chiếu policy và số record được dự kiến loại trước khi mở incident.

## 18. Chẩn đoán exporter send_failed và queue tăng

Nếu send_failed tăng:

1. Xác định exporter name và destination.
2. Kiểm tra lỗi timeout, unavailable, TLS, authentication hoặc throttling trong logs.
3. So sánh sent rate và queue size.
4. Kiểm tra backend ingestion latency và quota.
5. Kiểm tra retry/backoff và exporter queue configuration.
6. Đánh giá network path giữa Collector và backend.
7. Scale hoặc khôi phục downstream trước khi tăng queue vô hạn.

Nếu enqueue_failed tăng, queue có thể đã đầy hoặc không nhận thêm item. Xử lý bottleneck và capacity; tăng queue chỉ tạo thêm bộ đệm và tăng memory/disk footprint.

## 19. Kiểm tra metrics ở từng replica

Khi chạy nhiều Collector replicas, mỗi replica có counters và queue riêng. Dashboard chỉ tổng hợp cluster có thể che giấu một pod bị lỗi.

Nên có cả hai góc nhìn:

- **Per-instance:** phát hiện pod cụ thể có refused, send_failed hoặc queue pressure.
- **Cluster aggregate:** đánh giá tổng throughput và tỷ lệ lỗi của toàn pool.

Dùng labels như pod, instance hoặc job từ Prometheus target discovery. Tránh gắn tenant/request ID làm label cho internal metrics vì có thể làm cardinality tăng ngoài kiểm soát.

Khi pod restart, counters của pod mới bắt đầu lại. Prometheus `rate` và `increase` xử lý counter reset tốt hơn phép trừ raw values, miễn là scrape interval và series identity được cấu hình đúng.

## 20. Phân biệt Collector telemetry với application telemetry

Application metrics mô tả hoạt động nghiệp vụ và runtime của Spring Boot, ví dụ HTTP request count, JVM heap, database pool. Collector internal metrics mô tả hoạt động vận chuyển và xử lý telemetry.

| Câu hỏi | Nên xem |
| --- | --- |
| Request nghiệp vụ có tăng không? | Application metrics |
| JVM có hết heap không? | JVM/runtime metrics |
| Collector có nhận spans không? | Receiver accepted counters |
| Collector có từ chối logs không? | Receiver refused log records |
| Processor có loại dữ liệu không? | Processor flow/refused metrics và pipeline policy |
| Exporter có gửi thành công không? | Exporter sent/send_failed counters |
| Queue có sắp đầy không? | Exporter queue size/capacity |
| Backend có ingest được không? | Backend ingestion metrics/logs |

Cần giám sát cả ứng dụng, Collector và backend. Nếu chỉ quan sát application metrics, có thể không phát hiện telemetry đang bị mất trên đường export.

## 21. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Accepted tăng nhưng backend không có dữ liệu | Exporter lỗi hoặc pipeline chưa nối đúng | Xem sent/send_failed, queue và exporter logs |
| Refused tăng ở một signal | Receiver limit, auth, TLS hoặc payload issue | Nhóm theo signal/receiver và đọc logs |
| Processor outgoing thấp | Filter/sampling chủ động drop hoặc processor error | Kiểm tra processor config và refused metrics |
| Send failed tăng nhưng queue chưa đầy | Downstream lỗi nhưng queue còn chỗ/retry đang chạy | Kiểm tra exporter logs và queue trend |
| Enqueue failed tăng | Sending queue không nhận thêm dữ liệu | Kiểm tra queue capacity và downstream throughput |
| Queue size luôn bằng 0 | Queue tắt, không có traffic hoặc export nhanh | Kiểm tra exporter config và metric availability |
| Không thấy metric internal | Sai telemetry config, level hoặc scrape target | Kiểm tra endpoint và schema theo version |
| Một pod lỗi nhưng cluster tổng bình thường | Dashboard chỉ aggregate toàn pool | Xem per-instance panels |
| Refused bằng 0 nhưng trace thiếu | Sampling, source drop hoặc exporter issue khác | Kiểm tra cả SDK, processor và exporter |
| Counter giảm về 0 | Collector restart hoặc series identity thay đổi | Dùng rate/increase và theo dõi process uptime |

## 22. Checklist giám sát bộ đếm

- [ ] Expose Collector internal metrics bằng schema đúng phiên bản.
- [ ] Scrape từng Collector replica.
- [ ] Theo dõi receiver accepted/refused theo signal.
- [ ] Theo dõi processor incoming/outgoing/refused nếu component phát các metric này.
- [ ] Theo dõi exporter sent/send_failed theo signal và destination.
- [ ] Theo dõi enqueue_failed khi exporter queue được bật.
- [ ] Theo dõi queue_size và queue_capacity.
- [ ] Dùng rate/increase cho counters và xử lý counter reset.
- [ ] Không cộng spans, metric points và log records thành một đơn vị chung.
- [ ] Phân biệt filter drop có chủ đích với refusal/error.
- [ ] Không coi accepted hoặc sent là bằng chứng backend đã lưu bền vững.
- [ ] Dashboard có cả per-instance và cluster aggregate.
- [ ] Alert theo refused, send_failed, enqueue_failed và queue pressure.
- [ ] Đối chiếu Collector metrics với backend ingestion và application traffic.
- [ ] Kiểm tra metric names, labels và stability theo Collector version.

Bộ đếm receiver, processor và exporter tạo thành chuỗi bằng chứng để xác định telemetry bị nghẽn hoặc thất bại ở đâu. Accepted cho biết dữ liệu vào Collector; refused cho biết dữ liệu bị từ chối ở một chặng; processor flow cho thấy dữ liệu được biến đổi hoặc loại bỏ; sent/send_failed và queue cho biết khả năng chuyển tiếp. Khi đọc đúng signal, đơn vị, labels, counter reset và phiên bản Collector, đội vận hành có thể khoanh vùng lỗi nhanh hơn mà không nhầm việc tiếp nhận với việc backend đã lưu dữ liệu.

## Tài liệu tham khảo

- [OpenTelemetry Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector components](https://opentelemetry.io/docs/collector/components/)
