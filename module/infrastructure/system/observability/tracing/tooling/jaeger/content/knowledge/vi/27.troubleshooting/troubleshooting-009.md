# Query chậm, trace quá lớn và giao diện thiếu bộ nhớ

Jaeger giúp tìm trace, xem quan hệ giữa các span và xác định dịch vụ gây chậm. Khi dữ liệu tăng, ba vấn đề thường xuất hiện cùng lúc: truy vấn mất nhiều thời gian, một trace chứa quá nhiều span hoặc thuộc tính lớn, và trình duyệt dùng nhiều bộ nhớ khi hiển thị trace. Ba hiện tượng có thể liên quan nhưng cần được chẩn đoán riêng.

Query chậm có thể bắt nguồn từ storage, bộ lọc quá rộng, index hoặc tài nguyên Query service. Trace quá lớn thường bắt nguồn từ instrumentation tạo quá nhiều span, fan-out rộng, vòng lặp hoặc payload được ghi vào thuộc tính. Giao diện thiếu bộ nhớ thường xảy ra khi người dùng mở trace có hàng nghìn span, nhiều event hoặc giá trị lớn khiến trình duyệt phải giữ và dựng một lượng dữ liệu đáng kể.

Bài viết trình bày cách nhận biết từng loại vấn đề, thu thập bằng chứng, thu hẹp truy vấn, giảm kích thước trace và bảo vệ tài nguyên Jaeger v2.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Phân biệt Query service chậm, storage chậm và trace có kích thước quá lớn.
- Thu hẹp truy vấn theo service, operation, khoảng thời gian và điều kiện phù hợp.
- Đo kích thước trace qua số span, event, link và kích thước thuộc tính.
- Xác định nguyên nhân làm giao diện Jaeger tiêu thụ nhiều bộ nhớ.
- Tối ưu instrumentation, sampling, Collector pipeline và storage.
- Đặt ngưỡng cảnh báo và quy trình xử lý khi Query hoặc UI suy giảm.

## 1. Phân biệt ba triệu chứng

| Triệu chứng | Dấu hiệu thường gặp | Vùng cần kiểm tra đầu tiên |
|---|---|---|
| Query chậm | Tìm trace lâu, danh sách service/operation tải chậm, API trả lời trễ hoặc timeout | Bộ lọc truy vấn, Jaeger Query, storage backend và index |
| Trace quá lớn | Một trace có hàng nghìn span, nhiều event/link hoặc thuộc tính chứa payload dài | Instrumentation, fan-out, vòng lặp, propagation và pipeline |
| UI thiếu bộ nhớ | Tab trình duyệt tăng RAM, thao tác cuộn/zoom chậm, tab bị treo hoặc bị trình duyệt đóng | Kích thước trace trả về, số span cần render, trình duyệt và extension |

Các triệu chứng có thể nối tiếp nhau. Ví dụ, một truy vấn rộng trả về nhiều trace lớn làm Query service phải đọc và serialize nhiều dữ liệu; trình duyệt sau đó phải dựng nhiều span và có thể dùng hết bộ nhớ. Ngược lại, nếu một trace riêng lẻ đã rất lớn, ngay cả truy vấn chỉ trả một trace cũng có thể làm UI chậm.

Trước khi thay đổi cấu hình, hãy xác định phạm vi:

- Tất cả người dùng đều gặp Query chậm hay chỉ một truy vấn cụ thể?
- Chỉ một service hoặc operation có trace lớn hay mọi dịch vụ đều bị?
- API trả dữ liệu chậm hay API trả nhanh nhưng trình duyệt bị treo khi mở trace?
- Storage latency tăng cùng thời điểm hay Query Pod bị thiếu CPU/bộ nhớ?
- Sự cố bắt đầu sau khi tăng lưu lượng, thay đổi instrumentation, bật debug hoặc nâng cấp backend?

Phân biệt được điểm bắt đầu sẽ tránh việc tăng RAM trình duyệt để xử lý một storage chậm, hoặc tăng replica Query để che một trace có hàng chục nghìn span.

## 2. Hiểu luồng truy vấn trong Jaeger v2

