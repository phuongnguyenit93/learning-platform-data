# Chuyển từ một bất thường trên Monitor đến tập trace liên quan

## Mục tiêu

Jaeger Monitor cung cấp góc nhìn tổng hợp về hoạt động của service và operation thông qua các chỉ số RED: request rate, error rate và duration. Khi một biểu đồ cho thấy latency tăng, tỷ lệ lỗi bất thường hoặc lưu lượng đột ngột thay đổi, bước tiếp theo là tìm những trace được tạo trong cùng service, operation và khoảng thời gian để xác định điều gì đang xảy ra bên trong request.

Quy trình này nối hai mức quan sát:

- **Monitor/metrics:** cho biết bất thường xảy ra ở đâu, bắt đầu khi nào và ảnh hưởng tới operation nào.
- **Trace:** cho biết một request cụ thể đi qua những span nào, gọi service nào, chờ ở đâu và lỗi xuất hiện tại operation nào.

Jaeger v2 nhận span qua OpenTelemetry/OTLP, xử lý chúng trong traces pipeline, lưu vào trace storage và cung cấp Query/UI để tìm kiếm. Monitor cần metrics backend được cấu hình tương ứng; tùy kiến trúc SPM, RED metrics có thể được tạo từ span bằng Span Metrics connector và lưu trong Prometheus, hoặc được truy vấn từ backend trace được hỗ trợ. Một điểm bất thường trên Monitor không tự động đồng nghĩa mọi request liên quan đều có trace đầy đủ trong storage.

Sau bài học, bạn có thể:

- Đọc RED metrics để xác định service, operation và loại bất thường.
- Chọn khoảng thời gian phù hợp quanh thời điểm metric thay đổi.
- Chuyển từ service/operation trên Monitor sang truy vấn trace tương ứng.
- Kết hợp time range, operation, duration và tags để tạo tập trace điều tra.
- Chọn trace đại diện và trace ngoại lệ để so sánh span, dependency và status.
- Hiểu vì sao metric có bất thường nhưng không tìm thấy trace tương ứng.
- Ghi lại bằng chứng từ Monitor và trace để chuyển giao điều tra.

## Monitor cho biết điều gì?

Service Performance Monitoring (SPM) của Jaeger thường trình bày ba nhóm tín hiệu RED:

| Tín hiệu | Câu hỏi | Ví dụ bất thường |
|---|---|---|
| Request rate | Có bao nhiêu request hoặc operation được quan sát trong một đơn vị thời gian? | Lưu lượng tăng đột ngột hoặc giảm về gần 0 |
| Error rate | Bao nhiêu request được phân loại là lỗi? | Tỷ lệ lỗi tăng dù request rate ổn định |
| Duration | Request/operation mất bao lâu? | P95/P99 tăng, histogram dịch sang vùng chậm |

Monitor giúp phát hiện một thay đổi trong tập dữ liệu tổng hợp. Nó không hiển thị toàn bộ chi tiết của từng request. Ví dụ, P95 latency tăng cho biết phần đuôi phân phối chậm hơn; nó không chỉ ra ngay dependency nào gây chậm. Error rate tăng cho biết có nhiều operation bị đánh dấu lỗi; nó không xác định exception hoặc service downstream gây ra lỗi.

### Phân biệt bất thường theo RED

**Latency tăng, error rate ổn định:** request vẫn thành công nhưng chậm hơn. Tập trace cần ưu tiên là những request có duration cao trong operation bị ảnh hưởng. Mở span client/server và kiểm tra dependency, retry, queue wait hoặc database operation.

**Error rate tăng:** ưu tiên tìm trace có status lỗi hoặc error attributes trong cùng khoảng thời gian. Nếu operation lỗi trả về nhanh, không nên chỉ đặt Min Duration cao; hãy lọc theo error/status theo dữ liệu thực tế của span.

**Request rate tăng:** cần kiểm tra liệu tải tăng có làm latency hoặc error rate tăng theo hay không. So sánh trace ở thời điểm trước và trong đợt tăng tải, tập trung vào dependency dùng chung, connection pool và giới hạn concurrency.

