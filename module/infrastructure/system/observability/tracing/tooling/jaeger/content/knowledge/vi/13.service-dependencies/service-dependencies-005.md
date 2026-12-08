# Dữ liệu đầu vào cần có để tính liên kết phụ thuộc

Service dependency graph (đồ thị phụ thuộc dịch vụ) cho biết dịch vụ nào gọi dịch vụ nào và các lời gọi đó xuất hiện bao nhiêu lần trong tập trace được quan sát. Trong Jaeger, mỗi cạnh thường có dạng **caller → callee**. Ví dụ, **checkout → inventory** có nghĩa trace ghi nhận các thao tác từ checkout gọi inventory trong khoảng thời gian đang xem.

Jaeger không thể suy ra đầy đủ topology chỉ từ tên service hoặc từ việc các service cùng xuất hiện trong một trace. Để tạo cạnh có ý nghĩa, dữ liệu phải nhận diện được dịch vụ phát span, quan hệ giữa các thao tác và dịch vụ đích của lời gọi. Với hệ thống có nhiều storage backend, còn cần một quy trình tổng hợp dependency data để đưa các cạnh vào nơi Jaeger Query có thể đọc.

Bài này tập trung vào dữ liệu đầu vào cho hai cách tạo service graph thường gặp trong hệ sinh thái Jaeger: dependency graph được tính từ trace đã lưu và service graph metrics được tạo bởi OpenTelemetry Collector connector. Hai cách này cùng phân tích quan hệ dịch vụ nhưng có đầu ra và yêu cầu vận hành khác nhau.

## 1. Một cạnh phụ thuộc được hình thành từ đâu?

Một cạnh **A → B** cần có bằng chứng rằng một thao tác do dịch vụ A thực hiện đã gọi hoặc gửi công việc tới dịch vụ B. Bằng chứng thường đến từ một trong hai dạng:

- Có span ở phía caller và span tương ứng ở phía callee, được nối với nhau bằng quan hệ cha-con trong cùng trace.
- Có span phía caller mô tả lời gọi ra ngoài và có thuộc tính nhận diện peer, ví dụ **peer.service**, khi phía đích chưa được instrument để phát span.

~~~text
Trace ID: T1

Resource service.name=checkout
  SERVER span: POST /checkout
       |
       +-- CLIENT span: GET /stock
                    |
                    | parent/child context
                    v
             Resource service.name=inventory
               SERVER span: GET /stock

Dependency edge: checkout -> inventory
~~~

Ở ví dụ trên, Resource của span phía caller nhận diện checkout; Resource của span phía server nhận diện inventory. Quan hệ span cho biết hai thao tác thuộc cùng lời gọi phân tán. Khi tổng hợp nhiều trace, mỗi lần gọi hợp lệ đóng góp vào số đếm của cạnh.

Không được tạo cạnh chỉ vì hai service xuất hiện trong cùng một trace. Một trace có thể chứa các thao tác nội bộ, nhánh song song, message link hoặc nhiều công việc không gọi trực tiếp nhau. Thuật toán cần quan hệ gọi phù hợp để xác định đúng caller và callee.

## 2. Những trường dữ liệu cốt lõi

Các dữ liệu sau giúp định danh span, khôi phục quan hệ và tổng hợp cạnh:

| Dữ liệu | Nơi xuất hiện | Vai trò |
| --- | --- | --- |
| **service.name** | OpenTelemetry Resource | Nhận diện dịch vụ phát span |
| **trace_id** | Span context | Gom các span thuộc cùng trace |
| **span_id** | Span context | Định danh một thao tác trong trace |
| **parent_span_id** hoặc span reference | Span context / quan hệ span | Xác định thao tác cha và thao tác con |
| **span.kind** | Span | Phân biệt CLIENT, SERVER, PRODUCER, CONSUMER hoặc INTERNAL |
| **peer.service** hoặc thuộc tính peer tương đương | Span attributes | Nhận diện dịch vụ đích khi không có span phía callee |
| **start_time** và **duration** | Span | Xác định khoảng thời gian và cửa sổ tổng hợp |
| **operation name** | Span | Giúp hiểu lời gọi cụ thể và điều tra endpoint |

