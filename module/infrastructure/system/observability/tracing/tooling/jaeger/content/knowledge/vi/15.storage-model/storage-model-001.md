# Vai trò kho trace chính, kho archive và kho metric

Jaeger v2 cần nhiều loại dữ liệu để phục vụ các câu hỏi vận hành khác nhau. Trace storage giữ các trace và span để tìm kiếm, mở timeline và điều tra một request cụ thể. Archive storage là nơi lưu các trace được chuyển vào vùng lưu trữ dài hạn hoặc ít truy cập hơn theo quy trình archive được cấu hình. Metrics storage lưu chuỗi số liệu đã tổng hợp như request rate, error rate và latency histogram để theo dõi xu hướng, dashboard và cảnh báo.

Ba loại kho có thể cùng tham gia một nền tảng quan sát nhưng không thay thế nhau. Trace store không phải kho metrics; metrics store không thể tái tạo đầy đủ span; archive store cũng không mặc định là một tầng cold storage tự động nhận mọi trace cũ. Khi thiết kế Jaeger v2, cần xác định dữ liệu nào được ghi vào đâu, thành phần nào đọc dữ liệu, thời gian lưu giữ và cách khôi phục khi backend gặp sự cố.

## 1. Ba loại kho và mục đích sử dụng

| Loại kho | Dữ liệu chính | Truy vấn điển hình | Mục tiêu |
|---|---|---|---|
| Kho trace chính (primary trace storage) | Trace, span, resource attributes, events, links và metadata | Tìm trace theo service, operation, thời gian, tag hoặc trace ID | Phục vụ truy vấn và điều tra thường xuyên |
| Kho archive (archive storage) | Trace được lưu trữ qua quy trình archive | Tìm lại trace cũ hoặc trace được lưu riêng để điều tra | Giữ dữ liệu cần bảo tồn nhưng ít truy cập hơn |
| Kho metric (metrics storage) | Counter, gauge, histogram và time series đã tổng hợp | Rate, error rate, percentile, service performance và dashboard | Theo dõi xu hướng, SLI/SLO và cảnh báo |

Kho trace chính thường nằm trên đường ghi dữ liệu của Jaeger: receiver nhận OTLP, processor xử lý span rồi storage exporter ghi trace. Jaeger Query đọc kho này để phục vụ giao diện và API. Archive storage thường là tùy chọn; chỉ các trace được đưa vào quy trình archive mới có trong đó. Metrics storage thường là một hệ thống metrics riêng, chẳng hạn Prometheus, nhận metrics từ OpenTelemetry SDK hoặc Collector.

## 2. Kho trace chính: dữ liệu phục vụ truy vấn hằng ngày

Primary trace storage là backend mà Jaeger dùng để ghi và truy vấn trace thông thường. Mỗi trace có trace ID chung; các span có span ID, parent span ID, timestamps, duration, kind, status, attributes, events và links. Resource attributes xác định service và môi trường tạo ra telemetry.

Luồng ghi cơ bản:

    Ứng dụng và OpenTelemetry SDK
              |
              | OTLP/gRPC hoặc OTLP/HTTP
              v
        Jaeger v2 receiver
              |
          processors
              |
       storage exporter
              |
              v
       Primary trace store
              |
              v
        Jaeger Query/UI

Kho chính thường được tối ưu cho các truy vấn phổ biến: tìm trace theo service và operation, lọc theo thời gian, xem trace ID cụ thể hoặc tìm theo attributes được index. Cấu trúc lưu trữ, khả năng tìm kiếm và chi phí phụ thuộc backend được triển khai. Elasticsearch/OpenSearch, Cassandra và các backend khác có đặc tính vận hành khác nhau; một số bản dựng hoặc cấu hình có thể hỗ trợ các lựa chọn khác. Cần kiểm tra danh sách component và khả năng của Jaeger v2 distribution đang dùng.

Các yếu tố cần đánh giá khi chọn primary storage:

- Throughput ghi: số span/giây và kích thước batch mà backend có thể tiếp nhận.
- Query latency: thời gian tìm trace theo service, operation, tag và trace ID.
- Retention: số ngày hoặc giờ giữ trace trong vùng truy vấn thường xuyên.
- Indexing: thuộc tính nào được index và chi phí index.
- Replication và durability: khả năng chịu lỗi node hoặc zone.
- Scaling: cách tăng dung lượng, shard/partition, node và throughput.
- Backup/restore: cách sao lưu và khôi phục dữ liệu.
- Chi phí: compute, memory, disk, network và vận hành.

