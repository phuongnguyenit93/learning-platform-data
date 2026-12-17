# Chọn sampling theo ngân sách quan sát và kiểm tra tính liên tục của trace qua request, công việc nền cùng các dịch vụ liên quan

> **Trọng tâm bài học:** Chọn tỷ lệ sampling từ ngân sách có đơn vị, đồng thời kiểm chứng quan hệ trace qua request, dịch vụ tra cứu và công việc nền. **Nguyên tắc cốt lõi:** Sampling quyết định dữ liệu được giữ, còn propagation bảo toàn quan hệ nhân quả; giảm tỷ lệ không được dùng để che một trace đã chọn bị đứt.

## Mục tiêu học tập

Sau bài này, người học cần làm được các việc sau:

- Đổi ngân sách byte/ngày hoặc span/ngày thành một tỷ lệ lấy mẫu có giả định rõ ràng.
- Phân biệt head sampling, tail sampling và việc truyền context.
- Chọn quyết định ở đầu trace, rồi duy trì quyết định đó qua các thành phần liên quan.
- Kiểm tra `trace_id`, `span_id`, quan hệ cha-con và thông tin dịch vụ, thay vì chỉ đếm span.
- Nhận diện trường hợp công việc nền tiếp nối cùng trace và trường hợp cần trace riêng có link.
- Phân biệt “không được chọn lấy mẫu” với “được chọn nhưng thiếu span”.

## 1. Bối cảnh và kiến thức nền

Một ứng dụng Python có thể ghi đầy đủ log ở từng tiến trình nhưng vẫn không trả lời được câu hỏi: “Request tạo báo cáo này đã đi qua đâu, và vì sao công việc nền thất bại?”. Ngược lại, bật trace cho mọi thao tác giúp quan sát rõ hơn nhưng có thể vượt ngân sách lưu trữ và tăng chi phí vận hành.

Bài này nối hai quyết định thường bị tách rời: **giữ lại bao nhiêu trace** và **giữ đúng quan hệ nhân quả của những trace đó**. Giảm lượng dữ liệu không được che lấp lỗi truyền context; sửa truyền context cũng không tự giải quyết giới hạn dung lượng.

Phạm vi minh họa là các thành phần do nhóm ứng dụng sở hữu: một API Python, một thành phần tra cứu và một worker. Toàn bộ request, thông điệp và định danh đều tổng hợp. Fixture chỉ dùng lời gọi hàm, carrier dạng dictionary và exporter trong bộ nhớ; không kết nối HTTP, broker, cơ sở dữ liệu hay hệ thống quan sát thật. Mã là tài liệu minh họa để đọc và thiết kế kiểm thử, không phải báo cáo một lần thực thi.

Kiến thức nền: context manager của Python, hàm và dictionary, kiểm thử bằng `assert`, vòng đời request và tác vụ nền. Ví dụ sử dụng API của `opentelemetry-api` và `opentelemetry-sdk`; dự án áp dụng thực tế cần khóa các phiên bản tương thích trong môi trường và tệp phụ thuộc của mình. Không cần cài exporter mạng để hiểu hoặc chuyển ví dụ này thành component test.

## 2. Ba hợp đồng độc lập: sampling, propagation, export

### 2.1 Trace không phải một dòng log dài

Một **span** mô tả một thao tác có điểm bắt đầu và kết thúc. Một **trace** liên kết các thao tác có quan hệ nhân quả. Trong mô hình cha-con đơn giản:

- Các span cùng trace có cùng `trace_id`.
- Mỗi span có `span_id` riêng.
- Span con tham chiếu `span_id` của cha, không dùng lại ID của cha làm ID của mình.
- `service.name` cho biết thành phần phát sinh span. Đổi dịch vụ không đồng nghĩa phải đổi trace.

Sơ đồ kỳ vọng cho fixture của bài:

```text
api: POST /reports                          SERVER
├── api: GET catalog                       CLIENT
│   └── catalog: GET /catalog              SERVER
└── api: enqueue report                    PRODUCER
    └── worker: process report             CONSUMER
        └── worker: render report          INTERNAL
```

Dấu nối biểu thị quan hệ cha-con, không phải mọi span con đều phải kết thúc trước span cha. Trong fixture, request kết thúc rồi worker mới xử lý thông điệp. Không giữ span HTTP mở suốt thời gian chờ hàng đợi để tạo ấn tượng rằng phản hồi HTTP còn đang diễn ra.

Sơ đồ Mermaid dưới đây biểu diễn cùng sáu span. Hai nhánh tách từ request cho thấy vì sao chỉ kiểm tra một chuỗi ID hoặc tổng số span là chưa đủ:

```mermaid
flowchart TD
    request["api: POST /reports - SERVER"]
    client["api: GET catalog - CLIENT"]
    server["catalog: GET /catalog - SERVER"]
    producer["api: enqueue report - PRODUCER"]
    consumer["worker: process report - CONSUMER"]
    render["worker: render report - INTERNAL"]
    request --> client
    client -->|"inject và extract HTTP carrier"| server
    request --> producer
    producer -->|"metadata sau khi request kết thúc"| consumer
    consumer --> render
```

### 2.2 Ba câu hỏi cần kiểm chứng riêng

| Hợp đồng | Câu hỏi | Bằng chứng trong fixture |
| --- | --- | --- |
| Sampling | Thao tác này có được chọn ghi và xuất không? | Cờ sampled, trạng thái recording và số span đã xuất |
| Propagation | Thành phần nhận có tiếp nối đúng context không? | Context được inject/extract, cùng trace và đúng parent |
| Export | Span đã kết thúc có đến nơi thu nhận không? | Snapshot từ `InMemorySpanExporter` sau khi đóng span |