Trong mô hình Jaeger, tên dịch vụ được lưu cùng process của span dưới dạng **serviceName**. Với OpenTelemetry, trường tương ứng là Resource attribute **service.name**. Khi dùng Jaeger v2, hãy khai báo **service.name** nhất quán ở các ứng dụng phát trace.

**trace_id**, **span_id** và quan hệ parent/reference là phần quan trọng để nhóm span và xác định lời gọi. Nếu trace context bị mất giữa hai dịch vụ, các span có thể trở thành hai trace độc lập và dependency job không còn đủ bằng chứng để ghép lời gọi.

**span.kind** đặc biệt quan trọng với các công cụ tạo service graph dựa trên OpenTelemetry semantic conventions. Ví dụ, OpenTelemetry Collector Service Graph connector ghép span **CLIENT** với span **SERVER**, hoặc **PRODUCER** với **CONSUMER** trong luồng messaging. Dependency Spark job của Jaeger có cách tổng hợp riêng dựa trên các trace và quan hệ parent-child được lưu trong span; không nên giả định mọi thuật toán sử dụng cùng điều kiện ghép span.

## 3. Đặt service.name đúng và ổn định

**service.name** là danh tính logic của dịch vụ, không phải tên Pod, hostname hoặc tên container. Nếu mỗi replica dùng một service name khác nhau, đồ thị sẽ tách một dịch vụ thành nhiều node và làm số cạnh bị phân mảnh.

Ví dụ Resource phù hợp:

~~~text
service.name = checkout
service.namespace = commerce
service.version = 2.4.1
service.instance.id = pod-uid-7f82
deployment.environment.name = production
~~~

Trong đó:

- **service.name** nhận diện node dịch vụ trong topology.
- **service.namespace** bổ sung miền hoặc nhóm dịch vụ.
- **service.version** hỗ trợ phân tích thay đổi theo phiên bản.
- **service.instance.id** phân biệt từng instance nhưng không nên trở thành tên node dịch vụ.
- **deployment.environment.name** giúp phân biệt môi trường khi phân tích telemetry.

Giữ cùng một **service.name** cho các replica của cùng dịch vụ trong cùng miền topology. Nếu các môi trường cần đồ thị độc lập, hãy tách dữ liệu hoặc phạm vi truy vấn theo môi trường thay vì nối tên Pod hoặc tên môi trường vào service name một cách tùy tiện.

Nếu **service.name** bị thiếu, hệ thống có thể hiển thị một tên mặc định như **unknown_service** hoặc tạo node không có ý nghĩa. Nếu nhiều ứng dụng cùng dùng tên **api**, đồ thị cũng có thể gộp nhầm các hệ thống khác nhau. Hãy chọn tên có tính duy nhất trong phạm vi topology và duy trì quy ước đặt tên giữa các đội.

## 4. Cặp span CLIENT và SERVER cho lời gọi trực tiếp

Với lời gọi HTTP hoặc RPC giữa hai dịch vụ đã được instrument, nên có span ở cả hai phía:

| Phía | Span kind | Resource service.name | Nội dung |
| --- | --- | --- | --- |
| Caller | **CLIENT** | **checkout** | Gửi request tới inventory |
| Callee | **SERVER** | **inventory** | Nhận và xử lý request |

Context propagation giúp server span nhận được trace context từ client span. Khi server span là child của client span trong cùng trace, công cụ có thể xác định cạnh **checkout → inventory** và ghép thời lượng ở hai phía.

Ví dụ dữ liệu minh họa:

~~~text
Trace T1
  Span C1
    service.name = checkout
    span.kind = CLIENT
    span.name = GET /stock
    span_id = 111
    parent_span_id = 010
        |
        +---- child span S1
                service.name = inventory
                span.kind = SERVER
                span.name = GET /stock
                span_id = 222
                parent_span_id = 111
~~~