Với Jaeger v2, extension jaeger_query nhận yêu cầu từ UI hoặc Query API, đọc dữ liệu thông qua backend được khai báo trong jaeger_storage và trả kết quả cho client. Một truy vấn tìm trace thường cần xác định các trace phù hợp với service, operation, khoảng thời gian và tags.

    Người dùng / ứng dụng gọi Query API
                 |
                 v
          Jaeger Query HTTP/gRPC
                 |
                 v
       Storage backend và index
                 |
                 v
       Đọc các trace phù hợp
                 |
                 v
       Serialize kết quả trả về
                 |
          +------+------+
          |             |
          v             v
       Jaeger UI     Query client

Độ trễ tổng thể có thể bao gồm:

1. Thời gian client gửi request và nhận response.
2. Thời gian Query service xác thực, phân tích bộ lọc và điều phối truy vấn.
3. Thời gian storage tìm index và đọc trace.
4. Thời gian Query service chuyển đổi, gom và serialize kết quả.
5. Thời gian trình duyệt tải, phân tích và dựng dữ liệu.

Cần đo riêng các chặng nếu có thể. Thời gian API response cao thường hướng điều tra về Query/storage/network. API response nhanh nhưng UI vẫn treo thường hướng điều tra về khối lượng dữ liệu cần dựng, hiệu năng JavaScript hoặc bộ nhớ trình duyệt.

## 3. Thu hẹp truy vấn trước khi tối ưu hạ tầng

Truy vấn càng rộng thì storage càng phải kiểm tra nhiều dữ liệu và Query càng phải xử lý nhiều kết quả. Khi điều tra, bắt đầu với một service cụ thể và khoảng thời gian ngắn, sau đó mở rộng dần.

Một quy trình tìm kiếm hiệu quả:

1. Chọn đúng service.
2. Chọn operation nếu đã biết loại request.
3. Giới hạn khoảng thời gian quanh thời điểm xảy ra lỗi.
4. Dùng tags hoặc điều kiện duration khi cần thu hẹp thêm.
5. Giới hạn số trace trả về.
6. Mở một trace đại diện trước khi chọn thêm trace khác.

Không dùng khoảng thời gian cả ngày hoặc nhiều ngày như mặc định khi đang tìm một lỗi vừa xảy ra. Hãy dùng timestamp từ log, metric hoặc sự kiện ứng dụng để xác định cửa sổ tìm kiếm.

### 3.1. Dùng Query API với bộ lọc hẹp

Jaeger Query API tương thích thường cung cấp endpoint tìm trace tại /api/traces. Ví dụ sau truy vấn service checkout trong một khoảng lookback ngắn và giới hạn số trace trả về:

    curl -G 'http://localhost:16686/api/traces' \
      --data-urlencode 'service=checkout' \
      --data-urlencode 'operation=POST /orders' \
      --data-urlencode 'lookback=1h' \
      --data-urlencode 'limit=20'

Endpoint và các tham số được hỗ trợ cần đối chiếu với phiên bản Jaeger đang chạy. Nếu Query được bảo vệ bằng TLS hoặc authentication, dùng HTTPS và thông tin xác thực được cấp. Không đưa token vào shell history hoặc tài liệu vận hành.

Có thể so sánh thời gian phản hồi của truy vấn:

    curl -sS -o /tmp/jaeger-traces.json \
      -w 'http_status=%{http_code} total_seconds=%{time_total} size_bytes=%{size_download}\n' \
      'http://localhost:16686/api/traces?service=checkout&lookback=1h&limit=20'

Kích thước response và thời gian API giúp phân biệt trường hợp server xử lý chậm với trường hợp client tải một response quá lớn. File response có thể chứa dữ liệu nhạy cảm trong span; lưu ở vị trí được kiểm soát và xóa theo chính sách sau khi điều tra.

### 3.2. Dùng khoảng thời gian và operation ổn định

Truy vấn chỉ theo service nhưng để khoảng thời gian rộng có thể trả về nhiều trace. Nếu operation name chứa ID động, danh sách operation cũng có thể rất lớn và khó chọn. Hãy dùng tên operation ổn định theo route template hoặc RPC method.

