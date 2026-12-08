# Đối chiếu sơ đồ dịch vụ với trace cụ thể trước khi kết luận

Sơ đồ phụ thuộc dịch vụ giúp nhìn nhanh những thành phần thường giao tiếp với nhau trong một hệ thống. Trace trong Jaeger cho biết một request cụ thể đã đi qua những span nào, theo thứ tự và khoảng thời gian nào. Hai góc nhìn bổ sung cho nhau: sơ đồ cho biết bức tranh tổng thể trong một khoảng thời gian, còn trace cung cấp bằng chứng chi tiết cho một lần thực thi.

Không nên kết luận một service luôn gọi service khác chỉ từ một trace, cũng không nên kết luận mọi request đều đi qua một cạnh chỉ từ sơ đồ phụ thuộc. Một trace có thể đi theo nhánh hiếm, một service có thể gọi dependency có điều kiện, và sơ đồ tổng hợp có thể phản ánh nhiều request, nhiều phiên bản hoặc nhiều môi trường. Cần đối chiếu cả hai trước khi xác định kiến trúc thực tế, phạm vi ảnh hưởng hoặc nguyên nhân sự cố.

Trong Jaeger v2, span thường được tạo bởi OpenTelemetry SDK, gửi qua OTLP, xử lý trong pipeline và lưu vào backend để Query Service cung cấp cho UI. Sơ đồ service dependency có thể được tạo từ dữ liệu trace, từ các metric được sinh bởi connector như service graph, hoặc từ một cơ chế tổng hợp riêng của nền tảng. Khả năng và cách hiển thị phụ thuộc bản phân phối, storage và cách triển khai. Vì vậy, hãy xác minh nguồn dữ liệu và khoảng thời gian của sơ đồ trước khi so sánh với một trace cụ thể.

## 1. Hai góc nhìn trả lời hai loại câu hỏi

**Sơ đồ phụ thuộc dịch vụ** thường tổng hợp mối quan hệ giao tiếp được quan sát trong một khoảng thời gian:

- Service nào thường gọi service nào?
- Có bao nhiêu request hoặc span được quan sát trên một cạnh?
- Lỗi hoặc latency tổng hợp tập trung ở nhóm dịch vụ nào?
- Một thay đổi có thể ảnh hưởng đến những thành phần downstream nào?

**Trace cụ thể** tập trung vào một lần thực thi:

- Request này có đi qua service cần điều tra không?
- Span nào gọi dependency và span nào nhận request?
- Thao tác bắt đầu, kết thúc và kéo dài bao lâu?
- Span có status, event hoặc attribute nào?
- Có nhánh song song, retry, message hoặc tác vụ nền nào trong trace?

| Góc nhìn | Phạm vi | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Sơ đồ dịch vụ | Tập hợp giao tiếp trong cửa sổ thời gian | Nhìn tổng thể và tìm vùng phụ thuộc | Có thể trộn nhiều request, phiên bản, môi trường và loại span |
| Trace | Một trace ID cụ thể | Thấy span, quan hệ context và timeline của request | Chỉ phản ánh span đã được tạo, export, giữ và truy vấn |
| Log | Sự kiện ứng dụng/runtime | Chi tiết thông báo và lỗi | Có thể thiếu trace context hoặc không có cấu trúc nhất quán |
| Metric | Số liệu tổng hợp theo thời gian | Xu hướng, tỷ lệ, phân phối và tải | Thường không chỉ ra chính xác trace ID gây ra số liệu |

Sơ đồ và trace không phải hai bản sao của cùng dữ liệu. Sơ đồ thường được tổng hợp; trace là một mẫu thực thi cụ thể. Khi chúng không khớp, trước tiên kiểm tra phạm vi thời gian, môi trường, cách tạo sơ đồ, sampling và instrumentation.

## 2. Sơ đồ service dependency thể hiện điều gì?

Một sơ đồ phụ thuộc thường biểu diễn service bằng node và giao tiếp giữa chúng bằng edge. Ví dụ:

~~~text
                    +----------------+
                    |  api-gateway   |
                    +----------------+
                       |          |
                       v          v
              +---------------+  +----------------+
              | order-service |  | catalog-service|
              +---------------+  +----------------+
                       |
                       v
              +----------------+
              | payment-service|
              +----------------+
                       |
                       v
              +----------------+
              | payment-db     |
              +----------------+
~~~