**Request rate giảm bất thường:** có thể là traffic thực sự giảm, routing thay đổi, instrumentation/export bị gián đoạn hoặc metrics pipeline mất dữ liệu. Trace search cần được dùng cùng log, metrics của ứng dụng và trạng thái ingest để phân biệt.

## Hiểu mối liên hệ giữa metrics và trace

RED metrics là dữ liệu tổng hợp, còn trace là dữ liệu chi tiết theo từng lần thực thi. Khi Span Metrics connector tạo metrics từ span, connector tổng hợp các thuộc tính của span thành counter/histogram theo những dimensions đã cấu hình. Một time series có thể đại diện cho nhiều request, không phải một trace duy nhất.

```mermaid
flowchart TD
    A[Ứng dụng tạo span] --> B[OTLP receiver của Jaeger]
    B --> C[Traces pipeline]
    C --> D[Jaeger storage exporter]
    C --> E[Span Metrics connector]
    D --> F[(Trace storage)]
    E --> G[Metrics pipeline]
    G --> H[(Prometheus hoặc metrics backend)]
    H --> I[Jaeger Monitor]
    F --> J[Jaeger Query / Trace Search]
    I --> K[Phát hiện service/operation bất thường]
    K --> J
    J --> L[Tập trace để điều tra]
```

Monitor và Trace Search là hai góc nhìn trên dữ liệu có liên hệ, nhưng chúng không phải một phép join một-một. Metrics có thể được roll up theo service, operation, status hoặc các dimensions đã chọn. Trace Search trả về các trace còn được lưu, phù hợp với điều kiện truy vấn và retention. Vì vậy, số lượng request trên biểu đồ không nhất thiết bằng số trace tìm thấy.

### Điều kiện để pivot từ Monitor sang trace

Để chuyển từ bất thường sang tập trace liên quan, cần xác định được ít nhất:

1. **Service:** tên `service.name` đang được Monitor hiển thị.
2. **Operation:** operation hoặc nhóm operation có metric bất thường.
3. **Time window:** khoảng thời gian trước, trong và sau khi metric thay đổi.
4. **Loại bất thường:** latency, error rate hay request rate.
5. **Điều kiện chọn trace:** duration, status/tags hoặc các thuộc tính phù hợp.

Nếu Monitor hiển thị service nhưng không có operation chi tiết, bắt đầu bằng service và time range rồi xem danh sách operation trong Trace Search. Không tự đoán operation name từ tên endpoint hoặc tên method trong source code; dùng giá trị thực tế được ghi trong span.

## Quy trình từ bất thường đến tập trace

### Bước 1: xác nhận bất thường trên Monitor

Mở Monitor tab và chọn service đang được cảnh báo. Kiểm tra time range bao phủ thời điểm bất thường. Quan sát cả ba tín hiệu RED để hiểu đây là vấn đề latency, error hay traffic.

Ghi lại:

- Tên service đúng như Jaeger hiển thị.
- Operation bị ảnh hưởng nếu Monitor có phân tách theo operation.
- Thời điểm bắt đầu và kết thúc bất thường.
- Giá trị hiện tại và baseline gần nhất có thể so sánh.
- Metric nào thay đổi: request rate, error rate, duration hoặc nhiều metric cùng lúc.

Không chọn time range chỉ chứa đỉnh biểu đồ. Nên lấy một cửa sổ có phần trước khi bất thường bắt đầu và phần sau khi metric trở lại bình thường, nếu có. Phần trước giúp tạo baseline; phần sau giúp xác định liệu thay đổi chỉ là một spike ngắn hay kéo dài.

### Bước 2: xác định service và operation

Service name trên Monitor phải khớp với `service.name` trong resource attributes của span. Một workload có thể xuất hiện dưới nhiều service name nếu cấu hình instrumentation không thống nhất; kiểm tra giá trị thực tế trước khi tìm kiếm.

Nếu operation cụ thể đã có trên Monitor, ghi lại chính xác operation name. Nếu chỉ có service-level anomaly, mở Trace Search và xem các operation được ghi nhận trong time range. Có thể cần thử một truy vấn service-only trước để phát hiện operation nào tạo ra tập trace chậm hoặc lỗi.