Nếu đang tìm một request cụ thể, ưu tiên trace ID đã lấy từ log ứng dụng hoặc correlation context. Truy vấn theo trace ID tránh phải tìm kiếm toàn bộ tập trace theo điều kiện rộng.

Không tăng limit chỉ để "chắc chắn thấy" trace. Tăng limit làm response lớn hơn và có thể khiến Query/UI dùng thêm bộ nhớ. Nếu cần phân tích nhiều kết quả, chia truy vấn theo khoảng thời gian hoặc service.

## 4. Chẩn đoán Query chậm

Bắt đầu bằng cách xác định Query service hay storage là điểm nghẽn. Kiểm tra thời gian phản hồi API, log Query, CPU/bộ nhớ Pod, số request đồng thời và metric của backend.

Các dấu hiệu thường gặp:

- Query Pod dùng CPU cao trong lúc serialize response hoặc xử lý nhiều request.
- Query Pod tăng memory theo số request đồng thời hoặc response lớn.
- Storage search latency tăng, thread pool/queue bị bão hòa hoặc backend trả lỗi.
- Index thiếu, mapping không phù hợp hoặc dữ liệu bị phân mảnh theo cách làm truy vấn tốn kém.
- Truy vấn không có service/operation/time range khiến storage phải tìm trên phạm vi lớn.
- Network giữa Query và storage có độ trễ hoặc lỗi kết nối.
- Backend đang merge, compact, rebalance shard/partition hoặc thực hiện tác vụ bảo trì.

### 4.1. Kiểm tra Kubernetes workload

Kiểm tra tài nguyên Query và Pod do OpenTelemetry Operator quản lý:

    kubectl get opentelemetrycollectors -n observability
    kubectl get deployments,pods,services -n observability
    kubectl top pods -n observability
    kubectl describe pod <jaeger-query-pod> -n observability
    kubectl logs <jaeger-query-pod> -n observability --since=15m

Nếu Query và Collector chạy chung một tiến trình Jaeger v2 all-in-one, tải nhận trace có thể cạnh tranh CPU và memory với tải truy vấn. Khi cần, cân nhắc tách vai trò ingest và Query thành workload riêng với storage dùng chung được hỗ trợ.

Kiểm tra requests/limits. Nếu container thường xuyên chạm CPU limit, thời gian phản hồi có thể tăng do throttling. Nếu memory tăng đến giới hạn và Pod bị OOMKilled, Query có thể restart giữa lúc tải cao.

Không tăng giới hạn tài nguyên một cách mù quáng. Đo trước lượng request, response size, concurrency và backend latency để biết tài nguyên nào đang thiếu.

### 4.2. Kiểm tra storage backend

Storage backend là nguồn dữ liệu của Query. Tùy loại backend, hãy theo dõi:

| Backend | Chỉ số hoặc tình trạng cần xem |
|---|---|
| Elasticsearch/OpenSearch | Search latency, rejected requests, thread pool queue, shard health, heap, disk và merge/refresh |
| Cassandra | Read latency, pending compactions, tombstone, consistency errors, node health và disk |
| Kafka trong topology streaming | Consumer lag, broker request latency, partition distribution và lỗi xác thực |
| Backend khác | Read/write latency, connection pool, queue, retry, timeout và tình trạng tài nguyên theo hướng dẫn nhà cung cấp |

Nếu storage có nhiều shard hoặc partition, kiểm tra phân bố dữ liệu và mức độ mất cân bằng. Không tự tăng shard, replica hoặc concurrency khi chưa biết giới hạn backend; các thay đổi đó có thể tăng chi phí quản lý và làm hệ thống chậm hơn.

Đối chiếu cùng một truy vấn ở hai thời điểm: lúc tải thấp và lúc sự cố. Nếu Query latency tăng cùng storage search latency, điều tra backend và index trước. Nếu storage trả lời nhanh nhưng Query API vẫn chậm, xem CPU, memory, concurrency và serialization ở Query service.

### 4.3. Kiểm tra danh mục service và operation

