# Trace không hoàn chỉnh, span mồ côi và dữ liệu đến muộn

Một trace trong Jaeger được ghép từ các span do nhiều thành phần tạo ra và gửi về backend. Trong hệ thống phân tán, các span có thể đi qua nhiều tiến trình, mạng, hàng đợi, collector và storage độc lập. Vì vậy, việc mở một trace và chỉ thấy một phần thao tác không nhất thiết có nghĩa là ứng dụng chưa thực hiện các thao tác còn lại. Span có thể chưa được tạo, context có thể không được truyền, sampling hoặc processor có thể loại dữ liệu, exporter có thể chưa gửi xong, hay storage chưa kịp nhận và lập chỉ mục.

Jaeger v2 tiếp nhận và xử lý trace trên nền OpenTelemetry Collector. Các receiver, processor và exporter tạo thành pipeline; Jaeger Storage Extension ghi span vào backend, còn Jaeger Query Extension đọc dữ liệu để phục vụ API và Jaeger UI. Việc hiểu trace thiếu, span mồ côi và dữ liệu đến muộn vì thế cần nhìn xuyên suốt từ OpenTelemetry SDK đến storage và query, thay vì chỉ kiểm tra giao diện.

Bài này tập trung vào ba hiện tượng có liên quan nhưng khác nhau:

- **Trace không hoàn chỉnh**: trace được truy vấn chỉ chứa một phần span mà người vận hành kỳ vọng.
- **Span mồ côi (orphan span)**: span con tham chiếu một parent span không có trong tập span đang truy vấn.
- **Dữ liệu đến muộn (late-arriving data)**: span được ghi nhận sau thời điểm thao tác thực tế xảy ra hoặc sau khi người vận hành đã truy vấn trace.

Ba hiện tượng có thể xuất hiện đồng thời. Một span con đến muộn có thể tạm thời trông như span mồ côi; nếu parent không bao giờ đến, trace vẫn không hoàn chỉnh.

## Nhận biết trace không hoàn chỉnh và span mồ côi

Một trace thường bắt đầu bằng root span. Các span được tạo bởi những lời gọi tiếp theo có thể mang cùng trace ID và parent span ID trỏ về thao tác gọi chúng. Với luồng đơn giản, cấu trúc thường trông như sau:

~~~text
Trace ID: T
root: api-gateway
  |
  +-- order-service
        |
        +-- inventory-service
        |
        +-- payment-service
~~~

Nếu **payment-service** xuất hiện nhưng **order-service** không có trong kết quả, span thanh toán có thể là orphan span: trường parent span ID của nó trỏ đến một span không có trong tập dữ liệu hiện tại. Nếu root span không xuất hiện, các span còn lại có thể được hiển thị như một hoặc nhiều nhóm rời rạc.

Không phải span nào không có parent cũng là orphan. Một root span hợp lệ có parent span ID rỗng theo thiết kế. Cần phân biệt:

| Trạng thái quan sát | Ý nghĩa |
| --- | --- |
| Root span không có parent | Điểm bắt đầu hợp lệ của một trace hoặc một trace mới được tạo tại ranh giới tin cậy. |
| Span con có parent ID nhưng không tìm thấy parent | Span mồ côi trong tập dữ liệu đang xem; parent có thể bị mất, bị lọc, chưa đến hoặc nằm ngoài kết quả truy vấn. |
| Có nhiều nhóm span cùng trace ID | Trace có thể thiếu span nối các nhóm, hoặc luồng xử lý chủ động dùng span link và quan hệ bất đồng bộ. |
| Không có span của một dịch vụ | SDK có thể chưa tạo span, sampler có thể loại trace, propagation có thể tạo trace ID khác, hoặc dữ liệu chưa tới backend. |
| Có trace nhưng thiếu một số nhánh | Một phần dịch vụ hoặc pipeline đã gửi dữ liệu, trong khi nhánh khác gặp lỗi, bị sampling/filter hoặc đến muộn. |

