# Sơ đồ System Architecture và ý nghĩa của cạnh phụ thuộc một bước

Trong Jaeger v2, trace cho biết một request đi qua những span nào, còn sơ đồ kiến trúc dịch vụ giúp nhìn mối quan hệ gọi trực tiếp giữa các service trên nhiều trace. Khi xem sơ đồ, mỗi node thường đại diện cho một service hoặc một thành phần được nhận diện trong dữ liệu tracing; mỗi cạnh có hướng thể hiện một quan hệ phụ thuộc trực tiếp từ bên gọi tới bên được gọi. Cạnh một bước (one-hop dependency) trả lời câu hỏi: “Service A trực tiếp phụ thuộc vào service nào?” Nó không có nghĩa A phụ thuộc trực tiếp vào mọi thành phần có thể đi tới qua nhiều bước.

Sơ đồ này hữu ích để hiểu phạm vi ảnh hưởng khi một service gặp sự cố, xác định dependency cần kiểm tra và định hướng điều tra trace. Tuy nhiên, sơ đồ phụ thuộc được suy ra từ telemetry đã thu thập trong một khoảng thời gian. Nó không phải bản vẽ đầy đủ của mọi kết nối mạng, mọi đường code hay mọi quan hệ nghiệp vụ. Nếu một service chưa được instrument, span bị sampling hoặc metadata không nhất quán, một cạnh có thể không xuất hiện dù dependency vẫn tồn tại.

## 1. Hai loại sơ đồ thường bị nhầm lẫn

Khi nói tới System Architecture, cần phân biệt sơ đồ triển khai thành phần Jaeger với sơ đồ phụ thuộc giữa các service được quan sát.

**Sơ đồ kiến trúc Jaeger** mô tả các thành phần của hệ thống tracing và đường đi của telemetry:

~~~text
Ứng dụng được instrument
          |
          | OTLP
          v
Jaeger v2 / Collector pipeline
          |
          v
Storage backend
          |
          v
Jaeger Query API
          |
          v
Jaeger UI
~~~

Sơ đồ này trả lời câu hỏi dữ liệu trace đi qua receiver, processor, exporter, storage và query như thế nào.

**Sơ đồ phụ thuộc dịch vụ** mô tả các service trong hệ thống ứng dụng gọi lẫn nhau:

~~~text
web-frontend
     |
     v
checkout-api -------> inventory-api
     |
     v
payment-api --------> payment-database
~~~

Sơ đồ này trả lời câu hỏi service nào gọi service nào trong dữ liệu đã quan sát. Hai sơ đồ có mục đích khác nhau: sơ đồ Jaeger giúp vận hành nền tảng tracing; sơ đồ phụ thuộc giúp hiểu kiến trúc runtime của ứng dụng.

Một màn hình hoặc báo cáo có thể kết hợp cả hai loại thông tin, nhưng không nên diễn giải node của collector hoặc storage như một service nghiệp vụ nếu dữ liệu không nói như vậy.

## 2. Node và cạnh trong sơ đồ phụ thuộc

### Node

Node thường đại diện cho một service được nhận diện qua resource attribute như service.name. Ví dụ:

- web-frontend
- checkout-api
- inventory-api
- payment-api
- pricing-service

Tên service nên ổn định theo đơn vị triển khai logic. Không nên dùng pod name, container ID, hostname hoặc process ID làm service.name vì mỗi lần rollout có thể tạo node mới, làm sơ đồ bị phân mảnh.

Nếu service.name thiếu hoặc không nhất quán, một dịch vụ có thể xuất hiện thành nhiều node khác nhau. Ví dụ, cùng dịch vụ thanh toán nhưng có nơi gửi payment, nơi gửi payments-api và nơi gửi payment-service. Trước khi phân tích topology, cần chuẩn hóa resource attributes và xác nhận dữ liệu từ các phiên bản ứng dụng.

### Cạnh có hướng

Một cạnh A → B biểu diễn quan hệ trong đó service A gọi hoặc gửi công việc tới service B theo telemetry đã thu thập. Hướng cạnh đi từ caller/source tới callee/target. Ví dụ:

