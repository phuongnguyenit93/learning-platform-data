# Gom lô bằng batch processor và đánh đổi với việc xác nhận ghi

Trong Jaeger v2, trace thường đi qua pipeline OpenTelemetry Collector trước khi được ghi vào backend. Khi lưu lượng tăng, gửi từng span hoặc từng nhóm rất nhỏ có thể tạo nhiều request, tăng overhead mạng và làm backend phải xử lý quá nhiều thao tác ghi. `batch` processor gom telemetry thành các lô rồi mới chuyển tiếp, giúp cải thiện hiệu suất và giảm số lần gọi exporter.

Đổi lại, dữ liệu có thể nằm trong bộ nhớ một khoảng thời gian trước khi được chuyển tiếp. Một phản hồi thành công từ OTLP client hoặc receiver không phải lúc nào cũng chứng minh trace đã được ghi bền vững vào storage. Cần phân biệt thời điểm receiver chấp nhận dữ liệu, batch processor nhận dữ liệu, exporter gửi thành công và backend xác nhận lưu trữ. Hiểu rõ các mốc này giúp chọn kích thước batch, timeout và cơ chế retry phù hợp với mục tiêu độ trễ cũng như độ tin cậy.

## 1. Batch processor nằm ở đâu trong pipeline?

Batch processor nhận telemetry từ component đứng trước, giữ dữ liệu trong bộ đệm của tiến trình và chuyển tiếp một lô khi đạt ngưỡng kích thước hoặc hết thời gian chờ. Với trace, nó gom các span trước khi exporter gửi đến Jaeger storage.

```text
Ứng dụng Java / OpenTelemetry SDK
              |
              | OTLP/gRPC hoặc OTLP/HTTP
              v
        Jaeger v2 receiver
              |
              v
       memory_limiter
              |
              v
          batch
       [bộ đệm RAM]
              |
       đủ kích thước hoặc hết timeout
              |
              v
     Jaeger storage exporter
              |
              v
        Trace backend
              |
              v
       Jaeger Query / UI
```

Một pipeline traces tối thiểu có thể dùng receiver OTLP, `memory_limiter`, `batch` và exporter lưu trữ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 2s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Ví dụ chỉ minh họa cách nối pipeline. `jaeger_storage_exporter` và storage backend cần được khai báo theo cấu hình Jaeger v2 đang triển khai. Các giá trị bộ nhớ và batch không phải cấu hình tối ưu chung; hãy đo tải thực tế, giới hạn container và khả năng backend trước khi áp dụng.

Thông thường, `memory_limiter` được đặt sớm để kiểm soát áp lực bộ nhớ, còn `batch` được đặt gần cuối pipeline để gom dữ liệu sau các bước lọc hoặc biến đổi. Thứ tự cụ thể vẫn phụ thuộc yêu cầu xử lý: nếu cần loại attribute nhạy cảm, bước redaction phải chạy trước khi dữ liệu được chuyển sang exporter hoặc component khác.

## 2. Batch được gửi khi nào?

Batch processor thường dùng hai điều kiện chính để quyết định thời điểm flush:

- **Ngưỡng kích thước (`send_batch_size`):** khi số lượng phần tử trong batch đạt ngưỡng, processor chuyển batch xuống component tiếp theo.
- **Timeout (`timeout`):** nếu chưa đủ ngưỡng, processor vẫn flush sau khoảng thời gian chờ để dữ liệu lưu lượng thấp không bị giữ quá lâu.

`send_batch_size` là ngưỡng kích hoạt flush, không phải giới hạn cứng tối đa của một batch. Nếu cần giới hạn kích thước tối đa, cấu hình thêm `send_batch_max_size`. Khi đặt giá trị tối đa, hãy bảo đảm nó không nhỏ hơn ngưỡng `send_batch_size` theo yêu cầu validation của phiên bản processor đang dùng. Nếu không cấu hình giới hạn tối đa, batch có thể lớn hơn ngưỡng do cách dữ liệu được tiếp nhận và chia lô.

Ví dụ:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 500
    send_batch_max_size: 1000
