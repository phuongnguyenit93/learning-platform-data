# Trạng thái span, sự kiện và thông tin ngoại lệ

Trong Jaeger v2, mỗi span mô tả một đơn vị công việc trong một trace phân tán. Ngoài tên thao tác và thời gian bắt đầu/kết thúc, span còn mang trạng thái thực thi, các sự kiện xảy ra trong lúc xử lý và những thuộc tính giải thích nguyên nhân lỗi. Ba loại dữ liệu này trả lời ba câu hỏi khác nhau: thao tác kết thúc ra sao, điều gì đã xảy ra tại một thời điểm, và ngoại lệ nào đã khiến thao tác thất bại.

Jaeger v2 tiếp nhận dữ liệu truy vết theo mô hình OpenTelemetry. Ứng dụng dùng OpenTelemetry API/SDK để tạo span, gắn status và event, sau đó xuất trace qua OTLP. Jaeger nhận, xử lý, lưu trữ và cung cấp giao diện truy vấn dữ liệu đó. Vì vậy, Jaeger không tự suy ra mọi lỗi từ log ứng dụng: chất lượng thông tin status và exception phụ thuộc trước hết vào cách ứng dụng được instrument, rồi mới đến cấu hình pipeline và lưu trữ của Jaeger.

## 1. Đọc các thành phần của một span

Một span thường có các thành phần sau:

- **Resource** mô tả thực thể phát telemetry, thường gồm **service.name**, môi trường triển khai và định danh instance.
- **Span context** gồm **trace_id**, **span_id** và thông tin liên hệ với span cha. Các ID này nối những thao tác thuộc cùng một trace.
- **Tên và loại span** mô tả thao tác, chẳng hạn **POST /orders**, **inventory.reserve** hoặc một lời gọi cơ sở dữ liệu.
- **Thời gian** gồm thời điểm bắt đầu và kết thúc, từ đó xác định thời lượng của thao tác.
- **Attributes** là các cặp khóa/giá trị mô tả ngữ cảnh của toàn bộ thao tác, ví dụ tên hệ thống phụ thuộc, phương thức HTTP hoặc loại lỗi.
- **Events** là các mốc có dấu thời gian xảy ra bên trong span.
- **Status** biểu thị kết quả của thao tác.
- **Links** liên kết span với những span context khác khi quan hệ xử lý không thể mô tả đầy đủ bằng quan hệ cha-con.

Resource và span attributes có phạm vi khác nhau. **service.name** thường thuộc Resource vì nó nhận diện dịch vụ tạo ra nhiều span. **http.request.method** hoặc **db.system.name** thường thuộc span vì chúng mô tả một thao tác cụ thể. Status và events cũng gắn với từng span, không phải trạng thái chung của toàn bộ dịch vụ.

| Thành phần | Phạm vi | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- | --- |
| Status | Kết quả của span | Thao tác có thất bại không? | **ERROR** |
| Attribute | Ngữ cảnh của span | Thao tác đang xử lý đối tượng hay phụ thuộc nào? | **db.system.name=postgresql** |
| Event | Một thời điểm trong span | Điều gì vừa xảy ra trong lúc xử lý? | **retry.scheduled** |
| Exception event | Một ngoại lệ cụ thể | Ngoại lệ nào chưa được xử lý và làm thao tác thất bại? | **exception.type=TimeoutError** |

Jaeger v2 hiển thị dữ liệu theo thuật ngữ OpenTelemetry. Khi đọc tài liệu hoặc dữ liệu từ Jaeger v1, cần nhớ rằng **span tags** tương ứng với **span attributes**, còn **span logs** tương ứng với **span events**. Event vẫn là một phần của span; nó không phải một span độc lập và không có thời lượng riêng.

## 2. Trạng thái của span

Status là kết quả của đơn vị công việc được span đại diện. OpenTelemetry định nghĩa ba mã trạng thái:

