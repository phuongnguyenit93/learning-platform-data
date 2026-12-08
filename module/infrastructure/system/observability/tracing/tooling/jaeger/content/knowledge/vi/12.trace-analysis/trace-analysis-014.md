# Phân biệt bằng chứng trong trace với giả thuyết về nguyên nhân

Khi một request chậm hoặc thất bại, trace trong Jaeger cung cấp nhiều dữ liệu hữu ích: thời điểm bắt đầu và kết thúc span, quan hệ cha-con, service thực hiện thao tác, status, events và attributes. Tuy nhiên, trace chỉ ghi lại những gì instrumentation quan sát và gửi đến backend. Một span có duration cao là bằng chứng thao tác đó mất nhiều thời gian trong khoảng được đo; nó chưa tự chứng minh vì sao thao tác chậm.

Trong Jaeger v2, các span thường được tạo bởi OpenTelemetry SDK, gửi qua OTLP, xử lý trong pipeline rồi lưu để Query Service cung cấp cho UI. Người phân tích cần tách rõ **bằng chứng quan sát được** khỏi **giả thuyết giải thích nguyên nhân**. Nếu coi một dấu hiệu tương quan là nguyên nhân đã được xác nhận, nhóm vận hành có thể sửa nhầm thành phần, bỏ qua lỗi thực sự hoặc đưa ra kết luận không thể tái hiện.

Bài này trình bày cách đọc trace theo hướng điều tra có căn cứ: ghi nhận điều gì thực sự xuất hiện trong dữ liệu, xác định điều gì chưa biết, xây dựng giả thuyết có thể kiểm chứng, tìm bằng chứng bổ sung và chỉ kết luận ở mức mà dữ liệu hỗ trợ.

## 1. Bằng chứng và giả thuyết khác nhau như thế nào?

**Bằng chứng trong trace** là dữ liệu được ghi trực tiếp trong span hoặc cấu trúc trace mà người phân tích có thể quan sát và đối chiếu. Ví dụ:

- Span server của order-service bắt đầu lúc 10:15:20.100 UTC và kết thúc lúc 10:15:22.600 UTC.
- Span client gọi payment-service có duration 2,1 giây.
- Span payment-service có status ERROR.
- Span chứa event exception với loại lỗi và stack trace đã được ghi.
- Parent span ID của span database trỏ đến span gọi database.
- Resource của span có service.name là payment-service và service.version là 1.8.0.

**Giả thuyết về nguyên nhân** là lời giải thích được suy ra từ một hoặc nhiều bằng chứng nhưng chưa được xác nhận đầy đủ. Ví dụ:

- Payment-service chậm vì database bị khóa.
- Request chậm do DNS lookup.
- Retry từ client làm thời gian xử lý tăng.
- Một lần deploy mới gây regression.
- Network giữa hai service bị mất gói.

Các giả thuyết này có thể hợp lý, nhưng cần thêm dữ liệu để xác nhận. Một span client kéo dài có thể bao gồm thời gian chờ kết nối, truyền request, chờ server, nhận response và xử lý ở client. Chỉ nhìn duration của span client chưa xác định được phần nào chiếm thời gian.

| Quan sát trực tiếp | Giả thuyết có thể đặt ra | Bằng chứng bổ sung cần tìm |
|---|---|---|
| Span gọi payment-service mất 2,1 giây | Payment-service xử lý chậm | Server span phía payment, log, metric CPU/queue/database |
| Span có status ERROR | Một dependency bị lỗi | Exception event, response code, log và trạng thái dependency |
| Span database mất 1,8 giây | Database bị quá tải hoặc chờ lock | DB metrics, query plan, lock/wait event và database log |
| Không thấy span downstream | Request không gọi downstream | Log ứng dụng, sampling, export status và context propagation |
| Trace bắt đầu sau một lần deploy | Bản deploy gây lỗi | So sánh phiên bản, tỷ lệ lỗi trước/sau và khả năng tái hiện |

Một cách ghi chép hữu ích là dùng ba nhãn:

- **Đã quan sát:** dữ liệu hiện diện trực tiếp trong trace hoặc log/metric đã đối chiếu.
- **Đang giả thuyết:** lời giải thích có thể đúng nhưng còn thiếu bằng chứng xác nhận.
- **Chưa biết:** trace không cung cấp đủ dữ liệu để trả lời.