```

Với cấu hình minh họa này, batch được flush khi đạt ngưỡng 500 phần tử hoặc khi hết một giây; `send_batch_max_size` đặt giới hạn trên cho lô. Timeout ngắn giúp trace xuất hiện nhanh hơn trong Jaeger khi lưu lượng thấp, trong khi ngưỡng kích thước giúp gom nhiều span khi lưu lượng cao.

Batch processor hoạt động theo pipeline và instance của tiến trình. Mỗi replica Jaeger/Collector có bộ đệm riêng; nó không gom dữ liệu toàn cluster thành một batch duy nhất. Khi chạy nhiều replica, mỗi replica nhận một phần lưu lượng và tạo batch độc lập.

### Minh họa theo tốc độ span

Giả sử một pipeline nhận trung bình 2.000 span mỗi giây và timeout là 500 ms. Trong điều kiện lưu lượng đều, khoảng 1.000 span có thể đến trong một khoảng timeout. Nếu ngưỡng kích thước là 800, batch thường flush theo ngưỡng trước khi hết timeout. Nếu lưu lượng chỉ còn 100 span mỗi giây, trong 500 ms chỉ có khoảng 50 span; timeout sẽ là điều kiện flush chính.

Ước lượng sơ bộ:

\[
N \approx R \times T
\]

Trong đó:

- (N) là số span dự kiến đến trong một khoảng chờ.
- (R) là tốc độ span trung bình, tính bằng span/giây.
- (T) là khoảng thời gian, tính bằng giây.

Đây chỉ là phép ước lượng để chọn giá trị thử nghiệm. Lưu lượng thường có burst, nhiều request đồng thời và nhiều pipeline/replica; kích thước thực tế còn phụ thuộc cách receiver chia request, batch processor và các nhóm metadata nếu được bật.

## 3. Đánh đổi giữa throughput và độ trễ

Batch lớn thường giảm số lần gọi exporter và tận dụng hiệu quả hơn kết nối đến backend. Tuy nhiên, batch lớn cũng giữ nhiều dữ liệu trong RAM, có thể làm tăng thời gian chờ và khiến một lần ghi thất bại ảnh hưởng đến nhiều span hơn.

| Lựa chọn | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Batch nhỏ | Trace được chuyển tiếp thường xuyên, độ trễ chờ batch thấp | Nhiều request ghi, tăng overhead mạng và CPU |
| Batch lớn | Giảm số lần export, tăng hiệu quả xử lý khi tải cao | Tăng bộ nhớ tạm, batch lỗi có phạm vi lớn hơn, có thể tăng độ trễ |
| Timeout ngắn | Dữ liệu ít vẫn được flush nhanh | Batch thường nhỏ hơn khi lưu lượng thấp |
| Timeout dài | Có thêm thời gian gom dữ liệu để tạo batch lớn | Trace mới có thể chờ lâu hơn trước khi xuất |
| Có giới hạn `send_batch_max_size` | Kiểm soát kích thước lô tối đa | Batch có thể cần chia nhỏ thành nhiều lần export |

Không có một giá trị batch tối ưu cho mọi hệ thống. Với môi trường cần quan sát gần thời gian thực, ưu tiên timeout ngắn và batch vừa phải. Với pipeline có lưu lượng cao, backend chịu được tải lớn và chấp nhận thêm độ trễ, có thể tăng ngưỡng kích thước sau khi đo throughput, CPU, bộ nhớ và thời gian export.

## 4. Phân biệt batch processor với sending queue của exporter

Batch processor và sending queue giải quyết hai vấn đề khác nhau:

| Cơ chế | Vai trò | Dữ liệu được giữ ở đâu? |
|---|---|---|
| `batch` processor | Gom nhiều span thành lô trước khi chuyển tiếp | Bộ đệm trong bộ nhớ của batch processor |
| Exporter sending queue | Tách tốc độ nhận dữ liệu khỏi tốc độ gửi của exporter, tạo hàng đợi chờ xử lý | Hàng đợi của exporter; thường ở RAM, có thể có cơ chế lưu bền nếu exporter/queue hỗ trợ và được cấu hình |
| Retry | Thử gửi lại khi thao tác export thất bại theo điều kiện retry | Dữ liệu được giữ trong lần xử lý hoặc hàng đợi tùy cách triển khai |

Batch không tự tạo hàng đợi bền vững, không tự bảo đảm retry vô hạn và không thay thế cơ chế queue của exporter. Một batch được flush có thể vẫn cần chờ exporter gửi đi; nếu exporter hỗ trợ queue, dữ liệu có thể tiếp tục nằm trong queue sau khi batch processor đã chuyển tiếp.

Ví dụ cấu hình `sending_queue` và `retry_on_failure` dưới exporter phụ thuộc exporter cụ thể và phiên bản component. Không phải mọi exporter, bao gồm mọi Jaeger-specific exporter, đều hỗ trợ cùng tập tùy chọn. Hãy kiểm tra schema của exporter đang dùng trước khi thêm các khóa này. Nếu queue có hỗ trợ persistent storage, cần cấu hình storage extension và quyền ghi đĩa phù hợp; queue RAM vẫn có thể mất dữ liệu khi tiến trình dừng đột ngột.

## 5. Phản hồi thành công có xác nhận trace đã được ghi không?

Đây là điểm quan trọng khi thiết kế pipeline. Có nhiều mốc xác nhận khác nhau:

1. **Client gửi thành công:** SDK/agent gửi request OTLP và nhận phản hồi từ receiver.
2. **Receiver chấp nhận:** receiver giải mã payload và chuyển dữ liệu vào pipeline.
3. **Batch processor nhận dữ liệu:** span được giữ trong bộ đệm RAM, có thể chưa đến exporter.
4. **Exporter gửi thành công:** exporter hoàn tất thao tác chuyển dữ liệu tới backend hoặc thành phần đích theo hợp đồng của exporter.
5. **Backend lưu bền vững:** backend xác nhận dữ liệu đã được ghi theo mức đảm bảo của chính storage đó và có thể được truy vấn sau đó.

Các mốc này không đồng nghĩa với nhau. Khi batch processor nhận span, nó có thể trả quyền điều khiển cho upstream sau khi đưa dữ liệu vào bộ đệm, trong khi việc flush diễn ra sau đó khi đạt ngưỡng hoặc timeout. Vì vậy, phản hồi OTLP thành công có thể chỉ cho biết receiver/pipeline đã chấp nhận dữ liệu, không phải bằng chứng batch đã được flush hoặc trace đã tồn tại bền vững trong storage.

Ngay cả khi exporter báo gửi thành công, ý nghĩa cuối cùng còn phụ thuộc hợp đồng của exporter và backend. Một exporter có thể nhận dữ liệu vào queue nội bộ trước khi backend xác nhận ghi. Một backend có thể xác nhận ghi vào bộ đệm hoặc replica chưa đồng bộ hoàn toàn. Hãy hiểu rõ ngữ nghĩa acknowledgment của từng lớp thay vì xem mọi phản hồi HTTP/gRPC thành công là xác nhận durable write.

### Ví dụ tình huống mất dữ liệu

Giả sử batch processor đang giữ 300 span trong RAM và ngưỡng flush là 1.000. OTLP client đã nhận phản hồi thành công sau khi receiver chuyển 300 span vào pipeline. Nếu Pod bị OOMKilled hoặc máy chủ mất điện trước khi timeout kích hoạt, 300 span chưa được flush có thể bị mất.

Tình huống khác: batch được flush, nhưng backend tạm thời không khả dụng. Nếu exporter không có retry phù hợp hoặc queue đã đầy, export có thể thất bại và dữ liệu có thể bị loại bỏ sau khi lỗi được báo cáo. Batching cải thiện hiệu suất, nhưng tự nó không tạo ra đảm bảo giao nhận bền vững.

## 6. Tác động của batch đến bộ nhớ và backpressure

Mỗi batch giữ một số lượng span trong bộ nhớ. Bộ nhớ thực tế phụ thuộc số span, số attribute, event, link, độ dài chuỗi và cấu trúc resource. Hai batch cùng số span có thể chiếm dung lượng rất khác nhau.

Khi tăng `send_batch_size`, tăng `timeout` hoặc tăng số nhóm metadata, bộ nhớ tạm có thể tăng. Với nhiều replica, tổng bộ nhớ của toàn hệ thống là tổng bộ đệm ở từng replica cộng với queue, retry và các cấu trúc dữ liệu khác.

Nếu exporter hoặc storage chậm, pipeline có thể bị backpressure. Tùy cách triển khai exporter và queue, lời gọi flush có thể bị chặn, queue có thể tăng đến giới hạn hoặc exporter có thể từ chối dữ liệu. Khi queue đầy, receiver có thể bắt đầu trả lỗi hoặc dữ liệu bị drop theo chính sách của component.

`memory_limiter` nên được cấu hình dựa trên giới hạn bộ nhớ thực tế của container, có chừa chỗ cho runtime, queue và các thành phần khác. Nó giúp bảo vệ tiến trình nhưng không thay thế capacity planning. Nếu memory limiter thường xuyên từ chối span, cần điều tra lưu lượng, batch size, exporter throughput và storage trước khi chỉ tăng giới hạn RAM.

Các dấu hiệu cần theo dõi:

- Bộ nhớ tiến trình tăng liên tục hoặc thường xuyên tiến sát memory limit.
- Số span receiver refused tăng.
- Số span exporter gửi thất bại hoặc số lần retry tăng.
- Thời gian export kéo dài và queue tiến gần dung lượng tối đa.
- Số span được nhận tăng nhanh hơn số span được gửi trong thời gian dài.

Tên metric Collector có thể thay đổi theo phiên bản. Các metric thường gặp gồm `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`. Hãy kiểm tra metric thực tế được expose trong Jaeger v2 đang chạy và đối chiếu cùng log của exporter/storage.

## 7. Thứ tự processor và batch theo nhóm metadata

Thông thường, batch processor được đặt sau các processor cần lọc hoặc biến đổi span để dữ liệu cuối cùng được gom lô trước khi export. Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 1s
    send_batch_size: 800

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [jaeger_storage_exporter]
```