~~~text
checkout-api  ------>  inventory-api
     A                    B
   caller               callee
~~~

Điều này không có nghĩa inventory-api gọi ngược checkout-api. Nếu có cả A → B và B → A, đó là hai quan hệ có hướng riêng và cần xem từng luồng gọi.

Trong trace đồng bộ, quan hệ thường được thể hiện qua span CLIENT ở phía gọi và span SERVER ở phía nhận, có cùng trace context. Span cha-con, remote service attributes và thông tin peer có thể giúp xác định service ở hai đầu. Cách tạo dependency record phụ thuộc vào cơ chế phân tích và storage được cấu hình.

Không phải mọi quan hệ parent-child đều là cạnh giữa hai service. Một span con nội bộ trong cùng service có thể chỉ biểu diễn thao tác code hoặc database instrumentation; cần xác định service identity ở hai đầu trước khi diễn giải thành dependency giữa các service.

## 3. Cạnh một bước (one-hop dependency) có nghĩa gì?

Một dependency một bước là quan hệ trực tiếp từ một node tới node kề nó. Nếu A gọi B, A có dependency một bước tới B. Nếu B gọi C, A có thể phụ thuộc gián tiếp vào C thông qua B, nhưng A không có cạnh một bước tới C chỉ vì đường đi A → B → C tồn tại.

~~~text
        one hop             one hop
A ----------------> B ----------------> C

A phụ thuộc trực tiếp vào B.
A phụ thuộc gián tiếp vào C qua B.
Không suy ra cạnh A ----------------> C.
~~~

Phân biệt này quan trọng khi phân tích blast radius:

- Sự cố ở B có thể ảnh hưởng trực tiếp tới A nếu A đang gọi B.
- Sự cố ở C có thể ảnh hưởng tới B, sau đó lan tới A nếu B không xử lý được lỗi hoặc không có fallback.
- A không nhất thiết có kết nối mạng trực tiếp tới C.
- Thay đổi API của C có thể tác động tới A thông qua B, nhưng đó là quan hệ nhiều bước.

Một cạnh một bước thể hiện quan hệ quan sát trực tiếp trong trace, không phải toàn bộ đường phụ thuộc bắc cầu. Khi cần xem ảnh hưởng xuyên nhiều tầng, hãy lần theo các cạnh liên tiếp thay vì tự tạo một cạnh rút gọn.

## 4. Đọc sơ đồ theo hướng gọi

Khi mở sơ đồ phụ thuộc, hãy đọc theo chiều mũi tên:

1. Chọn node service đang cần điều tra.
2. Xác định các cạnh đi ra: service mà node này gọi trực tiếp.
3. Xác định các cạnh đi vào: service nào đang gọi node này.
4. Mở trace đại diện để xác nhận hướng gọi và span tương ứng.
5. Lần tiếp các cạnh từ dependency trực tiếp nếu cần xem ảnh hưởng nhiều bước.

Ví dụ:

~~~text
             web-frontend
                  |
                  v
              checkout
              /      \
             v        v
        inventory   payment
                       |
                       v
                    database
~~~

Từ sơ đồ:

- checkout có hai dependency một bước: inventory và payment.
- payment có dependency một bước tới database.
- checkout có quan hệ phụ thuộc gián tiếp tới database qua payment.
- web-frontend gọi checkout trực tiếp.

Nếu database chậm, payment có thể tăng latency và kéo dài checkout. Nếu checkout có timeout hoặc fallback, ảnh hưởng quan sát được ở web-frontend có thể khác với trường hợp checkout chờ payment vô hạn. Sơ đồ cho biết đường gọi; trace và logic ứng dụng mới cho biết request xử lý lỗi như thế nào.

## 5. Cạnh thể hiện điều gì và không thể hiện điều gì?

Tùy cách xây dựng dependency data và phiên bản UI, cạnh có thể được gắn các thông tin tổng hợp như số lần gọi, latency hoặc lỗi. Hãy kiểm tra nhãn và legend của giao diện đang dùng trước khi diễn giải.