Trong ví dụ, sơ đồ gợi ý api-gateway giao tiếp với order-service và catalog-service; order-service giao tiếp với payment-service; payment-service truy cập payment-db. Đây là mô hình tổng hợp để định hướng điều tra, không phải cam kết mọi request đều đi qua tất cả node.

Một edge có thể được suy ra từ cặp span client/server, producer/consumer hoặc cách nền tảng tổng hợp quan hệ. Cần biết rõ semantics của công cụ tạo sơ đồ:

- Edge biểu diễn lời gọi đồng bộ hay cả luồng message bất đồng bộ?
- Edge có hướng từ caller đến callee hay theo một quy ước khác?
- Số liệu là số span, số request, số cặp service hay số trace?
- Latency trên edge là duration của client span, server span hay một phép tổng hợp?
- Lỗi được tính theo status của span nào?
- Sơ đồ đang gộp mọi environment hay tách theo resource attributes?

Không nên đọc nhãn cạnh như một định nghĩa kiến trúc nếu chưa biết nó được tạo ra như thế nào. Ví dụ, một cạnh order-service -> payment-service có thể chỉ xuất hiện trong những request thanh toán, không có nghĩa mọi thao tác của order-service đều cần payment-service.

## 3. Trace cụ thể cho biết một request đã đi qua đâu

Trace được định danh bằng trace ID. Các span trong cùng trace thường có cùng trace ID; span ID xác định từng thao tác. Quan hệ parent-child và span links thể hiện cách instrumentation truyền context hoặc liên kết các công việc.

Ví dụ một trace:

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

api-gateway       SERVER  250 ms
  |
  +-- order-service       SERVER  220 ms
        |
        +-- catalog-service CLIENT  35 ms
        |      |
        |      +-- catalog-service SERVER  28 ms
        |
        +-- payment-service CLIENT  145 ms
               |
               +-- payment-service SERVER  130 ms
                      |
                      +-- payment-db CLIENT  18 ms
~~~

Từ trace này, có thể nói request cụ thể đã có span cho catalog-service và payment-service; các span được ghi nhận có duration như sơ đồ minh họa. Nếu trace được instrumentation đầy đủ và dữ liệu không bị thiếu, nó cung cấp bằng chứng chi tiết cho lần thực thi đó.

Tuy nhiên, trace này không chứng minh tất cả request của order-service đều gọi cả catalog và payment. Nó cũng không chứng minh các service không xuất hiện chưa từng được gọi ở một nhánh không được instrument hoặc đã bị sampling/filter loại.

## 4. Đối chiếu edge bằng client span và server span

Đối với giao tiếp đồng bộ giữa hai service, một cặp span thường giúp xác định mối quan hệ:

- Client span ở phía gọi mô tả thao tác gửi request đến dependency.
- Server span ở phía nhận mô tả thao tác xử lý request tại service đích.
- Hai span thường liên kết qua trace context và có cùng trace ID nếu propagation hoạt động.

Ví dụ:

~~~text
order-service
  CLIENT span: POST payment/authorize
      |
      | trace context qua HTTP
      v
payment-service
  SERVER span: POST /authorize
~~~

Khi thấy cặp span phù hợp trong trace, có thể xác nhận request cụ thể đã có hoạt động client từ order-service và server span ở payment-service. So sánh attributes như HTTP method, route, server address, response status và thời điểm để kiểm tra cặp span có thực sự mô tả cùng một lần gọi.

Nếu chỉ có client span mà không có server span, không thể kết luận payment-service không nhận request. Có thể service đích không được instrument, context propagation bị mất, span bị sampling/filter, exporter lỗi hoặc trace được chia thành ID khác. Hãy kiểm tra log và metric của service đích.

Nếu chỉ có server span mà không thấy client span, request có thể đến từ một client chưa được instrument, từ ingress/gateway không có span, hoặc client span bị loại. Trace không cho biết toàn bộ caller nếu dữ liệu đầu vào không được ghi.

## 5. Không nhầm quan hệ service với quan hệ parent-child

Quan hệ service dependency và quan hệ span parent-child có liên quan nhưng khác cấp độ:

| Khái niệm | Đơn vị | Ý nghĩa |
|---|---|---|
| Service dependency | Service A và service B | Hai thành phần có giao tiếp được quan sát |
| Parent-child | Hai span | Span con được tạo trong context có parent span |
| Span link | Span và một hoặc nhiều SpanContext khác | Quan hệ tham chiếu không tạo parent |
| Network connection | Endpoint/socket | Kết nối mạng thực tế; không phải lúc nào cũng tương ứng một span |

