# Thử nghiệm backend gián đoạn để đánh giá queue, retry và dữ liệu bị mất

Khi backend lưu trữ Jaeger tạm thời không khả dụng, pipeline vẫn có thể nhận span từ ứng dụng trong một khoảng thời gian. Dữ liệu có được giữ lại hay bị mất phụ thuộc vào vị trí đặt queue, loại queue, chính sách retry, thời lượng gián đoạn, tốc độ phát sinh span và khả năng ghi bù sau khi backend phục hồi. Một thử nghiệm có kiểm soát giúp xác định giới hạn thực tế thay vì suy luận chỉ từ cấu hình.

Jaeger v2 dựa trên OpenTelemetry Collector: receiver tiếp nhận OTLP, processor xử lý span và exporter chuyển dữ liệu đến storage backend. Trong một số kiến trúc còn có Collector agent hoặc gateway ở trước Jaeger. Queue và retry thuộc về exporter cụ thể ở từng hop. Vì vậy, cần phân biệt lỗi kết nối đến Jaeger OTLP receiver với lỗi từ Jaeger storage exporter đến backend. Queue ở gateway có thể giữ dữ liệu khi Jaeger không nhận được OTLP, nhưng không tự động bảo vệ dữ liệu mà Jaeger đã nhận nếu backend phía sau Jaeger bị gián đoạn.

Bài thực hành này xây dựng baseline, gây gián đoạn backend trong môi trường cô lập, quan sát queue/retry, khôi phục backend và đối chiếu số span thực sự truy vấn được. Mục tiêu là xác định rõ dữ liệu nào được giữ, dữ liệu nào bị loại bỏ, có bản ghi trùng hay không và thời gian cần để xử lý backlog.

## 1. Mục tiêu và phạm vi thử nghiệm

Sau bài thực hành, người vận hành cần trả lời được:

- Khi backend ngừng nhận ghi, receiver còn nhận span hay bắt đầu từ chối?
- Exporter có queue hay không, queue nằm ở thành phần nào và đo theo request, item hay byte?
- Retry có tiếp tục trong suốt thời gian outage hay dừng khi đạt giới hạn thời gian?
- Queue có đầy không; enqueue failure hoặc dropped span xuất hiện khi nào?
- Queue nằm trong RAM hay được lưu bền vững trên đĩa?
- Sau khi backend phục hồi, backlog có được gửi hết và tốc độ ghi bù là bao nhiêu?
- Restart Collector trong lúc outage có làm mất queue không?
- Có span bị gửi lại hoặc ghi trùng sau retry hay không?
- Những giới hạn nào cần đưa vào SLO, cảnh báo và quy trình vận hành?

Phạm vi nên là một Jaeger v2 thử nghiệm cùng backend storage riêng, hoặc một namespace/cluster lab có thể gây gián đoạn mà không ảnh hưởng người dùng. Không thực hiện thao tác dừng backend, chặn mạng hay làm đầy queue trên production để thử nghiệm.

## 2. Mô hình và ranh giới queue

Một topology tối thiểu:

```mermaid
flowchart LR
    A["Ứng dụng phát trace kiểm thử"] --> B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Exporter và sending queue"]
    D --> E[("Jaeger storage backend")]
    E --> F["Jaeger Query"]
    G["Prometheus / dashboard"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    H["Trace ID ledger"] --> I["Đối chiếu kết quả"]
    F --> I
```

Nếu có Collector gateway trước Jaeger, thêm một queue ở exporter của gateway. Ghi rõ queue đó bảo vệ chặng gateway-to-Jaeger. Queue tại Jaeger storage exporter, nếu component và phiên bản hỗ trợ, mới trực tiếp bảo vệ chặng Jaeger-to-storage.

### 2.1. Phân biệt hai loại gián đoạn

| Điểm gián đoạn | Thành phần phát hiện lỗi | Queue có thể giữ dữ liệu |
|---|---|---|
| Jaeger OTLP receiver không truy cập được | SDK hoặc upstream Collector exporter | Queue của SDK/upstream Collector |
| Jaeger vẫn nhận OTLP nhưng storage backend không ghi được | Jaeger storage exporter | Queue/retry của Jaeger exporter nếu được hỗ trợ |
| Storage đã ghi nhưng Query tạm thời không truy cập được | Jaeger Query hoặc đường đọc | Queue ghi không giải quyết lỗi truy vấn |
| Backend ghi chậm, chưa ngừng hẳn | Exporter và backend | Queue hấp thụ chênh lệch tốc độ trong giới hạn |
| Queue hoặc tiến trình Collector bị restart | Thành phần sở hữu queue | Queue RAM có thể mất; persistent queue có thể khôi phục nếu cấu hình đúng |