| Thông tin trên cạnh | Cách hiểu | Giới hạn |
|---|---|---|
| Call count | Số lần gọi được quan sát trong cửa sổ dữ liệu | Có thể bị ảnh hưởng bởi sampling, retry và thời gian thu thập |
| Error count/rate | Số hoặc tỷ lệ lời gọi có lỗi theo định nghĩa của nguồn dữ liệu | Không phải mọi lỗi ứng dụng đều được gắn status ERROR |
| Latency | Thời gian được tổng hợp cho quan hệ gọi | Có thể là client duration hoặc cách tổng hợp khác; cần xác minh nguồn |
| Direction | Caller tới callee | Không biểu diễn đường phản hồi riêng nếu telemetry không tạo cạnh đó |
| Service labels | Danh tính service hai đầu | Phụ thuộc chất lượng service.name và resource metadata |

Một cạnh đậm hoặc có số lượng lớn thường biểu thị quan hệ được quan sát nhiều hơn theo cách trực quan hóa của UI. Không suy luận chính xác throughput, p95 hay error rate chỉ từ độ dày đường nối nếu giao diện không định nghĩa rõ.

Sơ đồ phụ thuộc không trực tiếp cho biết:

- Số replica hoặc pod đang chạy.
- Mọi kết nối TCP đang mở.
- Luồng dữ liệu nội bộ trong một service.
- API contract hoặc quan hệ sở hữu dữ liệu.
- Dependency chưa xuất hiện trong trace được thu thập.
- Quan hệ gián tiếp nếu không có đường gọi được quan sát.

## 6. Từ span đến cạnh phụ thuộc

Để hiểu một cạnh, mở trace có chứa lời gọi tương ứng. Trong một lời gọi HTTP đồng bộ, thường có thể tìm:

- CLIENT span ở service gọi.
- SERVER span ở service nhận.
- Trace ID chung được truyền qua request.
- Parent span ID và quan hệ context.
- service.name ở resource của từng span.
- Attributes mô tả peer, HTTP method, route hoặc RPC method.
- Status và event ghi nhận lỗi nếu có.

Ví dụ:

~~~text
Trace ID: T

checkout-api
  Span: POST /checkout
    CLIENT span: POST /inventory/reserve
       |
       | trace context propagated
       v
inventory-api
  SERVER span: POST /inventory/reserve
~~~

Đây là bằng chứng rõ hơn cho cạnh checkout-api → inventory-api so với việc chỉ thấy hai service xuất hiện trong cùng trace. Cùng trace ID không tự động chứng minh service A gọi trực tiếp service B: hai service có thể xuất hiện trong cùng luồng bất đồng bộ, qua message broker hoặc qua một thành phần trung gian.

Với RPC, message queue hoặc event-driven architecture, quan hệ có thể được biểu diễn bằng producer/consumer span và span links thay vì một cặp CLIENT/SERVER đơn giản. Cần xem span kind, messaging attributes và links trước khi diễn giải cạnh như một request đồng bộ.

## 7. Dependency trực tiếp qua HTTP, RPC và message broker

### HTTP hoặc RPC đồng bộ

Service gọi gửi request tới service nhận. Cạnh thường được đọc theo hướng caller → callee. Latency ở phía client có thể bao gồm thời gian mạng, queueing, server xử lý và chờ response. So sánh CLIENT span với SERVER span tương ứng để phân tích phần chênh.

### Message broker

Producer gửi message tới broker; consumer nhận và xử lý sau đó. Sơ đồ có thể biểu diễn producer → consumer hoặc đưa broker thành một node riêng, tùy dữ liệu và cách dependency được tính. Đây không nhất thiết là một lời gọi đồng bộ: producer có thể hoàn tất trước khi consumer bắt đầu.

### Database hoặc external dependency

Một span database có thể cho biết service gọi database. Sơ đồ có thể thể hiện database như một node hoặc chỉ ghi nhận dependency attribute tùy nguồn dữ liệu. Không nên coi database là một microservice chỉ vì nó xuất hiện trong topology. Hãy phân biệt service, database, cache, broker và external API theo metadata và loại span.