Một service có thể tạo nhiều span nội bộ nhưng không gọi service khác. Một service có thể gọi nhiều dependency song song, làm nhiều edge xuất hiện dưới cùng request. Một message consumer có thể có link đến producer span nhưng không nằm trong cùng trace ID.

Vì vậy, không suy ra số service từ số span hoặc suy ra edge service chỉ từ một quan hệ parent-child bất kỳ. Hãy xem resource service.name, span kind, attributes, trace ID và span link để xác định vai trò của từng span.

## 6. Phân biệt giao tiếp đồng bộ và bất đồng bộ

Sơ đồ dependency có thể biểu diễn các service trao đổi message, nhưng quan hệ này khác với lời gọi HTTP đồng bộ.

### Giao tiếp đồng bộ

Một client span thường bao quanh thời gian gửi request và chờ response. Server span ở service đích xử lý request. Hai span có thể được đối chiếu bằng trace context, timestamp, operation và attributes.

### Giao tiếp bất đồng bộ

Với message broker, producer gửi message và consumer xử lý sau đó. Producer và consumer có thể nằm trong cùng trace qua context propagation, hoặc consumer có thể bắt đầu trace mới và tạo span link đến producer. Thời gian nằm trong queue có thể dài hơn thời gian thực thi consumer.

Một cạnh producer-service -> consumer-service trên sơ đồ không có nghĩa consumer xử lý ngay khi producer gửi. Để phân tích độ trễ, cần xem producer span, consumer span, message metadata và metric queue lag.

Nếu trace dùng span link, hai công việc có thể thuộc hai trace ID khác nhau. Sơ đồ dependency có thể vẫn tổng hợp mối quan hệ service, nhưng mở trace producer không nhất thiết hiển thị toàn bộ trace consumer trong cùng cây span.

## 7. Sơ đồ tổng hợp và trace cụ thể có thể khác nhau vì sampling

Sơ đồ dependency có thể được tạo từ trace đã lưu hoặc metric tổng hợp được sinh từ pipeline. Trace cụ thể cũng chỉ có thể truy vấn nếu được giữ lại. Sampling làm thay đổi tập dữ liệu mà mỗi góc nhìn nhận được.

- Head sampling ở SDK có thể loại trace trước khi gửi đến collector.
- Tail sampling có thể chọn hoặc loại trace sau khi collector nhận span.
- Filter processor có thể loại một số span hoặc thuộc tính.
- Các collector replica không được định tuyến theo trace ID có thể chỉ nhìn thấy một phần trace khi tail sampling.
- Metric service graph có thể được sinh ở một pipeline khác với pipeline lưu trace, nên số liệu hai nơi không nhất thiết có cùng tập mẫu.

Ví dụ, sơ đồ cho thấy order-service thường gọi payment-service, nhưng trace đang xem không có payment span. Điều đó không đủ để nói sơ đồ sai hoặc request không gọi payment. Trace có thể bị thiếu span do sampling, instrumentation hoặc export. Ngược lại, một trace hiếm có thể chứa cạnh không xuất hiện trong sơ đồ tổng hợp do lưu lượng thấp hoặc cửa sổ thời gian khác nhau.

Khi đối chiếu, ghi rõ sampling policy ở SDK và collector, tỷ lệ trace được giữ, và nguồn dữ liệu dùng để tạo sơ đồ.

## 8. Cửa sổ thời gian và môi trường phải tương thích

Một sơ đồ được tổng hợp trong 24 giờ không thể so sánh trực tiếp với trace của một request trong một phút nếu traffic thay đổi theo giờ hoặc deployment. Cũng không nên so sánh sơ đồ production với trace staging.

Trước khi kết luận, đối chiếu:

- Khoảng thời gian mà sơ đồ sử dụng.
- Timestamp của trace cụ thể và múi giờ.
- deployment.environment.name hoặc thuộc tính môi trường tương đương.
- service.name, service.namespace và service.version.
- Cluster, namespace và workload nếu dữ liệu có các resource attributes này.
- Retention và độ trễ cập nhật của sơ đồ/index.

Nếu sơ đồ gộp nhiều môi trường, cạnh có thể xuất hiện do traffic staging hoặc test chứ không phải production. Nếu service name được đặt khác nhau giữa các môi trường, cùng một logical service có thể bị chia thành nhiều node.