Danh sách service/operation có thể tải chậm nếu dữ liệu có nhiều giá trị khác nhau hoặc backend phải tổng hợp trên tập dữ liệu lớn. Tên thao tác chứa UUID, email, URL đầy đủ hoặc ID người dùng làm danh mục bị phân mảnh.

Chuẩn hóa operation name ở instrumentation:

- GET /orders/{orderId} thay cho GET /orders/12345.
- inventory.v1.InventoryService/GetItem thay cho method name có gắn item ID.
- process-payment thay cho process-payment-<transactionId>.

Không xóa các operation khác nhau về nghiệp vụ. Mục tiêu là loại phần động, vẫn giữ phương thức và route có ý nghĩa.

## 5. Nhận diện trace quá lớn

Một trace có thể lớn do số lượng span, số event/link, kích thước thuộc tính hoặc sự kết hợp của chúng. Cần xem cả số span lẫn payload.

Các nguyên nhân thường gặp:

- Một request fan-out đến hàng trăm hoặc hàng nghìn downstream calls.
- Vòng lặp tạo span cho từng item trong một batch rất lớn.
- Instrumentation ghi span cho các thao tác nội bộ quá nhỏ hoặc quá thường xuyên.
- Retry lồng nhau tạo thêm nhiều span cho cùng một request.
- Messaging consumer xử lý một batch lớn và tạo span cho từng message/item.
- Event chứa stack trace, payload, SQL literal hoặc request/response body.
- Thuộc tính lặp lại trên nhiều span dù đã có ở resource level.
- Một trace sống quá lâu, gồm nhiều hoạt động nền không có giới hạn.

Ví dụ, một API tổng hợp gọi 500 dịch vụ con và mỗi dịch vụ con lại tạo 20 span. Trace có thể chứa hơn 10.000 span. Dù từng span nhỏ, tổng trace vẫn lớn và khó hiển thị.

### 5.1. Phân tích cấu trúc trace

Khi mở một trace đại diện, kiểm tra:

- Tổng số span và độ sâu của cây span.
- Dịch vụ hoặc operation tạo nhiều span nhất.
- Số lượng sibling span lớn bất thường.
- Các vòng lặp có cùng tên operation và cùng parent.
- Event count và link count trên mỗi span.
- Thuộc tính có giá trị dài hoặc lặp lại.
- Span có thời lượng cực dài hoặc trace bị kéo dài bởi hoạt động nền.
- Retry tạo nhiều nhánh tương tự hoặc lỗi lặp lại.

Tìm một span gốc có quá nhiều con trước, rồi xác định instrumentation hoặc vòng lặp tạo ra chúng. Không xóa span chỉ vì số lượng lớn nếu chúng cần cho phân tích dependency; hãy xác định cấp độ chi tiết phù hợp.

### 5.2. Đo kích thước thay vì chỉ nhìn số span

Hai trace có cùng 1.000 span có thể có kích thước rất khác nhau. Trace A chỉ có vài thuộc tính ngắn trên mỗi span; trace B chứa body, stack trace và event lớn. Do đó, ghi nhận:

- Số span mỗi trace.
- Số event và link.
- Kích thước thuộc tính trung bình và percentile cao.
- Kích thước OTLP payload trước và sau batch/compression.
- Kích thước response Query trả về.
- Thời gian Query đọc, serialize và trả trace.

Không phải phiên bản Jaeger nào cũng cung cấp metric kích thước trace theo cùng một tên. Nếu cần, đo tại SDK/exporter hoặc telemetry nội bộ của Collector. Tránh tạo metric có label là trace ID hoặc span ID vì cardinality sẽ tăng nhanh.

## 6. Giảm kích thước trace ở nguồn

Giảm dữ liệu tại instrumentation thường hiệu quả nhất vì span bị loại hoặc rút gọn trước khi serialize và truyền qua OTLP.

### 6.1. Chỉ tạo span cho thao tác có giá trị

Giữ span cho các ranh giới có ý nghĩa: request, RPC, truy vấn database, thao tác messaging, lời gọi dịch vụ và công đoạn quan trọng trong xử lý nghiệp vụ. Không tạo span cho từng phép gán biến, từng vòng lặp nhỏ hoặc từng bước nội bộ không giúp điều tra.