## 8. Cửa sổ thời gian và dữ liệu tạo sơ đồ

Sơ đồ phụ thuộc là ảnh chụp thống kê của một khoảng thời gian. Khi thay đổi time range, node và edge có thể xuất hiện hoặc biến mất:

- Dependency chỉ được gọi vào giờ cao điểm có thể không xuất hiện trong cửa sổ yên tĩnh.
- Một service mới triển khai có thể chưa có đủ trace để tạo cạnh.
- Sampling có thể làm số lần gọi quan sát được thấp hơn số request thực tế.
- Retention hoặc indexing có thể làm dữ liệu cũ không còn sẵn sàng.
- Thay đổi service.name có thể khiến một cạnh cũ tách thành hai cạnh mới.

Khi so sánh hai sơ đồ, dùng cùng độ dài cửa sổ, cùng timezone và điều kiện môi trường. Ví dụ, so sánh 30 phút trước và sau deploy có thể hữu ích, nhưng cần ghi mốc UTC cụ thể và xác nhận cả hai cửa sổ có lưu lượng tương đương.

Một sơ đồ chỉ phản ánh telemetry mà hệ thống đã giữ. Nếu SDK head sampling loại phần lớn trace, cạnh ít xuất hiện không nhất thiết đồng nghĩa dependency ít được gọi. Nếu tail sampling chỉ giữ trace lỗi, sơ đồ có thể thiên lệch về đường gọi phát sinh lỗi.

## 9. Service name và metadata quyết định chất lượng topology

Sơ đồ có ý nghĩa khi danh tính node nhất quán. Hãy đặt service.name theo tên dịch vụ logic và giữ giá trị đó qua các pod/replica. Dùng thêm resource attributes để phân biệt môi trường, namespace và instance:

~~~text
service.name = checkout-api
deployment.environment.name = production
service.namespace = commerce
service.instance.id = checkout-api-7d9f8c6b5f-k2m4p
~~~

service.name dùng để nhóm các instance thành service logic; service.instance.id dùng để phân biệt instance. Không ghép instance ID vào service.name nếu mục tiêu là xem topology ở cấp dịch vụ.

Nếu cùng service được triển khai ở nhiều môi trường, hãy lọc theo environment hoặc tenant khi phân tích. Nếu gộp production và staging, sơ đồ có thể tạo cạnh không tồn tại trong cùng một môi trường thực tế.

Các thuộc tính peer như peer.service hoặc server.address có thể hỗ trợ nhận diện dependency, nhưng tên và semantics phụ thuộc instrumentation và semantic conventions đang dùng. Không coi một thuộc tính tùy ý là danh tính service đáng tin cậy nếu chưa chuẩn hóa.

## 10. Phân biệt cạnh trực tiếp với quan hệ bắc cầu

Giả sử topology:

~~~text
frontend -> checkout -> payment -> payment-db
                    \
                     -> inventory -> inventory-db
~~~

Các dependency một bước:

- frontend → checkout
- checkout → payment
- checkout → inventory
- payment → payment-db
- inventory → inventory-db

Các quan hệ gián tiếp:

- frontend tới payment qua checkout.
- frontend tới inventory qua checkout.
- checkout tới payment-db qua payment.
- checkout tới inventory-db qua inventory.

Nếu một báo cáo nói “frontend phụ thuộc payment-db”, cần ghi rõ đó là dependency gián tiếp qua checkout và payment. Nếu nói “frontend có cạnh tới payment-db”, điều đó ngụ ý một lời gọi trực tiếp cần được chứng minh bằng trace.

Đồ thị có thể chứa chu trình, ví dụ A → B và B → A. Chu trình có thể xuất phát từ callback, lời gọi ngược, orchestration hoặc thiết kế phụ thuộc hai chiều. Nó không tự động chứng minh lỗi; cần mở trace và xem luồng gọi thực tế, tần suất và khả năng tạo vòng lặp.

## 11. Dùng one-hop dependency để đánh giá blast radius