Các giá trị ID trên chỉ minh họa quan hệ. Trong dữ liệu thật, trace ID phải giống nhau và **parent_span_id** của server span phải trỏ tới span ID của client span theo cách instrumentation đang tạo context.

Nếu chỉ có server span, có thể biết inventory đã xử lý một request nhưng không nhất thiết biết caller là dịch vụ nào. Nếu chỉ có client span, có thể biết checkout gọi ra ngoài nhưng cần thông tin peer để xác định đích khi không có server span tương ứng. Có cả hai phía sẽ cho dữ liệu đầy đủ hơn để phân tích quan hệ và latency.

## 5. Peer service khi dịch vụ đích chưa được instrument

Trong thực tế, không phải mọi dependency đều phát span. Một dịch vụ có thể gọi hệ thống cũ, API của nhà cung cấp, database hoặc một endpoint không hỗ trợ OpenTelemetry. Khi đó, span phía caller cần ghi thuộc tính peer để chỉ ra đích.

Dependency Spark job của Jaeger dùng tên tag **peer.service** theo mặc định. Có thể đổi tên tag mà job đọc bằng tham số **PEER_SERVICE_TAG**. Ví dụ:

~~~text
Resource:
  service.name = checkout

CLIENT span:
  span.name = GET /legacy-stock
  peer.service = legacy-inventory
  http.request.method = GET
  server.address = legacy-inventory.internal
~~~

Trong ví dụ này, **peer.service** cho biết tên node đích mong muốn là **legacy-inventory**. **server.address** có thể giúp xác định địa chỉ mạng nhưng không nhất thiết là tên service logic; một service có thể có nhiều hostname, IP hoặc load balancer. Vì vậy, hãy ưu tiên một tên peer ổn định nếu thuật toán dependency đang sử dụng thuộc tính đó.

OpenTelemetry semantic conventions và instrumentation phiên bản mới có thể dùng các thuộc tính khác để mô tả peer hoặc server, ví dụ **peer.service.name**, **server.address**, **db.system.name**, **db.namespace** hoặc **messaging.destination.name**. Không giả định dependency job cũ tự động hiểu tất cả thuộc tính này. Kiểm tra tên tag mà job thực sự đọc và ánh xạ thuộc tính của ứng dụng về trường được hỗ trợ.

Đối với database, nên ghi rõ hệ thống và tên database/namespace khi có thể. Đối với message broker, ghi hệ thống messaging và destination/topic/queue. Những thuộc tính này giúp nhận diện node phụ thuộc và phân loại kết nối, đặc biệt khi phía database hoặc broker không phát trace span tương ứng.

## 6. Dữ liệu cho database và message broker

Không phải mọi dependency đều là một HTTP service. Đồ thị có thể cần thể hiện các node database, cache hoặc messaging system:

| Loại dependency | Thuộc tính nên có | Ví dụ |
| --- | --- | --- |
| Database | **db.system.name**, **db.namespace** hoặc **db.name** | postgresql, orders |
| Cache | **db.system.name** hoặc peer service phù hợp | redis |
| Message broker | **messaging.system**, **messaging.destination.name** | kafka, orders |
| HTTP/RPC service | **peer.service**, **server.address**, RPC/HTTP attributes | inventory |
| External API | Tên peer ổn định và địa chỉ server | tax-provider |

Với OpenTelemetry Collector Service Graph connector, một database request được nhận diện từ span kind **CLIENT** cùng thuộc tính **db.name**. Các thuộc tính peer/database cũng có thể được dùng để tạo virtual node khi không có span phía server, tùy cấu hình connector.

Đối với messaging, cần phân biệt thao tác publish và consume. Một span **PRODUCER** cùng span **CONSUMER** có thể mô tả kết nối qua message system nếu instrumentation và context propagation phù hợp. Tuy nhiên, một message consumer xử lý bất đồng bộ sau khi request gốc kết thúc không nhất thiết là lời gọi đồng bộ chặn response. Hãy diễn giải cạnh là quan hệ giao tiếp hoặc truyền công việc, không mặc định là quan hệ gọi đồng bộ.

## 7. Trace context và quan hệ parent-child