Không nâng một giả thuyết thành kết luận chỉ vì nó phù hợp với kinh nghiệm hoặc xuất hiện trong nhiều sự cố trước đây.

## 2. Trace cho biết điều gì và không tự cho biết điều gì?

Trace mô tả một luồng thực thi được instrumentation quan sát. Nó có thể cho biết:

- Những span nào đã được ghi và lưu.
- Span thuộc service/resource nào.
- Span bắt đầu, kết thúc và kéo dài bao lâu theo timestamp được ghi.
- Quan hệ parent-child hoặc span link được instrumentation truyền vào.
- Các attributes, events và status đã được ghi.
- Một số thông tin về HTTP, database, messaging hoặc exception nếu instrumentation có hỗ trợ.

Trace không tự chứng minh:

- Mọi thao tác trong hệ thống đều đã được instrument.
- Mọi span của request đều đã được export và lưu thành công.
- Một service không xuất hiện trong trace nghĩa là service đó không được gọi.
- Một span dài là do CPU, database, network hay lock.
- Exception được ghi là nguyên nhân gốc thay vì hậu quả của lỗi upstream.
- Hai sự kiện có timestamp gần nhau thì sự kiện này gây ra sự kiện kia.
- Dữ liệu trace đầy đủ nếu sampling, filter hoặc exporter có thể loại span.

Trace là bằng chứng về những gì hệ thống ghi nhận, không phải bản sao đầy đủ của mọi hoạt động bên trong hệ thống. Mức độ tin cậy phụ thuộc chất lượng instrumentation, context propagation, sampling, đồng bộ thời gian và việc pipeline ingest có giữ đủ dữ liệu hay không.

## 3. Đọc timeline mà không suy diễn quá mức

Trong Jaeger UI, timeline cho thấy span theo thời gian tương đối trong trace. Một span con thường nằm trong khoảng thời gian của span cha, nhưng nhiều span con có thể chạy song song và chồng lấp.

Ví dụ:

~~~text
api-gateway       |-------------------------- 2.5 s --------------------------|
order-service       |---------------------- 2.2 s --------------------|
inventory-service     |------ 0.4 s ------|
payment-service             |---------------- 1.5 s ----------------|
database payment             |-- 0.2 s --|
external provider               |-------- 0.9 s --------|
~~~

Từ timeline này có thể ghi nhận payment-service span kéo dài 1,5 giây và nằm trong khoảng xử lý của order-service. Nếu database span chỉ 0,2 giây, dữ liệu hiện có không ủng hộ kết luận rằng toàn bộ 1,5 giây nằm trong database call. Tuy nhiên, điều đó cũng chưa chứng minh phần còn lại do external provider; cần xác nhận span provider có thuộc cùng trace và bao phủ đúng khoảng thời gian.

### Duration của parent không phải tổng duration của các child

Các span con có thể chạy song song. Tổng duration của chúng có thể lớn hơn duration parent do chồng lấp. Ngược lại, parent có thể dài hơn tổng duration của child đã được instrument vì còn thời gian xử lý nội bộ, chờ queue, serialize, scheduling hoặc các đoạn chưa instrument.

Không cộng duration của mọi span để suy ra thời gian request. Với một trace có nhiều nhánh song song, thời gian tổng thể thường được đọc từ khoảng bao phủ của root span hoặc các span đầu/cuối thích hợp, đồng thời phải tính đến thiếu span và sai lệch clock.

### Khoảng trống giữa các span

Khoảng trống trên timeline là một quan sát về dữ liệu đã ghi. Nó có thể tương ứng với:

- Code chạy giữa hai đoạn đã instrument.
- Chờ executor hoặc scheduler.
- Chờ queue hoặc message broker.
- Thao tác không có instrumentation.
- Span bị sampling/filter hoặc export thất bại.
- Sai lệch đồng hồ giữa các process.

Không tự động gán khoảng trống cho network hoặc database. Hãy kiểm tra span ở hai phía, log ứng dụng, metric queue và dữ liệu runtime để phân biệt.

## 4. Phân biệt lỗi được ghi nhận với nguyên nhân gốc