Ví dụ minh họa thứ tự: kiểm soát bộ nhớ, xóa attribute nhạy cảm rồi mới gom lô để xuất. Cấu hình `attributes` cần được hỗ trợ trong distribution đang dùng; trường `actions` phải khớp schema của phiên bản processor.

Batch processor có thể hỗ trợ nhóm theo metadata thông qua `metadata_keys` và giới hạn số tổ hợp metadata bằng `metadata_cardinality_limit` ở các phiên bản tương ứng. Cơ chế này hữu ích khi cần giữ các nhóm dữ liệu theo tenant hoặc metadata của request tách biệt. Tuy nhiên, mỗi nhóm có thể có bộ đệm riêng; cardinality cao tạo nhiều batch nhỏ, làm giảm hiệu quả gom lô và tăng bộ nhớ. Chỉ bật nhóm metadata khi có yêu cầu rõ ràng và giới hạn số tổ hợp phù hợp.

Không nên thêm tenant ID, user ID hoặc request ID vào metadata key nếu chúng có cardinality rất cao. Với dữ liệu cần cách ly tenant, hãy đánh giá đầy đủ yêu cầu bảo mật, storage và query; batching theo metadata không tự tạo ranh giới bảo mật hay quyền truy cập ở backend.

## 8. Shutdown, rollout và dữ liệu còn trong batch