Với một vòng lặp xử lý nhiều item, có thể tạo một span cho toàn bộ batch và ghi số lượng item, thời gian xử lý, số thành công/thất bại. Chỉ tạo span con cho từng item khi cần chẩn đoán lỗi riêng hoặc latency riêng và đã đánh giá chi phí.

### 6.2. Tránh ghi payload lớn

Không ghi toàn bộ request body, response body, message body, SQL có literal hoặc stack trace dài vào span. Thay bằng metadata đủ dùng:

| Giá trị lớn | Thay bằng |
|---|---|
| Request/response body | Content type, kích thước, mã kết quả và loại thao tác |
| Danh sách item | Số lượng, số thành công/thất bại và một số thống kê |
| SQL có literal | Tên thao tác hoặc câu truy vấn đã chuẩn hóa |
| Message payload | Message type, destination, kích thước và correlation ID không nhạy cảm |
| Exception dài | Exception type, error code và thông báo đã làm sạch |

Không đưa password, token, cookie, authorization header hoặc dữ liệu cá nhân không cần thiết vào trace. Nếu payload cần cho điều tra, lưu ở hệ thống có kiểm soát truy cập và retention riêng; trace chỉ giữ mã tham chiếu phù hợp.

### 6.3. Giới hạn thuộc tính, event và link

OpenTelemetry SDK thường cung cấp giới hạn số lượng span attributes, độ dài giá trị, số event và số link. Ví dụ các biến môi trường có thể được hỗ trợ tùy ngôn ngữ/SDK:

    OTEL_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
    OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_SPAN_EVENT_COUNT_LIMIT=32
    OTEL_SPAN_LINK_COUNT_LIMIT=32

Đây là điểm khởi đầu để thử nghiệm, không phải ngưỡng chuẩn cho mọi hệ thống. Kiểm tra tài liệu SDK và phiên bản cụ thể để xác nhận biến nào được hỗ trợ, giới hạn nào ghi đè giới hạn chung và hành vi khi vượt ngưỡng.

Giới hạn số lượng không thay thế việc chọn dữ liệu. Một span có 64 thuộc tính nhưng chứa 64 payload dài vẫn có thể rất lớn.

## 7. Dùng Collector để bảo vệ pipeline

Jaeger v2 dùng cấu hình OpenTelemetry Collector. Có thể áp dụng processor để xóa thuộc tính không cần, cắt giá trị còn lại và batch trước khi export.

Ví dụ cấu hình sau xóa query string và header nhạy cảm, rồi cắt ngắn thuộc tính string:

    processors:
      attributes/minimize:
        actions:
          - key: url.query
            action: delete
          - key: http.request.header.authorization
            action: delete
          - key: http.request.header.cookie
            action: delete
      transform/bound-values:
        error_mode: ignore
        trace_statements:
          - context: span
            statements:
              - truncate_all(attributes, 1024)
      batch: {}

    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [attributes/minimize, transform/bound-values, batch]
          exporters: [jaeger_storage_exporter]

Đây là đoạn minh họa cần ghép vào cấu hình Jaeger v2 hiện tại. Image phải chứa attributes processor và transform processor tương ứng. Kiểm tra component availability của image đã cố định; nếu binary không có component, tiến trình sẽ không khởi động được với cấu hình đó.

Xóa trường nhạy cảm bằng action delete trước khi áp dụng truncate. Cắt ngắn một token vẫn có thể để lộ phần đầu hoặc phần cuối tùy cách xử lý. Processor cũng chỉ hoạt động sau khi Collector nhận payload; nếu request quá lớn gây áp lực trên ứng dụng hoặc mạng, cần giảm ngay tại SDK.

Nếu một trace chứa quá nhiều span do fan-out, attributes processor không làm giảm số span. Cần sửa instrumentation, giới hạn batch/fan-out, xem xét sampling phù hợp hoặc thay đổi mô hình xử lý.

## 8. Điều chỉnh sampling có chủ đích