| Mã | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| **UNSET** | Trạng thái mặc định, chưa gắn kết luận thành công hay lỗi vào span | Giữ nguyên khi thao tác kết thúc mà không có lỗi |
| **OK** | Ứng dụng hoặc người vận hành đã xác nhận thao tác hoàn tất thành công | Chỉ đặt khi có chủ đích xác nhận kết quả thành công |
| **ERROR** | Thao tác có lỗi | Đặt khi thao tác thực sự thất bại theo ngữ nghĩa của operation |

Một điểm dễ hiểu nhầm là **UNSET** không đồng nghĩa với một lỗi chưa xác định. Đây là giá trị mặc định của OpenTelemetry. Quy ước ghi nhận lỗi khuyến nghị để status ở **UNSET** nếu thao tác không có lỗi; instrumentation cũng thường không cần đặt **OK** cho mọi span thành công. Nếu nghiệp vụ cần biểu thị rõ một thao tác đã được xác nhận thành công, mã **OK** có thể được đặt bởi mã ứng dụng hoặc người vận hành.

Khi thao tác thất bại, instrumentation nên đặt status thành **ERROR** và gắn thuộc tính **error.type** để phân loại lỗi. Có thể thêm mô tả status nếu nó cung cấp thông tin hữu ích, ổn định và không chứa dữ liệu nhạy cảm. Không nên lặp lại nguyên mã lỗi hoặc **error.type** trong phần mô tả.

Status **OK** có thứ tự ưu tiên cao hơn **ERROR**, còn **ERROR** cao hơn **UNSET**. Theo API OpenTelemetry, **OK** nên được xem là trạng thái cuối: một lần đặt **OK** có thể khiến lần đặt **ERROR** về sau bị bỏ qua. Vì thế, không đặt **OK** quá sớm khi thao tác vẫn có thể thất bại ở bước tiếp theo. Nếu không có yêu cầu rõ ràng, để status mặc định và chỉ đặt **ERROR** khi có lỗi là cách instrument phù hợp với quy ước chung.

Status được đánh giá theo ý nghĩa của operation, không chỉ theo một mã giao thức riêng lẻ. Ví dụ, HTTP 404 có thể là lỗi nếu ứng dụng kỳ vọng tài nguyên phải tồn tại, nhưng có thể là kết quả bình thường khi ứng dụng chỉ đang kiểm tra sự tồn tại của tài nguyên. Hãy áp dụng semantic conventions của giao thức và ngữ cảnh nghiệp vụ thay vì đánh dấu mọi phản hồi không thuộc nhóm 2xx là lỗi.

Status cũng không tự động lan truyền giữa các span. Nếu span gọi cơ sở dữ liệu thất bại, span cha chỉ nên mang **ERROR** khi thao tác cấp cao hơn thực sự thất bại theo kết quả mà nó chịu trách nhiệm. Một dịch vụ có thể bắt lỗi của dịch vụ phụ thuộc, dùng dữ liệu dự phòng và hoàn tất yêu cầu thành công; trong trường hợp đó, span cha có thể không phải là một lỗi.

## 3. Sự kiện trong span

Event là một bản ghi có cấu trúc, gắn với một thời điểm trong vòng đời span. Theo mô hình OpenTelemetry, event gồm:

1. Tên event.
2. Dấu thời gian xảy ra event.
3. Tập attributes mô tả event; tập này có thể rỗng.

Nếu instrumentation không truyền dấu thời gian tùy chỉnh, SDK ghi thời điểm event được thêm vào span. Các event thường xuất hiện theo thứ tự được ghi nhận. Vì event không có thời lượng, hãy dùng child span cho một thao tác cần đo thời gian riêng, chẳng hạn một lời gọi RPC hoặc một truy vấn cơ sở dữ liệu.

Event phù hợp để ghi lại các mốc đáng chú ý bên trong một thao tác: lịch retry, chuyển sang cơ chế dự phòng, nhận thông điệp hoặc hoàn tất một bước nội bộ. Tên event nên ngắn, ổn định và mô tả loại sự kiện; thông tin thay đổi theo từng lần thực thi nên nằm trong attributes.