Đây là điểm quan trọng nhất của bài lab: nếu muốn đo tác động của storage outage, phải quan sát đúng exporter đang ghi vào storage. Việc làm Jaeger OTLP receiver không truy cập được chỉ kiểm tra khả năng buffer ở phía client hoặc Collector upstream.

### 2.2. Xác định exporter có hỗ trợ queue/retry

OpenTelemetry Collector có cơ chế exporter helper hỗ trợ sending queue và retry cho nhiều exporter, nhưng không nên giả định mọi exporter trong mọi bản build đều hỗ trợ giống nhau. Trước khi thử:

1. Xác định đúng tên exporter đang ghi vào backend.
2. Kiểm tra tài liệu của component và phiên bản Jaeger v2/Collector đang chạy.
3. Xác nhận cấu hình có chấp nhận các trường queue và retry.
4. Kiểm tra metric queue, retry và lỗi gửi thực tế được phát ra.
5. Nếu Jaeger storage exporter không hỗ trợ queue hoặc persistent queue, ghi rõ giới hạn đó trong kết quả; queue ở upstream chỉ bảo vệ hop upstream đang sở hữu nó.

Không thêm cấu hình queue vào một component chỉ vì một exporter khác có trường tương tự. Cấu hình không được hỗ trợ có thể làm tiến trình không khởi động hoặc tạo cảm giác sai rằng dữ liệu đã được buffer.

## 3. Chuẩn bị môi trường lab

Tách workload kiểm thử khỏi dữ liệu thật. Dùng namespace riêng, backend riêng hoặc một cụm thử nghiệm có thể phục hồi. Chuẩn bị các thành phần:

- Jaeger v2 với cấu hình receiver, processor, storage exporter và Query đã biết.
- Backend storage phù hợp với cấu hình Jaeger.
- Một ứng dụng phát trace có thể điều khiển tốc độ và thời lượng.
- Một Collector upstream nếu cần thử queue ở hop gửi OTLP đến Jaeger.
- Prometheus hoặc hệ thống thu thập metrics của Collector và backend.
- Công cụ gây outage có thể bật/tắt rõ ràng, chẳng hạn dừng backend lab hoặc áp dụng policy chặn đúng kết nối trong namespace thử nghiệm.
- Một trace ID ledger để ghi danh sách trace/span được phát ra.

Ghi lại phiên bản Jaeger, Collector, backend, cấu hình queue, retry, batch, sampling và storage. Không thay đổi nhiều biến giữa các lần chạy; nếu thay đổi, lưu lại cấu hình của từng lần để so sánh.

### 3.1. Cố định điều kiện đầu vào

Để kết quả phản ánh đúng queue và retry:

- Dùng sampling xác định và cố định; tốt nhất giữ toàn bộ trace kiểm thử trong lab.
- Tắt các filter hoặc tail-sampling rule có thể loại span trong thời gian thử.
- Dùng service name và attribute riêng, ví dụ service.name=queue-outage-lab.
- Tạo trace ID và span ID duy nhất hoặc lưu ledger của từng ID.
- Giữ tốc độ phát span ổn định trong từng pha.
- Đảm bảo đồng hồ ứng dụng, Collector và backend được đồng bộ.
- Đặt batch size cố định hoặc ghi lại rõ giá trị đang dùng.
- Không chạy workload không liên quan trên backend trong lúc đo.

Nếu sampling, filter hoặc batch thay đổi giữa các lần chạy, số span đầu vào và số span ghi được không còn so sánh trực tiếp.

### 3.2. Ghi lại baseline

Trước khi gây outage, phát một đợt trace ngắn và xác nhận:

1. Ứng dụng gửi đủ số trace/span đã định.
2. Receiver chấp nhận span.
3. Exporter gửi thành công và queue trở về mức nền.
4. Backend ghi dữ liệu bình thường.
5. Jaeger Query tìm được trace ID trong ledger.
6. Không có lỗi retry, enqueue failure hoặc dropped span ngoài dự kiến.