Span có status ERROR là bằng chứng instrumentation đánh dấu thao tác đó thất bại theo quy ước đang dùng. Nó chưa chắc là nguyên nhân đầu tiên trong chuỗi sự cố.

Ví dụ:

~~~text
checkout-service
  └── call order-service       status=ERROR
        └── call inventory     status=ERROR
              └── database    status=ERROR
~~~

Ba span cùng có status ERROR. Có thể database call là điểm phát sinh lỗi ban đầu và các lỗi phía trên là hậu quả. Nhưng cũng có thể inventory-service tự đặt status sai, database span ghi một lỗi không liên quan, hoặc checkout-service đánh dấu lỗi do timeout ở tầng khác.

Để xác định chuỗi lỗi:

1. Mở span lỗi sâu nhất có bằng chứng rõ ràng.
2. Đọc status, exception event, error.type, response status và message nếu được ghi.
3. So sánh thời điểm lỗi với span cha và các span liên quan.
4. Kiểm tra log của service tại cùng thời điểm và cùng trace ID.
5. Kiểm tra dependency metrics hoặc server-side logs.
6. Xác định lỗi đầu tiên có thể tái hiện và kiểm tra xem các lỗi phía trên có phải phản ứng dây chuyền hay không.

Span sâu nhất không mặc nhiên là nguyên nhân gốc. Một span database có status ERROR có thể chỉ ghi nhận lỗi được trả từ proxy hoặc bị hủy bởi caller. Cần đối chiếu hướng truyền lỗi và log ở cả hai phía.

### HTTP status và span status

HTTP response code là dữ liệu giao thức; span status là trạng thái telemetry. Chúng liên quan nhưng không phải lúc nào cũng ánh xạ một-một. Quy tắc đánh dấu ERROR phụ thuộc semantic conventions, loại span, mã trạng thái và instrumentation version. Ví dụ, một số mã 4xx có thể là lỗi của client nhưng không nhất thiết được coi là lỗi server theo mọi quy ước.

Khi phân tích, ghi rõ điều gì đang quan sát:

- Attribute response status có giá trị cụ thể.
- Span status là ERROR hoặc UNSET.
- Exception event có được ghi hay không.
- Log ứng dụng ghi exception nào.

Không viết “HTTP 500 nên database chắc chắn hỏng” nếu trace chỉ cho thấy response code 500 mà không có bằng chứng từ database.

## 5. Attributes và events: dữ liệu có giá trị nhưng có giới hạn

Span attributes cung cấp ngữ cảnh về thao tác, ví dụ HTTP method, route, status code, database system hoặc messaging destination. Events ghi nhận sự kiện tại một thời điểm trong span, ví dụ exception hoặc một mốc nghiệp vụ.

Khi đọc attributes:

- Xác nhận tên key theo semantic conventions và phiên bản instrumentation.
- Xem attribute thuộc resource hay span.
- Kiểm tra giá trị có bị làm sạch, băm hoặc loại bỏ bởi privacy policy không.
- Không suy diễn giá trị bị thiếu thành giá trị mặc định.
- Đối chiếu với log hoặc metric nếu attribute cần thiết không được ghi.

Ví dụ span có attributes:

~~~text
http.request.method = POST
http.route = /orders
http.response.status_code = 503
server.address = payment.internal
~~~

Những trường này cho biết span đã ghi nhận một POST đến route /orders và response status 503 từ server address được ghi. Chúng chưa xác định server trả 503 do quá tải, bảo trì, circuit breaker, lỗi upstream hay một quy tắc nghiệp vụ.

### Exception event không phải lúc nào cũng đầy đủ

Exception event có thể chứa exception type, message và stacktrace tùy SDK/instrumentation và cấu hình bảo vệ dữ liệu. Nếu event không có, không thể kết luận không có exception; instrumentation có thể không ghi event hoặc processor có thể loại attribute nhạy cảm.

Nếu event có stacktrace, dùng nó để định hướng vị trí code và so sánh với log. Stacktrace cho biết đường gọi tại thời điểm exception được ghi, nhưng không tự chứng minh dependency hoặc dữ liệu đầu vào nào đã tạo ra trạng thái lỗi.