Ví dụ, một span gọi dịch vụ kho có thể ghi nhận lần retry:

~~~python
span.add_event(
    "retry.scheduled",
    {
        "retry.attempt": 2,
        "retry.delay_ms": 250,
        "dependency.name": "inventory",
    },
)
~~~

Khi xem trace trong Jaeger, event giúp đặt một mốc cụ thể lên dòng thời gian của span. Người phân tích có thể so sánh thời điểm retry với thời gian chờ dịch vụ phụ thuộc, thời điểm phát sinh exception và thời điểm span kết thúc. Cách này giúp xác định lỗi xuất hiện trước hay sau một hành động quan trọng.

Không nên biến mọi dòng log hoặc mọi vòng lặp nhỏ thành event. Event gắn với trace sẽ làm tăng kích thước dữ liệu được xuất và lưu. Với log chi tiết, tần suất cao hoặc cần tìm kiếm độc lập, hãy dùng hệ thống log tương ứng và liên kết log với trace bằng trace ID/span ID khi phù hợp. Với thao tác có thời lượng và ranh giới rõ ràng, hãy tạo child span.

## 4. Ghi nhận ngoại lệ

Trong OpenTelemetry, exception trên span được biểu diễn bằng một event có tên chính xác là **exception**. Event này thường có ba thuộc tính:

| Thuộc tính | Nội dung | Ví dụ |
| --- | --- | --- |
| **exception.type** | Kiểu ngoại lệ; ưu tiên tên kiểu đầy đủ nếu ngôn ngữ hỗ trợ | **builtins.TimeoutError** |
| **exception.message** | Thông điệp của ngoại lệ | **inventory request timed out** |
| **exception.stacktrace** | Stack trace ở định dạng tự nhiên của runtime | Chuỗi các frame trong lời gọi |

Không phải mọi exception từng xuất hiện trong mã đều cần được ghi thành exception event. Quy ước OpenTelemetry khuyến nghị ghi event này khi exception vẫn chưa được xử lý tại thời điểm span kết thúc và khiến status của span trở thành **ERROR**. Nếu exception được xử lý hoặc retry thành công, làm cho operation hoàn tất bình thường, không nên đánh dấu operation đó là lỗi chỉ vì một exception trung gian đã xảy ra. Có thể ghi một event nghiệp vụ như **retry.scheduled** nếu mốc retry có ích cho việc chẩn đoán.

Phân biệt **error.type** và **exception.type**:

- **error.type** là thuộc tính trên span dùng để phân loại lỗi của operation. Nó cũng hữu ích khi tổng hợp tỷ lệ lỗi và thời lượng theo loại lỗi.
- **exception.type** là thuộc tính trên exception event, mô tả kiểu của đối tượng exception cụ thể.
- Một operation thất bại bằng mã lỗi hoặc kết quả lỗi mà không ném exception vẫn có thể có status **ERROR** và **error.type**, nhưng không cần tạo exception event giả.
- Khi một exception chưa được xử lý gây thất bại, span thường có cả **error.type**, status **ERROR** và exception event với thông tin chi tiết.

Không nên ghi cùng một exception nhiều lần ở các lớp instrumentation lồng nhau. Hãy chọn nơi có đủ ngữ cảnh để ghi nhận một lần, rồi để exception được truyền lên theo luồng xử lý. Việc ghi lặp lại có thể làm một lỗi duy nhất trông như nhiều lỗi độc lập khi xem trace.

### Bảo vệ dữ liệu nhạy cảm

**exception.message** có thể chứa dữ liệu đầu vào, thông tin tài khoản, chuỗi kết nối hoặc nội dung truy vấn. Stack trace cũng có thể để lộ đường dẫn nội bộ, tên lớp hoặc chi tiết triển khai. Trước khi xuất telemetry, hãy:

- Tránh đưa token, mật khẩu, khóa API, cookie, dữ liệu cá nhân hoặc nội dung request đầy đủ vào message và attributes.
- Dùng mô tả đã chuẩn hóa nếu thông điệp gốc chứa dữ liệu nhạy cảm.
- Giới hạn kích thước stack trace và các thuộc tính có thể tăng kích thước trace.
- Dùng processor trong pipeline để xóa hoặc che thuộc tính nhạy cảm khi cần, đồng thời kiểm tra kết quả sau xử lý.
- Giới hạn quyền truy cập Jaeger và thời gian lưu trace theo chính sách dữ liệu của hệ thống.

## 5. Instrumentation từ ứng dụng

Ứng dụng tạo status và event bằng OpenTelemetry API/SDK. Ví dụ Python dưới đây ghi một lỗi timeout chưa được xử lý trên span gọi dịch vụ kho:

~~~python
from opentelemetry.trace import Status, StatusCode

with tracer.start_as_current_span("inventory.reserve") as span:
    try:
        reserve_inventory()
    except TimeoutError as exc:
        exception_type = (
            f"{type(exc).__module__}.{type(exc).__qualname__}"
        )
        span.set_attribute("error.type", exception_type)
        span.record_exception(exc)
        span.set_status(
            Status(StatusCode.ERROR, "Inventory reservation timed out")
        )
        raise
~~~

Trong ví dụ:

- **record_exception** tạo event **exception** và ghi thông tin ngoại lệ theo quy ước của OpenTelemetry.
- **error.type** phân loại lỗi trên chính span.
- **set_status** đánh dấu operation thất bại. Mô tả status dùng thông điệp đã kiểm soát thay vì mặc định xuất nguyên văn nội dung exception.
- **raise** truyền exception lên caller; context manager kết thúc span sau khi luồng xử lý thoát khỏi khối **with**.

Nếu lỗi được trả về dưới dạng mã hoặc kết quả thay vì exception, hãy đặt **error.type** và status **ERROR** theo ngữ nghĩa operation. Không gọi **record_exception** nếu không có exception thực tế cần ghi nhận.

Nếu exception được xử lý thành công, không đặt status **ERROR** chỉ để ghi lại việc đã từng có exception. Ví dụ, khi retry lần đầu thất bại nhưng lần sau thành công, span của operation có thể giữ **UNSET**; event **retry.scheduled** có thể ghi lần retry và độ trễ. Nếu từng lần gọi phụ thuộc cần đo thời gian riêng, tạo span con cho từng lần gọi.

## 6. Dữ liệu đi qua pipeline Jaeger v2

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Ở cấu hình mặc định, OTLP thường nhận trace qua:

- gRPC tại cổng **4317**.
- HTTP tại cổng **4318**, endpoint **/v1/traces**.

Các cổng có thể thay đổi theo cấu hình. Jaeger chỉ lưu dữ liệu truy vết; việc nhận metric hoặc log cần hệ thống telemetry tương ứng.

Luồng dữ liệu khái quát:

~~~text
Ứng dụng + OpenTelemetry SDK
        |
        | OTLP trace (span, status, attributes, events)
        v
Jaeger v2 / OTLP receiver
        |
        v
Processors (batch, memory limit, attributes, filter, sampling...)
        |
        v
Jaeger storage exporter
        |
        v
Trace storage
        |
        v
Jaeger Query API và Web UI
~~~

Status và events được tạo ở phía ứng dụng rồi đi cùng span qua OTLP. Receiver tiếp nhận dữ liệu; processor có thể gom batch, giới hạn bộ nhớ, làm giàu hoặc loại bỏ dữ liệu theo cấu hình; exporter ghi span vào storage. Query service đọc trace đã lưu để UI hiển thị. Nếu một processor được cấu hình lọc span hoặc span event, event có thể biến mất trước khi tới storage. Nếu processor sửa hoặc xóa thuộc tính, phần thông tin exception hiển thị cũng có thể khác dữ liệu ban đầu từ SDK.