Batch processor thường giữ dữ liệu trong RAM, do đó vòng đời tiến trình ảnh hưởng đến dữ liệu chưa flush. Khi Collector nhận tín hiệu shutdown đúng cách, các component có thể thực hiện quy trình dừng và cố gắng chuyển tiếp dữ liệu đang giữ theo khả năng triển khai. Tuy nhiên, không nên xem shutdown hook là cam kết không mất dữ liệu trong mọi tình huống.

Trong Kubernetes, một rollout hoặc scale-down có thể dừng Pod đang giữ batch. Cần:

- Cho tiến trình đủ thời gian termination grace period để hoàn tất shutdown và export.
- Tránh kill -9 hoặc cưỡng chế xóa Pod khi chưa cần thiết.
- Theo dõi log shutdown và metric exporter trong giai đoạn rollout.
- Đảm bảo readiness và cách drain traffic phù hợp để Pod ngừng nhận request mới trước khi kết thúc.
- Kiểm tra hành vi thực tế của Jaeger v2 và storage exporter trong phiên bản đang chạy.

Nếu yêu cầu không mất dữ liệu ở mức cao, cần đánh giá thêm queue có lưu bền, retry, storage bền vững và khả năng khôi phục. Batch processor đơn lẻ không thể bảo vệ dữ liệu trước sự cố tiến trình hoặc node.