### Bước 3: chọn time window có chủ đích

Đặt khoảng thời gian của Trace Search bao phủ bất thường trên Monitor. Cân nhắc ba vùng:

- **Trước bất thường:** lấy trace làm baseline.
- **Trong bất thường:** tìm trace có khả năng thể hiện triệu chứng.
- **Sau bất thường:** kiểm tra hành vi đã hồi phục hay còn kéo dài.

Nếu đồng hồ giữa các service lệch nhau, timestamps của span có thể làm việc đối chiếu khó hơn. Dùng thời gian của Monitor và Query cùng timezone, kiểm tra đồng bộ đồng hồ của host/pod khi timeline không hợp lý.

### Bước 4: tạo tập trace theo loại bất thường

Chọn điều kiện tìm kiếm phù hợp:

| Bất thường trên Monitor | Điều kiện Trace Search khởi đầu | Mục đích |
|---|---|---|
| Duration/P95 tăng | Service + operation + time range + Min Duration | Tìm trace chậm hơn ngưỡng cần điều tra |
| Error rate tăng | Service + operation + time range + error/status tag nếu có | Tìm trace có lỗi trong khoảng sự cố |
| Request rate tăng | Service + operation + time range | Lấy mẫu trace trong đợt tải cao và so sánh với baseline |
| Request rate giảm | Service + time range, sau đó kiểm tra ingest và instrumentation | Phân biệt traffic giảm với dữ liệu telemetry bị thiếu |
| Latency và error cùng tăng | Service + operation + time range + error filter; có thể bổ sung duration | Tìm trace vừa lỗi vừa chậm và so sánh với các nhóm khác |

Không áp dụng Min Duration cao cho mọi loại bất thường. Lỗi có thể xảy ra nhanh; request rate tăng có thể gồm nhiều request ngắn. Bộ lọc phải phản ánh câu hỏi điều tra.

### Bước 5: chọn trace đại diện và trace ngoại lệ

Sau khi có tập trace, không chỉ mở trace dài nhất. Chọn một số trace thuộc các nhóm:

- Trace gần median hoặc hành vi thường gặp trong khoảng bất thường.
- Trace ở vùng P95/P99 hoặc vượt ngưỡng SLO.
- Trace có status lỗi.
- Trace có dependency khác thường hoặc số lượng span bất thường.
- Trace baseline trước khi metric thay đổi.

So sánh các nhóm giúp phân biệt một outlier đơn lẻ với vấn đề xảy ra trên diện rộng. Ghi Trace ID của các ví dụ đại diện để có thể tái lập điều tra.

### Bước 6: drill down trong trace

Trong mỗi trace, kiểm tra:

1. Span gốc và tổng duration.
2. Client span gọi dependency có liên quan.
3. Server span tương ứng ở service nhận.
4. Span có status lỗi, exception event hoặc error attributes.
5. Span database, messaging hoặc external call nằm trên critical path.
6. Parent Span ID, links và context propagation nếu trace có nhiều nhánh.

Nếu Monitor báo latency tăng ở `checkout-service`, nhưng trace cho thấy phần lớn thời gian nằm trong client span tới `payment-service`, tiếp tục mở trace của payment để xác định thời gian ở payment server, database hay external provider. Không kết luận chỉ dựa trên tên service hoặc một cạnh dependency.

## Ví dụ: điều tra P95 latency tăng

Giả sử Monitor cho thấy `checkout-service` có P95 duration tăng từ mức nền 350 ms lên 1,4 giây trong một khoảng thời gian. Error rate gần như ổn định và request rate không thay đổi nhiều.

Quy trình:

1. Ghi service `checkout-service`, operation bị ảnh hưởng và time window.
2. Mở Trace Search với cùng service, operation và khoảng thời gian.
3. Đặt Min Duration gần ngưỡng cần điều tra, ví dụ `800ms`; điều chỉnh theo phân phối thực tế.
4. Tìm một số trace chậm, không chỉ trace dài nhất.
5. Mở timeline và xác định nhánh chiếm phần lớn thời gian.
6. So sánh client span tới inventory và payment.
7. Mở trace nhanh trong khoảng baseline để đối chiếu.
8. Kiểm tra liệu payment latency tăng ở server span, database span hay external call.