Nên chuẩn hóa service.name và dùng resource attribute riêng để phân biệt environment/version. Khi query trace, dùng cùng môi trường và khoảng thời gian với sơ đồ nếu giao diện hoặc backend hỗ trợ bộ lọc tương ứng.

## 9. Cách đối chiếu một cạnh cụ thể

Giả sử sơ đồ cho thấy cạnh order-service -> payment-service và nhóm vận hành muốn xác minh cạnh này có xuất hiện trong request tạo đơn hàng đang điều tra hay không.

Thực hiện:

1. Chọn khoảng thời gian và environment đã dùng để tạo sơ đồ.
2. Ghi lại hướng edge, metric/nhãn của edge và nguồn tạo sơ đồ.
3. Trong Jaeger Search, chọn order-service và operation tạo đơn hàng.
4. Tìm trace ID của request cần điều tra.
5. Mở trace và tìm span có resource service.name=order-service cùng span kind client hoặc operation gọi payment.
6. Tìm span phía payment-service có cùng trace ID hoặc quan hệ context phù hợp.
7. So sánh operation, HTTP method/route, server address, status và timestamp.
8. Ghi nhận edge có bằng chứng trong trace cụ thể hay không.
9. Nếu không có span tương ứng, kiểm tra log, metric, sampling, instrumentation và context propagation trước khi kết luận.

Kết quả nên được ghi rõ theo một trong các dạng:

- “Trace ID X có client span từ order-service đến payment-service và server span tương ứng.”
- “Trace ID X có client span gọi payment-service nhưng không quan sát thấy server span trong dữ liệu truy vấn.”
- “Trace ID X không có span thể hiện lời gọi payment-service; chưa đủ dữ liệu để xác định request có gọi service này hay không.”

Các cách diễn đạt này phân biệt điều trace chứng minh với điều chưa biết.

## 10. Đối chiếu latency và lỗi trên cạnh

Một sơ đồ dependency có thể hiển thị latency hoặc error rate tổng hợp theo cạnh. Một trace cụ thể cho thấy span của một lần gọi. Không nên coi metric cạnh là duration của mọi request hoặc dùng một trace đơn lẻ để kết luận về hiệu năng tổng thể.

| Dữ liệu | Ý nghĩa phù hợp | Không nên suy ra |
|---|---|---|
| Edge latency p95 tăng | Phân vị latency tổng hợp của tập quan sát tăng theo định nghĩa công cụ | Mọi request đều chậm |
| Edge error rate tăng | Tỷ lệ lỗi tổng hợp trong tập dữ liệu tăng | Trace cụ thể nào cũng lỗi |
| Client span duration 1,7 s | Lần gọi được span đo mất 1,7 s | Service đích xử lý 1,7 s |
| Server span duration 1,2 s | Server span được ghi nhận kéo dài 1,2 s | 0,5 s chênh lệch chắc chắn là network |
| Một trace có status ERROR | Span/trace được instrumentation đánh dấu lỗi | Edge error rate toàn hệ thống cao |

Nếu cạnh có latency cao, lấy nhiều trace đại diện thay vì chỉ chọn một trace. So sánh trace nhanh và chậm cùng service, operation, environment và phiên bản. Sau đó kiểm tra phân bố duration, span con, log và metric để tìm phần khác biệt.

Nếu một trace có lỗi nhưng edge error rate thấp, đây có thể là lỗi hiếm. Nếu edge error rate cao nhưng trace đang xem thành công, request hiện tại chỉ là một mẫu thành công trong tập có cả lỗi.

## 11. Xác định service upstream và downstream

Khi đọc sơ đồ, hãy thống nhất quy ước hướng cạnh. Thông thường, nếu A gọi B thì edge được diễn giải là A upstream/caller và B downstream/callee. Tuy nhiên, một số công cụ có thể trình bày producer-consumer hoặc dependency theo quy ước khác.

Để xác minh hướng:

- Xem client span thuộc service nào.
- Xem server span thuộc service nào.
- Đọc service.name ở resource, span kind và các network/peer attributes.
- Đối chiếu operation và endpoint.

Không suy ra upstream/downstream chỉ từ vị trí node trái/phải hoặc trên/dưới trong sơ đồ. Layout thường do thuật toán bố trí, không nhất thiết mang ý nghĩa thứ tự gọi.