Dependency calculation cần đủ dữ liệu để nhận diện các span thuộc cùng một trace và quan hệ giữa chúng. Các thành phần quan trọng gồm:

- Trace ID được truyền xuyên suốt request hoặc message.
- Span ID duy nhất cho mỗi thao tác.
- Parent span ID hoặc span reference thể hiện quan hệ.
- Context được inject/extract đúng ở ranh giới HTTP, RPC hoặc messaging.
- Span kind và service identity được khai báo đúng với semantic convention.

Nếu một middleware tạo span mới nhưng không extract context từ request, span server có thể trở thành root trace độc lập. Nếu client exporter không inject context vào header, server không biết span nào đã gọi nó. Khi đó, trace vẫn có thể hiển thị riêng lẻ nhưng thuật toán không thể ghép cạnh dựa trên quan hệ parent-child.

Span links thể hiện quan hệ nhân quả giữa các span context và hữu ích cho batch hoặc fan-in. Tuy nhiên, không nên mặc định mọi dependency job đều coi link là một lời gọi trực tiếp. Spark dependency job của Jaeger mô tả việc dựng graph từ quan hệ parent-child trong span references; Service Graph connector cũng tìm các cặp span có quan hệ parent-child và span kind phù hợp. Với luồng bất đồng bộ, cần kiểm tra rõ công cụ tạo graph có hỗ trợ kiểu quan hệ đang phát hay không.

## 8. Thời gian và phạm vi dữ liệu để tổng hợp

Một cạnh phụ thuộc là kết quả tổng hợp trên một tập trace và một khoảng thời gian. Vì vậy, cần có timestamp và thời lượng hợp lệ:

- **start_time** xác định thời điểm thao tác bắt đầu.
- **duration** xác định thời gian span tồn tại.
- Thời điểm của các span phải nằm trong phạm vi ngày hoặc lookback đang xử lý.
- Đồng hồ các host cần đồng bộ để phân tích thứ tự và latency chính xác.

Dependency Spark job của Jaeger đọc trace theo ngày UTC. Mặc định, job xử lý dữ liệu từ nửa đêm UTC của ngày hiện tại; có thể chỉ định ngày khác theo định dạng **YYYY-MM-DD**. Nếu chọn sai ngày hoặc hiểu UTC như giờ địa phương, một phần trace có thể không được đưa vào phép tổng hợp.

Query API của Jaeger cung cấp endpoint **/api/dependencies** với hai tham số **endTs** và **lookback**, đều tính bằng milliseconds. **endTs** là thời điểm kết thúc cửa sổ; **lookback** là độ dài cửa sổ. Kết quả trả về danh sách cạnh với caller, callee và count.

Không trộn trace từ các môi trường hoặc thời kỳ khác nhau nếu mục tiêu là hiểu topology tại một thời điểm cụ thể. Khi so sánh trước/sau triển khai, hãy giữ cửa sổ thời gian, sampling policy và phạm vi service tương đương.

## 9. Sampling và độ đầy đủ của dữ liệu

Dependency graph chỉ phản ánh những lời gọi có span được thu thập và xử lý. Nếu head sampling loại trace, dependency job không nhìn thấy các span đó. Nếu sampling hoặc filter làm mất một phía của cặp span, thuật toán ghép cặp có thể không nhận diện được lời gọi.

Ví dụ, checkout phát client span nhưng trace bị thiếu server span của inventory. Cạnh vẫn có thể được suy ra nếu client span có **peer.service** mà thuật toán hỗ trợ. Nếu không có span phía server lẫn peer identity, đích của lời gọi không thể xác định đáng tin cậy.

Khi dùng OpenTelemetry Collector Service Graph connector, cả hai phía của cạnh cần được xử lý để ghép cặp. Connector giữ span trong bộ nhớ chờ span tương ứng đến; nếu các span của cùng trace bị phân phối tới nhiều collector instance khác nhau, việc ghép cặp có thể thất bại. Một giải pháp là định tuyến các span cùng trace tới cùng instance bằng load balancing exporter trước các collector chạy connector.