Ví dụ trace chậm có payment client span kéo dài 1,1 giây, trong khi inventory hoàn tất trong 70 ms. Điều này hướng điều tra sang payment. Nếu payment server span chỉ xử lý 50 ms nhưng client span kéo dài hơn một giây, cần kiểm tra network, proxy, queue hoặc thời gian chờ trước khi server bắt đầu xử lý. Trace giúp phân tách các khoảng thời gian; metric Monitor chỉ ra nơi và lúc cần xem.

## Ví dụ: điều tra error rate tăng

Giả sử `payment-service` có error rate tăng từ gần 0 lên 8% trong 10 phút. Latency trung vị không đổi rõ rệt.

1. Chọn `payment-service` trên Monitor và ghi operation/time window bị ảnh hưởng.
2. Mở Trace Search với service, operation và cùng time range.
3. Dùng filter status/error nếu dữ liệu span có ghi các tag tương ứng.
4. Nếu không biết key tag, mở trace mẫu hoặc kiểm tra span details để xác định attribute thực tế.
5. Mở nhiều trace lỗi và phân loại theo exception type, HTTP status, database status hoặc dependency.
6. So sánh với trace thành công cùng operation.
7. Xác định lỗi xảy ra ở service payment hay được trả về từ downstream provider.

Không giả định mọi instrumentation dùng cùng một tag `error=true` hoặc cùng một HTTP status key. Semantic conventions và cách ghi lỗi phụ thuộc thư viện, phiên bản và cấu hình. Dùng attributes thực tế trong span.

## Ví dụ: điều tra request rate giảm

Request rate giảm có thể là một sự kiện nghiệp vụ bình thường, nhưng cũng có thể báo hiệu routing, ingress hoặc telemetry bị gián đoạn. Nếu Monitor giảm về gần 0:

1. Chọn service và time window có request rate giảm.
2. Tìm trace trong cùng khoảng thời gian mà không đặt operation hoặc duration filter quá chặt.
3. Mở rộng time range sang trước và sau sự kiện.
4. Kiểm tra service khác có tiếp tục nhận trace hay không.
5. Kiểm tra log ứng dụng, ingress, exporter và OTLP receiver.
6. So sánh metric của ứng dụng với span-derived metrics và metrics nội bộ Jaeger.

Nếu ứng dụng vẫn có traffic nhưng Jaeger không nhận span, vấn đề có thể nằm ở SDK sampling/exporter, network hoặc ingest pipeline. Nếu cả application metrics và trace đều giảm, có thể traffic thực sự giảm hoặc request không tới service. Không dùng trace search một mình để kết luận nguyên nhân mất traffic.

## Dùng Trace Search API để tái lập tập trace

Jaeger Query cung cấp HTTP API tìm trace. Có thể dùng service, operation, duration và tags để tái lập truy vấn đã xác định từ Monitor. Ví dụ tìm trace chậm của `checkout-service`:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'minDuration=800ms' \
  --data-urlencode 'limit=50'
```

Ví dụ tìm trace có error tag cần thay bằng key/value thực tế đã xác minh trong span:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=payment-service' \
  --data-urlencode 'operation=POST /payments' \
  --data-urlencode 'tags={"error":"true"}' \
  --data-urlencode 'limit=50'
```

Ví dụ thứ hai chỉ minh họa cách truyền JSON tags; không dùng nguyên key `error` nếu span thực tế không ghi key đó. Khi cần giới hạn chính xác thời gian, truyền các tham số time range theo API docs của phiên bản Jaeger đang chạy. UI thường giúp chọn khoảng thời gian trực quan hơn và giảm rủi ro sai đơn vị timestamp.

Trong Kubernetes, thay `localhost:16686` bằng DNS của Jaeger Query Service hoặc gateway được phép truy cập. Nếu Query API có xác thực, bổ sung cơ chế xác thực của môi trường. Không mở Query API công khai chỉ để tạo truy vấn điều tra.

## Chọn tập trace có tính đại diện