Sampling giúp giới hạn số trace được giữ, nhưng không thay thế việc sửa trace quá lớn. Một trace được lấy mẫu vẫn có thể chứa hàng nghìn span và payload lớn.

- Head sampling tại SDK giảm số trace được gửi từ nguồn. Dùng tỷ lệ và quy tắc phù hợp với SLO, đồng thời bảo đảm lỗi quan trọng có cơ hội được giữ.
- Tail sampling tại Collector có thể giữ trace dựa trên trạng thái lỗi, latency hoặc thuộc tính sau khi đã nhận span. Điều này cần Collector giữ dữ liệu trong thời gian chờ quyết định và có đủ bộ nhớ.
- Với tail sampling phân tán, định tuyến các span cùng trace ID đến cùng điểm ra quyết định; nếu không, Collector có thể chỉ nhìn thấy một phần trace.

Không hạ tỷ lệ sampling để che một trace lớn trước khi xác định nguyên nhân. Nếu một request duy nhất tạo ra quá nhiều span, sampling chỉ giảm số lần vấn đề xuất hiện, không làm trace đó nhỏ hơn.

## 9. Giảm áp lực cho Jaeger UI và trình duyệt

Jaeger UI cần tải dữ liệu trace rồi dựng cây span, timeline và chi tiết thuộc tính. Một trace lớn có thể tạo nhiều node, đường liên kết và nội dung text trong DOM. Trình duyệt vì thế có thể dùng nhiều RAM và CPU, ngay cả khi Query API đã trả response thành công.

Các cách xử lý:

1. Thu hẹp service, operation và khoảng thời gian trước khi mở trace.
2. Truy vấn một trace đại diện thay vì mở hàng loạt trace lớn cùng lúc.
3. Dùng trace ID từ log hoặc request để mở đúng trace cần điều tra.
4. Tránh mở đồng thời nhiều tab chứa trace lớn.
5. Đóng tab không dùng và thử lại với trình duyệt sạch extension nếu nghi ngờ extension gây tiêu thụ bộ nhớ.
6. Theo dõi kích thước response và thời gian API trước khi quy lỗi cho UI.
7. Nếu UI bị treo với một trace cụ thể, ghi nhận trace ID, số span và kích thước response rồi điều tra nguồn tạo span.

Không có một giới hạn số span phổ quát bảo đảm mọi trình duyệt đều hiển thị tốt. Khả năng phụ thuộc RAM, CPU, phiên bản browser, số event, độ sâu cây span và kích thước thuộc tính. Không nên khắc phục bằng cách tăng memory limit của browser hoặc máy trạm mà bỏ qua nguyên nhân trace quá lớn.

Nếu Query API phản hồi nhanh nhưng tab UI tăng RAM mạnh, tập trung vào trace size và client rendering. Nếu cả API lẫn UI đều chậm, tiếp tục kiểm tra Query service và storage.

## 10. Tối ưu storage và Query workload

Khi truy vấn rộng và dữ liệu lớn là nhu cầu thường xuyên, cần tối ưu storage và workload thay vì chỉ yêu cầu người dùng thu hẹp truy vấn.

Các biện pháp có thể xem xét:

- Dùng backend được Jaeger v2 hỗ trợ và cấu hình index/partition theo hướng dẫn backend.
- Đặt retention phù hợp để giới hạn lượng dữ liệu cần tìm kiếm.
- Theo dõi shard/partition health, compaction, merge, disk và heap.
- Cấp CPU/memory requests/limits cho Query và Collector dựa trên tải đo được.
- Tách Query khỏi ingest nếu hai vai trò cạnh tranh tài nguyên trong cùng tiến trình.
- Tăng Query replica khi backend và kiến trúc hỗ trợ scale ngang, đồng thời kiểm tra connection pool và giới hạn storage.
- Dùng cache hoặc cơ chế tối ưu truy vấn nếu phiên bản/backend hỗ trợ, sau khi đo tỷ lệ hit và tác động thực tế.
- Giới hạn request concurrency ở gateway hoặc reverse proxy nếu một nhóm client tạo quá nhiều truy vấn đồng thời.