Không phải mọi attribute đều nên index. Index quá rộng làm tăng chi phí ghi và dung lượng; index quá ít làm truy vấn khó hoặc chậm. Chọn các trường có giá trị điều tra rõ ràng như service, operation, environment, status và một số attribute ổn định.

## 3. Kho archive: giữ trace được chọn để tra cứu lâu hơn

Archive storage phục vụ trace cần được bảo tồn ngoài vòng truy vấn thông thường. Ví dụ, nhóm vận hành có thể archive một trace liên quan đến sự cố nghiêm trọng để giữ bằng chứng sau khi primary store áp dụng retention ngắn. Trace được archive có thể được truy vấn qua chức năng archive nếu Jaeger deployment và storage backend hỗ trợ.

Điểm quan trọng: archive không tự động đồng nghĩa với lifecycle tiering. Không nên giả định mọi trace cũ sẽ tự chuyển từ primary store sang archive store chỉ vì cấu hình hai backend. Cơ chế archive thường là thao tác có chủ đích hoặc quy trình riêng; việc chuyển dữ liệu, xóa bản gốc, lập lịch và chính sách retention phải được thiết kế rõ ràng.

Các tình huống dùng archive:

- Giữ trace quan trọng liên quan đến sự cố bảo mật hoặc sự cố production.
- Lưu trace phục vụ phân tích sau sự cố hoặc kiểm toán kỹ thuật.
- Bảo tồn một số trace mẫu của luồng nghiệp vụ hiếm.
- Giữ dữ liệu cần tra cứu sau khi primary store đã xóa theo retention.
- Tách chi phí lưu trữ dữ liệu ít truy cập khỏi workload truy vấn thường xuyên.

Archive không thay thế backup. Archive giữ những trace được chọn theo workflow; backup nhằm phục hồi dữ liệu khi backend bị hỏng, xóa nhầm hoặc gặp sự cố. Một archive store vẫn cần backup, access control, kiểm tra tính toàn vẹn và kế hoạch phục hồi phù hợp với giá trị dữ liệu.

## 4. Kho metric: lưu số liệu tổng hợp, không lưu toàn bộ span

Metrics storage giữ các time series đã được tổng hợp hoặc đo đếm, chẳng hạn:

- Request count và request rate.
- Error count và error rate.
- Duration histogram và các percentile tính từ histogram.
- Số span được nhận, từ chối, export hoặc drop.
- Queue utilization, exporter failures và storage latency.
- Service-level metrics phục vụ SLI/SLO.

Một metrics backend như Prometheus thường scrape hoặc nhận metrics từ ứng dụng, OpenTelemetry Collector hoặc thành phần xuất metrics. Jaeger có thể tích hợp với metrics backend để cung cấp một số góc nhìn service performance tùy phiên bản và cấu hình. Trong mô hình Service Performance Monitoring, span metrics có thể được tạo từ trace data bằng connector/processor phù hợp rồi gửi đến Prometheus. Khả năng và cách cấu hình cụ thể phụ thuộc Collector distribution và phiên bản Jaeger.

Metrics khác trace ở mức chi tiết và mục tiêu:

| Đặc điểm | Trace | Metric |
|---|---|---|
| Đơn vị | Một request/transaction và các span | Một phép đo theo thời gian |
| Cardinality | Có thể chứa trace ID, span ID và nhiều attributes | Cần giới hạn label cardinality |
| Truy vấn | Tìm trace cụ thể, xem cây span và timeline | Tính rate, ratio, histogram và xu hướng |
| Dữ liệu chi tiết | Có events, links và quan hệ parent-child | Thường không giữ toàn bộ sự kiện từng request |
| Chi phí | Phụ thuộc số trace/span, kích thước và retention | Phụ thuộc số time series, scrape/ingest và retention |
| Dùng để | Điều tra một request | Phát hiện vấn đề và đo hành vi tổng thể |

Không thể khôi phục trace đầy đủ từ metrics vì metrics không lưu mọi span và quan hệ cha-con. Ngược lại, tính RED từ trace đã sampling có thể gây thiên lệch; metrics nên được instrument độc lập tại ranh giới request nếu cần số liệu tổng thể.

