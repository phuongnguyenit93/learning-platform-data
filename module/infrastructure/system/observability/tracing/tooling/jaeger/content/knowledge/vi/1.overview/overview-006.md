# Các khả năng chính: tìm kiếm, xem trace, phân tích phụ thuộc và giám sát dịch vụ

Jaeger là nền tảng mã nguồn mở dùng để thu thập, lưu trữ, truy vấn và trực quan hóa dữ liệu truy vết phân tán. Với Jaeger v2, phần tiếp nhận và xử lý telemetry được xây dựng trên OpenTelemetry Collector. Ứng dụng có thể gửi trace bằng OTLP; pipeline của Jaeger tiếp nhận span, xử lý theo cấu hình rồi chuyển đến backend lưu trữ. Thành phần Query đọc dữ liệu từ backend và cung cấp giao diện để người vận hành tìm kiếm, phân tích trace, xem quan hệ giữa các dịch vụ và theo dõi hiệu năng.

Bốn khả năng thường được sử dụng nhất là:

1. **Tìm kiếm trace:** khoanh vùng các yêu cầu theo thời gian, dịch vụ, thao tác, thuộc tính hoặc thời lượng.
2. **Xem và phân tích trace:** lần theo các span theo trục thời gian, tìm lỗi và xác định công đoạn gây chậm.
3. **Phân tích phụ thuộc:** xem dịch vụ nào gọi dịch vụ nào để hiểu cấu trúc và phạm vi ảnh hưởng của hệ thống.
4. **Giám sát hiệu năng dịch vụ:** tổng hợp tốc độ yêu cầu, tỷ lệ lỗi và độ trễ để nhận biết nơi cần điều tra.

Các khả năng này bổ trợ lẫn nhau. Bảng giám sát giúp phát hiện dịch vụ bất thường; biểu đồ phụ thuộc cung cấp ngữ cảnh về các thành phần liên quan; Search tìm những trace đáng chú ý; trace view cho phép đi sâu đến span cụ thể. Mức độ hiển thị của từng tính năng phụ thuộc cấu hình Jaeger v2, loại backend và dữ liệu instrumentation mà ứng dụng gửi lên.

## 1. Vị trí của Jaeger trong luồng quan sát

Một triển khai Jaeger v2 thường có luồng dữ liệu như sau:

```text
Ứng dụng
  OpenTelemetry SDK / instrumentation
              |
              | OTLP
              v
Jaeger v2 - Collector pipeline
  Receiver -> Processor -> Exporter
              |
              v
       Trace storage backend
              |
              v
       Jaeger Query service
              |
              v
           Jaeger UI
   Search | Trace | Dependencies | Monitor
```

Collector pipeline có thể nhận trace qua OTLP/gRPC hoặc OTLP/HTTP, sau đó chạy các processor như batch hoặc memory limiter trước khi xuất dữ liệu. Tùy mục tiêu triển khai, Jaeger có thể chạy dưới dạng một tiến trình kết hợp nhiều vai trò hoặc tách riêng collector, query và ingester. Điểm quan trọng là pipeline ghi trace và Query phải sử dụng cùng backend logic; nếu chúng trỏ đến các kho dữ liệu khác nhau, giao diện có thể không tìm thấy trace dù collector đã nhận dữ liệu.

Jaeger tập trung vào trace. Log và metric vẫn thường được thu thập, lưu trữ và phân tích bằng các hệ thống tương ứng. Khi liên kết trace với log hoặc metric qua trace ID, service name và thời gian, người vận hành có thể chuyển từ dấu hiệu bất thường sang bằng chứng chi tiết nhanh hơn.

## 2. Tìm kiếm trace

Search giúp tìm những yêu cầu cụ thể trong lượng lớn trace đã được lưu. Trong Jaeger UI, người vận hành thường có thể kết hợp các điều kiện sau:

| Điều kiện | Ý nghĩa và cách sử dụng |
|---|---|
| Lookback / khoảng thời gian | Giới hạn dữ liệu theo thời điểm; cần bao phủ thời gian xảy ra sự cố |
| Service | Chọn dịch vụ có span cần điều tra |
| Operation | Chọn loại thao tác trong dịch vụ, chẳng hạn một route HTTP hoặc một lời gọi RPC |
| Tags | Lọc theo thuộc tính span hoặc resource mà backend hỗ trợ truy vấn |
| Min Duration / Max Duration | Tìm các trace có thời lượng nằm trong khoảng quan tâm |
| Trace ID | Mở trực tiếp một trace đã biết mã định danh |