Một span không được lấy mẫu vẫn có thể mang `SpanContext` hợp lệ để truyền tiếp. Không dùng `if span.is_recording(): inject(...)` làm điều kiện truyền context. Quyết định không ghi chi tiết không có nghĩa là được xóa quan hệ nhân quả. API Python cung cấp `NonRecordingSpan` phục vụ cả việc truyền context; `start_as_current_span()` quản lý span hiện hành theo phạm vi `with`. Xem [Trace API của OpenTelemetry Python](https://opentelemetry-python.readthedocs.io/en/latest/api/trace.html).

Ở chiều ngược lại, có `trace_id` trong log chưa chứng minh có trace đã lưu. Trace có thể không được lấy mẫu, span chưa kết thúc, hoặc pipeline xuất dữ liệu có lỗi. Trong bài này, “đã xuất” chỉ có nghĩa exporter trong bộ nhớ đã nhận span, không chứng minh khả năng tìm kiếm hay thời gian lưu giữ của một backend thật.

### 2.3 Không nhầm ba tỷ lệ

Nên đặt tên riêng cho ba phép đo:

1. **Tỷ lệ chọn ở gốc**: số root span được chọn / số root span đủ điều kiện.
2. **Độ đầy đủ của trace được chọn**: số luồng đã chọn có đủ cạnh bắt buộc / số luồng đã chọn thuộc ca cần đo.
3. **Tỷ lệ xuất thành công**: số span nhận được / số span đáng lẽ phải xuất theo hợp đồng kiểm thử.

Không kết luận độ liên tục chỉ đạt 6% vì tỷ lệ sampling là 6%. Nếu các trace đã chọn đều đủ sáu span trong fixture, độ đầy đủ của nhóm đó là 100%. Ngược lại, lấy mẫu 100% mà mất nhánh worker vẫn là lỗi liên tục.

## 3. Từ ngân sách đến tỷ lệ lấy mẫu

### 3.1 Tính đúng đơn vị và đúng ranh giới ngân sách

Dùng dữ kiện giả định sau, không phải số đo mặc định của OpenTelemetry:

| Đại lượng | Giá trị giả định |
| --- | ---: |
| Root request mỗi phút | 1.000 |
| Số phút mỗi ngày | 1.440 |
| Span trung bình trên toàn bộ luồng của một request | 12 |
| Kích thước trung bình một span tại ranh giới tính phí | 800 byte |
| Ngân sách trace mỗi ngày | 1,2 GB, với 1 GB = 1.000.000.000 byte |
| Phần dự phòng | 20% ngân sách |

Số 12 đã bao gồm span của API, dịch vụ liên quan, worker và các nhánh có xác suất xuất hiện trong luồng. Không cộng lại span worker như một nguồn độc lập nếu chúng đã nằm trong trung bình này. Job định kỳ không có request cha là một nhóm root khác, phải tính riêng.

Đặt:

- `N`: số root đủ điều kiện/ngày.
- `L`: số span trung bình/root trên toàn luồng.
- `b`: byte trung bình/span ở ranh giới đang lập ngân sách.
- `p`: xác suất lấy mẫu ở gốc.
- `B`: ngân sách byte/ngày; `r`: tỷ lệ dành dự phòng.

Khi lấy mẫu ở gốc không thiên lệch theo kích thước luồng và không có tầng lấy mẫu bổ sung:

```text
Dữ liệu nếu giữ tất cả: D100 = N × L × b
Dữ liệu kỳ vọng:        D(p) = N × L × b × p
Ngân sách sử dụng:      Buse = B × (1 - r)
Giới hạn tỷ lệ:         p ≤ min(1, Buse / D100)
```

Áp dụng:

```text
N     = 1.000 × 1.440 = 1.440.000 root/ngày
D100  = 1.440.000 × 12 × 800
      = 13.824.000.000 byte/ngày = 13,824 GB/ngày
Buse  = 1.200.000.000 × 0,8 = 960.000.000 byte/ngày
pmax  = 960.000.000 / 13.824.000.000 ≈ 0,06944
```

Chọn khởi điểm `p = 0,06`, tức 6%, thay vì làm tròn lên 7%. Khi đó:

```text
Root được chọn kỳ vọng = 86.400/ngày
Span được xuất kỳ vọng = 1.036.800/ngày
Dung lượng kỳ vọng     = 829.440.000 byte/ngày = 0,82944 GB/ngày
```

Đây là **kỳ vọng**, không phải hạn mức cứng. Lưu lượng tăng gấp đôi, span có thêm nhiều thuộc tính, hoặc số lần thử lại tăng đều có thể làm dung lượng vượt dự toán dù `p` không đổi. Dự phòng giúp hấp thụ sai số, không bảo đảm chặn mọi đột biến.

Tách rõ ngân sách SDK/CPU, băng thông xuất, lượng dữ liệu được nhận và lượng lưu trữ. Một chính sách giảm dữ liệu tại tầng lưu trữ không nhất thiết giảm chi phí tạo span ở ứng dụng. Nếu nhà cung cấp tính theo dung lượng trước nén, không đưa kích thước sau nén vào cùng công thức. Giá tiền, hệ số chỉ mục và thời gian lưu là đầu vào riêng cần xác minh theo môi trường, không có hệ số chi phí chung cho mọi backend.

### 3.2 Nhiều lớp lưu lượng và nhu cầu điều tra

Với nhiều lớp root độc lập, có thể lập dự toán:

```text
Tổng dữ liệu kỳ vọng = Σ(Ni × Li × bi × pi) ≤ Buse
```

Ví dụ, root của công cụ CLI chạy theo lô hoặc job định kỳ có thể là lớp khác root của web API. Nếu quyết định khác nhau theo nhóm, nhóm phải được xác định bằng dữ liệu tin cậy có ngay lúc bắt đầu root, chẳng hạn loại thao tác hữu hạn. Không dựa vào trạng thái lỗi chỉ biết sau khi xử lý xong để tuyên bố rằng head sampler đã chọn đúng mọi trace lỗi.

Tăng tỷ lệ cho luồng ít gặp có thể hữu ích hơn tăng đồng loạt. Tuy nhiên, mẫu thiên lệch theo lớp không phải quần thể đầy đủ. Không dùng trực tiếp tỷ lệ lỗi trên các trace được giữ làm tỷ lệ lỗi toàn hệ thống. Duy trì bộ đếm request/job và histogram thời gian xử lý riêng, không phụ thuộc việc span có được xuất hay không. Cũng không nhân một percentile độ trễ của mẫu với `1/p` để suy ra percentile toàn bộ.

Ngay cả mẫu ngẫu nhiên 6% cũng dễ bỏ lỡ sự cố hiếm. Nếu một cửa sổ có đúng 5 trace lỗi và quyết định chọn giữa các trace là độc lập với xác suất 0,06, xác suất không giữ trace lỗi nào là:

```text
P(không thấy lỗi) = (1 - 0,06)^5 ≈ 0,734 = 73,4%
```

Vì vậy, “không tìm thấy trace lỗi” không có nghĩa “không có lỗi”. Đây là lý do phải nêu yêu cầu điều tra trước khi chốt ngân sách: cần một mẫu đại diện để tìm xu hướng, hay cần bằng chứng cho các luồng hiếm cụ thể? Nếu yêu cầu quan sát và ngân sách không đồng thời thỏa mãn, ghi lại xung đột thay vì hứa sampling giải quyết được tất cả.

## 4. Chọn chiến lược mà không làm vỡ trace

### 4.1 Head sampling và giới hạn thông tin đầu vào

Head sampling quyết định từ sớm. Nó phù hợp khi cần giảm chi phí ghi và xuất tại nguồn, nhưng chưa biết toàn bộ kết quả tương lai. Đặt `span.set_status(ERROR)` sau khi xử lý không khôi phục dữ liệu đã không được ghi từ đầu.

Tail sampling xét dữ liệu đến sau để chọn theo lỗi, độ trễ hoặc thuộc tính của nhiều span. Đổi lại, nó cần nhận và đệm dữ liệu trước quyết định, cùng năng lực xử lý thích hợp. Nếu head sampling đã loại một trace, tầng sau không thể dựng lại đầy đủ trace đó. Bài này chỉ so sánh để ra quyết định; không triển khai Collector hoặc exporter mạng. Cơ sở khái niệm: [Sampling của OpenTelemetry](https://opentelemetry.io/docs/concepts/sampling/).

Với tác vụ nền kết thúc rất muộn, còn phải hỏi cửa sổ chờ của tầng lấy mẫu phía sau có bao phủ luồng đó không. “Cùng trace ID” không bảo đảm mọi span đến trước lúc quyết định giữ dữ liệu được chốt.

### 4.2 Lựa chọn nền tảng cho ví dụ Python

Ví dụ dùng cấu hình tường minh:

```python
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

provider = TracerProvider(
    sampler=ParentBased(root=TraceIdRatioBased(0.06))
)
```

`TraceIdRatioBased` nhận tỷ lệ trong khoảng `[0, 1]`; `ParentBased` dùng sampler gốc khi không có parent hợp lệ. Theo các nhánh mặc định, parent sampled dẫn đến chọn con, parent không sampled dẫn đến không chọn con. Vì vậy, đặt root rate của worker bằng 0 không có nghĩa worker bỏ mọi span: nó vẫn tiếp nối parent được chọn. Tham khảo [sampler của SDK Python](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.sampling.html).

| Tình huống với cấu hình trên | Nơi quyết định |
| --- | --- |
| API nhận luồng mới, chưa có parent | Root sampler của API |
| Dịch vụ nhận context hợp lệ đã được chọn | Nhánh sampled-parent của dịch vụ |
| Worker nhận context hợp lệ không được chọn | Nhánh non-sampled-parent của worker |
| Job định kỳ bắt đầu độc lập | Root sampler của worker |

Không lấy mẫu độc lập từng span con để tiết kiệm thêm chút dữ liệu. Cách đó có thể làm mất phần quan trọng nhất của một trace đã được chọn. Cũng không giả định cấu hình root 6% tại dịch vụ giữa chuỗi sẽ giữ tổng dung lượng của dịch vụ đó ở 6%: lưu lượng có parent được chọn từ phía trước có thể chiếm tỷ lệ lớn hơn.

**Lưu ý tương thích:** đặc tả OpenTelemetry hiện đánh dấu `TraceIdRatioBased` để chuyển dần sang cơ chế xác suất mới; tài liệu Python được đối chiếu vẫn công bố API này. Ví dụ giữ tên API Python đang được tài liệu hóa, không giả định mọi SDK đã có cùng cơ chế mới. Khi nâng phiên bản, kiểm tra hỗ trợ thực tế và giữ kiểm thử hành vi. Không dựa vào một trace ID cụ thể phải được chọn giống nhau giữa mọi ngôn ngữ hoặc mọi phiên bản. Đặc tả khuyến nghị dùng sampler tỷ lệ này ở root, kết hợp `ParentBased`, do cảnh báo khác biệt thuật toán: [Tracing SDK specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/).

Không viết kiểm thử rằng “đúng 6 trong 100 request bất kỳ phải được giữ”. Tỷ lệ xác suất không phải lịch lấy mẫu định kỳ. Trong component test dùng 0 và 1 để tạo kết quả chắc chắn; đánh giá phân bố của tỷ lệ trung gian là một bài kiểm tra thống kê riêng với tập root đủ lớn và khoảng chấp nhận có cơ sở.

## 5. Truyền context qua request và công việc nền

### 5.1 Carrier là dữ liệu giao tiếp, không phải đối tượng span

Tại phía gửi, inject context hiện hành vào carrier khi span gửi đang hoạt động. Tại phía nhận, extract carrier trước khi tạo span nhận. Với W3C Trace Context, `traceparent` chứa định danh trace, định danh parent và cờ trace; `tracestate` mang trạng thái bổ sung khi có. Không tự ghép chuỗi header trong mã ứng dụng. Dùng propagator để định dạng và kiểm tra hợp lệ. Xem [W3C Trace Context](https://www.w3.org/TR/trace-context/).

Trong HTTP thật, carrier thường là headers; trong tác vụ nền, nó là phần metadata được serializer giữ lại. Dictionary trong fixture chỉ mô phỏng hai ranh giới đó. Mỗi lần gửi cần một carrier riêng, không tái sử dụng dictionary chung có thể chứa context của job trước.

OpenTelemetry Python cung cấp `TraceContextTextMapPropagator` với `inject()` và `extract()` cho trường hợp truyền thủ công. Fixture truyền `Context()` rỗng vào điểm nhận để không vô tình lấy context hiện hành của tiến trình kiểm thử làm parent dự phòng. Cách inject/extract được trình bày tại [Python context propagation](https://opentelemetry.io/docs/languages/python/propagation/).

Truyền context không phải xác thực. Không dùng trace ID, cờ sampled hoặc baggage để cấp quyền nghiệp vụ. Với đầu vào ngoài ranh giới tin cậy, nhóm ứng dụng cần chính sách tiếp nhận context rõ ràng và giới hạn tài nguyên riêng. Không cho một header không được xác thực tự quyết định ngân sách vô hạn. Bài này chỉ dùng carrier do fixture sở hữu tạo ra.

### 5.2 Tác vụ nền không kế thừa context nhờ “chạy sau”

Một request kết thúc rồi worker xử lý ở tiến trình khác thì biến Python hiện hành không đi theo. Cần đóng gói context vào metadata trước khi enqueue và extract tại handler của từng message.

Trong cùng tiến trình, cơ chế truyền context phụ thuộc cách tạo task/thread và instrumentation. Không coi một kiểm thử lời gọi hàm đồng bộ là bằng chứng rằng thread pool, ASGI background task hoặc thư viện hàng đợi cụ thể cũng tự truyền đúng. Cần component test riêng cho adapter thực của dự án, bao gồm bước serialize/deserialize và vòng đời xử lý từng message. Không lưu đối tượng span vào payload của broker.

Khi dùng context manager như fixture, context cũ được khôi phục lúc thoát `with`. Nếu adapter tự attach context, phải detach bằng cơ chế dọn dẹp tương ứng trong `finally`. Worker nhận hai message liên tiếp không được để job sau trở thành con của job trước chỉ vì context chưa được dọn.

### 5.3 Tiếp nối cùng trace hay tạo trace có link?

Fixture chọn quan hệ cha-con cho một message, không có ambient span khác tại worker. Đây là hợp đồng có chủ ý cho một luồng ngắn, rõ nguồn tạo.

Không áp dụng máy móc cho mọi hàng đợi:

- Một batch gộp nhiều message không thể có nhiều parent trực tiếp. Cần biểu diễn các quan hệ bằng links theo mô hình đã chọn.
- Một job rất dài có thể được mô hình hóa thành trace riêng liên kết về span nguồn; lúc đó kiểm tra link thay vì bắt buộc cùng `trace_id`.
- Retry là lần thực thi mới, phải có span ID mới. Cần chốt retry tiếp nối parent nguồn hay liên kết đến lần trước; không tái sử dụng span ID để “nối” hai lần chạy.

Semantic conventions của messaging dùng links làm nền tảng tương quan và cho phép dùng creation context làm parent trong trường hợp xử lý một message. Một số phần quy ước còn ở trạng thái phát triển; kiểm tra hành vi và phiên bản instrumentation trước khi áp dụng. Xem [Messaging spans và quan hệ parent/link](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/).

Một link không biến hai trace thành một trace và không tự buộc sampler mặc định giữ cả hai đầu. Nếu chọn trace riêng, lập ngân sách cho nhóm root đó và ghi rõ khả năng một đầu liên kết không có dữ liệu đã lưu.

## 6. Sản phẩm mẫu: fixture trong bộ nhớ mô phỏng ba thành phần sở hữu

**Kịch bản đầu-cuối:** Một request tổng hợp tạo báo cáo, gọi tra cứu catalog, tạo message có payload `{"report_kind": "synthetic"}`, rồi kết thúc. Worker nhận message sau đó và tạo kết quả nội bộ `synthetic-report`. Đầu vào ca chuẩn là `root_rate=1.0`, không có incoming parent và không bỏ carrier; catalog cùng worker giữ root rate 0 để làm rõ tác dụng của parent. Đây là tỷ lệ kiểm chứng tất định, không thay cho tỷ lệ dự toán 6% với trung bình 12 span/root ở mục 3. Fixture rút gọn chỉ có sáu span.

Mã dưới đây không khởi động server hoặc broker. Ba `TracerProvider` riêng mô phỏng ba tiến trình; đây là cách cô lập component test, không phải khuyến nghị tạo một provider cho mỗi request trong ứng dụng thật. Trong một tiến trình ứng dụng, cấu hình provider ở vòng đời khởi động và dùng lại.

`InMemorySpanExporter` được dự án OpenTelemetry Python cung cấp cho kiểm thử; `get_finished_spans()` trả các span đã nhận. Dùng constructor không tham số để không phụ thuộc tùy chọn giới hạn bộ nhớ mới hơn. Nguồn đối chiếu: [mã chính thức của InMemorySpanExporter](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py). Fixture hữu hạn và tạo exporter mới mỗi ca; không dùng exporter này làm kho dữ liệu lâu dài.

```python
from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.trace import SpanKind
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)


PROPAGATOR = TraceContextTextMapPropagator()


def make_component(service_name, root_rate):
    exporter = InMemorySpanExporter()
    provider = TracerProvider(
        resource=Resource.create({"service.name": service_name}),
        sampler=ParentBased(root=TraceIdRatioBased(root_rate)),
    )
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("lesson.sampling-continuity")
    return provider, tracer, exporter


def observe(span):
    # Chỉ dùng để đối chiếu fixture, không ghi payload hay token.
    sc = span.get_span_context()
    return {
        "trace_id": sc.trace_id,
        "span_id": sc.span_id,
        "valid": sc.is_valid,
        "sampled": sc.trace_flags.sampled,
        "recording": span.is_recording(),
    }


def run_fixture(root_rate, incoming=None, omit_job_carrier=False):
    components = {
        "api": make_component("fixture-api", root_rate),
        "catalog": make_component("fixture-catalog", 0.0),
        "worker": make_component("fixture-worker", 0.0),
    }
    api = components["api"][1]
    catalog = components["catalog"][1]
    worker = components["worker"][1]
    observed = {}

    def receive_catalog(headers):
        parent = PROPAGATOR.extract(carrier=headers, context=Context())
        with catalog.start_as_current_span(
            "GET /catalog", context=parent, kind=SpanKind.SERVER
        ) as span:
            observed["GET /catalog"] = observe(span)
            return {"name": "synthetic-item"}

    def process_message(message):
        parent = PROPAGATOR.extract(
            carrier=message["trace_headers"], context=Context()
        )
        with worker.start_as_current_span(
            "process report", context=parent, kind=SpanKind.CONSUMER
        ) as span:
            observed["process report"] = observe(span)
            with worker.start_as_current_span("render report") as child:
                observed["render report"] = observe(child)
                # Không truy cập tệp, database hoặc dịch vụ ngoài.
                result = "synthetic-report"
        return result

    try:
        entry_context = PROPAGATOR.extract(
            carrier=dict(incoming or {}), context=Context()
        )
        with api.start_as_current_span(
            "POST /reports", context=entry_context, kind=SpanKind.SERVER
        ) as request_span:
            observed["POST /reports"] = observe(request_span)
            with api.start_as_current_span(
                "GET catalog", kind=SpanKind.CLIENT
            ) as client_span:
                observed["GET catalog"] = observe(client_span)
                http_headers = {}
                PROPAGATOR.inject(carrier=http_headers)
                receive_catalog(dict(http_headers))

            with api.start_as_current_span(
                "enqueue report", kind=SpanKind.PRODUCER
            ) as producer_span:
                observed["enqueue report"] = observe(producer_span)
                job_headers = {}
                PROPAGATOR.inject(carrier=job_headers)
                message = {
                    "payload": {"report_kind": "synthetic"},
                    "trace_headers": dict(job_headers),
                }

        # Request đã kết thúc. Biến thể này chỉ mô phỏng lỗi adapter.
        if omit_job_carrier:
            message["trace_headers"] = {}
        process_message(message)

        exported = []
        for provider, _, exporter in components.values():
            assert provider.force_flush()
            exported.extend(exporter.get_finished_spans())
        return {"observed": observed, "exported": tuple(exported)}
    finally:
        for provider, _, _ in components.values():
            provider.shutdown()
```

`observe()` ghi lại context ngay cả khi span không recording. Nó giúp kiểm tra đường đi của quyết định lấy mẫu mà không yêu cầu exporter giữ những span đã bị loại. `SimpleSpanProcessor` được chọn để fixture dễ suy luận; nó không phải phép đo throughput hoặc khuyến nghị xử lý xuất dữ liệu mạng trên luồng request. API processor được mô tả tại [Trace export SDK](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.export.html).

Trong ví dụ chỉ có một lần xuất cho mỗi span và sáu tên span duy nhất. Việc dùng tên làm khóa ở kiểm thử phía dưới chỉ đúng với điều kiện này. Kiểm thử có retry hoặc nhiều request phải dùng ID và quan hệ cạnh, không ghi đè các span trùng tên vào cùng một dictionary.

**Sản phẩm đầu ra:** `run_fixture()` trả dictionary có `observed` (sáu quan sát context) và `exported` (tuple span hoàn tất). Giá trị `synthetic-report` được tạo nội bộ; hàm cố ý trả bằng chứng quan sát thay vì payload nghiệp vụ. Bảng sau là hợp đồng kỳ vọng để đọc mã, không phải kết quả thực thi:

| Đầu vào độc lập | Quan sát kỳ vọng | Span xuất kỳ vọng |
| --- | --- | ---: |
| Root 1, carrier đủ | Một trace, sáu span ID riêng, năm cạnh đúng sơ đồ | 6: API 3, catalog 1, worker 2 |
| Root 0, carrier đủ | Context vẫn hợp lệ và cùng trace, tất cả không sampled/recording | 0 |
| Root 1, bỏ job carrier | Worker tạo root khác; sampled của worker là false | 4: API 3, catalog 1 |

Ba điểm thiết kế cần giữ khi đọc sản phẩm này:

1. **Inject trong span gửi, extract trước span nhận:** cách này khiến catalog là con của client và worker là con của producer, thay vì chỉ có chung trace ID nhưng sai cạnh.
2. **Tách provider và dùng `Context()` rỗng tại nơi nhận:** mô phỏng ranh giới tiến trình, tránh để ambient context của lời gọi hàm che lỗi mất metadata. `ParentBased` vẫn cho các thành phần root rate 0 tiếp nối trace đã chọn.
3. **Exporter trong bộ nhớ và dọn tài nguyên trong `finally`:** giữ sản phẩm hữu hạn, không gửi dữ liệu ra ngoài và vẫn đóng provider khi ca lỗi. Cặp `observed`/`exported` phân biệt không được lấy mẫu với mất dữ liệu trên đường xuất.

**Nhánh biên:** `omit_job_carrier=True` cố ý xóa metadata trước handler; kết quả bốn span phải bị phân loại là lỗi liên tục, không phải “sampling thành công”. Giữ nguyên parent policy, sửa việc bảo toàn carrier ở adapter; các kiểm thử mục 7 chỉ rõ cạnh và context phải đối chiếu. Với job cần trace riêng có link, đổi hợp đồng và ngân sách riêng thay vì ép ca đó vào bảng cha-con này.

## 7. Viết kiểm thử theo bất biến, không theo hình ảnh waterfall

### 7.1 Luồng được chọn: đủ span và đúng cạnh

Với root rate 1, API chọn trace mới. Catalog và worker có root rate 0 nhưng vẫn phải xuất span vì nhận parent sampled. Kiểm thử dưới đây là đặc tả mong đợi, chưa phải kết quả đã chạy:

```python
EDGES = {
    "GET catalog": "POST /reports",
    "GET /catalog": "GET catalog",
    "enqueue report": "POST /reports",
    "process report": "enqueue report",
    "render report": "process report",
}


def test_sampled_flow_is_connected():
    result = run_fixture(root_rate=1.0)
    exported = result["exported"]
    assert len(exported) == 6
    by_name = {span.name: span for span in exported}
    assert set(by_name) == {"POST /reports", *EDGES}
    assert by_name["POST /reports"].parent is None

    trace_ids = {span.context.trace_id for span in exported}
    span_ids = {span.context.span_id for span in exported}
    assert len(trace_ids) == 1
    assert len(span_ids) == 6
    assert all(span.context.is_valid for span in exported)
    assert all(span.context.trace_flags.sampled for span in exported)

    for child_name, parent_name in EDGES.items():
        child = by_name[child_name]
        parent = by_name[parent_name]
        assert child.parent is not None
        assert child.parent.span_id == parent.context.span_id
        assert child.parent.trace_id == parent.context.trace_id

    expected_services = {
        "POST /reports": "fixture-api",
        "GET catalog": "fixture-api",
        "GET /catalog": "fixture-catalog",
        "enqueue report": "fixture-api",
        "process report": "fixture-worker",
        "render report": "fixture-worker",
    }
    for name, service in expected_services.items():
        assert by_name[name].resource.attributes["service.name"] == service
    assert by_name["GET /catalog"].kind == SpanKind.SERVER
    assert by_name["process report"].kind == SpanKind.CONSUMER
```

Chỉ kiểm tra cùng `trace_id` sẽ bỏ sót trường hợp worker là con của request thay vì producer. Chỉ kiểm tra có sáu span sẽ bỏ sót trường hợp sáu span chia thành hai trace. Vì thế cần cả số lượng, ID, cạnh và resource.

### 7.2 Luồng không được chọn vẫn phải truyền context

```python
def test_unsampled_flow_still_propagates():
    result = run_fixture(root_rate=0.0)
    assert result["exported"] == ()
    observations = list(result["observed"].values())
    assert len(observations) == 6
    assert all(item["valid"] for item in observations)
    assert len({item["trace_id"] for item in observations}) == 1
    assert len({item["span_id"] for item in observations}) == 6
    assert not any(item["sampled"] for item in observations)
    assert not any(item["recording"] for item in observations)
```

Kết quả không có span đã xuất là đúng cho cấu hình này. Nó không phải bằng chứng mất dữ liệu. Bằng chứng propagation nằm ở các quan sát context; bằng chứng quan hệ parent chính xác ở ca sampled phía trước. Không yêu cầu `NonRecordingSpan` cung cấp toàn bộ thuộc tính của một span đã ghi.

### 7.3 Parent từ thành phần trước quyết định hành vi của thành phần sau

Carrier dưới đây là dữ liệu tổng hợp, chỉ dành cho fixture sở hữu. Nó không được lấy từ request thật:

```python
SYNTHETIC_TRACE = "1234567890abcdef1234567890abcdef"
SYNTHETIC_PARENT = "1234567890abcdef"


def synthetic_parent(sampled):
    flags = "01" if sampled else "00"
    return {
        "traceparent": (
            f"00-{SYNTHETIC_TRACE}-{SYNTHETIC_PARENT}-{flags}"
        )
    }


def test_sampled_parent_is_respected_even_when_root_rate_is_zero():
    result = run_fixture(
        root_rate=0.0, incoming=synthetic_parent(sampled=True)
    )
    assert len(result["exported"]) == 6
    entry = next(
        span for span in result["exported"] if span.name == "POST /reports"
    )
    assert entry.context.trace_id == int(SYNTHETIC_TRACE, 16)
    assert entry.parent.span_id == int(SYNTHETIC_PARENT, 16)
    assert entry.parent.is_remote


def test_unsampled_parent_is_respected_even_when_root_rate_is_one():
    result = run_fixture(
        root_rate=1.0, incoming=synthetic_parent(sampled=False)
    )
    assert result["exported"] == ()
    assert all(
        item["trace_id"] == int(SYNTHETIC_TRACE, 16)
        for item in result["observed"].values()
    )
```

Hai ca này giải thích vì sao tính ngân sách từ tỷ lệ root cục bộ có thể sai. Dịch vụ giữa chuỗi không sở hữu mọi quyết định đầu vào. Trong dự toán, tách luồng mới tại dịch vụ và luồng đã có parent; tính cả fan-out và số span phát sinh trên từng nhóm.

### 7.4 Ca đối chứng: carrier job bị adapter làm mất

```python
def test_missing_job_carrier_breaks_the_expected_trace():
    result = run_fixture(root_rate=1.0, omit_job_carrier=True)
    seen = result["observed"]
    assert (
        seen["process report"]["trace_id"]
        != seen["POST /reports"]["trace_id"]
    )
    assert len(result["exported"]) == 4
    assert not seen["process report"]["sampled"]
```

Ở biến thể này, worker không thấy parent nên trở thành root mới. Root rate worker là 0, vì vậy cả hai span worker không được xuất. Nếu tăng tỷ lệ worker lên 100% để “chữa”, có thể thấy sáu span trở lại nhưng vẫn là hai trace: lỗi propagation chưa được giải quyết. Cách sửa hợp đồng là bảo toàn carrier qua adapter và extract đúng tại handler.

Mở rộng thiết kế kiểm thử với các tình huống sau; không cần gửi dữ liệu ra ngoài để kiểm tra:

| Ca bổ sung | Bất biến cần kiểm tra |
| --- | --- |
| Hai request tổng hợp độc lập | Hai trace khác nhau, không rò context giữa ca |
| Hai message xử lý liên tiếp | Mỗi message gắn đúng nguồn của chính nó |
| Header thiếu hoặc không hợp lệ | Fallback theo chính sách root đã chốt; không dùng context của job trước |
| Worker lỗi có kiểm soát | Ca đã chọn vẫn có span kết thúc và trạng thái lỗi phù hợp |
| Message được thử lại | Mỗi attempt có span ID mới; parent/link theo hợp đồng retry |
| Job riêng có link về nguồn | Trace ID có thể khác; link giữ đúng trace ID và span ID nguồn |
| Adapter serialize/deserialize | Trường metadata được giữ đúng, không lẫn vào payload nghiệp vụ |

## 8. Chẩn đoán và đưa quyết định vào vận hành ứng dụng

### 8.1 Đọc triệu chứng trước khi đổi tỷ lệ

| Hiện tượng | Khả năng cần phân biệt | Kiểm tra gần nguồn nhất |
| --- | --- | --- |
| Không có span ở cả ba thành phần | Root không được chọn hoặc chưa kết thúc | Quan sát sampled, phạm vi `with`, fixture rate 1 |
| API có span, worker không có | Job thiếu carrier hoặc worker theo parent không sampled | Carrier của chính message đó, context tại handler |
| Đủ tên thao tác nhưng nhiều trace ID | Thành phần nhận tạo root mới | Điểm inject/extract và parent nhận vào |
| Cùng trace nhưng sai parent | Inject ở ngoài span gửi hoặc dùng carrier cũ | Parent ID của server/consumer so với span gửi |
| Job sau nối vào job trước | Context không được dọn hoặc carrier dùng chung | Phạm vi context và hai-message test |
| Tỷ lệ thấp nhưng dung lượng cao | Fan-out, kích thước span hoặc parent đầu vào thay đổi | Byte/span, span/root, lớp root và luồng kế thừa |

Không điều tra bằng cách ghi toàn bộ headers, token, payload hoặc câu SQL có dữ liệu thật vào log. Trong fixture, chỉ đối chiếu các định danh tổng hợp và một số thuộc tính hữu hạn. Trong ứng dụng thật, giới hạn thuộc tính, lọc dữ liệu nhạy cảm và kiểm soát thời gian lưu độc lập với quyết định sampling.

### 8.2 Một bản quyết định sampling tối thiểu

Một quyết định có thể được ghi gọn như sau:

```text
Phạm vi: root mới của luồng tạo báo cáo; job độc lập tính riêng.
Mục đích: mẫu đại diện cho điều tra, không hứa giữ mọi lỗi.
Giả định: 1.000 root/phút, 12 span/root, 800 byte/span.
Ngân sách: 1,2 GB/ngày, dự phòng 20%, tỷ lệ khởi điểm 0,06.
Quy tắc nối: child theo parent; một message tiếp nối producer.
Ngoại lệ: batch hoặc job rất dài cần hợp đồng link riêng.
Bằng chứng: component test 0/1, parent đầu vào, cạnh và resource.
Rà soát lại khi: lưu lượng, fan-out, byte/span hoặc mô hình job đổi.
```

Khi tích hợp vào web app WSGI/ASGI hoặc worker thật, giữ fixture này làm lớp kiểm tra logic, rồi bổ sung component test cho instrumentation/adapter thực. Tránh tạo span server thủ công trùng với span framework đã tạo. Quản lý provider theo vòng đời tiến trình; bảo đảm span kết thúc và quá trình dừng có thời gian cho cơ chế xuất đã cấu hình.

Theo dõi cả số công việc nghiệp vụ và sức khỏe pipeline quan sát. Nếu dung lượng tăng vì `L` từ 12 lên 20, trước tiên cập nhật dự toán; không kết luận sampler bị hỏng. Nếu độ đầy đủ giảm chỉ ở worker, ưu tiên kiểm tra metadata/context; không giảm tiếp sampling để che chi phí bất thường.

Một thay đổi tỷ lệ cần ghi lại lý do, giả định mới và tác động mong đợi. Không thay sampler tùy ý giữa một trace đang chạy để cố lấy lại span cũ. Việc đổi chính sách root chỉ có ý nghĩa cho các quyết định mới và cần tương thích với các thành phần nhận context.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Làm tròn `pmax ≈ 6,944%` lên 7% | Kỳ vọng 967.680.000 byte/ngày vượt phần dùng 960.000.000 byte | Chọn dưới ngưỡng, như 6%, ghi đơn vị GB thập phân và giữ dự phòng; tính lại khi `N`, `L`, `b` đổi |
| Chỉ inject khi `is_recording()` là true | Trace không sampled mất context; worker có thể thành root khác | Inject vô điều kiện trong span gửi; đối chiếu sáu context hợp lệ ở ca root 0 |
| Worker thiếu span nên tăng root rate worker lên 1 | Mất metadata làm worker tạo root; thêm span không nối lại trace | Giữ carrier qua serializer, extract trước consumer; đối chiếu parent ID của consumer với producer |
| Đủ sáu tên span nên kết luận trace liên tục | Sáu span có thể nằm ở hai trace hoặc dùng sai parent | Kiểm cả trace ID, sáu span ID riêng, năm cạnh trong `EDGES` và `service.name` |
| Dùng chung carrier hoặc quên detach giữa các message | Context của job trước rò sang job sau, tạo quan hệ nhân quả giả | Tạo dictionary riêng mỗi lần gửi; dùng phạm vi `with` hoặc detach trong `finally`; thiết kế ca hai message độc lập |
| Đòi đúng 6/100 root được giữ hoặc giữ mọi lỗi với head rate 6% | Xác suất không là hạn ngạch, head sampler chưa biết lỗi tương lai | Dùng 0/1 cho kiểm thử hành vi; đánh giá phân bố riêng, giữ metric toàn bộ và ghi rõ giới hạn điều tra lỗi hiếm |

## Bài thực hành

Không cần kết nối hệ thống ngoài hoặc chạy dịch vụ. Dựa trên số liệu và mã trong bài:

1. Giữ nguyên lưu lượng, kích thước span và ngân sách, nhưng số span trung bình/root tăng từ 12 lên 20. Tính lại `pmax`. Giữ 6% có còn nằm trong phần ngân sách được dùng không? Đề xuất tỷ lệ không vượt dự toán kỳ vọng. **Đầu vào:** 1.440.000 root/ngày, 800 byte/span, 1,2 GB/ngày, dự phòng 20%. **Đầu ra:** bảng `D100`, `Buse`, `pmax`, dung lượng ở 6% và ở tỷ lệ đề xuất, kèm đơn vị.
2. API dùng root rate 0, catalog và worker cũng dùng root rate 0, nhưng API nhận parent sampled hợp lệ. Có bao nhiêu span của fixture được xuất? Tại sao không phải 0? **Đầu vào:** carrier do `synthetic_parent(sampled=True)` tạo, metadata đầy đủ. **Đầu ra:** số span theo dịch vụ, trace ID của entry và parent ID kỳ vọng, giải thích nhánh sampler được dùng.
3. Ca thiếu carrier job xuất bốn span. Vì sao đây không phải một trace đầy đủ “hợp lệ do sampling”? Cần bổ sung bằng chứng gì ngoài số lượng? **Đầu vào:** `run_fixture(root_rate=1.0, omit_job_carrier=True)`, không có incoming parent. **Đầu ra:** kết luận lỗi, hai kiểm tra context/cạnh để khoanh vùng và vị trí sửa hợp đồng adapter; không đổi root rate để che lỗi.
4. Nếu đổi worker thành trace riêng có link, khẳng định nào trong `test_sampled_flow_is_connected` phải thay? Đâu là yêu cầu không nên giữ nguyên máy móc? **Đầu vào độc lập:** một message tổng hợp, worker chủ động bắt đầu root mới, link trỏ context producer; ca kiểm chứng chọn root worker với tỷ lệ 1. **Đầu ra:** danh sách assertion bỏ/giữ/thay cho cạnh producer-consumer, trace ID, span ID và resource; một ghi chú về dự toán root worker riêng.
5. Nhóm muốn giữ mọi trace lỗi nhưng chỉ chấp nhận tạo và truyền dữ liệu cho 6% root. Chỉ head sampling ở đầu request có đáp ứng đồng thời hai yêu cầu này không? **Đầu vào:** lỗi chỉ biết khi xử lý kết thúc, không có nguồn tái tạo span đã bỏ. **Đầu ra:** bản quyết định 4–6 dòng nêu xung đột, lựa chọn cần thương lượng và metric toàn bộ cần giữ; không đề nghị nối exporter mạng hay thử trên hệ thống thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `D100 = 1.440.000 × 20 × 800 = 23.040.000.000 byte/ngày`. `pmax = 960.000.000 / 23.040.000.000 ≈ 0,04167`. 6% cho kỳ vọng `1.382.400.000 byte/ngày`, vượt cả 0,96 GB phần sử dụng và 1,2 GB ngân sách tổng. Chọn 4% cho kỳ vọng `921.600.000 byte/ngày`, nằm dưới phần sử dụng theo các giả định này.
2. Sáu span. API không bắt đầu root mới mà theo parent sampled; các thành phần sau tiếp tục cùng quyết định. Phân bổ là API 3, catalog 1, worker 2; entry có `trace_id == int(SYNTHETIC_TRACE, 16)` và `parent.span_id == int(SYNTHETIC_PARENT, 16)`. Vì parent hợp lệ đã sampled, nhánh sampled-parent được dùng thay cho root sampler 0.
3. Hợp đồng của một trace đã chọn yêu cầu cả nhánh worker. Quan sát cho thấy worker đã tạo trace ID khác vì thiếu parent. Kiểm tra cạnh producer-consumer và context tại worker giúp phân biệt lỗi truyền context với loại toàn bộ trace ở gốc. Cụ thể, đối chiếu trace ID quan sát của worker với request và xác nhận context extract tại handler có trỏ producer hay không; ở ca hỏng nó không có parent hợp lệ. Sửa bước giữ `trace_headers` từ lúc tạo message đến handler, không tăng tỷ lệ worker.
4. Bỏ yêu cầu tất cả span có một trace ID và bỏ cạnh parent trực tiếp từ producer sang consumer nếu mô hình mới không dùng cạnh đó. Thay bằng kiểm tra link của worker trỏ đúng context nguồn, root độc lập của worker và ngân sách lấy mẫu tương ứng. Vẫn giữ yêu cầu span ID riêng và resource đúng. Trong ca này cần hai trace ID, consumer không có parent, link chứa đúng trace ID/span ID producer; cạnh render-consumer và các cạnh nhánh catalog vẫn giữ. Sáu span vẫn là kỳ vọng của ca có cả hai root được chọn, không phải bảo đảm khi thay root rate worker bằng tỷ lệ trung gian.
5. Không. Tại đầu request chưa biết mọi lỗi tương lai, và dữ liệu đã không ghi không thể dựng lại bằng một quyết định muộn. Cần thương lượng lại yêu cầu, ngân sách hoặc kiến trúc thu nhận; tiếp tục dùng metric đầy đủ để phát hiện lỗi ngay cả khi không có trace được giữ. Bản quyết định có thể ghi thành các dòng sau:

   ```text
   Mục tiêu giữ mọi trace lỗi xung đột với chỉ tạo dữ liệu cho 6% root.
   Head sampler không biết lỗi tương lai; không hứa khôi phục span đã bỏ.
   Thương lượng lại mức bao phủ lỗi hoặc ngân sách tạo và thu nhận dữ liệu.
   Nếu cân nhắc tail sampling, phải dự toán lượng nhận và đệm trước quyết định.
   Giữ bộ đếm request/job lỗi và histogram thời gian xử lý trên toàn bộ luồng.
   ```

</details>

## Câu hỏi tự kiểm tra

1. Sampling, propagation và export trả lời ba câu hỏi khác nhau nào?
2. Tại sao `NonRecordingSpan` vẫn hữu ích nếu exporter không nhận span đó?
3. Khi cùng một trace đi qua nhiều dịch vụ, thuộc tính nào cho biết nơi tạo span và ID nào phải duy nhất cho từng span?
4. Vì sao không giữ span request HTTP mở cho đến khi job nền hoàn tất?
5. Bộ đếm lỗi và histogram thời gian xử lý không phụ thuộc sampling giúp tránh nhầm lẫn nào khi đọc một mẫu trace thiên lệch?
6. Vì sao snapshot từ exporter trong bộ nhớ chưa chứng minh khả năng tìm kiếm hoặc lưu giữ trace ở backend?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sampling hỏi trace/span có được chọn ghi và xuất không; propagation hỏi context có nối đúng quan hệ nhân quả không; export hỏi span đã kết thúc có đến nơi thu nhận không. Kiểm từng hợp đồng giúp không sửa nhầm sampler khi lỗi nằm ở metadata hoặc pipeline.
2. Nó vẫn mang `SpanContext` để truyền trace ID, span ID và quyết định sampled sang bên nhận. Không recording chỉ giới hạn dữ liệu ghi chi tiết, không cho phép bỏ inject/extract.
3. `service.name` xác định thành phần phát sinh span; mỗi span có `span_id` riêng, còn `trace_id` chung cho mô hình cùng trace. Dùng lại ID của cha sẽ làm mất khả năng mô tả cạnh riêng của span con.
4. Span request phải phản ánh vòng đời xử lý HTTP, không phải toàn bộ thời gian đợi hàng đợi. Consumer có thể tiếp nối context producer dù request đã kết thúc; giữ request mở sẽ khiến diễn giải thời gian phản hồi sai.
5. Chúng cung cấp tổng số và phân bố thời gian trên toàn bộ hoạt động, thay vì coi mẫu trace ưu tiên một số lớp là quần thể. Vì xác suất giữ có thể khác theo lớp, tỷ lệ lỗi trong trace lưu không tự bằng tỷ lệ lỗi toàn hệ thống.
6. Fixture chỉ xác nhận SDK đã giao span hoàn tất cho exporter cục bộ. Nó không đi qua vận chuyển, lưu trữ, chỉ mục hay truy vấn backend nên không phải bằng chứng cho các bước đó.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ `N`, `L`, `b`, ngân sách và dự phòng; tất cả cùng đơn vị và ranh giới tính phí.
- [ ] Tính dung lượng kỳ vọng của tỷ lệ chọn, không trình bày xác suất như hạn mức cứng.
- [ ] Tách root mới, luồng kế thừa parent và root job độc lập, không cộng trùng span worker.
- [ ] Nêu rõ giới hạn head/tail sampling và không hứa giữ mọi lỗi bằng head rate thấp.
- [ ] Mô tả inject trong span gửi, bảo toàn carrier riêng từng message và extract trước span nhận.
- [ ] Đối chiếu sáu span, năm cạnh, trace ID, span ID riêng và resource của ca sampled.
- [ ] Đối chiếu context hợp lệ và không xuất span ở ca unsampled, không coi đó là mất dữ liệu.
- [ ] Có ca đối chứng thiếu carrier, đồng thời tách yêu cầu parent/link cho job dài hoặc batch.
- [ ] Thiết kế kiểm tra hai message liên tiếp để phát hiện context hoặc carrier bị dùng lại.
- [ ] Chỉ dùng dữ liệu tổng hợp, exporter trong bộ nhớ; không đưa token, payload thật hoặc header thật vào ví dụ.
- [ ] Ghi rõ đây là kỳ vọng từ đọc mã, chưa thực thi; không suy diễn fixture đồng bộ thành bảo đảm cho adapter thật.

## Tổng kết

Điểm chốt của bài: **tỷ lệ thấp là lựa chọn ngân sách; một trace đã chọn bị đứt là vấn đề chất lượng dữ liệu**. Chọn sampling bằng dự toán có đơn vị, duy trì quyết định qua context chuẩn và chứng minh tính liên tục bằng bất biến trên các fixture tổng hợp trước khi kết luận về hành vi của ứng dụng thật.

## Tài liệu tham khảo

1. [OpenTelemetry: Sampling](https://opentelemetry.io/docs/concepts/sampling/) — Tra cứu khác biệt head/tail sampling và những đánh đổi khi giảm lượng dữ liệu trace.
2. [OpenTelemetry Python: Trace sampling SDK](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.sampling.html) — Tra cứu `ParentBased`, `TraceIdRatioBased` và hợp đồng sampler đang dùng trong fixture.
3. [OpenTelemetry Python: Context propagation](https://opentelemetry.io/docs/languages/python/propagation/) — Tra cứu cách inject/extract context tại ranh giới gửi và nhận.
4. [W3C Trace Context](https://www.w3.org/TR/trace-context/) — Tra cứu cấu trúc và ý nghĩa `traceparent`, `tracestate`, phân biệt định danh với cơ chế xác thực.
5. [OpenTelemetry: Messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) — Tra cứu mô hình quan hệ parent/link khi công việc nền xử lý một hay nhiều message.
6. [OpenTelemetry Python: InMemorySpanExporter](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py) — Đối chiếu mã nguồn exporter dùng trong kiểm thử hữu hạn và cách đọc span đã hoàn tất.