## 5. Tách biệt luồng dữ liệu trace và metrics

Một kiến trúc phổ biến có hai pipeline:

    Ứng dụng
       |
       +---- OTLP traces ----> Jaeger v2 ----> Primary trace storage
       |
       +---- OTel metrics ---> Metrics Collector ---> Prometheus
                                      |
                                      +----> dashboards/alerts

Nếu dùng span-to-metrics, có thể thêm một nhánh chuyển đổi từ traces sang metrics:

    OTLP traces
         |
      Receiver
         |
      Span metrics connector/processor
         |
         +----> Trace pipeline ----> Jaeger storage
         |
         +----> Metrics pipeline --> Prometheus

Nhánh span metrics cần được cấu hình và kiểm thử riêng. Nó có thể tạo request count, error count và duration histogram từ span; nhưng phải xác định rõ span nào đại diện cho request để tránh đếm trùng client/server hoặc span nội bộ. Không nên đưa trace ID hoặc span ID làm label vì cardinality sẽ tăng rất nhanh.

Metrics pipeline và trace pipeline có thể chạy trong cùng OpenTelemetry Collector process hoặc các Collector deployment riêng. Tách riêng giúp độc lập scale và giới hạn tài nguyên, nhưng tăng số thành phần cần vận hành. Quyết định phụ thuộc tải, mức cô lập mong muốn và độ phức tạp của nền tảng.

## 6. Vai trò của Jaeger v2 storage components

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Cấu hình storage thường phân biệt backend và cách các component tham chiếu đến backend đó:

- Storage extension khai báo một hoặc nhiều backend lưu trace.
- Storage exporter nhận trace từ pipeline và ghi vào backend được chỉ định.
- Query extension dùng storage backend để tìm trace và phục vụ API/UI.
- Archive storage, nếu được cấu hình và hỗ trợ, là backend riêng cho trace được archive.
- Metrics backend có thể được cấu hình riêng cho các chức năng cần metrics, tùy bản dựng và tính năng được bật.

Ví dụ khái niệm về việc đặt tên các backend:

    extensions:
      jaeger_storage:
        backends:
          primary_store:
            # Cấu hình backend trace chính
          archive_store:
            # Cấu hình backend archive

    service:
      extensions: [jaeger_storage]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [batch]
          exporters: [jaeger_storage_exporter]

Đoạn trên chỉ minh họa cách phân tách backend theo vai trò; không phải cấu hình hoàn chỉnh có thể chạy nguyên trạng. Cấu trúc chính xác của storage extension, exporter và query extension phụ thuộc phiên bản Jaeger v2 cùng component được đóng gói. Hãy dùng schema của đúng distribution và xác minh cả đường ghi lẫn đường đọc. Không nên tự thêm một exporter hoặc extension name nếu binary không chứa component đó.

## 7. Retention của kho chính và archive

Retention xác định dữ liệu được giữ trong bao lâu. Với primary store, retention thường được đặt theo nhu cầu truy vấn thường xuyên, dung lượng và chi phí. Trace cũ hơn thời hạn có thể bị xóa bởi backend lifecycle policy hoặc cơ chế retention tương ứng.

Archive retention là chính sách riêng. Trace được archive có thể cần giữ lâu hơn, nhưng thời gian giữ phải phù hợp với mục tiêu điều tra, yêu cầu nội bộ và dung lượng. Archive không nên trở thành nơi chứa mọi trace không giới hạn; cần quy định tiêu chí chọn trace, quyền truy cập và thời hạn xóa.

| Chính sách | Kho trace chính | Kho archive |
|---|---|---|
| Phạm vi | Trace được ingest bình thường | Trace được chọn và archive |
| Thời gian giữ | Thường ngắn hơn để tối ưu truy vấn/chi phí | Có thể dài hơn theo nhu cầu |
| Truy cập | Truy vấn thường xuyên trong Jaeger | Truy vấn ít thường xuyên qua chức năng archive nếu hỗ trợ |
| Xóa dữ liệu | Theo retention/lifecycle của primary backend | Theo retention/lifecycle riêng |
| Mục tiêu | Điều tra sự cố gần đây và truy vấn hằng ngày | Bảo tồn bằng chứng hoặc trace đặc biệt |

Ví dụ một tổ chức giữ trace thông thường 7 ngày trong primary store và archive trace của sự cố nghiêm trọng trong 90 ngày. Đây chỉ là ví dụ chính sách, không phải mặc định Jaeger. Cần xác định ai được phép archive, trace nào đủ điều kiện và cách xác nhận thao tác thành công.

