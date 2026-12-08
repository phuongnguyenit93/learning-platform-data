# Sức khỏe kho dữ liệu, dung lượng, độ trễ ghi và chỉ mục

Trong Jaeger v2, kho dữ liệu quyết định trace đã tiếp nhận có được lưu bền vững và truy vấn đúng lúc hay không. Một collector vẫn có thể nhận OTLP bình thường trong khi exporter bị nghẽn, backend từ chối ghi hoặc chỉ mục chưa sẵn sàng. Vì vậy, giám sát Jaeger cần theo dõi xuyên suốt đường đi của span: từ receiver, qua processor và exporter, đến backend lưu trữ và lớp truy vấn.

Bài viết này tập trung vào bốn khía cạnh liên quan chặt chẽ với nhau: sức khỏe của backend, dung lượng lưu trữ, độ trễ ghi và chất lượng chỉ mục. Các ví dụ áp dụng cho Jaeger v2 triển khai theo mô hình OpenTelemetry Collector. Tên metric, thành phần exporter và cách cấu hình backend có thể khác nhau theo bản phát hành, bản phân phối và loại kho dữ liệu đang sử dụng; hãy đối chiếu telemetry thực tế của hệ thống trước khi đưa truy vấn hoặc ngưỡng vào vận hành.

## 1. Đường đi của trace và các điểm có thể phát sinh lỗi

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Một pipeline trace điển hình nhận dữ liệu OTLP, áp dụng processor rồi chuyển span tới exporter lưu trữ. Thành phần truy vấn đọc dữ liệu từ kho đã cấu hình.

```mermaid
flowchart LR
    A["Ứng dụng / OpenTelemetry SDK"] -->|"OTLP gRPC hoặc HTTP"| B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Backend lưu trữ")]
    E --> F["Jaeger Query API / UI"]
    G["Metrics và logs của Collector"] -.-> B
    G -.-> C
    G -.-> D
    H["Metrics của backend"] -.-> E
```

Mỗi chặng có một kiểu tín hiệu riêng:

- **Receiver:** số span được chấp nhận và bị từ chối. Nếu lưu lượng đến giảm bất thường, nguyên nhân có thể nằm ở SDK, mạng, cấu hình OTLP hoặc sampling trước khi span đến Jaeger.
- **Processor:** số span được xử lý, loại bỏ hoặc giữ lại trong bộ đệm. Processor như batch có thể gom span trước khi gửi; memory limiter hoặc tail sampling cũng có thể tác động đến lưu lượng và bộ nhớ.
- **Exporter:** số span gửi thành công, số lần gửi thất bại, số lần enqueue thất bại, kích thước hàng đợi và số lần retry. Hàng đợi tăng liên tục thường cho thấy tốc độ ghi thấp hơn tốc độ nhận.
- **Backend:** khả năng tiếp nhận ghi, độ trễ request, lỗi, throttling, dung lượng đĩa, trạng thái phân mảnh hoặc compaction.
- **Query:** khả năng tìm trace, service, operation và tag. Backend ghi thành công chưa chắc đồng nghĩa dữ liệu đã xuất hiện ngay trong kết quả truy vấn.

Cần quan sát cả đường ghi và đường đọc. Nếu chỉ kiểm tra trạng thái tiến trình Jaeger hoặc endpoint health của Collector, ta có thể bỏ sót tình trạng exporter đang tích lũy backlog hay backend đã hết dung lượng.

## 2. Đánh giá sức khỏe kho dữ liệu

Một kho dữ liệu được xem là khỏe khi nhận được ghi, duy trì dữ liệu theo chính sách retention và phục vụ truy vấn trong giới hạn vận hành đã đặt ra. Không nên dùng một chỉ số đơn lẻ như CPU hoặc trạng thái cluster để kết luận.

### 2.1. Các tín hiệu cần theo dõi

| Nhóm | Tín hiệu | Ý nghĩa khi bất thường |
|---|---|---|
| Khả năng ghi | Tốc độ span ghi thành công, lỗi ghi, timeout, retry | Backend từ chối hoặc xử lý chậm dữ liệu |
| Hàng đợi | Số phần tử, sức chứa, tỷ lệ sử dụng, enqueue thất bại | Exporter không theo kịp tốc độ nhận |
| Độ trễ | p50, p95, p99 của thao tác ghi và thời gian từ nhận đến truy vấn được | Span bị lưu chậm hoặc chưa sẵn sàng để tìm kiếm |
| Tài nguyên | Dung lượng đĩa, IOPS, độ trễ đĩa, CPU, RAM, heap và GC | Backend thiếu tài nguyên hoặc chịu áp lực I/O |
| Cấu trúc dữ liệu | Shard/partition, segment, compaction, tombstone hoặc chỉ mục lỗi | Phân phối dữ liệu kém, tác vụ nền bị tồn đọng |
| Khả năng đọc | Độ trễ truy vấn, lỗi truy vấn, số kết quả và trace mới nhất tìm được | Chỉ mục hoặc đường đọc không đáp ứng yêu cầu |