## 9. Chọn giá trị batch qua phép đo

Không nên chọn `send_batch_size` chỉ theo ví dụ trên mạng. Hãy bắt đầu từ lưu lượng và mục tiêu vận hành:

1. Đo tốc độ span trung bình và đỉnh trong giờ cao điểm.
2. Xác định độ trễ tối đa chấp nhận được từ lúc ứng dụng tạo span đến lúc trace xuất hiện trong Jaeger.
3. Ước lượng số span đến trong timeout bằng (N \approx R \times T).
4. Chọn `send_batch_size` và `send_batch_max_size` ban đầu phù hợp với tốc độ, sau đó đo số request export và kích thước payload.
5. Theo dõi CPU, bộ nhớ, queue, lỗi export và thời gian truy vấn backend.
6. Thay đổi từng tham số một và so sánh throughput, latency cùng tỷ lệ lỗi.

Ví dụ, pipeline nhận khoảng 1.500 span/giây và mục tiêu chờ batch dưới một giây. Có thể thử timeout 500 ms và ngưỡng 700 span, sau đó đo thực tế. Nếu backend xử lý tốt và số request export vẫn cao, tăng batch dần. Nếu trace xuất hiện quá trễ hoặc memory tăng, giảm timeout/ngưỡng hoặc mở rộng năng lực xử lý.

Nên thử cả tải đều và burst. Tải đều cho thấy hiệu quả gom lô trong điều kiện ổn định; burst giúp phát hiện batch lớn, queue đầy và backpressure khi nhiều request đến cùng lúc.

## 10. Chẩn đoán khi trace chậm xuất hiện hoặc bị mất

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace xuất hiện chậm nhưng cuối cùng vẫn có | Timeout dài hoặc lưu lượng thấp chưa đạt ngưỡng batch | Kiểm tra `timeout`, `send_batch_size` và thời điểm gửi request |
| Trace mất sau khi Pod restart | Batch hoặc queue chỉ lưu trong RAM, shutdown không hoàn tất | Kiểm tra log shutdown, termination grace period và cơ chế persistent queue nếu có |
| Receiver accepted tăng nhưng exporter sent chậm | Batch đang giữ dữ liệu, exporter hoặc backend xử lý chậm | Theo dõi kích thước batch, thời gian export, queue và log exporter |
| Exporter failed tăng | Backend lỗi, timeout, TLS/xác thực sai hoặc quá tải | Kiểm tra log, kết nối storage, retry và trạng thái backend |
| Memory tăng mạnh sau khi tăng batch | Batch lớn, nhiều nhóm metadata hoặc queue tích tụ | Giảm batch/timeout, giới hạn metadata cardinality và xem backpressure |
| OTLP client nhận success nhưng trace chưa tìm thấy | Receiver/batch đã nhận dữ liệu nhưng chưa flush hoặc Query đọc sai backend | Chờ timeout, kiểm tra exporter và xác nhận Query đọc cùng storage |
| Batch nhỏ dù cấu hình ngưỡng lớn | Lưu lượng thấp, nhiều nhóm metadata hoặc timeout ngắn | Đo tốc độ span theo pipeline và kiểm tra `metadata_keys` |
| Một số span bị thiếu trong trace | Filter/sampling, exporter drop hoặc giới hạn bộ nhớ | Kiểm tra processor theo thứ tự, metric refused/failed và log |