## 8. Dung lượng và chi phí của từng loại kho

Chi phí primary trace storage phụ thuộc vào số span, kích thước attributes/events, index và retention. Chi phí archive phụ thuộc vào số trace được chọn, thời gian giữ và loại backend lưu trữ. Chi phí metrics phụ thuộc vào số time series, số label, scrape interval, số histogram buckets và retention.

Một ước lượng sơ bộ cho trace storage:

    daily_trace_bytes
      = spans_per_second
        × average_span_size_bytes
        × 86,400

    retained_bytes
      ≈ daily_trace_bytes
        × retention_days
        × storage_overhead_factor

Đây là ước lượng ban đầu. Cần tính thêm replication, index, compression, metadata và tăng trưởng traffic. Average span size cần đo từ dữ liệu thực tế; một span có nhiều attributes/events có thể lớn hơn nhiều span đơn giản.

Với metrics, cardinality thường là yếu tố quan trọng. Mỗi tổ hợp label tạo một time series; thêm trace ID, user ID hoặc request ID vào label có thể làm số series tăng theo số request. Với trace, trace ID là định danh dữ liệu cần thiết; với metrics, nó nên được liên kết qua exemplar nếu backend hỗ trợ thay vì làm label.

## 9. Sao lưu, phục hồi và độ bền dữ liệu

Primary store, archive store và metrics store cần kế hoạch bảo vệ riêng vì semantics khác nhau:

- Primary trace store: backup hoặc snapshot theo khả năng backend; xác minh khôi phục index và dữ liệu trace.
- Archive store: bảo vệ trace được chọn khỏi xóa nhầm hoặc mất dữ liệu; lưu metadata để tìm lại.
- Metrics store: xác định retention, replication và khả năng phục hồi time series; chấp nhận rằng metrics có thể được tái tạo một phần từ nguồn telemetry mới nhưng không thể khôi phục lịch sử đã mất nếu không có backup.

Một số pipeline có queue hoặc persistent buffer trước storage để hấp thụ gián đoạn ngắn. Queue không thay thế backup và không đảm bảo dữ liệu bền vững nếu chưa cấu hình persistent storage, giới hạn dung lượng và retry. Nếu exporter queue đầy hoặc Collector restart khi dữ liệu chỉ nằm trong memory, span có thể mất.

Kiểm thử phục hồi nên gồm:

1. Tạo trace có trace ID đã biết và xác nhận xuất hiện trong primary store.
2. Thực hiện backup/snapshot theo backend.
3. Mô phỏng sự cố trong môi trường thử nghiệm và khôi phục vào môi trường cô lập.
4. Truy vấn lại trace ID và xác minh span count, attributes, events.
5. Thử truy vấn archive trace nếu có archive backend.
6. Xác nhận metrics history và dashboard sau khôi phục.
7. Ghi lại RPO/RTO thực tế thay vì chỉ dựa trên thông số lý thuyết.

## 10. Quyền truy cập và bảo mật giữa các kho

Trace có thể chứa URL, database statement, exception, user metadata hoặc dữ liệu nghiệp vụ. Metrics labels cũng có thể chứa thông tin nhạy cảm nếu instrumentation thiết kế không cẩn thận. Archive có thể giữ dữ liệu lâu hơn nên cần kiểm soát quyền chặt chẽ.

Các biện pháp cần cân nhắc:

- Phân quyền ghi/đọc riêng cho Jaeger Query, storage exporter và công cụ archive.
- Dùng TLS hoặc mTLS khi kết nối đến backend qua mạng.
- Lưu credentials trong secret manager hoặc Kubernetes Secret được quản lý đúng cách.
- Giới hạn quyền archive/delete để tránh xóa hoặc bảo tồn dữ liệu ngoài chính sách.
- Kiểm soát dữ liệu nhạy cảm trong span attributes, events và metric labels.
- Đặt retention và quy trình xóa dữ liệu phù hợp chính sách tổ chức.
- Audit các thao tác truy vấn hoặc archive nếu nền tảng hỗ trợ.

Không nên dùng một tài khoản có quyền quản trị toàn bộ backend cho mọi component. Tách quyền theo chức năng giúp giảm tác động khi một credential bị lộ hoặc một service bị xâm nhập.