## 6. Parent-child, links và quan hệ nhân quả

Parent-child thể hiện cấu trúc span được tạo trong một trace context. Span con có trace ID cùng trace và parent span ID trỏ đến span cha. Đây là bằng chứng về quan hệ context mà instrumentation ghi lại.

Tuy nhiên, parent-child không phải lúc nào cũng tương đương quan hệ nguyên nhân vật lý hoặc nghiệp vụ. Một framework có thể tạo span bao quanh một thao tác lớn; nhiều hoạt động nội bộ có thể nằm trong cùng span. Việc một span là child cho biết nó được tạo trong context đó, không nhất thiết mọi thời gian của child đều do parent trực tiếp thực hiện.

Span link biểu diễn tham chiếu đến một span context khác mà không làm span được link trở thành parent. Link thường hữu ích với batch, message queue, tác vụ detached hoặc nhiều nguồn đầu vào. Khi thấy link, ghi nhận đó là quan hệ được instrumentation cung cấp; không diễn giải nó thành quan hệ cha-con.

Khi một downstream span có trace ID khác với upstream:

- Context có thể đã bị mất hoặc không được inject/extract.
- Worker có thể chủ động bắt đầu trace mới và link về span nguồn.
- Tác vụ có thể độc lập và không có quan hệ propagation.

Hãy kiểm tra traceparent/message metadata và cách tạo span trước khi kết luận hai trace không liên quan.

## 7. Span bị thiếu là dữ liệu chưa quan sát được, không phải bằng chứng không xảy ra

Một trace chỉ hiển thị các span được tạo, export, chấp nhận, giữ lại và truy vấn được. Span thiếu có nhiều nguyên nhân:

- Service không được instrument.
- SDK sampler loại trace hoặc span theo chính sách.
- Exporter gặp timeout, queue đầy hoặc lỗi kết nối.
- Collector processor filter hoặc tail sampler loại dữ liệu.
- Span đến muộn sau khi tail sampling đã quyết định.
- Các span của cùng trace bị định tuyến đến các collector tail-sampling khác nhau.
- Context propagation bị đứt và downstream tạo trace ID mới.
- Storage hoặc Query Service chưa hiển thị dữ liệu do độ trễ index.

Ví dụ, trace có span từ api-gateway và order-service nhưng không có payment-service. Chỉ từ trace đó có thể kết luận “không thấy span payment-service trong dữ liệu truy vấn”. Chưa thể kết luận “order-service không gọi payment-service”.

Để kiểm chứng, đối chiếu log gọi downstream, metric request ở payment-service, trace ID/traceparent, SDK export log và collector metrics. Nếu downstream có log request nhưng trace không có span, vấn đề có thể nằm ở instrumentation, propagation, sampling hoặc export.

## 8. Timestamp, clock skew và thứ tự sự kiện

Span timestamps được tạo trên các process có thể chạy ở nhiều máy hoặc container. Nếu đồng hồ không đồng bộ, timeline có thể hiển thị span con bắt đầu trước span cha hoặc thời gian chồng lấp bất thường.

Một thứ tự timestamp đáng ngờ không tự chứng minh ứng dụng thực thi sai thứ tự. Cần kiểm tra:

- Đồng hồ node/container có được đồng bộ qua NTP hoặc cơ chế thời gian của nền tảng không.
- Span được tạo trên cùng process hay nhiều host khác nhau.
- Timestamp do SDK ghi hay bị transform bởi collector.
- Span có được gửi trễ hoặc đến storage không theo thứ tự không.
- Parent-child context có hợp lệ và trace ID có khớp không.

Đối với các thao tác trong cùng process, monotonic clock thường được dùng để đo duration; timestamp wall-clock được dùng để định vị trên timeline. Khi so sánh span qua nhiều host, clock skew vẫn có thể ảnh hưởng mốc bắt đầu/kết thúc hiển thị.

Nếu nghi ngờ clock skew, đối chiếu log timestamp, host time metrics và trace từ một request thử có mốc thời gian biết trước. Không dùng một ảnh timeline đơn lẻ làm bằng chứng về thứ tự nhân quả khi các đồng hồ có thể lệch.

## 9. Phân tích một span chậm theo từng lớp