Baseline xác nhận đường đi hoạt động khi backend khỏe. Nếu baseline đã thiếu trace, phải xử lý vấn đề đó trước khi thử outage.

## 4. Xác định queue và retry cần đo

Queue hấp thụ chênh lệch giữa tốc độ nhận và tốc độ exporter có thể gửi. Retry giúp gửi lại khi lỗi có khả năng tạm thời. Cả hai đều có giới hạn.

### 4.1. Queue trong bộ nhớ và queue bền vững

| Loại queue | Hành vi | Rủi ro cần đo |
|---|---|---|
| In-memory queue | Giữ request trong RAM của tiến trình | Mất phần backlog chưa gửi nếu process/pod bị dừng đột ngột |
| Persistent queue | Ghi phần tử queue vào storage bền vững được cấu hình | Có thể khôi phục sau restart, nhưng phụ thuộc filesystem/PV, flush và tính toàn vẹn dữ liệu |
| Queue không bật | Exporter gửi trực tiếp hoặc dùng cơ chế nội bộ khác | Lỗi backend có thể truyền ngược về pipeline và gây drop/backpressure tùy component |

Persistent queue thường cần storage extension và một thư mục lưu trữ được mount trên volume bền vững. Nếu thư mục nằm trên filesystem tạm của container, queue vẫn có thể mất khi Pod được tạo lại. Cần xác minh đường dẫn, quyền ghi, dung lượng volume và cách mount qua rollout.

Queue bền vững cũng không phải bảo đảm tuyệt đối: volume có thể đầy, hỏng hoặc không được gắn lại; dữ liệu vẫn có thể bị loại bỏ khi retry hết hạn hoặc queue vượt giới hạn.

### 4.2. Chính sách retry

Retry thường áp dụng cho lỗi được xem là có thể phục hồi như timeout, lỗi mạng hoặc backend tạm thời không sẵn sàng. Cấu hình thường có các tham số:

- enabled: bật hoặc tắt retry.
- initial_interval: thời gian chờ ban đầu trước khi thử lại.
- max_interval: giới hạn thời gian giữa các lần thử.
- max_elapsed_time: tổng thời gian tối đa tiếp tục retry trước khi từ bỏ request.

Tên trường và cách diễn giải có thể thay đổi theo phiên bản/component. Hãy kiểm tra cấu hình thực tế của exporter đang dùng. Retry không sửa được lỗi cấu hình kéo dài như sai endpoint, sai certificate hoặc thiếu quyền; nó chỉ lặp lại request và có thể làm tăng tải khi backend vừa phục hồi.

### 4.3. Ví dụ cấu hình minh họa cho Collector upstream

Đoạn sau minh họa một OpenTelemetry Collector upstream gửi OTLP tới Jaeger v2 receiver. Nó kiểm tra queue ở chặng upstream-to-Jaeger; nó không tự chứng minh Jaeger storage exporter có queue khi backend phía sau Jaeger ngừng hoạt động.

```yaml
extensions:
  file_storage/jaeger_queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    sending_queue:
      enabled: true
      storage: file_storage/jaeger_queue
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/jaeger_queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger]
```

Đây là ví dụ minh họa cho Collector upstream; phải đối chiếu schema, component và phiên bản thực tế trước khi dùng. Thư mục queue cần được mount trên volume phù hợp nếu muốn thử khả năng khôi phục qua restart. Cấu hình TLS, authentication, limits và resource của tiến trình cũng phải được bổ sung theo môi trường lab.

Nếu thử queue trong Jaeger v2 storage exporter, dùng đúng tên exporter và storage extension theo cấu hình Jaeger đang chạy, rồi xác minh component có hỗ trợ sending_queue, retry_on_failure và persistent storage hay không. Không dùng đoạn cấu hình upstream để kết luận về queue nội bộ của Jaeger.

## 5. Thiết kế số liệu và cách tính dung lượng queue

Cần đo cả tốc độ đầu vào, tốc độ ghi thành công, queue và dữ liệu cuối cùng có thể truy vấn.

### 5.1. Số liệu cần thu thập