Tăng Query replica không làm một truy vấn đơn lẻ luôn nhanh hơn nếu storage là bottleneck. Tăng replica còn có thể làm số kết nối đồng thời đến storage tăng. Điều chỉnh cần dựa trên metric backend và giới hạn connection pool.

Retention cũng cần cân bằng. Giảm retention làm tập dữ liệu nhỏ hơn và truy vấn lịch sử ngắn hơn, nhưng có thể ảnh hưởng điều tra sự cố muộn. Thống nhất thời hạn lưu trữ với yêu cầu vận hành và tuân thủ trước khi thay đổi.

## 11. Quy trình điều tra từ triệu chứng đến nguyên nhân

Dùng quy trình sau để tránh thay đổi nhiều lớp cùng lúc.

### Bước 1: Ghi nhận phạm vi

Ghi thời điểm, service, operation, người dùng bị ảnh hưởng, trace ID nếu có, khoảng thời gian truy vấn, kích thước response và lỗi hiển thị.

### Bước 2: Đo Query API

Gọi API với bộ lọc hẹp, ghi HTTP status, total time và response size. Lặp lại cùng truy vấn khi tải thấp để so sánh.

### Bước 3: So sánh Query với storage

Kiểm tra log Query và metric search/read của backend. Nếu storage chậm, điều tra index, shard/partition, disk, heap và backend queue. Nếu storage nhanh nhưng Query chậm, kiểm tra CPU, memory, concurrency và serialization.

### Bước 4: Phân tích trace đại diện

Ghi số span, event, link, thuộc tính dài và operation lặp lại. Tìm span cha tạo ra nhiều nhánh hoặc vòng lặp. Không đưa payload nhạy cảm vào báo cáo.

### Bước 5: Phân biệt server với browser

So sánh API response time và kích thước response với thời gian UI dựng trace. Nếu API nhanh mà browser treo, giảm trace size và số trace mở đồng thời; nếu API chậm, tiếp tục ở Query/storage.

### Bước 6: Thay đổi một nhóm chính sách

Ưu tiên sửa instrumentation và route naming, sau đó giới hạn SDK, áp dụng Collector processors và cuối cùng điều chỉnh Query/storage. Ghi lại cấu hình trước/sau để có thể quay lui.

### Bước 7: Kiểm chứng

Gửi trace thử nghiệm, xác minh span cần thiết vẫn còn, Query trả đúng dữ liệu và UI hoạt động ổn định. So sánh CPU, memory, storage latency, response size và dropped spans.

## 12. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Tìm trace theo service mất nhiều giây | Khoảng thời gian quá rộng hoặc index lớn | Giới hạn lookback, thêm operation và kiểm tra storage search latency |
| Danh sách service/operation tải chậm | Nhiều giá trị động hoặc backend phải tổng hợp trên dữ liệu lớn | Chuẩn hóa resource/service/operation naming và rà soát retention/index |
| API chậm nhưng UI chưa mở | Query service hoặc storage chậm | Đo API time, Query CPU/memory, storage latency và queue |
| API nhanh nhưng UI treo | Response lớn hoặc trace có quá nhiều span | Kiểm tra response size, span count, event và thuộc tính dài |
| Một trace làm browser tăng RAM | Fan-out lớn, vòng lặp hoặc payload lớn | Phân tích cây span, giảm instrumentation và thuộc tính |
| Trace có hàng nghìn span giống nhau | Span tạo trong vòng lặp hoặc retry lặp | Giảm span chi tiết, gom thống kê hoặc giới hạn fan-out |
| Query Pod OOMKilled | Response lớn, concurrency cao hoặc memory limit thấp | Xác định query pattern, giảm response/concurrency và đo memory trước khi tăng limit |
| Query timeout khi storage tải cao | Backend queue, shard/partition hoặc disk bị bão hòa | Kiểm tra backend health, search queue và hoạt động bảo trì |
| Collector queue tăng và dropped spans tăng | Storage chậm hoặc payload lớn | Giảm payload, kiểm tra exporter retry, queue và backend latency |
| UI hiển thị trace thiếu span | Sampling, propagation hoặc mất dữ liệu ở pipeline | Kiểm tra trace ID, parent/child, exporter errors và tail-sampling routing |
| Sau khi truncate vẫn thấy token | Chỉ cắt giá trị, chưa xóa trường nhạy cảm | Dùng delete tại nguồn/Collector và xoay vòng credential nếu đã lộ |
| Tăng Query replica nhưng không cải thiện | Storage hoặc network là bottleneck | Đo storage latency, connection pool và network trước khi scale thêm |