Theo dõi tốc độ theo cửa sổ thời gian ngắn và dài để nhận ra cả đột biến lẫn xu hướng. Ví dụ, lưu lượng ghi tăng trong vài phút có thể là một đợt tải hợp lệ; dung lượng tăng đều qua nhiều ngày có thể báo hiệu retention không hoạt động hoặc khối lượng trace đã thay đổi.

### 2.2. Kiểm tra theo loại backend

Các chỉ số chi tiết phụ thuộc backend mà Jaeger v2 được cấu hình sử dụng. Hãy giám sát bằng exporter hoặc công cụ quản trị chính thức của backend, sau đó liên hệ các tín hiệu đó với metric của Collector.

**Elasticsearch hoặc OpenSearch**

- Trạng thái cluster, shard chưa được gán, shard đang di chuyển và tác vụ cluster đang chờ.
- Dung lượng đĩa trên từng node, các disk watermark và mức sử dụng theo index.
- Tốc độ indexing, thời gian indexing, write rejection, thread pool queue và request timeout.
- JVM heap, garbage collection, CPU, I/O, số kết nối và áp lực bộ nhớ.
- Kích thước shard, số shard trên node, segment, merge và refresh.
- Mapping tăng nhanh, số lượng field hoặc cardinality cao do tag không được kiểm soát.
- Trạng thái rollover và chính sách retention như ILM/ISM nếu hệ thống dùng chúng.

Cluster màu xanh không bảo đảm mọi thao tác ghi đều có độ trễ tốt. Ví dụ, shard có thể vẫn được gán đầy đủ nhưng một node đang gần chạm disk watermark hoặc indexing queue liên tục bị đầy.

**Cassandra**

- Dung lượng đĩa theo node và mức phân bố dữ liệu giữa các node.
- Read/write latency, timeout, lỗi hoặc dropped mutation.
- Số compaction đang chờ, tốc độ compaction, số SSTable và áp lực I/O.
- Trạng thái node, replication factor, consistency level và tiến độ repair.
- TTL và thời gian thực tế để dữ liệu hết hạn được dọn khỏi đĩa.

TTL xác định thời điểm dữ liệu hết hạn về mặt logic; dung lượng vật lý có thể giảm muộn hơn do compaction và hoạt động dọn dẹp. Vì vậy, không nên coi việc đặt TTL là bằng chứng rằng dung lượng sẽ giảm ngay tại thời điểm hết hạn.

**Kho nhúng hoặc lưu trữ cục bộ**

Nếu triển khai dùng backend lưu trữ cục bộ cho môi trường thử nghiệm hoặc một cấu hình đơn nút, cần theo dõi dung lượng filesystem, inode, độ trễ đọc/ghi, lỗi I/O, dung lượng trống và hoạt động compaction. Phải xác minh đặc tính chia sẻ dữ liệu, tính bền vững và khả năng mở rộng của backend cụ thể trước khi dùng mô hình này cho tải production hoặc nhiều replica.

## 3. Ước lượng và quản lý dung lượng

Dung lượng trace phụ thuộc vào số span được lưu, kích thước trung bình của span, thời gian giữ dữ liệu và phần chi phí của backend. Ước lượng theo số trace mỗi giây thường thiếu chính xác nếu số span trên mỗi trace thay đổi lớn.

Có thể bắt đầu bằng công thức:

\[
B_{primary} \approx R_{span} \times S_{disk} \times T
\]

Trong đó:

- \(R_{span}\): số span được lưu trung bình mỗi giây sau các bước sampling và lọc.
- \(S_{disk}\): số byte trung bình trên đĩa cho mỗi span, nên lấy từ số liệu thực tế của backend trong một khoảng đại diện.
- \(T\): thời gian retention tính bằng giây.
- \(B_{primary}\): dung lượng dữ liệu chính ước lượng trước khi tính bản sao và phần dự phòng.

Dung lượng vật lý toàn cụm có thể ước lượng tiếp:

\[
B_{physical} \approx B_{primary} \times RF \times (1 + H)
\]

Trong đó \(RF\) là hệ số bản sao tương ứng với cấu hình backend và \(H\) là tỷ lệ dự phòng cho tăng trưởng, shard/segment, metadata và biến động tải. Nếu \(S_{disk}\) đã được đo từ dung lượng vật lý bao gồm index hoặc bản sao, không nhân lại các phần đó. Cần thống nhất rõ phạm vi đo để tránh tính trùng.

**Ví dụ minh họa:** hệ thống lưu 2.000 span/giây, mỗi span chiếm trung bình 1,5 KB trên đĩa và giữ dữ liệu 7 ngày.

\[
2.000 \times 1.500 \times 604.800
= 1.814.400.000.000 \text{byte}
\]

Dung lượng dữ liệu chính xấp xỉ 1,81 TB theo đơn vị thập phân. Nếu backend có hệ số bản sao 2 và dự phòng vận hành 30%, dung lượng vật lý sơ bộ là:

\[
1,8144 \text{TB} \times 2 \times 1,3
\approx 4,72 \text{TB}
\]

Đây là phép ước lượng ban đầu. Kết quả thực tế còn chịu ảnh hưởng của compression, index, metadata, phân bố dữ liệu, kích thước shard, compaction, replication và thời gian dọn dữ liệu hết hạn. Hãy đo \(S_{disk}\) từ tải đại diện và so sánh dự báo với tốc độ tăng dung lượng thực tế.

### 3.1. Những yếu tố làm thay đổi tốc độ tăng dữ liệu

- **Lưu lượng span:** số request tăng, số service tăng hoặc một service phát sinh nhiều span hơn sẽ làm dung lượng tăng.
- **Sampling:** thay đổi tỷ lệ head sampling hoặc tail sampling làm thay đổi số trace được lưu. Phải phân biệt giảm dữ liệu do sampling có chủ đích với mất span ngoài ý muốn.
- **Kích thước span:** nhiều attribute, event, link hoặc giá trị tag dài làm tăng dung lượng và chi phí index.
- **Retention:** giữ trace lâu hơn làm tăng dữ liệu tích lũy; xóa dữ liệu có thể bị trễ do cơ chế backend.
- **Replication và index:** số bản sao, metadata, index phụ và cấu trúc shard/segment làm dung lượng vật lý lớn hơn dữ liệu đầu vào.
- **Độ lệch tải:** một tenant, service hoặc khoảng thời gian có thể tạo phần lớn dữ liệu và làm một số shard/partition nóng hơn phần còn lại.

Nên lập dự báo theo ít nhất ba kịch bản: tải bình thường, tải đỉnh và tăng trưởng dự kiến. Với mỗi kịch bản, ghi rõ tốc độ span, kích thước span, retention, replication và mức dự phòng. Dùng số liệu theo ngày hoặc theo tuần để hiệu chỉnh dự báo.

### 3.2. Kiểm soát dung lượng

Thiết lập retention phù hợp với nhu cầu điều tra sự cố và giới hạn chi phí. Trước khi rút ngắn retention, cần xác nhận yêu cầu lưu trữ, chính sách dữ liệu và khả năng truy vết của các nhóm sử dụng.

Giới hạn cardinality và chuẩn hóa attribute giúp tránh tạo quá nhiều field hoặc giá trị index khác nhau. Chỉ giữ các tag cần thiết cho tìm kiếm và phân tích; dữ liệu không cần index có thể được xử lý theo khả năng của backend. Sampling cần được thiết kế theo mục tiêu quan sát, tránh giảm tỷ lệ quá mức khiến trace của lỗi hiếm không còn được lưu.

Theo dõi dung lượng theo node và index/tenant, không chỉ tổng dung lượng toàn cụm. Tổng dung lượng còn trống có thể trông an toàn trong khi một node cụ thể đã chạm watermark hoặc một partition đang quá tải.

## 4. Độ trễ ghi và áp lực hàng đợi

Độ trễ ghi thể hiện thời gian backend cần để tiếp nhận và xử lý dữ liệu. Trong pipeline, cần phân biệt:

1. Thời gian receiver tiếp nhận span.
2. Thời gian processor xử lý hoặc chờ gom batch.
3. Thời gian exporter đưa dữ liệu vào hàng đợi và gửi đi.
4. Thời gian backend xác nhận thao tác ghi.
5. Độ trễ từ lúc span được nhận đến lúc có thể tìm thấy qua Jaeger Query.