Một service có thể vừa upstream của dependency này, vừa downstream của service khác. Trong trace, cùng service có thể xuất hiện ở nhiều span và nhiều vai trò khác nhau. Hãy phân tích theo từng span thay vì gắn một vai trò cố định cho service trong mọi request.

## 12. Khi sơ đồ có edge nhưng trace không có

Đây là tình huống thường gặp. Có một số khả năng:

1. Edge đến từ request khác trong cửa sổ tổng hợp.
2. Trace cụ thể không đi qua nhánh đó vì điều kiện nghiệp vụ.
3. Trace bị sampling hoặc filter loại một số span.
4. Service gọi chưa được instrument hoặc instrumentation không tạo client span.
5. Context propagation bị đứt, downstream tạo trace ID khác.
6. Span nằm trong một trace liên kết bằng span link thay vì cùng trace tree.
7. Sơ đồ được tạo từ metric/pipeline khác với nguồn trace đang query.
8. Sơ đồ và trace thuộc environment, version hoặc khoảng thời gian khác nhau.

Quy trình xác minh:

- Tìm log của caller theo trace ID và request/job ID.
- Kiểm tra metric request ở downstream trong cùng cửa sổ thời gian.
- Kiểm tra trace ID và traceparent tại ranh giới service.
- Kiểm tra sampling và collector routing.
- Xác định nguồn dữ liệu và cửa sổ của service graph.

Kết luận phù hợp là “không quan sát thấy edge trong trace cụ thể” cho đến khi có bằng chứng độc lập xác nhận request không thực hiện lời gọi.

## 13. Khi trace có edge nhưng sơ đồ không hiển thị

Một trace đơn lẻ có thể chứa quan hệ hiếm chưa đủ điều kiện xuất hiện trên sơ đồ tổng hợp. Các nguyên nhân có thể gồm:

- Lưu lượng thấp hoặc chỉ có một request trong cửa sổ.
- Sơ đồ chỉ hiển thị các cạnh vượt ngưỡng hoặc có đủ số mẫu.
- Dữ liệu service graph chưa được cập nhật.
- Span kind hoặc attributes không đáp ứng quy tắc tạo edge của connector.
- Cạnh nằm trong môi trường hoặc tenant khác.
- Trace được lưu nhưng pipeline tạo service graph không nhận cùng span.

Hãy kiểm tra cấu hình tạo sơ đồ, connector/pipeline, metric đầu ra, ngưỡng hiển thị và thời gian cập nhật. Không xóa trace hoặc thay instrumentation chỉ vì cạnh không xuất hiện trên sơ đồ.

## 14. Vai trò của span kind và semantic attributes

Span kind giúp hiểu vai trò của span trong giao tiếp:

| Span kind | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| SERVER | Nhận và xử lý request từ bên ngoài | HTTP server span |
| CLIENT | Gọi một service hoặc dependency | HTTP client span |
| PRODUCER | Tạo/gửi message | Publish message |
| CONSUMER | Nhận/xử lý message | Consume message |
| INTERNAL | Thao tác nội bộ | Tính toán hoặc xử lý trong process |

Service graph connector thường cần thông tin span và resource đủ để nhận diện hai phía của giao tiếp. Nếu instrumentation thiếu service.name, peer/destination attributes hoặc span kind phù hợp, edge có thể không được tạo hoặc bị gán sai.

Tên semantic attributes thay đổi theo phiên bản OpenTelemetry conventions. Khi điều tra, xem key thực tế trên span và đối chiếu phiên bản instrumentation; không giả định mọi trace dùng cùng key cũ/mới. Với HTTP, có thể xem method, route, server address, peer/service attributes và response status. Với messaging, xem destination, operation, producer/consumer context và message metadata.

Không tự tạo một edge chỉ từ một span INTERNAL có attribute tên service khác nếu không có bằng chứng đó là giao tiếp giữa hai service. Phân loại sai có thể làm sơ đồ thể hiện quan hệ không tồn tại.

## 15. Sơ đồ dịch vụ không thay thế service discovery hoặc kiến trúc khai báo

Sơ đồ dependency phản ánh giao tiếp quan sát được từ telemetry trong một khoảng thời gian. Nó có thể không hiển thị:

- Service chưa có traffic trong cửa sổ.
- Dependency chỉ được gọi trong nhánh hiếm.
- Thành phần chưa được instrument.
- Kết nối bị sampling/filter loại khỏi nguồn dữ liệu.
- Service mới triển khai nhưng chưa xử lý request.
- Quan hệ dự phòng hoặc failover chưa được kích hoạt.