## 13. Theo dõi và đặt cảnh báo

Để phát hiện sớm, theo dõi các nhóm chỉ số:

| Nhóm | Chỉ số nên quan sát | Dấu hiệu cần điều tra |
|---|---|---|
| Query | Request rate, error rate, latency percentile, response size | p95/p99 tăng, timeout hoặc response bất thường lớn |
| Collector | Accepted/refused spans, exporter failures, send queue, dropped spans | Queue tăng kéo dài, export retry hoặc drop tăng |
| Tài nguyên | CPU, memory, throttling, OOMKilled, restart count | Pod chạm limit hoặc restart tăng |
| Storage | Read/write latency, rejected requests, queue, disk, heap, shard health | Search latency tăng hoặc backend từ chối request |
| Dữ liệu trace | Span/trace, event/link count, operation count, kích thước payload | Một service tạo trace lớn hoặc operation name tăng nhanh |
| Trình duyệt | Response size, thời gian UI dựng trace, RAM/CPU tab | UI treo khi mở một trace cụ thể |

Không tạo metric label theo trace ID, span ID, request ID hoặc giá trị động có cardinality cao. Nếu cần theo dõi trace lớn, dùng histogram/count hoặc log/diagnostic event đã kiểm soát, có thể nhóm theo service và loại operation ổn định.

Đặt ngưỡng theo baseline và SLO của hệ thống. Ví dụ, cảnh báo khi p95 Query latency tăng liên tục so với baseline, exporter error vượt ngưỡng đã duyệt, hoặc dropped spans xuất hiện trong khoảng thời gian quan sát. Tránh dùng một con số chung cho mọi cluster vì tải, backend và retention khác nhau.

## 14. Checklist xử lý Query chậm và trace lớn

- [ ] Đã xác định sự cố nằm ở Query API, storage hay trình duyệt.
- [ ] Truy vấn có service, operation và khoảng thời gian đủ hẹp.
- [ ] Response time và response size đã được đo.
- [ ] Query Pod không bị CPU throttling, OOMKilled hoặc restart bất thường.
- [ ] Storage search/read latency, queue, disk và index health đã được kiểm tra.
- [ ] Trace đại diện đã được phân tích về số span, event, link và kích thước thuộc tính.
- [ ] Operation name không chứa ID hoặc giá trị động.
- [ ] Instrumentation không tạo span dư thừa trong vòng lặp/fan-out.
- [ ] SDK giới hạn thuộc tính, event, link và độ dài giá trị phù hợp.
- [ ] Collector xóa trường không cần và cắt giá trị theo chính sách.
- [ ] Sampling và routing không làm mất span ngoài dự kiến.
- [ ] UI được kiểm tra với một trace nhỏ trước khi mở trace lớn.
- [ ] Đã xác minh trace mới vẫn đủ thông tin cho điều tra sau tối ưu.
- [ ] Có dashboard/cảnh báo cho Query latency, exporter errors, dropped spans và tài nguyên.

## Tài liệu tham khảo

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình Query, storage và pipeline trong Jaeger v2.
- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Query API và cách truy vấn trace.
- [Jaeger - Storage](https://www.jaegertracing.io/docs/2.23/deployment/storage/) — backend storage và các yếu tố vận hành.
- [OpenTelemetry - General SDK Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/general/) — giới hạn thuộc tính, event và link trong SDK.
- [OpenTelemetry - Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/) — quy ước thuộc tính và tên thao tác ổn định.
- [OpenTelemetry Collector - Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor) — xóa và biến đổi span attributes.
- [OpenTelemetry Collector - Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor) — xử lý thuộc tính bằng OTTL.
- [Kubernetes - Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits và quản lý CPU/bộ nhớ.