Khi một service gặp lỗi, cạnh một bước giúp lập danh sách service cần kiểm tra đầu tiên.

Ví dụ payment-api đang tăng latency:

1. Xem các cạnh đi vào payment-api để biết caller trực tiếp như checkout-api.
2. Xem các cạnh đi ra từ payment-api để xác định dependency trực tiếp như payment-db hoặc fraud-check.
3. Mở trace từ checkout-api để xác định caller đang chờ payment-api ở span nào.
4. Mở trace phía payment-api để tìm span chậm hoặc lỗi ở dependency phía sau.
5. Lần tiếp các cạnh khi cần xác định ảnh hưởng nhiều bước.

Không kết luận mọi node ở phía thượng nguồn đều bị ảnh hưởng như nhau. Có thể một caller dùng timeout ngắn, một caller có retry, caller khác có cache hoặc fallback. Sơ đồ xác định khả năng kết nối; trace và cấu hình ứng dụng cho biết mức độ ảnh hưởng thực tế.

## 12. Tìm dependency mới hoặc cạnh bất thường

Một cạnh mới xuất hiện có thể phản ánh:

- Một tính năng mới bắt đầu gọi service khác.
- Một cấu hình endpoint hoặc service discovery thay đổi.
- Instrumentation mới làm lộ dependency trước đây chưa quan sát.
- service.name thay đổi hoặc được chuẩn hóa.
- Một luồng retry hoặc callback tạo quan hệ mới.
- Một dependency ngoài dự kiến đã được thêm vào code path.

Khi thấy cạnh bất thường:

1. Ghi lại hai node, hướng cạnh và time range.
2. Mở trace đại diện để xác nhận caller/callee.
3. Kiểm tra operation, span kind, resource attributes và peer metadata.
4. So sánh với phiên bản ứng dụng hoặc thời điểm deploy.
5. Xác định cạnh xuất hiện trong production, staging hay nhiều môi trường.
6. Kiểm tra sampling và lượng trace đủ để kết luận hay chưa.

Không xóa cạnh khỏi sơ đồ chỉ vì tên node lạ. Trước tiên xác định đó là service thật, database, broker, external API hay node được tạo do metadata không nhất quán.

## 13. Jaeger v2 và dữ liệu phục vụ sơ đồ phụ thuộc

Jaeger v2 tập trung vào ingest, xử lý, lưu trữ và truy vấn trace qua các component theo cấu hình. Khả năng hiển thị System Architecture hoặc service dependency graph phụ thuộc phiên bản UI, Query service, storage backend và cách dữ liệu dependency được tạo/cung cấp trong triển khai.

Trong một số kiến trúc, dependency data được tạo từ span đã lưu bằng job hoặc pipeline riêng; trong kiến trúc khác, một thành phần phân tích có thể tạo dependency records khi xử lý trace. Vì vậy:

- Xác nhận deployment hiện tại có hỗ trợ API hoặc view dependency graph.
- Xác nhận backend có lưu hoặc cung cấp dependency data theo yêu cầu của query.
- Xác nhận job/pipeline tạo dependency data đã chạy và cập nhật theo time range.
- Kiểm tra các component và schema đúng release Jaeger v2.
- Nếu UI có trace search nhưng không có graph, không suy luận rằng ingest trace thất bại; có thể phần dependency data chưa được tạo hoặc chưa được cấu hình.

Đừng giả định một cấu hình Jaeger v2 tối thiểu luôn tự tạo service dependency graph. Kiểm tra kiến trúc đang triển khai và tài liệu của release cụ thể trước khi cam kết tính năng cho người dùng.

## 14. Quy trình phân tích một cạnh trong Jaeger

Khi chọn một cạnh A → B:

1. Ghi service nguồn A và service đích B.
2. Ghi time range, environment và bộ lọc của sơ đồ.
3. Xem thông tin tổng hợp trên cạnh nếu UI cung cấp, như call count, latency hoặc errors.
4. Tìm trace đại diện có span từ A gọi B.
5. Xác nhận CLIENT span ở A và SERVER span ở B nếu có.
6. Đối chiếu trace ID, parent span ID, operation và resource attributes.
7. Kiểm tra lỗi và latency trên span gọi, span nhận và các dependency phía sau.
8. Xác định đây là one-hop hay chỉ là một phần của đường phụ thuộc nhiều bước.
9. So sánh với khoảng thời gian trước/sau khi thay đổi hệ thống.
10. Ghi lại kết luận cùng bằng chứng trace cụ thể.

Nếu cạnh không có trace đại diện, kiểm tra nguồn dependency data, sampling, retention và time range. Không suy luận quan hệ chỉ từ việc hai node cùng xuất hiện trong một sơ đồ hoặc cùng một trace.

## 15. Các lỗi diễn giải thường gặp

| Cách hiểu sai | Vì sao sai | Cách diễn giải đúng |
|---|---|---|
| A → B nghĩa là B gọi A | Đọc ngược hướng cạnh | Mũi tên đi từ caller A tới callee B |
| A → B → C nghĩa A gọi trực tiếp C | Cạnh thứ hai là quan hệ B → C | A phụ thuộc gián tiếp vào C qua B |
| Cạnh không xuất hiện nghĩa không có dependency | Có thể thiếu instrumentation, sampling hoặc dependency data | Kiểm tra trace và cấu hình thu thập |
| Hai service cùng trace chắc chắn gọi trực tiếp nhau | Trace có thể chứa message/event hoặc quan hệ bất đồng bộ | Xem span kind, context, links và operation |
| Độ dày cạnh là throughput chính xác | Có thể chỉ là số liệu tổng hợp hoặc trực quan hóa | Đọc legend và nguồn metric của UI |
| Node là một pod | Node thường nhóm theo service identity | Phân biệt service.name và service.instance.id |
| Sơ đồ là bản đồ mạng đầy đủ | Chỉ phản ánh quan hệ được suy ra từ telemetry | Kết hợp service graph với network/service discovery |
| Mọi dependency gián tiếp là cạnh trực tiếp | Quan hệ bắc cầu không phải lời gọi một bước | Lần theo từng cạnh và ghi rõ số hop |

## 16. Checklist đọc System Architecture

Trước khi dùng sơ đồ để ra quyết định:

- Xác định đang xem sơ đồ kiến trúc Jaeger hay sơ đồ phụ thuộc ứng dụng.
- Đọc đúng hướng caller → callee của cạnh.
- Phân biệt one-hop dependency và dependency gián tiếp.
- Kiểm tra service.name và environment của hai node.
- Xác nhận cạnh có trace đại diện và span kind phù hợp.
- Đọc legend để hiểu call count, latency và error metrics nếu có.
- Kiểm tra time range, timezone, sampling và retention.
- Xem xét HTTP/RPC đồng bộ và message-driven bất đồng bộ khác nhau.
- Không coi sơ đồ là bản đồ mạng hoặc dependency inventory đầy đủ.
- Ghi trace ID và bằng chứng trước khi kết luận blast radius.

## 17. Kết luận

Sơ đồ System Architecture và sơ đồ phụ thuộc dịch vụ giúp nhìn hệ thống ở hai cấp độ khác nhau. Sơ đồ Jaeger mô tả đường đi của telemetry qua receiver, pipeline, storage và query; sơ đồ phụ thuộc mô tả các service gọi nhau theo trace đã thu thập. Trong sơ đồ phụ thuộc, cạnh A → B là quan hệ một bước từ caller A tới callee B. Đường A → B → C cho thấy A phụ thuộc gián tiếp vào C qua B, không chứng minh A gọi C trực tiếp.

Hãy dùng sơ đồ để định hướng điều tra, sau đó mở trace để xác nhận span, trace context, service identity và hướng gọi. Kết hợp time range, sampling, metadata và dữ liệu dependency để đánh giá độ tin cậy của topology. Cách đọc theo từng hop giúp xác định dependency trực tiếp, lần theo ảnh hưởng nhiều tầng và tránh nhầm lẫn giữa sơ đồ quan sát với bản thiết kế đầy đủ của hệ thống.
