# Tìm theo thuộc tính hoặc tag và kiểm tra khả năng lập chỉ mục của backend

Jaeger cho phép tìm trace theo dịch vụ, operation, khoảng thời gian, thời lượng và các thuộc tính gắn với span. Khi dùng OpenTelemetry, các thuộc tính Resource và span attributes được hiển thị trong chi tiết trace; trong mô hình tìm kiếm của Jaeger, chúng thường được gọi bằng thuật ngữ lịch sử là **tags**. Tuy nhiên, một thuộc tính xuất hiện khi mở trace không có nghĩa backend chắc chắn đã lập chỉ mục thuộc tính đó để tìm kiếm.

Khả năng tìm theo tag phụ thuộc vào storage backend, schema hoặc mapping, cấu hình index và cách Jaeger Query chuyển bộ lọc thành truy vấn lưu trữ. Vì vậy, khi không tìm thấy trace bằng một thuộc tính, cần phân biệt ba tình huống: trace không được thu thập hoặc lưu, trace đã lưu nhưng thuộc tính không được lập chỉ mục, hoặc truy vấn dùng sai tên/giá trị thuộc tính.

## 1. Tìm trace theo những tiêu chí nào?

Trong Jaeger UI, truy vấn thường bắt đầu bằng việc chọn service, operation và khoảng thời gian. Có thể thu hẹp kết quả bằng thời lượng và tags:

| Bộ lọc | Mục đích | Ví dụ |
| --- | --- | --- |
| Service | Chọn dịch vụ phát sinh span | **checkout** |
| Operation | Chọn thao tác trong dịch vụ | **POST /checkout** |
| Lookback / time range | Giới hạn thời gian tìm kiếm | 15 phút gần nhất |
| Min duration | Chỉ tìm trace có thời lượng từ ngưỡng trở lên | **500ms** |
| Max duration | Loại trace dài hơn ngưỡng | **5s** |
| Tags / attributes | Lọc theo cặp khóa và giá trị | **http.response.status_code=500** |

Service và operation giúp khoanh vùng tập trace trước khi áp dụng tag filter. Ví dụ, để điều tra lỗi thanh toán, hãy chọn service **checkout**, operation **POST /checkout**, khoảng thời gian có sự cố và tag **error.type** hoặc mã trạng thái HTTP nếu instrumentation đã ghi các thuộc tính đó.

Tag filter thường dùng phép so khớp theo khóa và giá trị. Không nên giả định ô tìm kiếm tag hoạt động như tìm kiếm toàn văn hoặc hỗ trợ wildcard/substring. Hãy dùng đúng tên thuộc tính và giá trị được lưu; nếu backend hoặc giao diện hỗ trợ toán tử nâng cao, kiểm tra tài liệu của phiên bản đang chạy.

## 2. Phân biệt Resource attributes và span attributes

OpenTelemetry gắn metadata ở các phạm vi khác nhau:

- **Resource attributes** mô tả dịch vụ hoặc instance phát telemetry, ví dụ **service.name**, **service.namespace**, **service.version** và **deployment.environment.name**.
- **Span attributes** mô tả một thao tác, ví dụ **http.request.method**, **http.response.status_code**, **db.system.name** hoặc **messaging.destination.name**.
- **Events** ghi lại mốc thời gian bên trong span. Attributes của event không nhất thiết được truy vấn giống span tags.

Jaeger hiển thị Resource và span attributes trong chi tiết span. Mô hình dữ liệu Jaeger truyền thống gọi các cặp khóa/giá trị này là tags; khi chuyển từ Jaeger v1 sang Jaeger v2, có thể gặp cả hai cách gọi trong UI, API và tài liệu.

Ví dụ một trace của dịch vụ checkout:

~~~text
Resource:
  service.name = checkout
  service.namespace = commerce
  service.version = 2.4.1
  deployment.environment.name = production

Span: POST /checkout
  http.request.method = POST
  http.response.status_code = 500
  error.type = InventoryTimeout