Orphan span là mô tả trạng thái của dữ liệu đang quan sát, không phải kết luận rằng span đó sai. Parent có thể đang nằm trong một collector queue, đang chờ Kafka consumer, chưa được flush từ SDK hoặc đã bị loại theo chính sách. Nếu cùng một trace ID có nhiều span không có parent, hãy xem đó là cấu trúc rời rạc cần điều tra: context có thể đã bị đứt, root span có thể chưa được gửi, hoặc các luồng độc lập đã vô tình dùng chung trace ID.

### Trace ID, span ID và parent span ID

Mỗi span có trace ID để xác định trace chung, span ID để nhận diện chính span đó và parent span ID để biểu diễn quan hệ cha-con. Trace ID giống nhau chưa đủ chứng minh quan hệ cha-con được bảo toàn: parent ID phải trỏ đúng span cha. Nếu một service tạo trace mới do không trích xuất context đầu vào, dữ liệu của service đó có thể xuất hiện dưới một trace ID khác.

Với HTTP, W3C Trace Context thường truyền context bằng header **traceparent**. Ví dụ:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Giá trị này gồm phiên bản, trace ID, parent span ID và trace flags. Dịch vụ nhận cần trích xuất context từ header rồi tạo span mới trong context đó. Nếu middleware, ingress, proxy hoặc mã ứng dụng xóa header, đổi header không đúng cách hay tạo root span mới, chuỗi quan hệ có thể bị đứt. **tracestate** có thể mang thông tin vendor bổ sung; nó không thay thế trace ID và parent span ID.

Với message broker, trace context phải được inject vào metadata của message khi producer gửi và được extract ở consumer. Nếu worker xử lý message mà không extract context, worker có thể bắt đầu trace độc lập. Với một consumer gom nhiều message từ nhiều trace, một span không thể có nhiều parent span ID; dùng span link để liên kết span xử lý với context của các message nguồn.

## Vì sao trace bị thiếu span

Nên phân loại nguyên nhân theo từng chặng dữ liệu. Việc này giúp xác định span chưa từng được tạo, bị loại có chủ ý, bị mất trên đường truyền hay chỉ chưa hiển thị tại thời điểm truy vấn.

### Instrumentation và vòng đời SDK

Ứng dụng có thể không tạo span vì thư viện chưa được instrument, middleware không chạy, nhánh code không được bọc bằng span, hoặc SDK chưa được khởi tạo đúng. Một số lỗi thường gặp:

- Chỉ instrument inbound HTTP nhưng không instrument outbound HTTP/RPC, truy vấn database hoặc consumer của message.
- Tạo span thủ công nhưng không đặt đúng context cha hoặc không kết thúc span.
- Dùng sampler ở SDK khiến trace không được ghi; các span bị loại ở head sampling sẽ không xuất hiện ở collector.
- Tiến trình thoát trước khi **BatchSpanProcessor** flush hàng đợi; ứng dụng không gọi shutdown/flush đúng lúc.
- Cấu hình exporter sai endpoint, protocol, TLS, xác thực hoặc timeout.

Nếu một service hoàn toàn không có span, hãy kiểm tra SDK và sampling ở service đó trước. Nếu service có span nhưng parent bị thiếu, cần kiểm tra cả context propagation và đường truyền dữ liệu của parent.

### Context propagation bị đứt

Propagation bị đứt là nguyên nhân phổ biến tạo ra trace tách rời hoặc span mồ côi. Kiểm tra các ranh giới giữa:

- Ingress, API gateway và service mesh.
- HTTP client/server hoặc RPC interceptor.
- Producer, broker, consumer và worker.
- Scheduler, background job và tiến trình xử lý định kỳ.
- Các ngôn ngữ hoặc framework sử dụng thư viện propagation khác nhau.

Ở mỗi ranh giới, xác nhận trace ID và parent span ID trước khi gửi, metadata thực sự đi qua transport, và context được extract ở đầu nhận. Với hệ thống đa ngôn ngữ, cần kiểm tra propagator mà SDK sử dụng; một bên dùng W3C Trace Context trong khi bên kia chỉ đọc định dạng khác có thể làm đứt trace.