Ngược lại, sơ đồ có thể còn hiển thị service đã dừng nếu storage vẫn giữ dữ liệu lịch sử. Vì vậy, không dùng sơ đồ trace như danh sách đầy đủ workload đang chạy, không thay thế Kubernetes Service/EndpointSlice, service registry hoặc sơ đồ kiến trúc được quản lý.

Khi cần xác nhận trạng thái triển khai, đối chiếu với Kubernetes API, service registry hoặc cấu hình hạ tầng. Khi cần xác nhận request thực sự đi qua đâu, dùng trace cụ thể và log/metric tương ứng.

## 16. Thực hành: đối chiếu sơ đồ với một trace lỗi

Giả sử sơ đồ tổng hợp cho thấy checkout-service gọi order-service, inventory-service và payment-service. Một trace lỗi của request checkout chỉ hiển thị span checkout, order và inventory; không thấy payment-service.

### Bước 1: xác nhận phạm vi

Ghi lại trace ID, thời điểm UTC, environment, service/version và khoảng thời gian dùng để tạo sơ đồ. Đảm bảo sơ đồ không gộp staging với production nếu trace đang phân tích là production.

### Bước 2: mô tả bằng chứng trong trace

Ghi những span thực sự có mặt, span kind, parent-child/link, status, duration và attributes. Ví dụ: order-service có client span gọi inventory-service; trace không có span nào mang resource service.name=payment-service.

### Bước 3: đặt các giả thuyết

- Request không cần thanh toán do nhánh nghiệp vụ hoặc điều kiện đã dừng trước đó.
- Payment call có xảy ra nhưng instrumentation không tạo span.
- Span payment bị sampling/filter hoặc exporter thất bại.
- Payment-service nhận request nhưng context propagation bị đứt và tạo trace ID khác.
- Edge trên sơ đồ đến từ request khác trong cùng cửa sổ tổng hợp.

### Bước 4: chọn bằng chứng phân biệt

- Đọc log checkout/order theo trace ID và order ID.
- Kiểm tra log/metric request của payment-service cùng thời điểm.
- Xác minh traceparent ở ranh giới gọi payment.
- Kiểm tra sampling và collector pipeline.
- Tìm trace ID mới ở payment nếu có dấu hiệu context bị đứt.

### Bước 5: kết luận đúng mức

Nếu log cho thấy request không gọi payment do điều kiện nghiệp vụ, có thể kết luận nhánh đó không được thực thi trong request này. Nếu log cho thấy payment nhận request nhưng trace thiếu span, kết luận là trace không ghi nhận đầy đủ giao tiếp; tiếp tục điều tra instrumentation/propagation/export. Nếu không có log hoặc metric phân biệt, giữ giả thuyết ở trạng thái chưa xác định.

## 17. Mẫu bảng đối chiếu service graph và trace

Sử dụng bảng sau trong một cuộc điều tra:

| Trường | Nội dung cần ghi |
|---|---|
| Nguồn sơ đồ | Jaeger UI, service graph connector, metric backend hay công cụ khác |
| Cửa sổ sơ đồ | Thời gian bắt đầu/kết thúc và timezone |
| Environment | Production, staging hoặc môi trường khác |
| Edge cần xác minh | Caller service -> callee service |
| Ý nghĩa edge | HTTP/gRPC, messaging hay loại giao tiếp khác |
| Trace ID | Trace đại diện được chọn |
| Caller span | Service, operation, kind, span ID |
| Callee span | Service, operation, kind, span ID nếu quan sát được |
| Quan hệ context | Cùng trace ID, parent-child hay span link |
| Bằng chứng bổ sung | Log, metric, request ID, message ID |
| Kết luận | Đã xác nhận, không quan sát thấy hoặc chưa đủ bằng chứng |

Ví dụ kết luận có thể dùng:

- **Đã xác nhận:** “Trong trace ID X, order-service có client span gọi payment-service; payment-service có server span tương ứng với cùng trace ID.”
- **Quan sát chưa đầy đủ:** “Trong trace ID X có client span từ order-service nhưng không thấy server span payment-service; log downstream đang được kiểm tra.”
- **Chưa xác định:** “Sơ đồ tổng hợp có edge order-service -> payment-service, nhưng trace đang xem không có span liên quan và chưa có log/metric để xác nhận request có gọi payment.”