Một tập trace điều tra tốt cần bao gồm cả request bình thường và bất thường. Nếu chỉ lấy trace chậm nhất, có thể tập trung vào một outlier hiếm gặp. Nếu chỉ lấy trace đầu tiên trong kết quả, có thể bỏ qua các nhóm lỗi khác.

Hãy chia tập dữ liệu thành các nhóm theo triệu chứng:

| Nhóm | Cách chọn | Điều cần so sánh |
|---|---|---|
| Baseline | Trace trước khi anomaly bắt đầu | Cấu trúc span và latency bình thường |
| Typical anomaly | Trace trong thời gian bất thường, gần xu hướng chung | Operation và dependency thường bị ảnh hưởng |
| Tail latency | Trace duration cao hoặc thuộc vùng P95/P99 | Critical path, queue wait, retry và dependency chậm |
| Error | Trace có status/exception lỗi | Loại lỗi, service phát sinh và downstream response |
| Recovery | Trace sau khi metric hồi phục | Xác nhận thay đổi đã biến mất hay còn tồn tại |

Jaeger Search có giới hạn số trace trả về và kết quả có thể chịu ảnh hưởng bởi sampling, storage và query limits. Nếu cần phân tích thống kê đầy đủ, dùng metrics/histogram hoặc truy vấn dữ liệu theo công cụ phù hợp; không coi vài trace mẫu là mẫu thống kê đại diện cho toàn bộ traffic.

## Những lý do Monitor có anomaly nhưng không tìm thấy trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Monitor có request rate nhưng Trace Search rỗng | Span-derived metrics và trace storage có đường xử lý khác nhau; trace bị sampling hoặc export lỗi | Kiểm tra SDK sampler/exporter, traces pipeline và storage exporter |
| Monitor báo latency tăng nhưng không có trace vượt Min Duration | Threshold quá cao, metric histogram/aggregation khác với trace sample hoặc trace bị head sampling | Bỏ Min Duration, mở rộng time range và kiểm tra sampling |
| Error rate tăng nhưng không tìm thấy error tag | Instrumentation không ghi status/exception theo key đã lọc | Mở span details và xác định attributes/status thực tế |
| Trace xuất hiện nhưng thiếu service downstream | Context propagation đứt, service chưa instrument hoặc filter loại span | Kiểm tra `traceparent`, client/server spans và processors |
| Monitor không có operation chi tiết | Metrics dimensions không chứa operation hoặc cardinality policy đã loại dimension | Kiểm tra Span Metrics connector dimensions và metric labels |
| Monitor trống nhưng trace vẫn tìm được | Metrics pipeline, Prometheus scrape hoặc Query metrics backend lỗi | Kiểm tra scrape target, connector và `jaeger_query.storage.metrics` |
| Dữ liệu Monitor lệch thời gian so với trace | Timezone, clock skew, scrape interval hoặc metric aggregation window | Đồng bộ timezone/clock và so sánh cửa sổ thời gian |
| Chỉ tìm thấy một phần trace | Query limit, retention hoặc sampling | Mở rộng query có kiểm soát và kiểm tra storage retention |

Quy trình khoanh vùng:

1. Xác nhận service và operation đúng với dữ liệu span.
2. Nới lỏng duration/tags để xác nhận Trace Search có dữ liệu trong time window hay không.
3. Kiểm tra sampling và SDK exporter ở ứng dụng.
4. Kiểm tra OTLP receiver, processors và storage exporter của Jaeger.
5. Kiểm tra metrics connector, Prometheus scrape và Query metrics backend nếu Monitor không khớp trace.
6. Đối chiếu timezone, scrape interval, aggregation window và retention.
7. Ghi rõ phần dữ liệu thiếu ở nhánh metrics hay nhánh trace.

## Ghi lại bằng chứng và chuyển giao điều tra

Khi phát hiện anomaly, lưu một bản ghi ngắn để người khác có thể tái lập:

- Service và operation.
- Loại metric bất thường: request rate, error rate hoặc duration.
- Time window và timezone.
- Baseline và giá trị quan sát được.
- Điều kiện Trace Search đã dùng.
- Một vài Trace ID đại diện cho baseline, anomaly và error.
- Span ID/Parent Span ID của operation đáng chú ý.
- Dependency nghi vấn và bằng chứng về duration/status.
- Các giả thuyết chưa được xác nhận và dữ liệu cần kiểm tra tiếp.

Không ghi payload, token, thông tin cá nhân hoặc baggage nhạy cảm vào ghi chú điều tra. Dùng Trace ID và span identifiers để tham chiếu dữ liệu trong hệ thống có quyền truy cập.

## Thực hành có hướng dẫn

### Bài 1: từ latency anomaly tới trace

1. Tạo traffic cho một service đã instrument.
2. Mở Monitor và xác định operation có duration tăng.
3. Ghi time window, service, operation và baseline.
4. Mở Trace Search với cùng điều kiện và Min Duration phù hợp.
5. Chọn một trace bình thường và hai trace chậm.
6. So sánh timeline, client/server spans và dependency latency.
7. Ghi Trace ID cùng span có bằng chứng rõ nhất.

### Bài 2: từ error rate tới trace lỗi

1. Tạo một số request thành công và một số request lỗi trong môi trường thử nghiệm.
2. Quan sát error rate trên Monitor.
3. Tìm trace trong cùng service/operation/time window.
4. Kiểm tra status, exception events và error attributes.
5. So sánh trace lỗi với trace thành công cùng operation.
6. Xác định service đầu tiên ghi nhận lỗi và dependency liên quan.

### Bài 3: xác minh Monitor và Trace Search không phải một-một

1. Cấu hình sampling ở mức thấp trong local hoặc staging.
2. Gửi traffic đủ lớn để metrics có thể tổng hợp.
3. So sánh request rate trên Monitor với số trace tìm thấy.
4. Kiểm tra SDK sampling và traces pipeline.
5. Giải thích vì sao metrics và số trace có thể khác nhau.
6. Khôi phục sampling policy ban đầu sau bài tập.

**Kết quả mong đợi:** có thể đi từ một tín hiệu RED cụ thể tới một tập trace có điều kiện rõ ràng, chọn trace đại diện và dùng span để xác định hướng điều tra tiếp theo.

## Checklist vận hành

- [ ] Đã xác nhận service và operation trên Monitor.
- [ ] Đã ghi loại RED anomaly và thời điểm bắt đầu/kết thúc.
- [ ] Đã chọn time window có baseline, anomaly và recovery khi phù hợp.
- [ ] Đã dùng cùng service/operation khi chuyển sang Trace Search.
- [ ] Điều kiện duration/status/tags phù hợp với loại anomaly.
- [ ] Đã chọn trace bình thường, trace điển hình và trace ngoại lệ.
- [ ] Đã kiểm tra Trace ID, Span ID, Parent Span ID và service dependencies.
- [ ] Không suy ra nguyên nhân chỉ từ biểu đồ Monitor hoặc một trace duy nhất.
- [ ] Đã xem xét sampling, filter, retention và query limit.
- [ ] Đã phân biệt lỗi metrics pipeline với lỗi traces pipeline.
- [ ] Đã ghi bằng chứng đủ để người khác tái lập điều tra.

## Nguyên tắc ghi nhớ

Monitor giúp xác định service, operation, thời điểm và loại bất thường qua RED metrics. Trace Search chuyển các thông tin đó thành tập trace bằng cùng service/operation/time window và điều kiện duration hoặc tags phù hợp. Mở trace để kiểm tra span, dependency, status và critical path. Metrics và trace có liên hệ nhưng không phải quan hệ một-một; sampling, aggregation, filter, retention và lỗi pipeline có thể khiến hai góc nhìn khác nhau.

## Tài liệu tham khảo

- [Jaeger Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/) — RED metrics, Monitor tab và kiến trúc SPM.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — metrics backend, traces pipeline và storage/query configuration.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — tìm trace theo service, operation, thời gian, duration và tags.
- [OpenTelemetry Collector Connectors](https://opentelemetry.io/docs/collector/components/connector/) — kết nối traces pipeline với metrics pipeline.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — span, status, attributes, events và quan hệ parent-child.