Khi một span có duration cao, hãy xác định chính xác span đo khoảng nào và nó bao gồm những công việc gì.

Ví dụ một span client gọi payment-service kéo dài 2,4 giây:

| Bằng chứng | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Client span duration 2,4 s | Khoảng thời gian span được đo là 2,4 s | Server xử lý toàn bộ 2,4 s |
| Server span duration 2,1 s | Server span ghi nhận 2,1 s | CPU là nguyên nhân |
| Database child span duration 0,3 s | Database span ghi nhận 0,3 s | Không có thời gian chờ DB ngoài span |
| External call span duration 1,2 s | External call span ghi nhận 1,2 s | Nhà cung cấp bên ngoài chắc chắn lỗi |
| Client span status ERROR | Client instrumentation đánh dấu lỗi | Lỗi bắt đầu ở client hay server |

Quy trình:

1. Chọn span có duration bất thường và ghi tên operation, service, trace ID, span ID.
2. Xem span cha và span con để xác định khoảng thời gian được bao phủ.
3. Kiểm tra các child chạy tuần tự hay song song.
4. Xác định phần thời gian không có span con tương ứng.
5. Kiểm tra attributes, events, status và exception.
6. Đối chiếu server span ở phía nhận nếu có.
7. So sánh với metric CPU, memory, queue, connection pool, database và network.
8. Ghi giả thuyết riêng cho từng khoảng thời gian chưa giải thích được.

Nếu client span dài hơn server span, phần chênh lệch có thể nằm ở client-side queue, kết nối, network, gateway hoặc thời gian trước/sau server span. Chênh lệch này là manh mối, không phải phép đo chính xác một thành phần cụ thể nếu chưa có span hoặc metric bổ sung.

## 10. Phân biệt correlation với causation

Hai span xuất hiện trong cùng trace hoặc có timestamp gần nhau không tự chứng minh span này gây ra span kia. Trace context cho biết cách instrumentation liên kết thao tác; quan hệ nhân quả cần được giải thích trong ngữ cảnh hệ thống.

Ví dụ:

- Một span cache miss xảy ra trước database query. Đây là thứ tự quan sát; để kết luận cache miss khiến query được gọi, cần xem code path hoặc instrumentation.
- Một deployment mới xuất hiện cùng lúc latency tăng. Đây là tương quan thời gian; cần so sánh nhóm phiên bản, traffic mix, dependency và khả năng tái hiện.
- Một message được publish trước khi worker lỗi. Cần đối chiếu message ID, producer/consumer context và retry để xác định worker đang xử lý đúng message đó.

Hãy dùng các định danh chung như trace ID, span ID, message ID hoặc request ID để liên kết bằng chứng. Không ghép hai sự kiện chỉ vì timestamp gần nhau nếu không có khóa liên kết hoặc quan hệ context đáng tin cậy.

## 11. Mẫu ghi nhận bằng chứng và giả thuyết

Trong một cuộc điều tra, dùng bảng ngắn để tách dữ liệu khỏi suy luận:

| Mục | Nội dung ví dụ |
|---|---|
| Sự cố | Request tạo đơn hàng p95 tăng |
| Phạm vi | order-service, production, khoảng thời gian UTC đã xác định |
| Trace ID | ID đầy đủ của trace đại diện |
| Bằng chứng 1 | Root span duration 2,8 s |
| Bằng chứng 2 | Span gọi payment-service duration 2,2 s |
| Bằng chứng 3 | Server span payment-service duration 2,0 s |
| Bằng chứng 4 | Database span trong payment-service duration 0,25 s |
| Giả thuyết A | Thời gian chậm nằm trong logic hoặc dependency của payment-service ngoài DB span |
| Giả thuyết B | Server span bao gồm chờ executor/queue trước khi xử lý |
| Chưa biết | Không có span riêng cho queue wait hoặc external call ở đoạn còn lại |
| Bằng chứng tiếp theo | Kiểm tra queue metrics, thread pool metrics và log payment-service cùng trace ID |

Ghi rõ mức độ chắc chắn:

- **Đã xác nhận:** nhiều nguồn độc lập hỗ trợ kết luận và không có bằng chứng mâu thuẫn quan trọng.
- **Có khả năng:** bằng chứng phù hợp nhưng còn thiếu một phép kiểm tra quyết định.
- **Chưa xác định:** có nhiều cách giải thích tương đương hoặc dữ liệu thiếu.

Đây là cách ghi chép điều tra, không phải một thang đo xác suất chính thức. Mục tiêu là giúp người khác biết kết luận dựa trên dữ liệu nào và điều gì cần xác minh tiếp.

## 12. Ví dụ: trace có lỗi nhưng chưa xác định được nguyên nhân gốc

Một request checkout có trace với các quan sát:

1. Root span của checkout-service có status ERROR và duration 3,2 giây.
2. Span gọi order-service có status ERROR, duration 2,9 giây.
3. Span gọi inventory-service có status ERROR, duration 2,4 giây.
4. Span database của inventory-service không có trong trace.
5. Exception event của inventory-service ghi timeout, nhưng không có thông tin chi tiết về dependency.

### Những điều đã biết

- Trace đã được lưu và có thể truy vấn.
- Các span được ghi nhận trong checkout, order và inventory.
- Instrumentation đánh dấu các span trên là ERROR.
- Một exception event ở inventory ghi timeout.
- Không có database span trong trace đang xem.

### Những điều chưa biết

- Inventory có thực sự gọi database trong request này không.
- Timeout xảy ra khi lấy connection, chờ query, gọi service khác hay chờ queue.
- Database span không có vì không có thao tác, instrumentation thiếu, sampling/filter hay export lỗi.
- Exception ở inventory là nguyên nhân đầu tiên hay hậu quả của timeout từ dependency khác.

### Các giả thuyết cần kiểm chứng

| Giả thuyết | Bằng chứng cần tìm |
|---|---|
| Connection pool cạn | Pool active/pending metrics, log acquire timeout |
| Query database chậm | Database logs, query duration, lock/wait metrics |
| Inventory gọi dependency khác | Span/log outbound và request metrics của dependency |
| Instrumentation database không hoạt động | Cấu hình agent, span ở request thành công và lỗi export |
| Span bị sampling/filter | SDK sampler, collector policy và processor metrics |

Kết luận phù hợp ở thời điểm này là: “Trace cho thấy inventory-service ghi nhận timeout; trace chưa đủ dữ liệu để xác định timeout phát sinh ở database, connection pool hay dependency khác.” Đây là kết luận chính xác hơn việc khẳng định database là nguyên nhân chỉ vì database nằm trong kiến trúc.

## 13. Dùng log và metric để kiểm chứng giả thuyết

Trace giúp định vị khoảng thời gian và service cần điều tra. Log thường cung cấp chi tiết lỗi hoặc trạng thái nội bộ; metric cho biết hành vi tổng thể và xu hướng theo thời gian.

| Nguồn | Câu hỏi phù hợp |
|---|---|
| Trace | Thao tác nào kéo dài hoặc thất bại? Span nào liên quan? |
| Application log | Code path ghi exception gì? Có retry, timeout hoặc fallback không? |
| Service metrics | CPU, memory, thread pool, queue và request rate có bất thường không? |
| Database metrics/log | Query, lock, connection pool hoặc storage có chậm không? |
| Network metrics | Có retransmission, timeout hoặc connection reset không? |
| Deployment history | Phiên bản/config nào thay đổi trước khi sự cố xuất hiện? |

Khi đối chiếu, dùng cùng khoảng thời gian, service/instance và trace ID nếu có. Metric tổng hợp không gắn trace ID có thể chứng minh một xu hướng ở cùng thời điểm nhưng không chứng minh một request cụ thể gây ra xu hướng đó.

Nếu log không có trace ID, có thể đối chiếu timestamp và request/job ID, nhưng phải ghi rõ mức độ chắc chắn thấp hơn. Tránh coi hai log cùng giây là cùng một request khi hệ thống có lưu lượng cao.

## 14. Giới hạn do sampling, processor và retention

Trace đang xem có thể là dữ liệu không đầy đủ. Cần xác định các giới hạn trước khi dùng nó để kết luận:

- Head sampling có thể loại toàn bộ trace trước khi gửi.
- Tail sampling có thể loại trace hoặc quyết định trước khi span đến muộn.
- Filter processor có thể bỏ một số span hoặc thuộc tính.
- Exporter có thể thất bại hoặc gửi vào backend khác.
- Storage retention có thể đã xóa trace cũ.
- Query Service có thể đọc một backend/tenant khác với nơi ingest ghi.

Một trace được tìm thấy không có nghĩa tất cả span đã được giữ. Nếu trace có các nhánh thiếu, hãy ghi rõ “không quan sát thấy span X” thay vì “X không xảy ra”.

Khi dùng tail sampling, các span của cùng trace cần được định tuyến đến cùng tail-sampling instance. Nếu chúng bị chia giữa nhiều replica, mỗi processor có thể chỉ thấy một phần trace và quyết định dựa trên dữ liệu không đầy đủ. Đây là giới hạn kiến trúc cần xem xét khi phân tích các trace thiếu span.

## 15. Những lỗi suy luận thường gặp

| Suy luận vội | Vì sao chưa đủ căn cứ | Cách diễn đạt và kiểm tra tốt hơn |
|---|---|---|
| Span dài nên service đó quá tải CPU | Duration bao gồm cả chờ và I/O | “Span dài 1,8 s”; kiểm tra CPU, queue, network và child spans |
| Không có span database nên không truy cập DB | Instrumentation, sampling hoặc export có thể thiếu | Kiểm tra log query, DB metrics và instrumentation |
| HTTP 500 nghĩa database hỏng | Status chỉ cho biết response lỗi | Đọc exception, downstream span và database logs |
| Span con bắt đầu trước parent nên trace sai | Có thể clock skew giữa host | Kiểm tra đồng bộ thời gian và trace context |
| Hai lỗi cùng lúc có quan hệ nhân quả | Tương quan thời gian chưa chứng minh causal link | Dùng trace ID, message ID và bằng chứng từ code/log |
| Trace có sampled flag nên chắc chắn đã lưu | Flag không xác nhận export, collector hay storage thành công | Kiểm tra receiver, exporter và Query API |
| Trace ID có trong log nên Jaeger phải tìm thấy | SDK có thể không export hoặc trace đã hết retention | Kiểm tra sampling, pipeline, storage và retention |
| Span ERROR sâu nhất là root cause | Có thể là lỗi được truyền từ upstream | Tìm lỗi đầu tiên theo thời gian và đối chiếu dependency |

## 16. Quy trình phân tích trace có căn cứ

Thực hiện theo trình tự sau khi nhận một trace liên quan đến sự cố:

1. **Xác định phạm vi.** Ghi trace ID, môi trường, service, thời gian UTC, operation và phiên bản ứng dụng.
2. **Xác nhận dữ liệu.** Kiểm tra trace có đủ span dự kiến hay có dấu hiệu sampling/filter/export/retention.
3. **Mô tả quan sát.** Ghi duration, status, events, attributes, parent-child và links mà không gán nguyên nhân.
4. **Khoanh vùng đoạn bất thường.** Xác định span có duration/error đáng chú ý và phần thời gian chưa được giải thích.
5. **Đặt nhiều giả thuyết.** Liệt kê ít nhất các nguyên nhân hợp lý khác nhau thay vì chỉ chọn nguyên nhân đầu tiên nghĩ đến.
6. **Chọn phép kiểm tra phân biệt.** Tìm log, metric, dependency telemetry hoặc một lần tái hiện có thể loại trừ một số giả thuyết.
7. **Đối chiếu bằng nguồn độc lập.** Kiểm tra cùng request/instance/time window để tránh dựa trên một trace duy nhất.
8. **Cập nhật kết luận.** Ghi giả thuyết nào được xác nhận, bị bác bỏ hoặc vẫn chưa xác định.
9. **Lưu bằng chứng.** Ghi trace ID, span ID, query, timestamp và nguồn log/metric cần thiết để người khác tái kiểm tra.

Nếu không có đủ dữ liệu, kết luận đúng là “chưa đủ bằng chứng”. Sau đó nêu cụ thể instrumentation, log, metric hoặc context propagation nào cần bổ sung để lần điều tra sau có thể phân biệt các nguyên nhân.

## 17. Thực hành: phân tích một trace chậm trong Jaeger