Event: exception
  exception.type = TimeoutError
  exception.message = inventory request timed out
~~~

**service.name** giúp chọn dịch vụ; **http.response.status_code** và **error.type** mô tả kết quả của span. **exception.message** thuộc event và có thể chứa nội dung biến thiên hoặc nhạy cảm, do đó không nên mặc định lập chỉ mục hoặc dùng làm điều kiện tìm kiếm.

## 3. Tạo thuộc tính có ích cho tìm kiếm

Một thuộc tính có ích cho tìm kiếm cần có tên ổn định, kiểu dữ liệu nhất quán và giá trị có ý nghĩa vận hành. Hãy ưu tiên semantic conventions của OpenTelemetry thay vì tự đặt nhiều tên khác nhau cho cùng một khái niệm.

Ví dụ:

| Mục tiêu điều tra | Thuộc tính gợi ý | Ví dụ giá trị |
| --- | --- | --- |
| Tìm request HTTP lỗi | **http.response.status_code** | **500** |
| Tìm operation có lỗi | **error.type** | **TimeoutError** |
| Phân biệt HTTP method | **http.request.method** | **POST** |
| Tìm thao tác với database | **db.system.name** | **postgresql** |
| Tìm message theo topic/queue | **messaging.destination.name** | **orders** |
| Tách môi trường | **deployment.environment.name** | **production** |
| Tách phiên bản dịch vụ | **service.version** | **2.4.1** |

Không tạo một khóa mới cho mỗi giá trị, ví dụ **http_500**, **http_404** hoặc **db_postgresql**. Hãy giữ một khóa có tên ổn định và đặt giá trị khác nhau cho từng span. Cách này giúp truy vấn nhất quán và giảm số lượng field cần quản lý trong backend.

Kiểu dữ liệu cũng cần nhất quán. Nếu một dịch vụ gửi **http.response.status_code** dưới dạng số nguyên còn dịch vụ khác gửi chuỗi **500**, backend có thể chuẩn hóa hoặc lập chỉ mục khác nhau tùy schema. Dùng đúng kiểu theo semantic convention và kiểm tra dữ liệu thực tế đã được xuất.

## 4. Tag có hiển thị chưa chắc đã tìm kiếm được

Đây là điểm quan trọng nhất khi kiểm tra indexability. Một span được lưu có thể chứa nhiều attributes, và Jaeger có thể hiển thị chúng khi truy vấn trace bằng ID. Nhưng tìm kiếm theo tag thường cần backend duy trì cấu trúc index riêng để tìm trace ID phù hợp với cặp khóa/giá trị.

Quy trình khái quát:

~~~text
Ứng dụng tạo span và attributes
             |
             v
         OTLP receiver
             |
             v
     Jaeger v2 pipeline
             |
             v
       Storage exporter
             |
             v
     Backend lưu trace
        |          |
        |          +--> Lưu nội dung span và attributes
        |
        +--> Tạo/cập nhật index phục vụ tìm kiếm
                         |
                         v
                 Jaeger Query API
                         |
                         v
                      Jaeger UI
~~~

Việc lưu nội dung trace và lập chỉ mục tìm kiếm là hai nhiệm vụ liên quan nhưng không đồng nhất. Backend có thể lưu toàn bộ span nhưng chỉ lập chỉ mục một số trường. Cũng có thể backend đã có index nhưng index chưa được tạo đúng schema, chưa cập nhật hoặc query service đang trỏ tới một storage khác.

Hãy phân biệt:

- **Trace retrieval:** lấy một trace đã biết **trace_id**. Đây thường là đường đọc trực tiếp theo định danh trace.
- **Trace search:** tìm các trace thỏa điều kiện service, operation, thời gian, duration hoặc tags. Đường này phụ thuộc index và khả năng truy vấn của backend.
- **Span detail:** xem attributes và events của span sau khi trace đã được tải. Việc đọc được chi tiết không chứng minh tag filter có thể tìm ra trace đó.