Ví dụ, khi người dùng báo rằng thao tác thanh toán đôi lúc thất bại, nhóm vận hành có thể chọn service `payment`, operation `POST /charges`, khoảng thời gian tương ứng và thuộc tính mã phản hồi lỗi nếu dữ liệu cùng backend hỗ trợ lọc thuộc tính đó. Sau đó, mở một kết quả để xem toàn bộ hành trình của yêu cầu.

Một kết quả Search là một trace, không chỉ là một span riêng lẻ. Điều kiện lọc giúp xác định trace có chứa dữ liệu phù hợp; khi mở kết quả, người vận hành vẫn có thể xem các span liên quan ở những dịch vụ khác. Đây là điểm hữu ích khi lỗi xuất hiện ở một dịch vụ phụ thuộc nhưng được người dùng cảm nhận tại API đầu vào.

Nên tìm kiếm theo trình tự từ rộng đến hẹp:

1. Chọn đúng khoảng thời gian và xác nhận dữ liệu còn nằm trong thời hạn lưu trữ.
2. Chọn service có liên quan đến luồng xử lý.
3. Chọn operation nếu đã biết tên thao tác thực tế.
4. Bổ sung tag hoặc giới hạn thời lượng để giảm số kết quả.
5. Mở nhiều trace đại diện, so sánh trace bình thường với trace lỗi hoặc chậm.

Nếu không có kết quả, hãy bỏ bớt điều kiện để xác định bộ lọc nào đang loại dữ liệu. Tên operation và tag phải khớp với dữ liệu thực tế; instrumentation có thể dùng semantic convention khác nhau theo phiên bản thư viện. Khoảng thời gian cũng phải tính đến độ trễ xuất dữ liệu, sai lệch đồng hồ và retention của backend.

## 3. Xem trace và phân tích span

Trace view trình bày các span của một trace theo thời gian. Mỗi span là một đơn vị công việc có thời điểm bắt đầu, thời lượng, tên, service phát sinh và ngữ cảnh liên kết với các span khác. Jaeger thường hiển thị trace dưới dạng biểu đồ Gantt hoặc waterfall; tùy phiên bản giao diện còn có thể cung cấp cách nhìn dạng đồ thị, flame graph, bảng thống kê hoặc JSON.

**Ví dụ một yêu cầu tạo đơn hàng**

```text
Thời gian ---------------------------------------------------->

api-gateway  POST /orders   [==============================]
  checkout   POST /orders      [=========================]
    checkout orders.validate   [====]
    inventory inventory.reserve     [==========]
    payment   POST /charges                [=========]
```

Sơ đồ minh họa cho thấy span cha bao trùm các công việc con. Các span con có thể chạy tuần tự hoặc song song; vì vậy tổng thời lượng của chúng không nhất thiết bằng thời lượng span cha. Khi đọc waterfall, hãy quan sát cả vị trí bắt đầu, độ dài thanh và quan hệ cha–con.

Khi chọn một span, người vận hành có thể kiểm tra:

- **Service và operation:** thành phần nào thực hiện công việc và loại thao tác đang chạy.
- **Thời gian và duration:** span bắt đầu khi nào, kéo dài bao lâu và có nằm trên đường găng của yêu cầu hay không.
- **Quan hệ cha–con:** span được gọi từ đâu, gọi tiếp thành phần nào và khoảng chờ xuất hiện ở vị trí nào.
- **Status:** span có báo lỗi hay không; lỗi có thể xuất hiện ở span con dù span cha vẫn hoàn tất theo cách xử lý của ứng dụng.
- **Attributes và resource attributes:** thông tin HTTP, RPC, database, môi trường triển khai hoặc dữ liệu nghiệp vụ đã được cho phép ghi nhận.
- **Events và links:** sự kiện xảy ra trong vòng đời span và liên kết đến ngữ cảnh trace khác, hữu ích với một số luồng bất đồng bộ.

Ví dụ, nếu span `POST /orders` mất hai giây và span con `POST /charges` chiếm phần lớn khoảng thời gian đó, nhóm vận hành có thể chuyển trọng tâm sang dịch vụ thanh toán. Nếu span thanh toán lại có span con truy vấn cơ sở dữ liệu kéo dài, trace cung cấp bằng chứng để tiếp tục điều tra ở tầng lưu trữ. Trace cho biết vị trí và thời điểm xảy ra chậm; log, metric và dữ liệu hệ thống liên quan giúp xác nhận nguyên nhân sâu hơn.