Jaeger v2 UI dùng các thuật ngữ OpenTelemetry như attributes và events. Trong màn hình trace, biểu đồ Gantt thể hiện thời lượng các span; chọn một span để mở phần chi tiết, kiểm tra status, attributes và các event theo dấu thời gian. Có thể xem cùng trace dưới dạng đồ thị, flame graph, bảng thống kê hoặc JSON tùy nhu cầu phân tích.

## 7. Phân tích lỗi trong Jaeger UI

Khi điều tra một trace có lỗi, nên đi từ toàn cảnh tới span cụ thể:

1. Tìm trace theo service, operation, khoảng thời gian hoặc trace ID mà hệ thống cung cấp.
2. Mở trace và xác định span có status **ERROR**. Quan sát vị trí của span trên dòng thời gian để biết lỗi xảy ra trong nhánh xử lý nào.
3. Mở span lỗi, đọc **error.type**, mô tả status và attributes liên quan như tên dịch vụ phụ thuộc, endpoint hoặc loại thao tác.
4. Xem event **exception** tại thời điểm xảy ra lỗi. Đối chiếu message và stack trace với các event trước/sau, ví dụ **retry.scheduled** hoặc **fallback.started**.
5. Đi theo quan hệ cha-con để xác định lỗi bắt đầu ở dịch vụ nào và được truyền lên các operation phía trên ra sao. Với span links, kiểm tra cả các quan hệ liên kết nếu trace có luồng xử lý bất đồng bộ.
6. So sánh thời lượng span lỗi với các span lân cận. Một timeout thường có thể biểu hiện thành span con kéo dài gần hết thời hạn chờ, sau đó span cha mới kết thúc với lỗi.

Ví dụ, một yêu cầu **POST /checkout** gọi **inventory.reserve**, rồi thao tác này gọi dịch vụ kho. Nếu lời gọi kho timeout, span **inventory.reserve** có thể mang status **ERROR**, **error.type** là kiểu timeout và event **exception** chứa stack trace. Span **POST /checkout** chỉ nên mang **ERROR** nếu kết quả checkout thực sự thất bại; nếu ứng dụng chuyển sang nguồn tồn kho dự phòng và vẫn hoàn tất yêu cầu, status của span cha cần phản ánh kết quả thực tế đó.

Không nên kết luận nguyên nhân chỉ từ một dòng exception. Hãy kết hợp status, thời lượng, attributes, event, quan hệ span và log ứng dụng có cùng trace context. Một exception có thể là triệu chứng ở tầng gọi phía trên, trong khi span con hoặc dịch vụ phụ thuộc mới chỉ ra nơi phát sinh vấn đề đầu tiên.

## 8. Sampling và nguyên nhân thiếu status/event

Một trace không được lấy mẫu sẽ không xuất hiện đầy đủ trong Jaeger, dù ứng dụng có tạo status hoặc exception event trong bộ nhớ. Với head-based sampling, quyết định lấy mẫu được đưa ra khi span bắt đầu; status và event thường chỉ được thêm sau đó nên không thể cứu một trace đã bị loại ở đầu luồng.

Jaeger v2 hỗ trợ head-based sampling và tail-based sampling. Nếu yêu cầu vận hành là giữ lại trace có lỗi, có thể cấu hình tail sampling ở pipeline Collector với chính sách phù hợp cho trace lỗi. Tail sampling cần giữ dữ liệu của trace đủ lâu để đưa ra quyết định sau khi các span đã tới Collector; chính sách, bộ nhớ đệm và tải thực tế phải được tính toán cẩn thận. Không nên giả định rằng chỉ cần đặt status **ERROR** là trace chắc chắn được lưu.