| Nhóm | Tín hiệu | Mục đích |
|---|---|---|
| Receiver | Accepted/refused spans | Biết dữ liệu có đến Collector hay không |
| Processor | Processed/dropped spans | Phát hiện filter hoặc memory limiter loại span |
| Exporter | Sent spans, send failures, enqueue failures | Đo khả năng gửi và lỗi |
| Queue | Queue size, capacity, utilization | Biết backlog và nguy cơ đầy |
| Retry | Số lần thử, thời gian chờ, lỗi cuối cùng | Xác định retry có tiếp tục và phục hồi không |
| Backend | Write rate, write latency, rejection, timeout | Đo khả năng tiếp nhận dữ liệu |
| Query | Trace tìm thấy, query error, query latency | Xác nhận dữ liệu thực sự đọc được |
| Runtime | Restart, OOM, disk/PV usage | Tìm nguyên nhân mất queue |

Các bản OpenTelemetry Collector có thể phát metric với tên như otelcol_receiver_accepted_spans, otelcol_exporter_sent_spans, otelcol_exporter_send_failed_spans, otelcol_exporter_enqueue_failed_spans, otelcol_exporter_queue_size và otelcol_exporter_queue_capacity. Tên metric, label và cách tính có thể thay đổi theo phiên bản hoặc cấu hình telemetry; xác minh endpoint metrics trước khi viết dashboard.

### 5.2. Ước lượng queue cần thiết

Nếu queue đo theo batch/request và tốc độ vào là \(R_b\) batch/giây, thời gian outage dự kiến là \(T_o\) giây, hệ số dự phòng là \(F\), có thể ước lượng:

\[
Q_{required} \ge R_b \times T_o \times F
\]

Nếu queue đo theo item hoặc byte, phải đổi tốc độ đầu vào sang đúng đơn vị đó. Không lấy spans/giây nhân thẳng với thời gian rồi so sánh với queue_size nếu queue thực tế đếm request/batch.

Ví dụ, exporter tạo 20 batch/giây, cần chịu outage 5 phút và chọn hệ số dự phòng 1,5:

\[
Q_{required} \ge 20 \times 300 \times 1,5 = 9.000\ \text{batch}
\]

Nếu queue đếm request, kết quả này là ước lượng 9.000 request. Nếu batch size thay đổi, cần đo lại số request và kích thước thực tế.

Với queue theo byte, dùng:

\[
B_{required} \ge R_{bytes} \times T_o \times F
\]

Đo kích thước dữ liệu queue thực tế vì encoding, metadata và overhead có thể làm kích thước lưu lớn hơn payload span ban đầu.

### 5.3. Ước lượng thời gian xả backlog

Khi backend phục hồi, tốc độ ghi phải lớn hơn tốc độ dữ liệu mới đến thì backlog mới giảm. Nếu backlog có \(B_q\) đơn vị, backend ghi bền vững ở tốc độ \(W\), và dữ liệu mới tiếp tục đến ở tốc độ \(R\), với \(W > R\):

\[
T_{drain} \approx \frac{B_q}{W-R}
\]

Nếu \(W \le R\), backlog không thể giảm về 0 trong khi tải mới duy trì ở mức đó. Cần tăng năng lực backend, giảm tốc độ đầu vào hoặc duy trì giới hạn tải phù hợp.

Ví dụ backlog 12.000 batch, backend có thể ghi 80 batch/giây và hệ thống tiếp tục tạo 20 batch/giây:

\[
T_{drain} \approx \frac{12.000}{80-20} = 200\ \text{giây}
\]

Đây là ước lượng tuyến tính. Retry, batch biến động, throttling và compaction có thể làm thời gian thực tế dài hơn.

## 6. Thực hiện thử nghiệm theo từng pha

Mỗi lần chạy cần có mã thử nghiệm riêng, thời điểm bắt đầu/kết thúc và ledger trace ID. Chỉ gây outage trên backend lab hoặc đúng đường mạng thử nghiệm đã được cô lập.

### Pha A — Baseline khi backend khỏe

1. Tạo namespace/index thử nghiệm mới theo cách backend hỗ trợ.
2. Ghi lại cấu hình Jaeger, queue, retry, batch, sampling và phiên bản.
3. Phát một số lượng trace xác định, ví dụ 10.000 trace với tốc độ ổn định.
4. Ghi trace ID/span ID đã phát vào ledger.
5. Chờ exporter gửi hết; xác nhận queue trở về gần 0.
6. Truy vấn các trace theo run ID và đối chiếu số lượng.