Quy trình điều tra nên đi theo các mốc xác nhận:

1. Ứng dụng có tạo và gửi span không?
2. Receiver có accepted span hay refused?
3. Batch processor đã flush chưa, có lỗi khi chuyển tiếp không?
4. Exporter đã gửi thành công hay đang retry/queue?
5. Backend có lưu dữ liệu và Query có đọc đúng backend không?
6. Trace có bị sampling, filter hoặc retention loại bỏ không?

Đừng tăng timeout để giải quyết exporter chậm; điều đó có thể làm dữ liệu nằm trong RAM lâu hơn. Cũng đừng giảm batch size nếu backend đang quá tải mà chưa kiểm tra tác động của số request export tăng lên. Chọn điều chỉnh dựa trên metric và log ở ranh giới xảy ra vấn đề.

## 11. Bài thực hành: quan sát batch và xác nhận ghi

Thực hiện trong môi trường local hoặc staging có Jaeger v2 và một pipeline traces dùng batch processor:

1. Cấu hình `timeout: 2s`, `send_batch_size: 100` và một giới hạn `send_batch_max_size` phù hợp.
2. Gửi một trace đơn lẻ qua OTLP và ghi lại thời điểm client nhận phản hồi.
3. Tìm trace trong Jaeger UI, ghi lại thời điểm trace xuất hiện.
4. Gửi một burst nhỏ vượt ngưỡng 100 span và quan sát số lần exporter gửi cùng thời gian xuất hiện.
5. Thử tăng timeout lên 5 giây trong môi trường thử nghiệm, gửi ít span và so sánh độ trễ xuất hiện.
6. Theo dõi metric receiver accepted/refused, exporter sent/failed và bộ nhớ tiến trình.
7. Nếu môi trường cho phép, thực hiện rollout có kiểm soát và quan sát log shutdown cùng số trace còn truy vấn được.

Kết quả cần ghi nhận gồm throughput, độ trễ từ lúc gửi đến lúc Search tìm thấy trace, số lần export, bộ nhớ và số span lỗi. Phản hồi OTLP thành công phải được ghi riêng với thời điểm trace xuất hiện trong storage; hai mốc này giúp minh họa sự khác nhau giữa chấp nhận dữ liệu và xác nhận ghi.

## 12. Checklist vận hành batch processor

- [ ] `memory_limiter` và các processor cần thiết được đặt theo thứ tự phù hợp.
- [ ] `batch` nằm gần cuối pipeline, sau các bước lọc/biến đổi cần áp dụng.
- [ ] `timeout` phù hợp với độ trễ trace mà ứng dụng chấp nhận.
- [ ] `send_batch_size` được chọn theo tốc độ span và kết quả đo.
- [ ] `send_batch_max_size` được đặt nếu cần giới hạn kích thước lô cứng.
- [ ] Bộ nhớ batch, queue và container được tính cùng nhau.
- [ ] Exporter retry/queue được cấu hình theo khả năng hỗ trợ của component cụ thể.
- [ ] Đã hiểu phản hồi thành công ở từng lớp và mức đảm bảo ghi của backend.
- [ ] Shutdown, rollout và termination grace period được kiểm tra.
- [ ] Có metric/log theo dõi accepted, refused, sent, failed, queue, memory và latency.
- [ ] Đã thử cả tải đều, burst và tình huống backend tạm thời không khả dụng.

Batch processor giúp Jaeger v2 xử lý trace hiệu quả hơn bằng cách gom span trước khi export. Để vận hành an toàn, cần cân bằng kích thước batch, timeout, bộ nhớ và năng lực backend; đồng thời tách biệt việc receiver chấp nhận dữ liệu với việc backend ghi dữ liệu bền vững. Chỉ khi theo dõi được từng mốc này, nhóm vận hành mới có thể giải thích chính xác trace xuất hiện trễ, bị mất hoặc bị từ chối ở đâu.