Các metric **unpaired_spans** và **dropped_spans** của connector giúp phát hiện dữ liệu không ghép được hoặc bị loại. Khi dependency graph thiếu cạnh, hãy kiểm tra sampling, propagation, collector routing và tỷ lệ span không ghép được trước khi kết luận dịch vụ không có dependency.

## 10. Jaeger tính dependency graph theo cách nào?

Jaeger UI hỗ trợ hai dạng service graph chính:

- **System Architecture:** đồ thị phụ thuộc một bước giữa các service. Cạnh **A → B** cho biết có trace ghi nhận lời gọi giữa A và B trong tập dữ liệu; nó không tự khẳng định A phụ thuộc trực tiếp vào C chỉ vì cũng có cạnh **B → C**.
- **Deep Dependency Graph:** đồ thị phụ thuộc bắc cầu được tạo từ các trace trong kết quả tìm kiếm và cần một focal service. Đồ thị có thể hiển thị đường đi qua service được chọn, nhưng không nhất thiết là toàn bộ topology hệ thống.

Với in-memory storage, Jaeger có thể tính System Architecture graph theo yêu cầu từ các trace còn trong bộ nhớ. Với distributed storage như Cassandra, Elasticsearch hoặc OpenSearch, quét toàn bộ dữ liệu để tạo graph rất tốn kém. Jaeger cung cấp các job tổng hợp:

- **Spark dependencies job:** chạy định kỳ, đọc span từ storage trong một khoảng thời gian, nhóm theo trace ID, dựng graph bằng parent-child references, rồi ghi cạnh **(parent service, child service, count)** vào nơi lưu dependency.
- **Flink analytics:** hướng xử lý streaming được Jaeger mô tả là thử nghiệm, có thể tổng hợp service graph liên tục theo các khoảng thời gian nhỏ hơn.

Vì vậy, lưu trace thành công chưa đủ để bảo đảm trang Dependencies có dữ liệu. Với distributed storage, cần có dependency aggregation job phù hợp và job phải ghi kết quả vào nơi Jaeger Query đang đọc.

## 11. Phân biệt Jaeger dependency job và OpenTelemetry Service Graph connector

Hai cơ chế thường được nhắc cùng nhau nhưng có mục tiêu triển khai khác nhau:

| Đặc điểm | Jaeger dependency job | OpenTelemetry Service Graph connector |
| --- | --- | --- |
| Đầu vào | Span đã lưu trong Jaeger storage | Trace data đi qua Collector pipeline |
| Cách ghép | Đọc trace, nhóm theo trace ID và dựng cạnh từ parent-child span references; có thể dùng peer service tag | Ghép span theo parent-child và span kind/semantic conventions |
| Đầu ra | Dependency edges được lưu để Jaeger Query/UI đọc | Metrics về request count, failure, latency, unpaired/dropped spans |
| Thời điểm | Spark chạy định kỳ; Flink analytics là hướng streaming thử nghiệm | Xử lý khi trace đi qua Collector |
| Lưu ý | Cần đúng storage backend, ngày UTC và cấu hình peer tag | Cần cả hai phía của edge tới cùng connector instance để ghép ổn định |

Service Graph connector hiện hỗ trợ lời gọi trực tiếp qua cặp **CLIENT/SERVER**, messaging qua cặp **PRODUCER/CONSUMER**, và database request dựa trên **CLIENT** span có **db.name**. Connector tạo metrics như tổng request, request thất bại và histogram latency theo cặp client/server.

Nếu mục tiêu là hiển thị Dependencies page của Jaeger, hãy kiểm tra đường dependency data của Jaeger. Nếu mục tiêu là xuất service graph metrics sang Prometheus/Grafana, hãy kiểm tra pipeline Service Graph connector. Không cấu hình connector rồi mặc định cho rằng nó đã ghi dependency edges vào Jaeger storage.

## 12. Kiểm tra dữ liệu đầu vào theo từng chặng

Khi graph trống hoặc thiếu cạnh, hãy kiểm tra từ span gốc tới dữ liệu tổng hợp:

1. **Service identity:** mở span và xác nhận Resource có **service.name** đúng, ổn định.
2. **Caller span:** xác nhận có span mô tả lời gọi ra ngoài, đúng operation và span kind.
3. **Callee span:** nếu dịch vụ đích có instrumentation, xác nhận server span xuất hiện và có cùng trace ID.
4. **Quan hệ:** kiểm tra parent span ID hoặc span reference nối hai thao tác.
5. **Peer identity:** nếu đích không phát span, kiểm tra **peer.service** hoặc thuộc tính peer mà dependency job/connector thực sự hỗ trợ.
6. **Thời gian:** xác nhận span nằm trong ngày UTC hoặc lookback đang truy vấn.
7. **Sampling:** kiểm tra trace có bị head sampler loại hoặc processor lọc hay không.
8. **Storage:** xác nhận span được ghi vào backend mà dependency job và query service đang dùng.
9. **Aggregation:** xác nhận Spark/Flink job đã xử lý đúng khoảng thời gian và ghi dependency output.
10. **Query/UI:** xác nhận Jaeger Query đọc đúng dependency store và khoảng thời gian.

Một trace cụ thể có thể dùng để kiểm tra từng chặng. Chọn trace ID, mở trace trong Jaeger, ghi lại **service.name**, span kind, span ID, parent ID và peer attributes. Sau đó so sánh với cạnh kỳ vọng. Nếu trace có đủ span nhưng graph không có cạnh, tập trung vào logic ghép cặp và job tổng hợp.

## 13. Bài thực hành

Tạo hai dịch vụ Java là **checkout** và **inventory**. Cấu hình cả hai dùng OpenTelemetry và gửi trace OTLP tới Jaeger v2.

Thực hiện các tình huống:

1. Instrument lời gọi HTTP với client span ở checkout và server span ở inventory. Đặt Resource **service.name** đúng cho từng dịch vụ.
2. Kiểm tra cùng trace ID và parent-child relationship giữa hai span.
3. Gửi nhiều request để tạo đủ dữ liệu cho cạnh **checkout → inventory**.
4. Tắt instrumentation ở inventory nhưng giữ client span và thêm **peer.service=inventory**. Quan sát khả năng suy ra peer theo dependency job đang dùng.
5. Tạo một lời gọi tới PostgreSQL và ghi các thuộc tính database phù hợp. Phân biệt node database với node service.
6. Gửi một message tới topic orders và instrument producer/consumer. Kiểm tra span kind, context propagation và thuộc tính destination.
7. Thử loại một phía của cặp span bằng sampling hoặc filter. Quan sát ảnh hưởng tới số cạnh và metric unpaired nếu dùng Service Graph connector.
8. Với distributed storage, chạy dependency aggregation cho đúng ngày UTC rồi kiểm tra Dependencies graph. Với in-memory storage, tạo trace và quan sát graph được tính từ dữ liệu còn trong bộ nhớ.

Người học hoàn thành khi chỉ ra được các trường tối thiểu để xác định caller/callee, phân biệt service identity với peer identity, giải thích vì sao trace ID và parent-child context quan trọng, và chẩn đoán được trường hợp trace đã lưu nhưng dependency graph vẫn trống.

## 14. Tài liệu tham khảo

- [Jaeger v2.23 – Features: Topology Graphs](https://www.jaegertracing.io/docs/2.23/features/): System Architecture, Deep Dependency Graph và cách tạo graph theo loại storage.
- [Jaeger v2.23 – Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/): lý do Dependencies page trống và các dependency aggregation jobs.
- [Jaeger Spark Dependencies](https://github.com/jaegertracing/spark-dependencies): cách đọc span, nhóm trace ID, dựng cạnh parent-child, PEER_SERVICE_TAG và cấu hình storage.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): dependency graph endpoint, endTs, lookback và kết quả caller/callee/count.
- [OpenTelemetry Collector – Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector): span kind, cặp span, peer attributes, metrics và yêu cầu định tuyến cùng collector instance.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): thuộc tính service.name và metadata của service.
- [OpenTelemetry – Messaging semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): span producer/consumer và metadata messaging.