Không nên kết luận một span là nguyên nhân chỉ vì nó có thời lượng dài. Một span có thể bao gồm thời gian chờ mạng, chờ tài nguyên, retry hoặc công việc con. Hãy kiểm tra các span con, events, status và log tương ứng trước khi xác định biện pháp khắc phục.

## 4. Phân tích phụ thuộc giữa các dịch vụ

Trang Dependencies thể hiện quan hệ gọi giữa các dịch vụ được quan sát trong trace. Mỗi nút đại diện cho một service; cạnh có hướng biểu diễn quan hệ gọi từ dịch vụ này sang dịch vụ khác. Ví dụ, đồ thị `api-gateway -> checkout -> payment` cho biết trace đã ghi nhận các lời gọi giữa những thành phần đó.

Biểu đồ phụ thuộc giúp trả lời các câu hỏi vận hành:

- Một dịch vụ đang phụ thuộc vào những dịch vụ nào?
- Nếu một dịch vụ gặp sự cố, những luồng xử lý nào có thể bị ảnh hưởng?
- Một dịch vụ mới có xuất hiện trong đường đi của yêu cầu sau lần triển khai gần đây không?
- Có thành phần nào trở thành điểm tập trung của nhiều luồng gọi hay không?

Jaeger có thể cung cấp cách xem kiến trúc hệ thống với các quan hệ trực tiếp giữa dịch vụ, và ở những phiên bản hỗ trợ có thể cung cấp đồ thị phụ thuộc sâu hơn theo một dịch vụ trọng tâm. Đồ thị quan hệ trực tiếp không chứng minh rằng mọi đường đi đều đi qua tất cả các nút. Chẳng hạn, việc thấy `A -> B` và `B -> C` không đủ để kết luận có một trace duy nhất đi theo chuỗi `A -> B -> C`.

### Dữ liệu tạo nên đồ thị phụ thuộc

Đồ thị được suy ra từ trace đã thu thập. Với bộ nhớ trong, một số triển khai có thể tính quan hệ từ trace hiện có. Khi dùng storage phân tán như Elasticsearch hoặc OpenSearch, quét toàn bộ dữ liệu để dựng đồ thị mỗi lần mở trang thường tốn kém. Triển khai thực tế có thể cần một tiến trình phân tích phụ thuộc chạy định kỳ hoặc liên tục để tổng hợp quan hệ rồi ghi kết quả vào storage.

Vì thế, trang Dependencies trống không nhất thiết có nghĩa là các dịch vụ không gọi nhau. Có thể chưa có trace, thiếu dữ liệu phụ thuộc đã tổng hợp, khoảng thời gian truy vấn không phù hợp, hoặc pipeline không truyền đủ trace context. Hãy kiểm tra cấu hình tạo dữ liệu phụ thuộc và trạng thái tác vụ phân tích tương ứng.

### Giới hạn khi đọc service graph

- Đồ thị phản ánh những quan hệ có mặt trong dữ liệu trace được lưu, không phải toàn bộ cấu hình mạng hoặc mọi đường gọi có thể xảy ra.
- Sampling có thể làm mất một số quan hệ ít gặp; dữ liệu trong một khoảng thời gian ngắn có thể không đại diện cho toàn hệ thống.
- Luồng bất đồng bộ qua hàng đợi có thể cần instrumentation và liên kết ngữ cảnh phù hợp để thể hiện đúng mối quan hệ.
- Đồ thị có thể trễ so với hệ thống đang chạy nếu tác vụ tổng hợp thực hiện theo lịch.
- Một cạnh thể hiện quan hệ phụ thuộc quan sát được, không tự xác định nguyên nhân lỗi hay thứ tự đầy đủ của mọi thao tác.

Hãy dùng service graph để hiểu phạm vi và định hướng điều tra, sau đó mở trace cụ thể để xác minh một yêu cầu thực sự đi qua những thành phần nào.

## 5. Giám sát hiệu năng dịch vụ với Service Performance Monitoring

Jaeger có tính năng Service Performance Monitoring (SPM), thường được hiển thị trong tab **Monitor** khi được bật và cấu hình. SPM tổng hợp span thành các chỉ số RED ở cấp service và operation:

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Request rate | Tốc độ yêu cầu hoặc lời gọi được quan sát | Lưu lượng có tăng hoặc giảm bất thường không? |
| Error rate | Tỷ lệ yêu cầu/span được phân loại là lỗi | Lỗi có tăng sau khi triển khai không? |
| Duration | Phân vị độ trễ, thường gồm P50, P75 và P95 | Độ trễ của phần lớn yêu cầu và nhóm yêu cầu chậm thay đổi ra sao? |