## 18. Các lỗi suy luận thường gặp

| Suy luận vội | Vì sao chưa đủ căn cứ | Cách kiểm tra |
|---|---|---|
| Có edge nghĩa mọi request đều gọi dependency | Edge thường tổng hợp nhiều request | Mở nhiều trace theo operation và nhánh nghiệp vụ |
| Không có edge trong sơ đồ nghĩa không có giao tiếp | Có thể thiếu traffic, instrumentation hoặc vượt ngưỡng hiển thị | Kiểm tra trace và nguồn tạo sơ đồ |
| Trace không có downstream span nghĩa service không được gọi | Span có thể bị sampling/filter hoặc propagation bị đứt | Đối chiếu log, metric và exporter |
| Client span dài bằng thời gian server xử lý | Client span bao gồm nhiều giai đoạn | So sánh client/server span và network metrics |
| Parent-child luôn chứng minh quan hệ nghiệp vụ | Đây là quan hệ context được ghi | Xem code path, span links và message metadata |
| Node ở bên phải là downstream | Layout không xác định hướng | Kiểm tra client/server span và span kind |
| Sơ đồ là danh sách service đang chạy | Nó phản ánh telemetry được quan sát | Kiểm tra Kubernetes/service registry |
| Một trace lỗi chứng minh edge có error rate cao | Trace chỉ là một mẫu | Xem metric tổng hợp và nhiều trace đại diện |

## 19. Quy trình kết luận quan hệ dịch vụ

1. **Xác định nguồn sơ đồ.** Biết sơ đồ được tạo từ trace, service graph connector, metric hay dữ liệu khác.
2. **Khóa phạm vi.** Cùng environment, service naming convention và cửa sổ thời gian.
3. **Chọn edge cụ thể.** Ghi caller, callee, loại giao tiếp và metric cạnh nếu có.
4. **Chọn trace đại diện.** Tìm theo service/operation/time range và lưu trace ID.
5. **Kiểm tra span hai phía.** Đối chiếu client/server hoặc producer/consumer span, resource, span kind và context.
6. **Đánh giá tính đầy đủ.** Kiểm tra sampling, filter, exporter, retention và propagation.
7. **Bổ sung nguồn độc lập.** Đối chiếu log, metric, message metadata hoặc service registry.
8. **Viết kết luận có giới hạn.** Nêu điều đã quan sát, điều chưa thấy và giả thuyết còn mở.

Khi cần xác định quan hệ kiến trúc ổn định, đối chiếu thêm với code, cấu hình và tài liệu hệ thống. Trace và sơ đồ phản ánh hành vi đã quan sát, có thể thay đổi theo traffic và điều kiện chạy.

## 20. Nguyên tắc cần nhớ

- Sơ đồ dịch vụ là góc nhìn tổng hợp; trace là bằng chứng của một lần thực thi cụ thể.
- Xác minh nguồn dữ liệu, cửa sổ thời gian, environment và semantics của edge trước khi so sánh.
- Dùng cặp client/server span hoặc producer/consumer span để xác nhận giao tiếp cụ thể khi instrumentation hỗ trợ.
- Không nhầm service dependency với parent-child, span link hoặc network connection.
- Edge trên sơ đồ không có nghĩa mọi request đều đi qua dependency; trace thiếu span không chứng minh lời gọi không xảy ra.
- Sampling, filter, propagation, exporter, retention và index delay có thể làm hai góc nhìn khác nhau.
- So sánh latency/error tổng hợp với nhiều trace đại diện; không suy rộng từ một trace.
- Dùng log, metric, message ID và service registry để kiểm chứng giả thuyết.
- Ghi kết luận theo mức bằng chứng: đã xác nhận, không quan sát thấy hoặc chưa đủ dữ liệu.

Sơ đồ dependency giúp định hướng nơi cần xem; trace cụ thể cho biết một request đã được ghi nhận đi qua những thao tác nào. Hãy xác định nguồn và phạm vi của sơ đồ, sau đó đối chiếu edge với client/server hoặc producer/consumer span trong trace, kiểm tra tính đầy đủ của dữ liệu và bổ sung log/metric khi cần. Cách làm này giúp mô tả chính xác quan hệ dịch vụ trong Jaeger v2 mà không biến một thống kê tổng hợp hoặc một trace đơn lẻ thành kết luận rộng hơn bằng chứng thực tế.