Nếu tra cứu theo trace ID thành công nhưng tìm theo tag không ra kết quả, hãy kiểm tra indexability, tên khóa, kiểu giá trị và cấu hình tìm kiếm trước khi kết luận trace đã mất.

## 5. Vai trò của storage backend

Jaeger v2 dùng storage extension và storage exporter để tách phần pipeline khỏi backend lưu trace. Query extension đọc dữ liệu từ backend được cấu hình. Khả năng tìm kiếm và cách lập chỉ mục cụ thể phụ thuộc implementation của backend cùng phiên bản đang triển khai.

Khi đánh giá một backend, cần xác định:

1. Backend có hỗ trợ tìm trace theo tag hay chỉ hỗ trợ truy xuất theo trace ID và các trường cơ bản?
2. Những nhóm tag nào được lập chỉ mục: span tags, process/resource tags hay cả hai?
3. Index được tạo tự động hay cần chạy schema/index setup riêng?
4. Có cấu hình chọn lọc tag được lập chỉ mục hay không?
5. Quy tắc so khớp là chính xác, theo kiểu dữ liệu, hay có hỗ trợ toán tử khác?
6. Retention và việc xóa index có ảnh hưởng tới khả năng tìm kiếm theo khoảng thời gian không?

Elasticsearch và OpenSearch thường dùng index/mapping để phục vụ truy vấn theo service, operation và tag. Cần kiểm tra index template, mapping thực tế, alias và quyền đọc/ghi của tài khoản Jaeger. Việc một field xuất hiện trong document không đủ để kết luận truy vấn tag đang dùng đúng mapping.

Các backend khác có thể dùng bảng hoặc cấu trúc index riêng. Không áp dụng hướng dẫn kiểm tra mapping của Elasticsearch cho Cassandra hoặc một storage plugin khác. Đọc cấu hình storage đang chạy và tài liệu của đúng backend/version trước khi thay đổi schema.

Kafka có thể làm tầng truyền hoặc đệm span giữa collector và ingester, nhưng bản thân Kafka topic không thay thế backend truy vấn trace. Jaeger Query vẫn cần một storage backend có khả năng đọc trace và thực hiện các truy vấn mà UI yêu cầu.

## 6. Kiểm tra indexability với Elasticsearch hoặc OpenSearch

Với backend dựa trên Elasticsearch/OpenSearch, hãy kiểm tra từ cấu hình Jaeger tới index thực tế:

1. Xác định storage extension mà collector/ingester và query đang sử dụng. Xác nhận chúng trỏ tới cùng cụm backend và cùng quy ước index.
2. Xác định index hoặc alias chứa trace trong đúng môi trường và khoảng thời gian.
3. Kiểm tra index template và mapping để biết trường tag được lưu dưới dạng nào, có thể tìm kiếm hay chỉ hiển thị.
4. Xác nhận index đã được tạo theo schema tương thích với phiên bản Jaeger hiện tại.
5. Kiểm tra quyền của tài khoản Jaeger: ghi span, tạo/cập nhật index nếu cần và đọc dữ liệu khi truy vấn.
6. Gửi một span thử nghiệm có khóa tag ổn định, chờ exporter ghi xong rồi thử truy vấn theo đúng cặp khóa/giá trị.

Tên index và cấu trúc mapping có thể thay đổi theo phiên bản Jaeger, cấu hình backend và cách nâng cấp. Không tự tạo field hoặc sửa mapping production dựa trên một ví dụ cũ. Dùng index template và hướng dẫn schema của đúng phiên bản Jaeger/backend, sau đó thử nghiệm trên môi trường staging.

Nếu backend dùng mapping động, cùng một khóa được ghi với kiểu dữ liệu không tương thích có thể gây mapping conflict hoặc làm truy vấn không nhất quán. Giữ tên khóa và kiểu dữ liệu ổn định giữa các dịch vụ. Khi thay đổi schema, cần có kế hoạch cho index cũ, index mới và dữ liệu lịch sử.