Không nên tự tạo header **traceparent** từ trace ID ngẫu nhiên. Hãy dùng API inject/extract của OpenTelemetry để bảo đảm trace ID, span ID và flags nhất quán. Baggage là dữ liệu ngữ cảnh bổ sung; không dùng baggage thay cho trace context.

### Sampling và processor lọc dữ liệu

Head-based sampling quyết định giữ trace ngay khi bắt đầu. Khi SDK từ chối trace, các span tiếp theo thường không được xuất đến collector. Vì thế, tail sampling ở collector không thể phục hồi trace đã bị head sampler loại trước đó.

Tail-based sampling chờ các span đến trong một khoảng thời gian cấu hình rồi mới quyết định giữ hay loại trace. Nếu một span đến sau khi processor đã đưa ra quyết định, nó có thể không được xử lý cùng trace ban đầu. Khi triển khai phân tán, phải định tuyến các span cùng trace ID đến cùng một tail-sampling instance hoặc nhóm xử lý có cơ chế giữ trạng thái nhất quán. Nếu phân tán span ngẫu nhiên qua nhiều collector, mỗi collector có thể chỉ thấy một phần trace và ra quyết định sai.

Các processor **filter** hoặc processor tùy biến có khả năng loại span cũng có thể làm trace không đầy đủ nếu điều kiện lọc áp dụng cho một số span. Cần xem cấu hình theo thứ tự pipeline, điều kiện match, log và số liệu telemetry của collector. Bộ lọc theo tên service hoặc attribute có thể loại một nhánh trong khi vẫn giữ các nhánh khác; processor attributes thông thường chỉ sửa thuộc tính và không tự loại span.

### Lỗi truyền tải và collector

Span có thể bị mất giữa SDK và Jaeger vì DNS, network policy, service endpoint, TLS, xác thực, timeout hoặc collector quá tải. Các tín hiệu cần kiểm tra gồm:

- Ứng dụng ghi lỗi OTLP export, timeout hoặc retry.
- Collector từ chối request do giới hạn bộ nhớ, dữ liệu không hợp lệ hoặc lỗi receiver.
- Hàng đợi exporter đầy, retry tăng hoặc exporter không kết nối được đến storage.
- Pod bị restart hoặc OOM trước khi hàng đợi trong bộ nhớ được xử lý.
- Kafka consumer bị lag, partition không được phân phối đúng hoặc consumer liên tục lỗi khi ghi storage.

**memory_limiter** có thể từ chối dữ liệu khi collector gần cạn bộ nhớ. Đây là cơ chế bảo vệ tiến trình; nó không tự lưu lại span đã từ chối. Hàng đợi exporter trong bộ nhớ cũng có thể mất nội dung khi tiến trình restart. Nếu cần chịu lỗi restart, cần thiết kế queue bền vững và cơ chế retry phù hợp, đồng thời kiểm tra hành vi xác nhận dữ liệu của từng thành phần.

### Storage và truy vấn

Span đã tới Jaeger collector vẫn có thể không xuất hiện trong kết quả vì exporter ghi storage lỗi, backend đạt giới hạn, index chưa cập nhật hoặc query extension đang đọc một backend khác. Cũng cần kiểm tra:

- Collector và query extension có tham chiếu cùng cấu hình storage hay không.
- Backend có đủ dung lượng, shard/index hoạt động bình thường và không từ chối ghi hay không.
- Retention hoặc thao tác xóa dữ liệu có loại span trước khi truy vấn không.
- Search time range, service, operation và tag filter có loại trace khỏi kết quả không.
- Với storage phân tán, thời gian refresh index hoặc độ trễ truy vấn có khiến dữ liệu mới chưa được tìm thấy không.