Kết quả baseline cần có số trace phát, span phát, receiver accepted, exporter sent, số trace truy vấn được và thời gian hoàn tất. Không tiếp tục nếu số liệu không khớp trong điều kiện backend khỏe.

### Pha B — Outage ngắn hơn giới hạn queue/retry

1. Bắt đầu phát trace với tốc độ đã cố định.
2. Xác nhận receiver và exporter đang hoạt động.
3. Gây gián đoạn backend lab trong thời lượng ngắn hơn thời gian queue/retry được thiết kế để chịu.
4. Tiếp tục phát trace trong suốt outage.
5. Theo dõi queue size, queue utilization, send failure, retry và log backend.
6. Khôi phục backend và chờ exporter gửi bù.
7. Đợi queue về mức nền rồi truy vấn trace ID trong ledger.

Kết quả mong đợi nếu queue và retry hoạt động đúng: backlog tăng trong outage, retry tiếp tục theo policy, queue không đầy, sau phục hồi exporter gửi bù và các trace trong ledger có thể truy vấn. Nếu queue không tăng mà dữ liệu mất, cần xác định lỗi xảy ra trước queue, queue không bật hoặc exporter không nhận request.

### Pha C — Outage dài hơn giới hạn retry

Lặp lại với thời lượng outage vượt max_elapsed_time hoặc giới hạn retry tương ứng của component.

Quan sát:

- Request có bị từ bỏ khi vượt thời gian retry tối đa không?
- Send failure hoặc dropped span có tăng không?
- Queue có giữ request sau khi retry hết hạn hay loại bỏ nó?
- Log có chỉ rõ nguyên nhân cuối cùng không?
- Sau phục hồi, các trace bị từ bỏ có được gửi lại không?

Không giả định queue sẽ giữ vô thời hạn khi retry hết hạn. Hành vi cuối cùng phụ thuộc exporter helper và component; phải xác nhận qua metrics, log và ledger. Đây là phép thử quan trọng để xác định giới hạn chịu outage thực tế.

### Pha D — Queue overflow

Đặt queue capacity nhỏ trong lab hoặc tăng tốc độ phát để queue đầy trong outage. Không cố tình làm đầy filesystem dùng chung hoặc volume production.

Quan sát:

1. Queue đạt bao nhiêu phần trăm capacity trước khi lỗi?
2. Enqueue failure xuất hiện ở thời điểm nào?
3. Receiver có backpressure hoặc bắt đầu từ chối span không?
4. SDK có retry, block hay drop khi Collector không nhận được?
5. Bộ nhớ và disk usage thay đổi ra sao?
6. Khi backend phục hồi, queue có drain và hệ thống có trở về baseline không?

Queue đầy có thể khiến dữ liệu mới không được enqueue. Tùy pipeline, backpressure có thể truyền ngược đến receiver/SDK hoặc span bị loại bỏ. Ghi lại chính xác thành phần đầu tiên báo lỗi thay vì quy mọi trường hợp thành “backend làm mất trace”.

### Pha E — Restart tiến trình trong outage

Chạy hai biến thể riêng:

- **E1 — In-memory queue:** giữ backend outage, chờ queue có backlog rồi restart Pod/Collector lab. Sau khi tiến trình trở lại, kiểm tra phần backlog còn tồn tại và ledger nào không còn truy vấn được.
- **E2 — Persistent queue:** lặp lại với file-backed queue trên PersistentVolume. Restart Pod trong khi volume vẫn được gắn lại đúng cách, sau đó kiểm tra queue được phục hồi và drain.

Nếu E2 mất dữ liệu, kiểm tra queue có thực sự dùng storage extension hay không, thư mục có nằm trên PV không, quyền filesystem, mount path, lifecycle của volume và log khôi phục. Persistent queue không có tác dụng nếu volume bị xóa cùng Pod hoặc cấu hình exporter không tham chiếu storage đó.

### Pha F — Backend phục hồi nhưng ghi chậm

Thay vì tắt hoàn toàn backend, mô phỏng năng lực ghi thấp hơn tốc độ đầu vào trong lab. Quan sát queue có tiếp tục tăng không và thời gian drain sau khi tăng throughput.