SPM giúp phát hiện service hoặc operation đáng chú ý mà không cần biết trước tên operation để bắt đầu tìm kiếm. Khi thấy tỷ lệ lỗi hoặc P95 tăng, người vận hành có thể mở truy vấn trace đã được điền sẵn service, operation và khoảng thời gian để điều tra chi tiết. Một số màn hình còn cung cấp chỉ số Impact kết hợp độ trễ và tốc độ yêu cầu để giúp ưu tiên operation có ảnh hưởng đáng kể.

SPM là tính năng cần cấu hình. Với backend metric tương thích PromQL, pipeline có thể dùng SpanMetrics Connector để tổng hợp span thành metric, xuất metric đến hệ thống như Prometheus, rồi cấu hình Jaeger Query đọc metric backend đó. Với Elasticsearch hoặc OpenSearch, Jaeger có thể hỗ trợ truy vấn metric trực tiếp từ backend theo cấu hình và phiên bản tương ứng. Tab Monitor cũng cần được bật trong cấu hình UI; việc chỉ gửi OTLP trace đến Jaeger không tự động đảm bảo SPM đã sẵn sàng.

Ví dụ cấu hình rút gọn cho hướng SpanMetrics và Prometheus:

```yaml
connectors:
  spanmetrics:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
```

Đây là đoạn minh họa quan hệ giữa pipeline traces và metrics; tên exporter, endpoint, extension storage và cấu hình cụ thể phải khớp bản Jaeger v2 cùng các component được đóng gói trong môi trường. Cần cấu hình thêm metrics backend cho Jaeger Query và bật `monitor.menuEnabled` trong UI config. Hãy tham khảo cấu hình triển khai thực tế trước khi áp dụng vào production.

SPM cũng phụ thuộc chất lượng instrumentation. Span cần có service và operation phù hợp; span kind và status phải được ghi đúng để phép tổng hợp phản ánh đúng request và error. Nếu một operation xuất hiện trong Search nhưng không có trong Monitor, hãy kiểm tra span kind, nhãn metric, pipeline SpanMetrics và truy vấn của metrics backend.

## 6. Giám sát chính Jaeger

Ngoài giám sát các dịch vụ nghiệp vụ, cần theo dõi chính Jaeger để biết trace có được tiếp nhận và lưu trữ hay không. Jaeger v2 dùng OpenTelemetry Collector nên có thể quan sát các metric nội bộ của receiver và exporter, ví dụ:

| Metric | Ý nghĩa |
|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver đã chấp nhận |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công |
| `otelcol_exporter_send_failed_spans` | Số span exporter gửi thất bại |

Nếu số span được chấp nhận tăng nhưng số span gửi thành công không tăng tương ứng, cần kiểm tra processor, exporter, kết nối storage, giới hạn tài nguyên và log của Jaeger. Các metric này giúp phân biệt tình huống ứng dụng không gửi trace với tình huống Jaeger nhận được trace nhưng không ghi thành công.

Jaeger cũng cần được giám sát về CPU, bộ nhớ, dung lượng storage, độ trễ truy vấn, lỗi kết nối backend và thời gian lưu dữ liệu. Các metric nội bộ nên được scrape bởi hệ thống giám sát phù hợp; Jaeger UI không thay thế nền tảng cảnh báo và quản lý metric hạ tầng.

## 7. Kết hợp các khả năng trong một quy trình điều tra

Giả sử sau khi phát hành phiên bản mới, người dùng phản ánh thao tác thanh toán chậm và đôi khi thất bại. Có thể kết hợp các khả năng của Jaeger theo quy trình sau:

1. **Kiểm tra Monitor:** xem request rate, error rate và các phân vị duration của service/operation liên quan. Xác định thời điểm bắt đầu bất thường và mức độ ảnh hưởng.
2. **Xem Dependencies:** xác định các dịch vụ gọi đến hoặc được gọi bởi `payment`; chú ý những thành phần vừa thay đổi hoặc có thể ảnh hưởng đến luồng thanh toán.
3. **Tìm trace:** mở Search với khoảng thời gian phù hợp, chọn service và operation, thêm điều kiện lỗi hoặc duration nếu có.
4. **Đọc waterfall:** mở trace chậm hoặc lỗi, xác định span kéo dài, span báo lỗi và các lời gọi con.
5. **Đối chiếu dữ liệu:** dùng trace ID, service, operation và timestamp để tìm log tương ứng; so sánh với metric hạ tầng và thay đổi triển khai.
6. **Xác minh đường dữ liệu:** nếu trace bị thiếu hoặc chỉ có một phần, kiểm tra metric accepted/refused/sent/failed của Jaeger, sampling, propagation và storage.