## 7. Kiểm tra indexability với backend khác

Không có một câu lệnh kiểm tra chung cho mọi storage. Với backend dạng bảng hoặc storage plugin, hãy tìm các phần tương ứng:

- Schema lưu span và tag.
- Bảng/index ánh xạ tag key/value tới trace ID.
- Index service và operation.
- Cơ chế cập nhật index khi ghi span.
- TTL hoặc retention của cả dữ liệu trace lẫn index.
- Quyền truy cập cần thiết cho query service.

Một số backend yêu cầu schema được tạo hoặc nâng cấp trước khi Jaeger ghi dữ liệu. Nếu bảng tag index thiếu, sai phiên bản hoặc chưa được cập nhật, trace có thể tồn tại nhưng tìm theo tag không hoạt động. Tránh chạy lệnh migration hoặc thay schema trực tiếp trong production khi chưa kiểm tra tính tương thích và kế hoạch khôi phục.

Nếu dùng storage plugin tùy chỉnh, kiểm tra implementation của thao tác tìm trace và hợp đồng query mà Jaeger Query gọi. Việc plugin hỗ trợ ghi/đọc trace không tự động chứng minh nó hỗ trợ mọi bộ lọc tag. Cần kiểm tra khả năng thực tế bằng một test case có kết quả đã biết.

## 8. Thử nghiệm một tag có kiểm soát

Một bài kiểm tra nhỏ giúp phân biệt lỗi instrumentation với lỗi index:

1. Chọn một service thử nghiệm và một khoảng thời gian ngắn.
2. Tạo một span có **service.name=trace-search-lab**.
3. Gắn một thuộc tính có giá trị cố định, ví dụ **search.test.case=jaeger-index-check**.
4. Xuất span qua OTLP và xác nhận exporter/receiver đã chấp nhận dữ liệu.
5. Lấy trace ID từ log thử nghiệm hoặc phản hồi ứng dụng.
6. Tìm trực tiếp theo trace ID để xác nhận trace được lưu.
7. Mở span và xác nhận **search.test.case** hiển thị đúng giá trị.
8. Dùng Jaeger UI tìm theo tag **search.test.case=jaeger-index-check**.
9. So sánh kết quả và ghi lại backend, index/schema, thời gian ghi và thời điểm tìm.

Kết quả có thể được diễn giải:

| Tra cứu theo trace ID | Tag filter | Diễn giải ban đầu |
| --- | --- | --- |
| Thành công | Thành công | Dữ liệu và đường tìm theo tag hoạt động với test case |
| Thành công | Không có kết quả | Kiểm tra index, tên/kiểu tag và khả năng backend hỗ trợ tag query |
| Thất bại | Không có kết quả | Kiểm tra exporter, receiver, storage, retention và trace ID |
| Thành công | Có kết quả nhưng thiếu trace khác | Kiểm tra tag không đồng nhất, sampling, filter và phạm vi thời gian |

Một trace vừa ghi có thể chưa xuất hiện ngay trong kết quả tìm kiếm do độ trễ ghi hoặc cập nhật index. Chờ theo đặc tính backend rồi thử lại. Không lặp truy vấn quá nhanh hoặc tăng tải vào storage trong lúc backend đang phục hồi.

## 9. Cardinality, kích thước index và dữ liệu nhạy cảm

Lập chỉ mục mọi thuộc tính có thể làm tăng đáng kể dung lượng và chi phí truy vấn. Những giá trị có cardinality cao thay đổi gần như theo từng request thường không phù hợp để lập chỉ mục rộng rãi.

Ví dụ:

| Thuộc tính | Đặc điểm | Khuyến nghị |
| --- | --- | --- |
| **service.name** | Số lượng giá trị thấp và ổn định | Phù hợp để tìm kiếm |
| **deployment.environment.name** | Tập giá trị nhỏ | Phù hợp để tìm kiếm |
| **http.response.status_code** | Tập giá trị hữu hạn | Thường hữu ích cho điều tra |
| **db.system.name** | Số giá trị thấp | Hữu ích để phân loại dependency |
| **user.id** | Có thể có hàng triệu giá trị | Chỉ lập chỉ mục khi có yêu cầu rõ ràng và kiểm soát dữ liệu |
| **request.id** hoặc **order.id** | Gần như duy nhất cho mỗi request | Cân nhắc truy vấn bằng log/correlation hoặc trace ID; tránh index rộng nếu không cần |
| **exception.message** | Dài và biến thiên | Không dùng làm tag tìm kiếm chung |

Giữ attributes cần cho chẩn đoán ngay cả khi backend không lập chỉ mục chúng; người phân tích vẫn có thể đọc chúng sau khi tìm được trace bằng service, thời gian hoặc trace ID. Nếu backend hỗ trợ cấu hình chọn lọc tag, chỉ bật index cho các khóa có nhu cầu truy vấn thực tế.

Không lập chỉ mục bí mật, token, session cookie, email hoặc dữ liệu cá nhân. Dữ liệu trace có thể được giữ lâu và được truy cập bởi nhiều nhóm vận hành. Hãy lọc hoặc che dữ liệu nhạy cảm trước khi xuất telemetry, không dựa vào việc bỏ index để thay thế kiểm soát quyền truy cập.

## 10. Dùng tag filter trong Jaeger UI và Query API

Trong Jaeger UI:

1. Chọn đúng service.
2. Chọn operation nếu cần giới hạn thao tác.
3. Đặt lookback hoặc khoảng thời gian phù hợp với thời điểm phát sinh sự cố.
4. Nhập cặp tag key/value theo định dạng mà giao diện đang hiển thị.
5. Thêm điều kiện duration nếu đang tìm trace chậm.
6. Mở một kết quả và kiểm tra span attributes để xác nhận điều kiện tìm kiếm khớp dữ liệu mong đợi.

Jaeger Query API có thể được dùng để kiểm tra độc lập với giao diện. Ví dụ dưới đây minh họa truy vấn trace theo service và một tag trên Query API:

~~~bash
curl --get \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'lookback=1h' \
  --data-urlencode 'limit=20' \
  'http://localhost:16686/api/traces'
~~~

API nhận bộ lọc tags dưới dạng JSON được URL encode. Ví dụ trên tìm service **checkout** có tag **http.response.status_code** với giá trị chuỗi **500** trong lookback một giờ. Endpoint, tham số và cách diễn giải giá trị cần được đối chiếu với Query API của phiên bản Jaeger đang chạy; không giả định mọi phiên bản UI hoặc backend đều hỗ trợ cùng một tập bộ lọc.

Nếu UI và Query API trả kết quả khác nhau, xác nhận cả hai đang truy cập cùng query service, cùng khoảng thời gian và cùng cấu hình storage. Query API hữu ích để tách vấn đề giao diện khỏi vấn đề truy vấn backend.

## 11. Troubleshooting khi tìm theo tag không ra kết quả

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mở trace bằng ID được nhưng tag search không thấy | Tag chưa được lập chỉ mục hoặc backend không hỗ trợ điều kiện đó | Kiểm tra schema/index và khả năng tag query của backend |
| Tìm theo service được nhưng operation không được | Operation name khác với giá trị đang chọn hoặc index operation lỗi | Mở span, xác nhận tên operation và index tương ứng |
| Tag key có trong span nhưng filter không khớp | Sai chính tả, tên legacy/semantic convention khác hoặc kiểu dữ liệu khác | Sao chép chính xác key/value từ span details và kiểm tra kiểu |
| Chỉ tìm thấy một số service | Các service phát attribute với tên hoặc kiểu không đồng nhất | Chuẩn hóa instrumentation và semantic conventions |
| Trace mới chưa tìm thấy | Index chưa cập nhật hoặc pipeline còn buffer | Kiểm tra batch/exporter, chờ thời gian cập nhật của backend rồi thử lại |
| Trace cũ không tìm thấy | Dữ liệu hoặc index đã hết retention | Kiểm tra TTL, lifecycle policy và khoảng thời gian truy vấn |
| Query API trả lỗi backend | Query service không kết nối được storage hoặc thiếu quyền | Kiểm tra storage endpoint, credentials, TLS và log query |
| Tìm kiếm chậm khi thêm tag | Index quá lớn, cardinality cao hoặc query không dùng index phù hợp | Kiểm tra mapping/query plan, cardinality và tải storage |
| Một số tag biến mất sau Collector | Processor xóa hoặc đổi attributes trước khi export | Kiểm tra pipeline processor và dữ liệu sau xử lý |
| Không thấy trace lỗi dù instrumentation đã đặt ERROR | Head sampling đã loại trace hoặc trace bị filter ở pipeline | Kiểm tra sampler, sampled flag và filter processor |