Giả sử một khách hàng báo thao tác xem đơn hàng mất gần ba giây. Thực hiện:

1. Chọn service và operation phù hợp trong Jaeger Search.
2. Chọn time range bao phủ request và mở trace có duration tương ứng.
3. Ghi trace ID, root span, service/version và timestamp.
4. Mở timeline; ghi duration của root span và từng child span lớn.
5. Kiểm tra các span chạy song song để không cộng duration chồng lấp.
6. Mở span chậm nhất; ghi status, events, attributes và exception nếu có.
7. Đối chiếu span client với server span ở service nhận request.
8. Ghi lại những khoảng thời gian chưa được giải thích bằng span con.
9. Đặt các giả thuyết riêng cho CPU, queue, network, database hoặc dependency.
10. Tìm log và metric tương ứng với trace ID, instance và time window.
11. Chọn một phép kiểm tra có thể phân biệt các giả thuyết, chẳng hạn queue depth hoặc connection pool pending.
12. Cập nhật kết luận theo bằng chứng mới và ghi rõ phần còn chưa xác định.

Không bắt đầu bằng việc thay đổi timeout hoặc tăng tài nguyên. Trước tiên cần xác định thời gian đang bị tiêu thụ ở đâu và bằng chứng nào hỗ trợ nguyên nhân đó. Thay đổi cấu hình khi chưa hiểu cơ chế có thể làm triệu chứng biến mất tạm thời nhưng không giải quyết được vấn đề gốc.

## 18. Cách viết kết luận sự cố từ trace

Một kết luận tốt nên phân biệt ba phần:

**Bằng chứng:** “Trace ID X có root span 2,8 giây. Span gọi payment-service kéo dài 2,2 giây. Server span payment-service kéo dài 2,0 giây và có status ERROR. Database child span kéo dài 0,25 giây.”

**Giả thuyết:** “Phần thời gian chưa giải thích có thể nằm trong xử lý nội bộ hoặc một dependency chưa được instrument của payment-service.”

**Bước xác minh tiếp theo:** “Đối chiếu thread pool/queue metrics và log payment-service cùng trace ID; kiểm tra outbound call chưa có span.”

Tránh viết “database gây ra latency” nếu trace chỉ cho thấy database span 0,25 giây. Cũng tránh viết “network bị lỗi” chỉ vì client span dài hơn server span. Kết luận cần khớp chính xác với dữ liệu đã quan sát.

## 19. Nguyên tắc cần nhớ

- Trace ghi lại các span và context mà instrumentation gửi đến backend; nó không phải bản ghi đầy đủ mọi hoạt động của hệ thống.
- Duration, status, events, attributes và quan hệ span là bằng chứng quan sát; nguyên nhân gốc thường cần log, metric hoặc phép kiểm tra bổ sung.
- Parent-child và span link thể hiện quan hệ context được ghi, không tự chứng minh mọi quan hệ nhân quả nghiệp vụ.
- Span thiếu không chứng minh thao tác không xảy ra; sampling, filter, export, propagation và retention đều có thể làm dữ liệu vắng mặt.
- Span dài không tự chứng minh CPU, database hoặc network là nguyên nhân.
- HTTP response code, span status và exception event là các dữ kiện liên quan nhưng không đồng nghĩa.
- Timeline có thể bị ảnh hưởng bởi span chồng lấp, khoảng trống instrumentation và clock skew.
- Dùng trace ID/span ID để đối chiếu log và các nguồn telemetry khác; ghi rõ khi chỉ có tương quan thời gian.
- Phân biệt rõ điều đã xác nhận, giả thuyết đang kiểm tra và điều chưa biết.

Phân tích trace có căn cứ bắt đầu bằng việc mô tả đúng dữ liệu trước khi giải thích nó. Hãy ghi nhận span nào chậm hoặc lỗi, quan hệ nào được instrumentation thể hiện và dữ liệu nào còn thiếu; sau đó xây dựng giả thuyết có thể kiểm chứng bằng log, metric hoặc tái hiện. Cách làm này giúp Jaeger v2 trở thành công cụ điều tra đáng tin cậy, đồng thời tránh biến một dấu hiệu trong timeline thành kết luận nguyên nhân khi chưa đủ bằng chứng.