Jaeger truy vấn những span mà storage hiện có. Backend không thể tự suy ra nội dung của span chưa bao giờ được ghi. Khi cần xác minh một trace cụ thể, tìm bằng trace ID và mở rộng khoảng thời gian để loại trừ sai lệch do bộ lọc tìm kiếm.

## Dữ liệu đến muộn: thời điểm xảy ra và thời điểm được ghi nhận

Để chẩn đoán late-arriving data, cần tách hai khái niệm:

- **Thời gian sự kiện (event time)**: thời điểm bắt đầu và kết thúc span theo đồng hồ của tiến trình tạo span.
- **Thời gian tiếp nhận (ingest/arrival time)**: thời điểm collector hoặc storage nhận span.

Span có thể mô tả thao tác xảy ra lúc 10:00:00 nhưng chỉ được storage nhận lúc 10:00:08 do SDK batch, retry mạng, queue, Kafka lag hoặc backend ghi chậm. Thời gian bắt đầu/kết thúc của span vẫn mô tả thời điểm sự kiện; độ trễ truyền tải không tự động biến thành thời lượng thực thi của span.

Ví dụ:

~~~text
10:00:00.000  payment-service thực hiện thao tác charge
10:00:00.180  span kết thúc trong ứng dụng
10:00:00.200  SDK đưa span vào batch queue
10:00:05.000  exporter retry sau lỗi kết nối
10:00:08.000  Jaeger collector nhận span
10:00:09.000  storage/query có thể truy vấn được span
~~~

Nếu người vận hành truy vấn trace lúc 10:00:03, span thanh toán chưa xuất hiện. Truy vấn lại sau khi pipeline xử lý xong có thể thấy span. Điều đó không có nghĩa thao tác thanh toán chạy thêm tám giây; nó có nghĩa telemetry được chuyển đến backend chậm hơn thời điểm thao tác xảy ra.

### Các nguồn tạo độ trễ

1. **Batching trong SDK**: **BatchSpanProcessor** đợi đủ batch hoặc đến chu kỳ export trước khi gửi. Cấu hình batch delay lớn làm tăng độ trễ hiển thị.
2. **Retry từ SDK/exporter**: lỗi mạng, timeout, server bận hoặc phản hồi tạm thời khiến exporter gửi lại sau một khoảng backoff.
3. **Collector queue**: collector nhận nhanh hơn khả năng exporter ghi; hàng đợi tăng làm span chờ lâu hơn.
4. **Kafka**: consumer lag, rebalance, partition nóng hoặc storage chậm khiến span chờ trong topic.
5. **Storage/index**: backend nhận dữ liệu nhưng index hoặc cơ chế truy vấn chưa sẵn sàng để trả kết quả ngay.
6. **Tail sampling**: processor giữ span trong bộ nhớ đến khi hết **decision_wait** hoặc đủ điều kiện ra quyết định; do đó span được xuất muộn hơn.
7. **Tác vụ bất đồng bộ**: worker có thể bắt đầu hoặc kết thúc lâu sau request gốc. Đây là độ trễ nghiệp vụ thực tế, khác với độ trễ vận chuyển telemetry.

### Phân biệt dữ liệu đến muộn với clock skew

Late arrival là chênh lệch giữa event time và thời gian tiếp nhận. Clock skew là chênh lệch đồng hồ giữa các máy tạo span. Hai vấn đề có thể xuất hiện cùng lúc nhưng cần cách xử lý khác nhau.

Nếu worker gửi span sau vài giây nhưng timestamp của span phản ánh đúng thời điểm xử lý, đó là late arrival. Nếu đồng hồ worker chạy nhanh hơn gateway, span con có thể có timestamp bắt đầu trước span cha dù nó thực sự được thực hiện sau. Khi đó, thứ tự hiển thị và phép tính thời lượng liên quan có thể khó hiểu. Hãy đồng bộ đồng hồ node/container bằng NTP hoặc dịch vụ đồng bộ thời gian của hạ tầng, rồi so sánh timestamp với log có timestamp đáng tin cậy. Cơ chế hiệu chỉnh clock skew khi hiển thị không thay thế việc đồng bộ đồng hồ gốc.