Ví dụ, Monitor cho thấy P95 của `payment.authorize` tăng sau triển khai. Search tìm được trace có cùng operation; waterfall cho thấy span gọi cơ sở dữ liệu chiếm phần lớn thời gian. Dependencies cho biết `payment` còn phụ thuộc vào một dịch vụ quản lý thông tin khách hàng. Nhóm vận hành có thể dùng các thông tin này để chọn đúng log và metric cần đối chiếu thay vì kiểm tra ngẫu nhiên mọi thành phần.

## 8. Các yếu tố ảnh hưởng đến độ đầy đủ của kết quả

Kết quả trong Jaeger chỉ phản ánh dữ liệu đã được instrument, gửi, tiếp nhận, lưu trữ và truy vấn thành công. Khi sử dụng các tính năng, cần lưu ý:

- **Instrumentation:** nếu một dịch vụ không tạo span hoặc không truyền trace context, hành trình sẽ bị đứt đoạn.
- **Sampling:** trace không được lấy mẫu sẽ không xuất hiện trong kết quả. Sampling thấp có thể làm mất các trường hợp hiếm cần điều tra.
- **Pipeline:** processor có thể loại bỏ hoặc thay đổi dữ liệu; exporter có thể thất bại khi backend quá tải hoặc không kết nối được.
- **Storage và retention:** dữ liệu hết hạn lưu trữ không còn tìm kiếm được; giới hạn backend ảnh hưởng đến thời gian và khả năng truy vấn.
- **Cardinality:** tên service, operation và tag chứa giá trị biến thiên theo từng request làm tăng cardinality, gây khó tìm kiếm và tăng chi phí lưu trữ.
- **Quyền truy cập và bảo mật:** span có thể chứa thông tin nhạy cảm; cần giới hạn quyền đọc, bảo vệ kết nối và tránh ghi token, mật khẩu hoặc dữ liệu cá nhân không cần thiết.

Không tìm thấy trace không đồng nghĩa chắc chắn ứng dụng không tạo ra yêu cầu. Hãy kiểm tra thời gian, bộ lọc, sampling, trạng thái receiver/exporter, backend và khả năng truy vấn theo từng bước. Khi cần độ tin cậy cao cho điều tra, nên kết hợp trace với log, metric và dữ liệu triển khai.

## 9. Bảng chọn tính năng theo câu hỏi

| Câu hỏi cần trả lời | Tính năng Jaeger nên dùng | Kết quả mong đợi |
|---|---|---|
| Yêu cầu nào bị chậm hoặc lỗi? | Search | Danh sách trace thỏa điều kiện |
| Công đoạn nào trong yêu cầu mất nhiều thời gian? | Trace view / waterfall | Span và quan hệ thời gian để khoanh vùng công đoạn |
| Dịch vụ nào gọi hoặc phụ thuộc vào dịch vụ nào? | Dependencies | Đồ thị quan hệ dịch vụ được suy ra từ trace |
| Dịch vụ nào có tỷ lệ lỗi hoặc độ trễ tăng? | Monitor / SPM | RED metrics theo service và operation |
| Jaeger có nhận và ghi trace thành công không? | Metric nội bộ và log của Jaeger | Số span accepted, refused, sent và failed |

Tìm kiếm, trace view, dependency graph và SPM tạo thành một chuỗi điều tra từ dấu hiệu tổng quan đến lần thực thi cụ thể. Khi hiểu rõ nguồn dữ liệu và điều kiện cấu hình của từng tính năng, nhóm vận hành có thể dùng Jaeger v2 để quan sát luồng yêu cầu xuyên dịch vụ, xác định điểm nghẽn và chẩn đoán vấn đề trong hệ thống phân tán.

## Tài liệu tham khảo

- [Jaeger v2 - Features](https://www.jaegertracing.io/docs/latest/features/)
- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/latest/architecture/spm/)
- [Jaeger v2 - Frequently Asked Questions](https://www.jaegertracing.io/docs/latest/faq/)
- [Jaeger v2 - Monitoring Jaeger](https://www.jaegertracing.io/docs/latest/operations/monitoring/)