Một backend có thể xác nhận ghi nhanh nhưng chỉ mục cần thêm thời gian refresh hoặc xử lý nền trước khi truy vấn thấy dữ liệu. Vì vậy, latency của request ghi và độ trễ hiển thị trace là hai SLI khác nhau.

### 4.1. Đọc tín hiệu exporter

Với pipeline dựa trên OpenTelemetry Collector, hãy quan sát các metric nội bộ về số span được nhận, số span gửi thành công, số span gửi thất bại, enqueue thất bại và hàng đợi exporter. Một số bản Collector phát hành các metric có tên như `otelcol_receiver_accepted_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_queue_size` và `otelcol_exporter_queue_capacity`. Tên và nhãn metric có thể thay đổi theo phiên bản hoặc cấu hình telemetry; hãy kiểm tra endpoint metrics đang chạy trước khi sử dụng.

Ví dụ PromQL dưới đây minh họa cách đọc counter và mức sử dụng hàng đợi khi các metric tương ứng được bật:

```promql
# Tốc độ span được exporter gửi thành công
sum(rate(otelcol_exporter_sent_spans[5m]))

# Tốc độ span gửi thất bại
sum(rate(otelcol_exporter_send_failed_spans[5m]))

# Tỷ lệ sử dụng hàng đợi exporter
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

Đọc các biểu đồ cùng nhau:

- Nếu span nhận tăng, span gửi thành công giảm và queue tăng, exporter hoặc backend có thể đang nghẽn.
- Nếu queue đầy và enqueue failure tăng, dữ liệu mới có nguy cơ không vào được hàng đợi.
- Nếu send failure tăng nhưng queue chưa đầy, hãy kiểm tra retry, timeout, kết nối mạng và lỗi backend.
- Nếu receiver accepted giảm trong khi exporter vẫn khỏe, cần kiểm tra nguồn phát, sampling, filter và receiver.
- Nếu exporter báo gửi thành công nhưng trace mới chưa truy vấn được, hãy kiểm tra thời gian indexing/refresh, alias hoặc đường đọc.

Không cộng các counter có cùng ý nghĩa từ nhiều replica mà không xử lý nhãn đúng cách. Với metric theo instance, dùng `sum(rate(...[5m]))` để tổng hợp tốc độ; khi cần xác định replica lỗi, giữ lại nhãn instance hoặc pod.

### 4.2. Đo độ trễ ghi

Ưu tiên histogram hoặc metric latency do exporter/backend cung cấp để tính p50, p95 và p99. Trung bình có thể che khuất một nhóm request chậm. Nếu backend chỉ cung cấp tổng thời gian và tổng số request, có thể tính trung bình gần đúng:

\[
L_{avg} = \frac{\Delta \text{write time}}{\Delta \text{write requests}}
\]

Chỉ so sánh các metric có cùng phạm vi và đơn vị. Ví dụ, latency request bulk của backend không tương đương latency của từng span, vì một request có thể chứa nhiều span.

Đặt SLO cho độ trễ ghi và độ trễ trace có thể truy vấn dựa trên yêu cầu điều tra sự cố. Theo dõi cả độ trễ và tỷ lệ lỗi; latency thấp trong khi nhiều span bị loại bỏ không phải là tình trạng khỏe.

### 4.3. Nguyên nhân thường gặp khi ghi chậm

- Backend gần hết dung lượng hoặc bị disk watermark hạn chế ghi.
- Shard/partition phân bố không đều, tạo node nóng.
- Quá nhiều shard nhỏ, segment hoặc tác vụ merge/compaction tồn đọng.
- Batch quá lớn làm request tốn thời gian hoặc vượt giới hạn payload; batch quá nhỏ làm tăng overhead request.
- Backend bị giới hạn thread pool, connection pool hoặc write throughput.
- Mapping/field cardinality tăng nhanh do attribute không được chuẩn hóa.
- Mạng có packet loss, timeout hoặc kết nối không ổn định.
- CPU, heap, garbage collection hoặc I/O của backend đã bão hòa.

Tăng số consumer hoặc kích thước queue không tự giải quyết được backend chậm. Queue lớn hơn chỉ trì hoãn thời điểm đầy queue và làm tăng bộ nhớ cần thiết. Trước khi thay đổi batch, concurrency hoặc queue capacity, cần xác định backend đang bị giới hạn bởi CPU, đĩa, mạng, shard hay cấu hình request.

## 5. Chất lượng chỉ mục và khả năng truy vấn

Jaeger cần các cấu trúc chỉ mục để tìm kiếm trace theo service, operation, thời gian và tag. Chỉ mục giúp truy vấn hiệu quả nhưng cũng tiêu tốn dung lượng và tài nguyên ghi. Một thay đổi về schema, mapping hoặc cardinality có thể làm tăng chi phí indexing mà không làm số span tăng tương ứng.

Theo dõi các khía cạnh sau:

- **Trạng thái chỉ mục:** index/partition tồn tại đúng khoảng thời gian, có thể ghi và có thể đọc.
- **Tính sẵn sàng:** alias hoặc cấu hình truy vấn trỏ tới đúng index; shard/partition cần thiết đều khả dụng.
- **Độ trễ cập nhật:** khoảng thời gian từ khi ghi được xác nhận đến khi trace xuất hiện trong tìm kiếm.
- **Tốc độ tăng kích thước:** so sánh tốc độ tăng index với tốc độ span và dự báo.
- **Chất lượng schema:** mapping lỗi, field vượt giới hạn, kiểu dữ liệu không nhất quán hoặc cardinality quá cao.
- **Tác vụ nền:** refresh, merge, compaction, rollover và xóa dữ liệu hết hạn có hoàn thành đúng nhịp không.

Đối với Elasticsearch/OpenSearch, kiểm tra trạng thái index, shard, mapping, alias, refresh và rollover. Với Cassandra, xem schema/keyspace, partition distribution, SSTable, compaction, TTL và repair. Tên thao tác và chỉ số cụ thể tùy backend.

Một bài kiểm tra end-to-end hữu ích là phát một trace kiểm thử có trace ID đã biết, xác nhận Collector nhận và exporter ghi thành công, sau đó truy vấn trace ID qua Jaeger Query. Ghi lại thời gian từ lúc gửi đến lúc truy vấn tìm thấy trace. Thực hiện bài kiểm tra với một service/tenant đại diện và tránh đưa dữ liệu kiểm thử nhạy cảm vào môi trường production.

## 6. Dashboard và cảnh báo vận hành

Dashboard nên giúp người trực ca trả lời nhanh ba câu hỏi: dữ liệu có đang đi vào không, backend có đang theo kịp không và trace mới có truy vấn được không.

Một dashboard cơ bản có thể chia thành các hàng:

| Hàng dashboard | Biểu đồ nên có |
|---|---|
| Ingestion | Span accepted, refused, processed và exported theo thời gian |
| Exporter | Queue size/capacity, send failure, enqueue failure, retry |
| Write path | Write request rate, latency p50/p95/p99, timeout và rejection |
| Storage | Dung lượng theo node/index, disk watermark, CPU, RAM/heap, I/O |
| Index | Shard/partition health, indexing rate, pending task, compaction/merge |
| Query | Query rate, latency, error rate và độ trễ trace mới có thể tìm thấy |

Cảnh báo nên dựa trên SLO và ngưỡng vận hành đã đo trong môi trường thực tế. Các tình huống đáng cảnh báo gồm:

- Tốc độ gửi thất bại hoặc enqueue thất bại lớn hơn 0 trong một khoảng thời gian đủ dài để loại trừ nhiễu ngắn hạn.
- Hàng đợi exporter tăng liên tục, tiến gần sức chứa hoặc không giảm sau khi tải trở lại bình thường.
- p95/p99 write latency vượt SLO hoặc tăng đồng thời với backend rejection.
- Dung lượng node tiến gần disk watermark hoặc thời gian dự kiến hết dung lượng ngắn hơn thời gian xử lý sự cố.
- Shard/partition không khả dụng, tác vụ indexing/compaction tồn đọng hoặc retention không dọn được dữ liệu.
- Trace kiểm thử không xuất hiện trong Jaeger Query trong giới hạn thời gian đã đặt.

Không dùng một ngưỡng phần trăm cố định cho mọi cluster. Ví dụ, queue sử dụng 70% có thể chấp nhận trong một đợt tải ngắn nhưng đáng lo nếu kéo dài và tiếp tục tăng. Cần kết hợp mức hiện tại, tốc độ tăng, dung lượng còn lại và thời gian khôi phục dự kiến.

## 7. Quy trình chẩn đoán khi trace bị thiếu hoặc xuất hiện chậm

Khi người dùng báo không tìm thấy trace, thực hiện theo trình tự để khoanh vùng:

1. **Xác nhận phạm vi tìm kiếm.** Kiểm tra trace ID, khoảng thời gian, service, tenant và môi trường. Đối chiếu múi giờ và đồng hồ hệ thống nếu thời gian truy vấn có vẻ lệch.
2. **Kiểm tra nguồn phát.** Xác nhận SDK đang export OTLP, endpoint và giao thức đúng, sampling/filter không loại trace cần kiểm tra.
3. **Kiểm tra receiver và processor.** So sánh số span accepted, refused, processed và dropped. Tìm lỗi decode, giới hạn kích thước, memory limiter hoặc tail sampling.
4. **Kiểm tra exporter.** Xem queue, send failure, enqueue failure, retry và log lỗi. Nếu queue tăng, xác định exporter đang chờ backend hay gặp vấn đề kết nối.
5. **Kiểm tra backend ghi.** Xem write latency, rejection, timeout, dung lượng, shard/partition và tài nguyên node.
6. **Kiểm tra chỉ mục và retention.** Xác nhận dữ liệu chưa hết hạn, index/alias đúng, tác vụ refresh/rollover/compaction bình thường và schema tương thích.
7. **Kiểm tra đường truy vấn.** Xác nhận Jaeger Query dùng đúng backend và tenant, sau đó tìm theo trace ID. So sánh thời gian ghi thành công với thời gian trace xuất hiện.
8. **Đối chiếu bằng trace kiểm thử.** Nếu có thể, phát một trace mới với ID đã biết và theo dõi nó qua từng chặng để phân biệt lỗi cũ trong dữ liệu với lỗi đang xảy ra.

Một số mẫu triệu chứng giúp định hướng nhanh:

| Triệu chứng | Vùng cần kiểm tra đầu tiên |
|---|---|
| Accepted giảm, exporter không lỗi | SDK, OTLP endpoint, sampling và processor |
| Accepted ổn định, queue tăng, send failure tăng | Exporter, mạng và backend ghi |
| Queue ổn định, backend ghi thành công, trace xuất hiện muộn | Refresh/indexing hoặc đường truy vấn |
| Một số service mất trace, service khác bình thường | Sampling/filter theo service, tenant hoặc shard nóng |
| Dung lượng tăng nhanh nhưng span rate ổn định | Kích thước span, attribute, replication, index và retention |
| Query chậm nhưng write latency bình thường | Search load, shard/partition, cardinality và tài nguyên đọc |

Khi khắc phục, ưu tiên xử lý nguyên nhân gây nghẽn hoặc lỗi ghi. Chỉ tăng queue, batch hoặc concurrency sau khi đã kiểm tra giới hạn tài nguyên và khả năng tiếp nhận của backend. Sau thay đổi, xác nhận queue giảm, tỷ lệ gửi thành công phục hồi, write latency trở lại SLO và trace mới xuất hiện qua truy vấn.

## 8. Thực hành vận hành bền vững

Để giữ kho trace ổn định theo thời gian:

- Ghi nhận baseline của span rate, kích thước span, write latency, query latency và tốc độ tăng dung lượng sau mỗi lần thay đổi tải.
- Định kỳ so sánh dung lượng dự báo với dung lượng thực tế theo node và index/tenant.
- Kiểm tra retention, rollover, TTL và tác vụ xóa dữ liệu bằng kết quả thực tế, không chỉ bằng cấu hình.
- Theo dõi thay đổi sampling và attribute cùng với biến động dung lượng để giải thích được nguyên nhân.
- Kiểm tra dashboard và cảnh báo bằng các tình huống có kiểm soát như backend chậm, queue tăng hoặc index không khả dụng trong môi trường thử nghiệm.
- Lưu lại trace kiểm thử và thời gian truy vấn được như một phép đo end-to-end.
- Sau khi nâng cấp Jaeger v2, OpenTelemetry Collector hoặc backend, xác minh lại tên metric, nhãn, component và hành vi indexing trước khi dùng lại dashboard/cảnh báo cũ.

Sức khỏe kho dữ liệu Jaeger không chỉ là trạng thái “đang chạy”. Nó thể hiện ở việc span được tiếp nhận và ghi bền vững, dung lượng còn đủ cho retention dự kiến, hàng đợi không tích lũy, độ trễ ghi nằm trong SLO và chỉ mục cho phép tìm thấy trace mới đúng thời hạn. Theo dõi đồng thời các tín hiệu của Collector, backend và Jaeger Query giúp phát hiện sớm điểm nghẽn, phân biệt mất dữ liệu với chậm indexing và giữ khả năng điều tra sự cố khi hệ thống tăng trưởng.