Khi mở một trace nhưng không thấy status hoặc event mong đợi, kiểm tra theo thứ tự:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy trace | SDK không xuất trace, context propagation bị đứt hoặc trace bị sampling loại | Kiểm tra exporter, propagation và sampling ở đầu nguồn |
| Có span nhưng không có status **ERROR** | Instrumentation chưa đặt status, lỗi được xử lý thành công hoặc quy tắc phân loại lỗi chưa phù hợp | Kiểm tra nhánh xử lý và semantic conventions của operation |
| Có status lỗi nhưng không có event **exception** | Lỗi không phát sinh exception, hoặc instrumentation chưa gọi **record_exception** | Kiểm tra kiểu kết quả lỗi và mã ghi nhận exception |
| Có event trong ứng dụng nhưng mất ở Jaeger | Processor lọc span event, dữ liệu bị biến đổi hoặc exporter/storage gặp lỗi | Kiểm tra cấu hình processor và số liệu receiver/exporter |
| Có span nhưng thiếu một số thuộc tính | SDK chưa gắn thuộc tính, processor đã xóa/đổi thuộc tính hoặc dữ liệu bị giới hạn | So sánh dữ liệu trước và sau pipeline |

Các metric Collector hữu ích khi kiểm tra đường đi của span gồm:

- **otelcol_receiver_accepted_spans**: số span receiver tiếp nhận.
- **otelcol_receiver_refused_spans**: số span receiver từ chối.
- **otelcol_exporter_sent_spans**: số span exporter gửi thành công.
- **otelcol_exporter_send_failed_spans**: số span exporter gửi thất bại.

Nếu số span được nhận và số span gửi thành công chênh lệch đáng kể, hãy xác định receiver, processor hoặc exporter nào gây ra chênh lệch. Những metric này giúp khoanh vùng vấn đề truyền và lưu trace; chúng không tự chứng minh một exception event cụ thể đã được tạo đúng trong ứng dụng.

## 9. Bài thực hành

Giả sử dịch vụ checkout gọi dịch vụ inventory. Lần gọi đầu tiên timeout, ứng dụng retry và lần retry cũng thất bại, khiến checkout trả lỗi. Hãy dùng OpenTelemetry để tạo các span cho request checkout và lời gọi inventory; ghi event **retry.scheduled** cho lần retry; ghi exception event ở span inventory khi exception còn chưa được xử lý; đặt **error.type** và status **ERROR** cho operation thất bại.

Sau khi trace xuất hiện trong Jaeger:

1. Mở trace của request checkout và xác định span lỗi đầu tiên theo quan hệ xử lý.
2. Kiểm tra status của span inventory và span checkout. Giải thích vì sao cả hai cùng lỗi hoặc chỉ một span lỗi theo kết quả nghiệp vụ.
3. Đọc event **retry.scheduled** và **exception** để xác định thứ tự thời gian giữa lần retry và exception cuối cùng.
4. Đối chiếu **error.type**, **exception.type** và stack trace. Nêu rõ thuộc tính nào phân loại operation, thuộc tính nào mô tả exception.
5. Thử xử lý timeout bằng fallback thành công. Quan sát cách status của span checkout thay đổi và quyết định có cần giữ exception trung gian hay chỉ ghi event mô tả fallback.
6. Cấu hình thử một processor lọc event trong môi trường kiểm thử, sau đó so sánh dữ liệu tại nguồn với dữ liệu trong Jaeger để nhận biết tác động của pipeline.

Kết quả mong đợi là người học có thể giải thích được status, event và exception event bằng dữ liệu cụ thể trên một trace; phân biệt lỗi cuối cùng với exception đã được xử lý; và xác định được liệu thông tin bị thiếu từ instrumentation, sampling hay pipeline Jaeger v2.

## 10. Tài liệu tham khảo

- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): vai trò collector/query, pipeline và lựa chọn kiến trúc.
- [Jaeger v2.23 – Features](https://www.jaegertracing.io/docs/2.23/features/): dữ liệu OpenTelemetry, giao diện trace và các hình thức sampling.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): cổng và định dạng OTLP dùng để gửi trace.
- [OpenTelemetry – Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): cấu trúc span, event và status.
- [OpenTelemetry – Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/): quy tắc ghi exception event và các thuộc tính exception.
- [OpenTelemetry – Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): quy tắc xác định lỗi và gắn status/error type.
- [OpenTelemetry – Exception attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/exception/): ý nghĩa các thuộc tính **exception.type**, **exception.message** và **exception.stacktrace**.