Pha này mô phỏng tình huống thực tế như backend throttling, disk I/O cao, shard nóng hoặc compaction. Một backend healthy về trạng thái cluster vẫn có thể không đủ throughput để xử lý backlog.

## 7. Cách gây gián đoạn an toàn

Chọn một phương pháp có thể đảo ngược và giới hạn trong lab:

- Dừng backend storage thử nghiệm trong một khoảng thời gian đã định.
- Scale workload backend lab về 0 rồi khôi phục replica ban đầu.
- Dùng NetworkPolicy chỉ áp dụng cho Pod thử nghiệm để chặn đúng kết nối exporter đến backend.
- Dùng proxy/fault injection trong môi trường lab để tạo timeout hoặc từ chối kết nối.
- Giới hạn throughput backend thử nghiệm để mô phỏng ghi chậm.

Trước khi gây lỗi, xác nhận namespace, label selector, service name và endpoint thuộc lab. Lưu bản cấu hình trước thử nghiệm. Đặt thời gian outage ngắn và có người theo dõi. Chuẩn bị lệnh hoặc thao tác khôi phục, đồng thời xác nhận backend đã Ready và có thể ghi trước khi kết thúc bài lab.

Không dùng lệnh xóa volume, xóa PVC, xóa index production hoặc chặn toàn namespace dùng chung để mô phỏng outage. Không dùng kubectl delete trên tài nguyên chưa xác minh thuộc môi trường thử nghiệm.

## 8. Đọc metric và log trong lúc thử nghiệm

Một số truy vấn PromQL minh họa nếu các metric tương ứng được bật:

```promql
# Tốc độ span exporter gửi thành công
sum(rate(otelcol_exporter_sent_spans[5m]))

# Tốc độ span gửi thất bại
sum(rate(otelcol_exporter_send_failed_spans[5m]))

# Tốc độ enqueue thất bại
sum(rate(otelcol_exporter_enqueue_failed_spans[5m]))

# Mức sử dụng queue tổng hợp
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

Các metric có thể không tồn tại hoặc có tên khác trong phiên bản đang dùng. Xác minh metric endpoint và label trước khi sử dụng. Giữ nhãn exporter/instance khi cần xác định chính xác queue của replica nào đang đầy; chỉ tổng hợp khi muốn xem toàn hệ thống.

Đọc biểu đồ theo thời gian:

- **Queue tăng, send failure tăng, receiver accepted ổn định:** exporter đang nhận dữ liệu nhưng backend không tiếp nhận kịp.
- **Enqueue failure tăng:** queue đã đạt giới hạn hoặc không thể ghi queue storage.
- **Receiver accepted giảm:** lỗi có thể nằm trước hoặc tại receiver, không chỉ ở backend.
- **Send success tăng sau phục hồi và queue giảm:** backlog đang được drain.
- **Queue bằng 0 nhưng ledger thiếu trace:** có thể dữ liệu bị drop trước queue, bị từ bỏ sau retry, bị filter/sampling hoặc backend/query chưa phản ánh dữ liệu.
- **Restart làm queue biến mất:** queue có thể chỉ nằm trong RAM hoặc persistent storage không được khôi phục.
- **Queue không giảm dù backend khỏe:** throughput ghi bù không vượt tốc độ dữ liệu mới đến, hoặc exporter vẫn gặp lỗi khác.

Đối chiếu log của receiver, processor, exporter và backend. Tìm các thông báo timeout, connection refused, retry, queue full, enqueue failure, permanent error, storage rejection và recovery. Log cần có timestamp đồng bộ để ghép với pha outage.

## 9. Đếm dữ liệu mất và dữ liệu trùng

Không thể kết luận mất dữ liệu chỉ từ một counter exporter. Counter gửi thành công thể hiện request được exporter xem là thành công, nhưng phép xác minh cuối cùng phải kiểm tra dữ liệu trong backend.

### 9.1. Đối chiếu bằng trace ID ledger

Mỗi lần chạy nên phát trace có run ID riêng và lưu danh sách:

- trace ID;
- span ID;
- service name;
- timestamp phát;
- pha thử nghiệm;
- số lần phát lại nếu có.

Sau khi queue drain và backend ổn định, truy vấn Jaeger theo run ID/service/time window rồi đối chiếu danh sách ID.

\[
N_{missing} = N_{generated} - N_{unique\_stored}
\]

\[
Loss\ Rate = \frac{N_{missing}}{N_{generated}} \times 100\%
\]

Trong đó N_unique_stored là số cặp trace ID/span ID duy nhất tìm thấy trong storage. Không dùng tổng số span trả về nếu retry có thể tạo bản ghi trùng.

### 9.2. Đo duplicate và at-least-once delivery

Nếu backend đã ghi request nhưng phản hồi ACK bị mất trên mạng, exporter có thể retry và gửi lại. Điều này có thể tạo duplicate tùy khả năng idempotency của backend và storage implementation. Vì vậy, retry thành công không đồng nghĩa exactly-once.

Đếm số bản ghi theo cặp trace ID/span ID:

\[
N_{duplicate} = N_{stored\_records} - N_{unique\_stored}
\]

Kiểm tra cả nội dung span, timestamp và backend behavior. Nếu backend hoặc Jaeger storage implementation deduplicate theo ID, kết quả có thể khác so với backend cho phép nhiều bản ghi cùng ID. Không giả định semantics exactly-once nếu chưa được xác minh.

### 9.3. Phân loại nguyên nhân thiếu trace

| Bằng chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Không có receiver accepted | Ứng dụng, DNS, TCP, TLS hoặc endpoint |
| Accepted có nhưng processor dropped tăng | Filter, sampling hoặc memory limiter |
| Send failure tăng, queue không bật | Exporter/backend outage và hành vi lỗi của component |
| Queue đầy, enqueue failure tăng | Capacity không đủ hoặc backend outage quá lâu |
| Retry hết hạn trước khi backend phục hồi | Request bị từ bỏ theo retry policy |
| In-memory queue mất sau restart | Backlog chưa gửi chỉ tồn tại trong RAM |
| Persistent queue mất sau restart | Storage extension/PV/mount/permission hoặc khôi phục queue sai |
| Exporter sent tăng nhưng trace không truy vấn được | Backend write, index/refresh, Query hoặc sai phạm vi truy vấn |
| Có nhiều record cùng span ID | Retry sau ACK không rõ ràng hoặc semantics ghi của backend |

Phải phân biệt “không truy vấn được” với “không được lưu”. Kiểm tra trực tiếp trạng thái backend và index/partition trong giới hạn quyền vận hành, đồng thời xem độ trễ refresh/indexing trước khi kết luận mất dữ liệu.

## 10. Ma trận thử nghiệm và báo cáo kết quả

Dùng ma trận để so sánh cấu hình và xác định giới hạn:

| Lần chạy | Queue | Retry | Outage | Restart | Kết quả cần quan sát |
|---|---|---|---|---|---|
| Baseline | Theo cấu hình chuẩn | Theo cấu hình chuẩn | Không | Không | Xác nhận không mất dữ liệu khi backend khỏe |
| A | Tắt | Tắt hoặc mặc định | Ngắn | Không | Hành vi lỗi trực tiếp khi không có buffer |
| B | RAM | Bật | Ngắn hơn giới hạn | Không | Khả năng retry và drain |
| C | Persistent | Bật | Ngắn hơn giới hạn | Không | Queue bền vững qua outage |
| D | Persistent | Bật | Dài hơn max elapsed time | Không | Hành vi khi retry hết hạn |
| E | RAM | Bật | Đang diễn ra | Có | Backlog có mất sau restart không |
| F | Persistent | Bật | Đang diễn ra | Có | Queue có được phục hồi từ volume không |
| G | Giới hạn nhỏ | Bật | Đủ lâu để đầy | Không | Enqueue failure và backpressure |

Với mỗi lần chạy, ghi:

| Trường | Giá trị cần ghi |
|---|---|
| Run ID và phiên bản | Jaeger, Collector, backend |
| Tốc độ đầu vào | Spans/s, batches/s hoặc bytes/s |
| Outage | Thời điểm bắt đầu, kết thúc và tổng thời lượng |
| Queue | Loại, capacity, đơn vị, peak utilization |
| Retry | Cấu hình, thời điểm bắt đầu/kết thúc, số lần thất bại |
| Backend | Write rate, latency, rejection và thời điểm Ready |
| Recovery | Thời gian queue drain, throughput ghi bù |
| Data integrity | Generated, unique stored, missing và duplicate |
| Runtime | Restart, OOM, disk/PV usage và log lỗi |
| Kết luận | Điều kiện nào gây mất dữ liệu và giới hạn đã đo |

## 11. Điều chỉnh queue, retry và năng lực phục hồi

Sau khi có baseline và ma trận thử nghiệm, điều chỉnh theo bằng chứng:

### 11.1. Chọn capacity theo outage mục tiêu

Tính queue theo đơn vị thực tế của exporter và chọn hệ số dự phòng dựa trên biến động tải. Kiểm tra RAM hoặc disk đủ cho queue ở peak. Nếu queue theo batch, batch size tăng có thể làm lượng byte trong queue tăng dù số phần tử không đổi.

### 11.2. Chọn retry window

max_elapsed_time cần phù hợp với outage mà hệ thống muốn chịu. Retry quá ngắn có thể từ bỏ dữ liệu trước khi backend phục hồi. Retry quá dài có thể giữ queue lâu, chiếm tài nguyên và làm chậm phục hồi. Cần xác định giới hạn từ SLO, dung lượng và thời gian khắc phục backend.

### 11.3. Chọn persistent storage

Nếu yêu cầu chịu được restart, dùng persistent queue được component hỗ trợ và mount trên volume bền vững. Theo dõi dung lượng volume, inode, lỗi I/O, quyền truy cập và khả năng gắn lại sau reschedule. Đặt cảnh báo trước khi volume đầy.

### 11.4. Tăng throughput drain

Khi backend phục hồi, cần có đủ năng lực để ghi backlog và dữ liệu mới. Kiểm tra giới hạn write throughput, shard/partition, batch, concurrency, connection pool và CPU/I/O. Tăng concurrency không giới hạn có thể làm backend quá tải lần nữa; thay đổi từng bước và theo dõi latency/rejection.

### 11.5. Xử lý backpressure

Nếu queue gần đầy, có thể giảm tốc độ phát sinh span ở upstream, giảm tải không cần thiết hoặc mở rộng backend. Sampling là quyết định chất lượng quan sát và cần được thiết kế rõ; không âm thầm giảm sampling để che mất dữ liệu. Nếu dùng backpressure, kiểm tra SDK và receiver có thể retry hoặc block trong giới hạn cho phép hay không.

## 12. Tiêu chí kết thúc bài lab

Một lần thử chỉ hoàn tất khi:

- Backend được khôi phục và trạng thái ghi/đọc bình thường.
- Queue trở về mức nền hoặc phần backlog còn lại đã được giải thích.
- Retry không còn tiếp tục thất bại kéo dài.
- Trace ID ledger đã được đối chiếu với dữ liệu truy vấn.
- Số missing và duplicate được tính, có phân loại nguyên nhân.
- Restart test xác định rõ queue RAM và persistent queue khác nhau thế nào.
- Không còn NetworkPolicy/fault rule thử nghiệm gây ảnh hưởng ngoài dự kiến.
- Dashboard và log đủ để tái hiện diễn biến outage và recovery.
- Kết quả ghi rõ phiên bản, cấu hình và giới hạn của exporter được thử.

## 13. Bài học vận hành

Queue và retry làm tăng khả năng chịu lỗi tạm thời, nhưng không tự tạo ra bảo đảm không mất dữ liệu. Kết quả phụ thuộc vị trí queue, capacity, đơn vị đo, thời gian retry, khả năng ghi bền vững và semantics của backend. Queue RAM có thể mất khi process dừng; persistent queue phụ thuộc volume; retry hết hạn hoặc queue đầy vẫn có thể dẫn đến drop; retry sau ACK không rõ ràng có thể tạo duplicate.

Với Jaeger v2, phải xác định rõ queue nào đang bảo vệ chặng nào trong pipeline OTLP và storage. Một thử nghiệm tốt không chỉ cho thấy backend đã phục hồi mà còn chứng minh từng trace kiểm thử có được lưu, truy vấn và giữ tính duy nhất hay không. Dùng số liệu đó để chọn capacity, retry window, persistent storage, cảnh báo và SLO phù hợp với thời gian outage mà hệ thống cần chịu.