### Tác động của khoảng thời gian tìm kiếm

Jaeger UI cho phép tìm trace theo khoảng thời gian, service, operation và điều kiện khác. Nếu span đến muộn nhưng timestamp sự kiện nằm ngoài khoảng thời gian tìm kiếm, truy vấn theo khoảng thời gian hẹp có thể không trả trace như mong đợi. Khi điều tra, hãy mở rộng time range và thử truy vấn trực tiếp bằng trace ID nếu đã biết ID. Kiểm tra retention và index của backend nếu trace vẫn không xuất hiện sau khi pipeline đã xử lý xong.

## Jaeger v2 nhìn thấy và xử lý dữ liệu như thế nào

Jaeger v2 dùng OpenTelemetry Collector để tiếp nhận và chạy pipeline. Một đường đi điển hình là:

~~~mermaid
flowchart LR
    A["OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Processor: memory limit, filter, tail sampling, batch"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Jaeger trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / API"]
    C -. "Pipeline trung gian tùy chọn" .-> H[("Kafka")]
    H --> I["Ingester"]
    I --> E
~~~

Mỗi chặng có thể tạo ra một kiểu thiếu dữ liệu khác nhau:

| Chặng | Rủi ro | Bằng chứng nên thu thập |
| --- | --- | --- |
| SDK | Không tạo span, sampler loại trace, batch chưa flush | Cấu hình instrumentation, sampler, lỗi exporter, shutdown/flush |
| OTLP receiver | Sai endpoint/protocol, lỗi mạng hoặc receiver từ chối | Log ứng dụng, log collector, phản hồi OTLP và số liệu receiver |
| Processor | Filter loại span, tail sampling ra quyết định trước khi span đến | Cấu hình processor, thứ tự pipeline, log và số liệu drop/sampling |
| Exporter/queue | Queue đầy, retry, exporter lỗi hoặc queue mất khi restart | Queue utilization, retry, send failure, log exporter |
| Kafka/ingester | Consumer lag, lỗi ghi, rebalance hoặc xử lý bản ghi lỗi | Consumer lag, offset, log consumer, trạng thái partition |
| Storage/query | Ghi lỗi, index trễ, retention hoặc query sai backend | Log storage, dung lượng, index health, query config và time range |

Trong Jaeger, Query Extension đọc các span đã được lưu trong backend. Trace được hình thành từ các span có cùng trace ID; việc query không phải là một giao thức xác nhận rằng mọi dịch vụ đã gửi xong. Do đó, một kết quả truy vấn có thể chỉ là ảnh chụp của dữ liệu hiện có tại thời điểm đó. Nếu span đến sau, hãy truy vấn lại để xem dữ liệu đã được bổ sung hay chưa.

Jaeger UI có thể thể hiện quan hệ cha-con dựa trên trace ID và span ID. Nếu parent span không có trong kết quả, span con có thể trông như một nhánh rời. Jaeger không thể tạo lại nội dung hoặc thời lượng của parent bị thiếu. Khi trace có span link, hãy xem phần link/context của span để hiểu quan hệ bất đồng bộ thay vì mong đợi mọi quan hệ đều là một cây cha-con duy nhất.

## Quy trình điều tra trace thiếu hoặc đến muộn

Hãy bắt đầu từ một trace ID cụ thể để các kiểm tra ở từng chặng có thể đối chiếu được.

### Bước 1: Xác định span nào được kỳ vọng

Vẽ luồng nghiệp vụ và liệt kê span dự kiến: root request, lời gọi dịch vụ, database, producer, consumer và worker. Ghi lại service name, operation, trace ID và parent span ID dự kiến. Xác định span bị thiếu là root, parent trung gian hay một nhánh độc lập.

Không kết luận trace bị mất chỉ vì một service không xuất hiện trong đồ thị dependency. Có thể service đó không được instrument, không thuộc request này, hoặc bị sampling/filter.

### Bước 2: Kiểm tra context ở ranh giới dịch vụ

Kiểm tra **traceparent** ở request đi vào và đi ra của gateway/service. Với message, kiểm tra metadata được ghi vào message khi publish và được đọc khi consume. So sánh trace ID và span ID ở cả hai phía:

- Trace ID thay đổi bất ngờ thường gợi ý context không được extract hoặc một root trace mới đã được tạo.
- Trace ID giống nhau nhưng parent span ID không trỏ đến span dự kiến có thể gợi ý context cũ, context bị ghi đè hoặc parent span không được gửi.
- Trace ID và parent span ID đúng nhưng span cha chưa thấy trong Jaeger có thể là dữ liệu đến muộn hoặc bị mất ở pipeline/storage.

### Bước 3: Kiểm tra SDK và sampling

Xác nhận instrumentation thực sự tạo span và đặt **service.name** đúng. Kiểm tra sampler tại SDK, remote sampling nếu có, và tail-sampling processor ở collector. Nếu đang dùng tail sampling, kiểm tra **decision_wait**, giới hạn số trace giữ trong bộ nhớ, tốc độ span mới và cơ chế định tuyến theo trace ID.

Trong môi trường thử nghiệm, có thể tăng sampling có kiểm soát hoặc dùng debug exporter để xác nhận span được SDK tạo và gửi. Không nên thay đổi sampling production trên diện rộng chỉ để kiểm tra một trace.

### Bước 4: Kiểm tra collector và transport

Đối chiếu log ứng dụng và collector quanh thời điểm span được tạo. Kiểm tra DNS, endpoint, port, TLS, xác thực, network policy và phản hồi OTLP. Xem các chỉ số nội bộ của collector để phát hiện dữ liệu được nhận, bị từ chối, bị drop, queue tăng hoặc exporter retry. Tên metric cụ thể có thể khác theo phiên bản và thành phần collector; hãy dùng telemetry được bật trong bản triển khai thực tế.

Nếu collector nhận được trace nhưng exporter lỗi, tập trung vào queue, trạng thái storage và quyền ghi. Nếu dùng Kafka, kiểm tra consumer lag, offset, lỗi partition và tiến độ ingester.

### Bước 5: Truy vấn lại và xác minh storage

Tìm theo trace ID trực tiếp nếu có. Mở rộng khoảng thời gian, bỏ bớt tag filter và xác nhận query extension đọc đúng storage mà exporter ghi. Kiểm tra log backend, index health, retention và độ trễ refresh. Chạy lại truy vấn sau khi queue/consumer đã xử lý hết để xác định span chỉ đến muộn hay đã mất.

### Bước 6: Đánh giá tính đầy đủ

Sau khi pipeline ổn định, đối chiếu các span hiện có với luồng nghiệp vụ dự kiến. Kiểm tra root span, parent span ID, span link, timestamp bắt đầu/kết thúc và service name. Nếu span vẫn thiếu, xác định chặng cuối cùng có bằng chứng span tồn tại và chặng đầu tiên không còn thấy span. Ranh giới đó thu hẹp phạm vi nguyên nhân cần xử lý.

## Ví dụ: worker tạo orphan span sau khi xử lý message

Giả sử **order-service** tạo đơn hàng và gửi message **order.created** đến Kafka. **notification-worker** nhận message rồi gửi email. Producer tạo span **publish order.created** với trace ID **T**, sau đó inject context vào message metadata. Consumer cần extract metadata đó và tạo span xử lý trong context liên quan.

~~~text
Trường hợp đúng:
Trace T
  order-service: create-order
    |
    +-- kafka: publish order.created
          |
          +-- notification-worker: process order.created
                |
                +-- email-provider: send

Trường hợp propagation bị đứt:
Trace T                         Trace U
  order-service                   notification-worker
    |                               |
    +-- kafka: publish              +-- process order.created
                                      |
                                      +-- email-provider: send
~~~

Ở trường hợp thứ hai, worker không extract context nên tạo trace U. Người vận hành tìm trace T sẽ không thấy hoạt động gửi email. Cần sửa producer/consumer instrumentation để inject/extract W3C context trong message metadata. Nếu worker gom nhiều message từ các trace khác nhau, span xử lý có thể tạo trace theo chính sách nghiệp vụ và liên kết các message nguồn bằng span links.

Một tình huống khác là worker đã extract đúng context và tạo span con, nhưng producer span chưa xuất hiện vì SDK chưa flush hoặc collector đang retry. Khi đó worker span có thể tạm thời hiển thị như orphan. Sau khi producer span được ghi, truy vấn lại trace có thể thấy quan hệ đầy đủ.

## Giảm nguy cơ mất span và xử lý late data

- Instrument các ranh giới quan trọng: inbound/outbound request, database, producer, consumer và background worker.
- Dùng OpenTelemetry API inject/extract context thay vì tự ghép header hoặc message metadata.
- Chuẩn hóa **service.name** và operation name để dễ tìm kiếm, nhưng không dùng giá trị cardinality cao như user ID hoặc URL đầy đủ làm nhãn phổ biến.
- Cấu hình SDK batch processor và exporter phù hợp với tải; gọi flush/shutdown khi tiến trình kết thúc có kiểm soát.
- Theo dõi collector queue, memory limiter, retry, exporter failures và tốc độ nhận/ghi để phát hiện nghẽn trước khi queue đầy.
- Chọn retry/backoff, queue và storage durability theo mức độ mất dữ liệu chấp nhận được. Queue trong bộ nhớ không bảo vệ được dữ liệu qua restart; queue bền vững cần được cấu hình và vận hành đúng.
- Với Kafka, theo dõi consumer lag, offset và lỗi ghi; bảo đảm ingester có thể tiếp tục xử lý sau restart và không âm thầm bỏ qua bản ghi lỗi.
- Nếu dùng tail sampling, cấp đủ bộ nhớ và **decision_wait** cho độ trễ thực tế của các span; định tuyến cùng trace ID đến cùng nơi ra quyết định.
- Đồng bộ đồng hồ giữa node và container; phân biệt độ trễ xử lý nghiệp vụ với độ trễ chuyển telemetry.
- Chọn time range rộng hơn khi điều tra trace đến muộn; giữ retention đủ lâu để truy vấn lại sau sự cố.
- Bảo vệ trace khỏi việc chứa token, mật khẩu, payload hoặc dữ liệu cá nhân không cần thiết; dữ liệu nhạy cảm có thể làm tăng rủi ro khi lưu và chia sẻ trace.

Không có cấu hình duy nhất bảo đảm trace luôn đầy đủ. Mục tiêu thực tế là tạo span đúng, truyền context nhất quán, biết dữ liệu bị loại ở đâu, phát hiện queue và storage nghẽn, rồi có đủ log/metric để xác định span đã dừng ở chặng nào.

## Checklist vận hành

| Câu hỏi | Kết quả cần xác nhận |
| --- | --- |
| SDK có tạo span và kết thúc span không? | Có span hợp lệ với trace ID, span ID và timestamp. |
| Context có đi qua mọi ranh giới không? | Trace ID và parent context được inject/extract đúng. |
| Sampling/filter có chủ động loại span không? | Chính sách và số liệu drop/sampling giải thích được phần thiếu. |
| Collector có nhận và export thành công không? | Không có receiver refusal, queue đầy hoặc exporter error chưa xử lý. |
| Kafka/ingester có bắt kịp không? | Consumer lag và lỗi ghi ở mức kiểm soát được. |
| Storage có lưu và query đọc đúng backend không? | Không có lỗi ghi, retention còn hiệu lực và query trả dữ liệu sau ingest. |
| Timestamp có phản ánh đúng thứ tự sự kiện không? | Đồng hồ đồng bộ và time range bao phủ thời gian span. |
| Trace đã đủ theo luồng nghiệp vụ chưa? | Root, parent-child và span links khớp với thiết kế instrumentation. |

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