## 11. Chẩn đoán khi trace, archive hoặc metrics không xuất hiện

| Triệu chứng | Nơi cần kiểm tra | Nguyên nhân có thể |
|---|---|---|
| Trace không xuất hiện trong Jaeger | Receiver, processor, storage exporter, primary backend | OTLP lỗi, filter/sampling, exporter lỗi hoặc backend từ chối ghi |
| Trace tìm thấy theo ID nhưng không tìm theo tag | Index mapping và query capabilities | Attribute không được index hoặc kiểu dữ liệu không phù hợp |
| Archive query không có kết quả | Archive operation, archive backend và query configuration | Trace chưa được archive, sai backend hoặc chức năng chưa được bật |
| Trace cũ biến mất | Primary retention/lifecycle | Dữ liệu đã hết hạn hoặc lifecycle xóa |
| Metrics không có trên dashboard | Metrics SDK, Collector metrics pipeline, Prometheus scrape/remote write | Instrumentation chưa bật, endpoint scrape sai hoặc exporter lỗi |
| RED metrics khác số trace | Sampling hoặc span metrics chọn sai loại span | Trace không phải mẫu đại diện; đếm trùng client/server |
| Storage tăng dung lượng nhanh | Span volume, attributes, index, retention và replication | Traffic tăng, span lớn hoặc index quá rộng |
| Archive và primary có dữ liệu khác nhau | Quy trình archive/copy và thời điểm truy vấn | Chỉ một số trace được archive hoặc thao tác chưa hoàn tất |

Điều tra theo đường đi của dữ liệu:

1. Xác nhận ứng dụng đã tạo span và exporter gửi đúng OTLP endpoint.
2. Kiểm tra receiver và processor của Jaeger v2 có nhận/giữ span.
3. Kiểm tra storage exporter và backend primary.
4. Nếu tìm archive, xác nhận trace đã được archive và query đang dùng đúng archive backend.
5. Nếu xem RED hoặc service metrics, kiểm tra metrics pipeline và metrics backend riêng.
6. So sánh trace ID, service, thời gian và số span với log/metrics của cùng request.
7. Kiểm tra retention, index, queue, exporter retries và backend health.

## 12. Thực hành tốt

- Dùng primary trace storage cho trace được truy vấn thường xuyên và đặt retention theo nhu cầu điều tra.
- Chỉ dùng archive cho trace cần bảo tồn; không giả định archive tự động là cold tier cho mọi trace cũ.
- Dùng metrics storage riêng cho time series, histogram và RED; không coi metrics là bản sao trace.
- Nếu tạo span metrics từ trace, xác định rõ loại span đại diện cho request và tránh đếm trùng.
- Đánh giá backend theo ingest throughput, query latency, retention, replication, index và chi phí.
- Chuẩn hóa resource attributes và giới hạn index vào các trường có giá trị truy vấn.
- Ước lượng dung lượng từ spans/s, kích thước span thực tế và retention; tính cả index/replication.
- Thiết kế backup/restore riêng cho primary, archive và metrics backend.
- Giới hạn quyền ghi, đọc, archive và delete; dùng TLS và quản lý secret an toàn.
- Theo dõi exporter errors, queue, storage latency, disk usage, retention và metrics scrape failures.
- Xác minh component/schema theo Jaeger v2 distribution đang chạy; ví dụ cấu hình phải khớp binary thực tế.

## 13. Tóm tắt

Kho trace chính giữ trace/span phục vụ truy vấn và điều tra hằng ngày. Kho archive giữ những trace được chọn để bảo tồn hoặc tra cứu lâu hơn theo một quy trình archive riêng; nó không mặc định tự động chuyển toàn bộ trace cũ khỏi primary store. Kho metric lưu time series đã tổng hợp như request rate, error rate và latency histogram, thường nằm trong metrics backend riêng như Prometheus.

Trong Jaeger v2, OTLP trace đi qua receiver, processors và storage exporter để ghi vào primary backend; Query đọc dữ liệu để phục vụ UI/API. Metrics có thể được instrument độc lập hoặc tạo từ span qua pipeline phù hợp, nhưng không thể thay thế trace chi tiết. Thiết kế tốt cần xác định vai trò từng kho, luồng ghi/đọc, retention, backup, quyền truy cập và cách chẩn đoán riêng cho từng loại dữ liệu.