Khi chẩn đoán, đi theo thứ tự từ nguồn tới nơi truy vấn:

1. Xác nhận ứng dụng tạo span và gắn đúng thuộc tính.
2. Xác nhận sampler không loại trace và exporter gửi OTLP thành công.
3. Kiểm tra receiver và processor có nhận hoặc loại span/tag không.
4. Xác nhận storage exporter ghi vào backend dự kiến.
5. Dùng trace ID để kiểm tra trace đã được lưu.
6. Kiểm tra index và thực hiện tag search.
7. Kiểm tra Query API và UI có dùng đúng backend, thời gian và bộ lọc.

Trình tự này giúp xác định ranh giới gây lỗi thay vì thay đổi mapping hoặc sampling khi chưa có bằng chứng.

## 12. Bài thực hành

Tạo một ứng dụng checkout phát trace với các thuộc tính:

- Resource: **service.name=checkout**, **deployment.environment.name=staging**.
- Span: **http.request.method=POST**, **http.response.status_code=500**, **error.type=InventoryTimeout**.
- Span khác: **db.system.name=postgresql**.

Gửi trace qua OTLP tới Jaeger v2. Tìm theo service và thời gian, sau đó thử từng tag filter. Mở trace theo ID và ghi lại thuộc tính nào hiển thị trong span details. So sánh với kết quả tag search để xác định thuộc tính nào thực sự được backend lập chỉ mục.

Tiếp theo, tạo một thuộc tính thử nghiệm có giá trị cố định như **search.test.case=jaeger-index-check**. Kiểm tra cả trace ID lookup và tag query. Nếu dùng Elasticsearch/OpenSearch, kiểm tra index template và mapping của index đang chứa trace. Nếu dùng backend khác, xác định schema hoặc tag index tương ứng. Thử lại sau khi index cập nhật và ghi nhận thời gian trễ.

Cuối cùng, thêm một thuộc tính có cardinality cao như **request.id** trong môi trường thử nghiệm. So sánh kích thước và hiệu năng khi lập chỉ mục so với khi chỉ lưu thuộc tính trong span. Không đưa dữ liệu cá nhân hoặc bí mật vào bài thử.

Người học hoàn thành khi giải thích được sự khác nhau giữa trace retrieval và trace search, phân biệt Resource/span attributes với tags trong mô hình Jaeger, xác minh được backend có lập chỉ mục một khóa hay không và khoanh vùng được lỗi khi tag filter không trả kết quả.

## 13. Tài liệu tham khảo

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): gửi trace OTLP và sử dụng Jaeger UI.
- [Jaeger v2.23 – Storage](https://www.jaegertracing.io/docs/2.23/storage/): cấu hình backend lưu trữ và khả năng truy vấn.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API và cách tìm trace.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): thuộc tính Resource dùng để nhận diện service và môi trường.
- [OpenTelemetry – General attributes](https://opentelemetry.io/docs/specs/semconv/general/attributes/): quy ước thuộc tính chung.
- [OpenTelemetry – Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): thuộc tính và cách ghi nhận lỗi trên span.
