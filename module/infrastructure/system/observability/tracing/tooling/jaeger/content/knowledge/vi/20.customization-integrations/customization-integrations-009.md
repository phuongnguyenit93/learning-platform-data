# Quản lý tùy chọn xem JSON, tải trace và hiển thị đường găng

Khi điều tra một request chậm hoặc lỗi trong Jaeger v2, người dùng thường cần chuyển qua lại giữa giao diện timeline, dữ liệu JSON và bản trace có thể lưu xuống máy. Timeline giúp đọc quan hệ cha-con và thời gian thực thi; JSON cho phép kiểm tra cấu trúc dữ liệu chi tiết; thao tác tải trace giữ lại bằng chứng để chia sẻ, so sánh hoặc phân tích ngoại tuyến. Đường găng (critical path) giúp tập trung vào chuỗi span quyết định thời gian hoàn thành của request.

Ba cách nhìn này phục vụ những mục tiêu khác nhau. JSON là representation của dữ liệu trace, download tạo một bản sao có thể lưu trữ, còn critical path là cách phân tích thời gian trên đồ thị span. Thay đổi tùy chọn hiển thị không sửa trace đã lưu trong storage. Tải trace cũng không đồng nghĩa dữ liệu đã được ẩn thông tin nhạy cảm. Và đường găng chỉ đáng tin khi quan hệ span cùng timestamp đủ chính xác.

Jaeger v2 tách ingest path và query path theo mô hình OpenTelemetry Collector. Query Service đọc trace từ storage và cung cấp dữ liệu cho UI hoặc client. Tên nút, tab JSON, định dạng file tải xuống và cách bật critical path phụ thuộc phiên bản Jaeger UI, API và distribution được triển khai. Hãy xem các thao tác dưới đây là quy trình sử dụng; xác nhận tên điều khiển thực tế trong bản UI đang chạy, không giả định mọi bản đều có cùng layout hoặc tính năng.

## 1. Ba chế độ làm việc với một trace

~~~text
                Jaeger Query Service
                         |
                         v
                    Trace data
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
         Timeline       JSON       Download
             |           |           |
             v           v           v
       Parent/child   Raw fields   Local artifact
       timing view    and values   for offline use
             |
             v
       Critical path
       time analysis
~~~

| Chế độ | Câu hỏi được trả lời | Dùng khi |
|---|---|---|
| Timeline | Span nào gọi span nào và mỗi span chạy trong bao lâu? | Đọc thứ tự, nesting và latency |
| JSON | Dữ liệu thực tế có field, attribute, event và link nào? | Kiểm tra metadata hoặc debug parser |
| Download | Làm sao giữ lại đúng trace để xem lại hoặc chia sẻ có kiểm soát? | Lưu bằng chứng, so sánh hoặc xử lý ngoại tuyến |
| Critical path | Chuỗi thao tác nào quyết định wall-clock duration? | Tìm span/nhánh đang chi phối độ trễ |

Một cuộc điều tra thường bắt đầu bằng tìm trace, xem timeline, mở JSON khi cần xác minh field, bật đường găng để tìm phần đóng góp latency lớn, rồi tải bản trace nếu cần phân tích sâu hơn.

## 2. Mở trace và xác nhận dữ liệu trước khi tùy chỉnh

Trước khi chọn chế độ hiển thị, hãy xác nhận trace đúng với request đang điều tra:

1. Tìm theo trace ID nếu log hoặc response của ứng dụng đã ghi lại ID.
2. Nếu tìm theo service/operation, giới hạn time range và môi trường.
3. Mở trace và kiểm tra root span, service name, operation, thời gian bắt đầu.
4. So sánh trace ID với log hoặc response header của request.
5. Kiểm tra số span và thời lượng tổng thể có hợp lý không.

Trace có thể chứa nhiều resource và instrumentation scope. Một request đi qua gateway, API, worker và database có thể tạo span từ nhiều service. Không kết luận trace sai chỉ vì tên service hoặc span không giống tên endpoint bên ngoài.

Nếu trace không đầy đủ, hãy kiểm tra sampling, context propagation và các lỗi export trước khi phân tích đường găng. Một trace thiếu span có thể vẫn hiển thị timeline, nhưng chuỗi latency suy ra từ dữ liệu đó không đại diện cho toàn bộ request.

## 3. Tùy chọn xem JSON

JSON view hữu ích khi cần xác minh field mà timeline không thể hiện hết. Dữ liệu có thể bao gồm:

- Trace ID và Span ID.
- Parent Span ID và quan hệ giữa các span.
- Resource attributes, ví dụ `service.name`, `service.version` và deployment environment.
- Instrumentation scope.
- Span name, kind, start time, end time và status.
- Span attributes, events và links.
- Trace state hoặc các trường telemetry khác nếu schema hỗ trợ.

Một số UI cung cấp tab JSON hoặc hành động mở dữ liệu dạng JSON. Tùy phiên bản, người dùng có thể mở rộng/thu gọn object, sao chép nội dung, chuyển giữa chế độ timeline và JSON hoặc tải dữ liệu. Tên tab và các tùy chọn cụ thể không phải hợp đồng API; kiểm tra UI đang chạy để biết điều khiển nào thực sự có.

### Đọc JSON theo cấu trúc

Với dữ liệu theo mô hình OpenTelemetry, nên đọc theo thứ tự:

1. Resource: service và môi trường tạo telemetry.
2. Instrumentation scope: thư viện hoặc instrumentation phát span.
3. Span identity: trace ID, span ID và parent span ID.
4. Timing: start/end timestamp và duration.
5. Attributes: dữ liệu mô tả operation.
6. Events: sự kiện xảy ra trong vòng đời span.
7. Links: quan hệ đến span khác ngoài cây parent-child.
8. Status: kết quả hoặc lỗi của thao tác.

Ví dụ cấu trúc khái niệm:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeSpans": [
        {
          "spans": [
            {
              "traceId": "TRACE_ID",
              "spanId": "SPAN_ID",
              "parentSpanId": "PARENT_SPAN_ID",
              "name": "POST /checkout",
              "startTimeUnixNano": "1730000000000000000",
              "endTimeUnixNano": "1730000000450000000",
              "attributes": [],
              "events": [],
              "links": [],
              "status": { "code": "STATUS_CODE_OK" }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là ví dụ minh họa cấu trúc OTLP JSON, không phải response schema cam kết của mọi Jaeger UI hoặc API release. Hãy đối chiếu OpenAPI và schema của bản server đang dùng. Các field bytes, enum và số nguyên 64-bit có thể được biểu diễn theo quy tắc ProtoJSON.

### Mở rộng và thu gọn object

Khi JSON viewer có cây dữ liệu:

- Mở resource trước để xác định service.
- Mở scope và span cần điều tra.
- Thu gọn các attribute không liên quan để giảm nhiễu.
- Giữ lại trace/span ID và parent ID khi so sánh.
- Tìm key có giá trị bất thường, ví dụ `error.type`, HTTP status hoặc database operation.
- Kiểm tra events tại thời điểm span chuyển trạng thái hoặc phát sinh exception.

Việc thu gọn object chỉ thay đổi cách đọc trên màn hình. Nó không xóa field khỏi trace trong storage và không làm bản tải xuống được ẩn dữ liệu.

### Sao chép JSON và giá trị field

Nếu UI có chức năng copy, xác định phạm vi nội dung được sao chép:

- Một field/value.
- Một span.
- Một trace đầy đủ.
- Response JSON của API, có thể bao gồm wrapper hoặc metadata.

Không gọi dữ liệu copy của một span là toàn bộ trace. Khi gửi dữ liệu cho người khác, kèm trace ID và phạm vi đã sao chép để người nhận hiểu ngữ cảnh.

## 4. Phân biệt JSON view với API response

JSON viewer có thể hiển thị dữ liệu đã được UI chuyển đổi hoặc định dạng lại để dễ đọc. API response là payload thực tế mà client nhận từ Query Service. Hai nội dung có thể tương đương về ý nghĩa nhưng khác wrapper, thứ tự field, tên field, metadata hoặc cách biểu diễn.

Khi cần tái tạo lỗi client:

1. Ghi lại Jaeger release và API version.
2. Gọi đúng operation theo OpenAPI contract.
3. Lưu response gốc ở dạng JSON UTF-8 nếu được phép.
4. So sánh response với nội dung UI hiển thị.
5. Kiểm tra UI có chuẩn hóa, lọc hoặc bỏ field nào không.

Không dùng ảnh chụp JSON viewer làm bằng chứng rằng API trả đúng nguyên văn payload. Nếu cần debug integration, giữ response HTTP đã làm sạch và metadata request tương ứng.

### Dấu thời gian và ID

Trace ID/Span ID là định danh, không phải timestamp. Timestamp telemetry có thể có độ chính xác nanosecond và được biểu diễn dưới dạng chuỗi trong JSON. Tránh parse số nguyên 64-bit bằng kiểu số floating point có thể mất độ chính xác.

Không tự đổi bytes sang hex hoặc base64 khi chưa xác định representation của field. ID trong URL có thể được thể hiện ở dạng hex, còn field bytes trong ProtoJSON có quy tắc khác. So sánh giá trị sau khi chuẩn hóa đúng schema.

## 5. Tải trace từ giao diện

Nếu UI đang chạy cung cấp hành động tải trace, quy trình tổng quát là:

1. Mở trace và xác nhận trace ID.
2. Chọn hành động download/export trong vùng thao tác của trace.
3. Xem tên file, định dạng và phạm vi dữ liệu được xuất nếu UI hiển thị.
4. Lưu vào thư mục được phép theo chính sách của nhóm.
5. Mở file bằng JSON viewer/editor để xác nhận file không rỗng và parse được.
6. Ghi nhận Jaeger release, thời điểm tải và mục đích sử dụng.

Tùy UI version, file có thể được tạo trực tiếp từ dữ liệu trace hoặc từ response truy vấn. Định dạng, tên file, nội dung wrapper và việc tải toàn bộ trace hay phần đang chọn phụ thuộc implementation. Kiểm tra file sau khi tải thay vì suy ra từ tên nút.

### Khi UI không có nút download

Có thể dùng API truy vấn theo đúng OpenAPI contract của Jaeger release. Xác định operation lấy trace theo ID, base URL, authentication và response schema. Không tự đoán URL hoặc query parameter từ phiên bản UI khác.

Ví dụ minh họa một request HTTP:

~~~bash
curl --fail-with-body -H 'Accept: application/json' -H 'Authorization: Bearer <TOKEN>' 'https://tracing.example.internal/<TRACE_API_PATH>/<TRACE_ID>' --output trace.json
~~~

`<TRACE_API_PATH>` phải được thay bằng path trong OpenAPI artifact của server thực tế. Không dùng placeholder này như endpoint mặc định. Nếu gateway thêm prefix, base URL và path phải phản ánh cấu hình gateway. Token nên được cấp qua cơ chế secret phù hợp, không ghi trực tiếp vào script chia sẻ hoặc shell history.

## 6. Xác minh file tải xuống

Một file trace có thể parse được nhưng vẫn không đầy đủ. Sau khi tải, kiểm tra:

- File có kích thước lớn hơn 0 byte.
- Nội dung là JSON hợp lệ và encoding đúng.
- Trace ID trong file khớp trace đang xem.
- Các span quan trọng có mặt.
- Resource và scope groups không bị bỏ sót.
- Events, links, status và attributes cần thiết còn nguyên.
- File không chỉ chứa metadata search result hoặc một span được chọn.

Nếu tải qua API, lưu thêm thông tin request như API version, operation, query parameters đã loại bỏ secret, HTTP status và thời gian tải. Không sửa file gốc để thêm ghi chú; nếu cần metadata, tạo manifest riêng theo quy trình lưu trữ của nhóm.

### Tên file có thể tìm kiếm

Một quy ước tên file nội bộ có thể gồm ngày UTC, môi trường, service và trace ID:

~~~text
2026-12-08-prod-checkout-api-<TRACE_ID>.json
~~~

Không đưa email, customer ID, token hoặc dữ liệu cá nhân vào tên file. Trace ID thường đủ để liên kết với hệ thống tra cứu, nhưng vẫn nên xem nó là metadata nội bộ.

### Giữ nguyên bản gốc

Nếu cần biến đổi JSON để phân tích:

1. Giữ file tải xuống nguyên bản ở vị trí được kiểm soát.
2. Tạo bản làm việc riêng.
3. Ghi lại thao tác lọc/ẩn field trên bản làm việc.
4. Không ghi đè bản gốc bằng JSON đã rút gọn.
5. Nếu chia sẻ, chỉ dùng bản đã được phê duyệt và kiểm tra dữ liệu nhạy cảm.

Điều này giúp nhóm có thể quay lại payload ban đầu khi phát hiện parser hoặc công cụ phân tích đã bỏ sót thông tin.

## 7. Dữ liệu nhạy cảm trong JSON và file trace

Trace thường chứa nhiều dữ liệu hơn những gì timeline hiển thị. Attributes và events có thể mang:

- URL đầy đủ, query string hoặc route parameters.
- User/account/customer identifiers.
- SQL statement hoặc database parameters.
- Request/response headers.
- Exception message và stack trace.
- Tên queue, topic, bucket hoặc tài nguyên nội bộ.
- Giá trị nghiệp vụ được gắn vào span.

Ẩn một cột trong UI không xóa dữ liệu khỏi JSON. Download trace có thể sao chép toàn bộ các field mà caller có quyền đọc. Vì vậy:

- Chỉ tải trace phục vụ mục đích công việc cụ thể.
- Lưu file ở thư mục có quyền truy cập phù hợp.
- Không đính kèm trace thô vào issue công khai hoặc kênh chat không được phép.
- Dùng redaction ở instrumentation/collector hoặc lớp xuất dữ liệu được kiểm soát.
- Không dựa vào CSS/UI hide để bảo vệ dữ liệu.
- Áp dụng retention và deletion policy cho file ngoại tuyến.

Nếu cần chia sẻ, tạo bản đã loại bỏ các field nhạy cảm theo chính sách. Giữ trace ID hoặc các ID liên quan chỉ khi người nhận được phép truy cập và việc giữ ID cần thiết cho điều tra.

## 8. Đường găng (critical path) là gì?

Một trace thường là đồ thị có hướng của các span, phần lớn được thể hiện bằng quan hệ parent-child. Nhiều span con có thể chạy tuần tự hoặc song song. Đường găng là chuỗi hoạt động phụ thuộc có tổng thời gian đóng góp lớn nhất vào thời gian hoàn thành của request, xét đến thời điểm bắt đầu/kết thúc và sự chồng lấp giữa các span.

Đường găng giúp trả lời: nếu muốn giảm wall-clock latency của request, nhánh nào cần được tối ưu trước?

Ví dụ một request gọi hai dịch vụ song song:

~~~text
                  API root
                 0 - 500 ms
                      |
             +--------+--------+
             |                 |
             v                 v
        Inventory          Payment
          40 ms             60 ms
          420 ms            300 ms
             |                 |
             +--------+--------+
                      |
                 API response
~~~

Hai nhánh bắt đầu gần cùng lúc. Nhánh Inventory kết thúc muộn hơn và có thể quyết định thời điểm API hoàn tất. Cộng 420 ms và 300 ms thành 720 ms sẽ sai nếu chúng chạy song song. Đường găng phải tính đến overlap và quan hệ phụ thuộc.

Đường găng không đơn giản là span có duration lớn nhất. Nó cũng không phải tổng duration của mọi span trong trace. Một span cha thường bao trùm thời gian span con; cộng cả hai sẽ đếm trùng thời gian.

## 9. Cách đọc critical path trên timeline

Nếu UI version có điều khiển Critical Path, người dùng thường có thể bật/tắt lớp hiển thị hoặc chuyển chế độ phân tích từ trace timeline. Hành vi chính xác và cách tô sáng span phụ thuộc UI build.

Khi xem:

1. Bắt đầu ở root span và xác nhận tổng wall-clock duration.
2. Xem các nhánh con và thời điểm bắt đầu/kết thúc.
3. Bật critical path hoặc chế độ tương ứng nếu UI cung cấp.
4. Tìm chuỗi span được đánh dấu là đóng góp vào thời gian hoàn thành.
5. Mở span trên đường găng để xem service, operation, status và attributes.
6. So sánh với các nhánh không nằm trên đường găng.
7. Kiểm tra xem span chậm có thể tối ưu ở service hiện tại hay phụ thuộc downstream.

Nếu không thấy tùy chọn critical path, không suy luận rằng trace không có đường găng. Có thể UI build chưa cung cấp tính năng, điều khiển nằm ở nơi khác hoặc trace không đủ quan hệ/timing để tính. Dùng timeline và dữ liệu span để phân tích thủ công.

### Phân biệt duration, self time và critical path

- **Span duration:** thời gian từ start đến end của một span.
- **Inclusive time:** khoảng thời gian span bao phủ, có thể gồm thời gian của span con.
- **Self/exclusive time:** phần thời gian span tự thực hiện sau khi trừ các đoạn con theo cách tính cụ thể.
- **Critical path:** chuỗi đóng góp vào thời gian hoàn thành toàn request, xét dependency và overlap.

Một span có duration lớn có thể chủ yếu chờ child span. Tối ưu code của parent span không chắc giảm latency nếu thời gian bị chi phối bởi database hoặc remote call bên dưới.

## 10. Cách suy luận đường găng từ span timing

Khi cần phân tích thủ công, biểu diễn trace thành đồ thị có hướng. Mỗi span có start/end time; cạnh parent-child thể hiện quan hệ lồng nhau. Với các công việc song song, thời gian request phụ thuộc nhánh hoàn tất muộn nhất cùng các phần tuần tự.

Quy trình đơn giản:

1. Xác định root span và khoảng thời gian tổng.
2. Liệt kê các span con trực tiếp và các khoảng thời gian của chúng.
3. Phân biệt span tuần tự với span chạy chồng lấp.
4. Theo các dependency đến leaf span.
5. Tính phần thời gian đóng góp theo đồ thị, tránh cộng trùng inclusive intervals.
6. Xác định chuỗi dài nhất theo thời gian phụ thuộc.
7. Đối chiếu kết quả với critical path UI nếu có.

Với trace phức tạp, không chỉ dùng parent-child. Span links có thể mô tả quan hệ giữa công việc bất đồng bộ hoặc các trace liên quan, nhưng không nhất thiết là dependency đồng bộ trong latency của request. Phải hiểu semantics của từng link trước khi đưa nó vào đồ thị tính critical path.

### Ví dụ tuần tự và song song

Giả sử root request có ba giai đoạn:

| Giai đoạn | Thời gian | Quan hệ |
|---|---:|---|
| Xác thực | 40 ms | Tuần tự trước fan-out |
| Inventory | 180 ms | Song song |
| Payment | 260 ms | Song song với Inventory |
| Tổng hợp response | 30 ms | Tuần tự sau hai nhánh |

Thời gian gần đúng của request là:

\[
40 + \max(180,260) + 30 = 330\text{ ms}
\]

Đường găng đi qua xác thực, nhánh Payment và bước tổng hợp. Giảm Inventory từ 180 ms xuống 100 ms không đổi wall-clock latency nếu Payment vẫn mất 260 ms. Giảm Payment 50 ms có thể giảm request khoảng 50 ms, nếu không có dependency khác.

Đây là mô hình đơn giản. Trace thật có thể có overlap một phần, retry, queue wait, asynchronous callback và clock skew. UI có thể áp dụng thuật toán cụ thể riêng; không dùng phép tính ví dụ thay cho kết quả chính thức của phiên bản UI.

## 11. Những trường hợp critical path dễ bị hiểu sai

### Span cha bao trùm span con

Span cha thường bắt đầu trước và kết thúc sau span con. Duration của parent bao gồm cả thời gian child. Không cộng duration parent với child để tính tổng request.

### Fan-out và fan-in

Nhiều child span có thể chạy đồng thời. Thời gian hoàn thành thường phụ thuộc nhánh chậm nhất, không phải tổng duration các nhánh. Bước fan-in có thể chờ tất cả nhánh hoàn tất.

### Async và message queue

Consumer span có thể xảy ra sau khi producer span kết thúc. Span link hoặc trace context có thể liên kết hai hoạt động, nhưng không phải mọi quan hệ async đều nằm trong latency đồng bộ của request gốc. Critical path của request và latency end-to-end của workflow là hai câu hỏi khác nhau.

### Retry

Nhiều lần gọi downstream có thể xuất hiện như nhiều span. Xác định lần thử nào nằm trên đường hoàn thành cuối cùng và liệu thời gian chờ giữa các lần thử có được biểu diễn bằng span riêng hay không.

### Missing spans

Sampling, exporter failure hoặc context propagation sai có thể làm mất một phần đồ thị. Đường găng được tính trên trace thiếu dữ liệu có thể bỏ qua nhánh thực sự chậm.

### Clock skew

Span được tạo trên nhiều host. Nếu đồng hồ hệ thống lệch nhau, timestamp có thể làm span con có vẻ bắt đầu trước parent hoặc có khoảng âm. Đồng bộ clock bằng NTP/chrony và kiểm tra thời gian host trước khi kết luận về thứ tự.

## 12. Dùng critical path để tìm cơ hội tối ưu

Khi một span nằm trên đường găng, hãy xem phần thời gian đó được tiêu thụ ở đâu:

- CPU hoặc xử lý nội bộ.
- Chờ lock, thread pool hoặc connection pool.
- Network round-trip đến service khác.
- Database query hoặc lock contention.
- Queue wait hoặc broker consumer delay.
- Retry/backoff.
- Serialization/deserialization.
- External API hoặc dependency chậm.

Attributes, events và logs tương quan có thể cung cấp nguyên nhân. Tuy nhiên, span duration tự nó chỉ cho biết khoảng thời gian; không chứng minh service đang tiêu thụ CPU hay chờ I/O. Kết hợp metrics, logs và profiling để xác định nguyên nhân.

### Ưu tiên theo tác động wall-clock

Một nhánh không nằm trên critical path có thể có duration lớn nhưng không ảnh hưởng response time nếu nó chạy song song và kết thúc trước nhánh găng. Tối ưu nhánh đó có thể cải thiện throughput hoặc tài nguyên, nhưng không nhất thiết cải thiện latency của request.

Ngược lại, một bước tuần tự ngắn có thể nằm trên critical path và mọi millisecond giảm được đều tác động đến thời gian hoàn thành. Vì vậy, ưu tiên dựa trên vị trí trong dependency graph và mục tiêu hệ thống, không chỉ dựa vào span duration lớn nhất.

## 13. So sánh critical path giữa hai trace

Khi so sánh trace trước và sau một thay đổi:

1. Chọn cùng service/operation và cùng môi trường.
2. So sánh trace có workload tương đương.
3. Xem wall-clock duration và critical path.
4. So sánh span cùng vai trò, không chỉ cùng tên.
5. Kiểm tra số lần retry, status và resource attributes.
6. Ghi nhận thay đổi về fan-out, số child và thời gian chờ.
7. Lặp lại trên nhiều trace để tránh kết luận từ một mẫu đơn lẻ.

Trace đơn lẻ là một mẫu thực thi. Dùng latency distribution từ metrics hoặc nhiều trace để xác nhận cải thiện có tính ổn định. So sánh p50, p95, p99 và error rate khi đánh giá thay đổi production.

Nếu trace trước/sau có sampling policy khác nhau, mức độ đầy đủ có thể không tương đương. Ghi lại sampling configuration và thời điểm rollout khi diễn giải.

## 14. Kết hợp JSON, download và critical path trong một cuộc điều tra

Một quy trình thực tế:

1. Tìm trace theo trace ID hoặc service/time range.
2. Xác nhận root span và service environment.
3. Đọc timeline để hiểu parent-child hierarchy.
4. Mở JSON để kiểm tra attributes, events, links và status của span đáng chú ý.
5. Bật critical path nếu UI hỗ trợ để xác định nhánh chi phối latency.
6. Mở từng span trên đường găng và kiểm tra metadata.
7. Tải trace nếu cần lưu bằng chứng hoặc dùng công cụ phân tích khác.
8. Xác minh file tải xuống có đầy đủ resource/scope/span.
9. Ẩn dữ liệu nhạy cảm trước khi chia sẻ.
10. Ghi lại trace ID, Jaeger release, UI/API version và kết luận.

Giữ sự khác biệt giữa quan sát và suy luận. Ví dụ: “span payment kéo dài 260 ms và nằm trên critical path” là quan sát về timing; “database lock gây ra độ trễ” là giả thuyết cần kiểm tra bằng attributes, database metrics hoặc profiling.

## 15. Troubleshooting JSON view và download

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy JSON tab | UI version/layout khác hoặc feature không được bật | Xác nhận Jaeger UI build và tài liệu release |
| JSON thiếu field trên timeline | UI chỉ hiển thị subset | Kiểm tra raw JSON/API response theo contract |
| File download rỗng | Request lỗi, browser bị chặn hoặc response không phải file | Kiểm tra network status và kích thước file |
| File không parse được | Tải trang HTML lỗi, response bị cắt hoặc sai encoding | Kiểm tra content type, đầu/cuối file và HTTP status |
| File chỉ có một phần trace | Download scope là span/selection hoặc API giới hạn | Kiểm tra response schema và số span |
| Trace ID trong file không khớp | Chọn nhầm trace hoặc file cũ | Đối chiếu ID trong UI và file |
| JSON viewer hiển thị khác API | UI transform hoặc wrapper khác | So sánh response HTTP đã làm sạch |
| Browser không tải file | Policy download, popup hoặc gateway header | Kiểm tra browser console/network và Content-Disposition nếu có |

### Kiểm tra download qua browser

- Xác nhận request trả status thành công.
- Xem response content type và response size.
- Kiểm tra tên file do browser nhận.
- Xem gateway có trả trang lỗi HTML với status không mong đợi hay không.
- Kiểm tra giới hạn response body hoặc timeout.
- Thử tải trace nhỏ trong môi trường test để phân biệt lỗi UI với trace quá lớn.

Không dùng file có đuôi `.json` làm bằng chứng JSON hợp lệ. Hãy parse file hoặc mở bằng công cụ đọc JSON.

## 16. Troubleshooting critical path

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy điều khiển critical path | UI build không hỗ trợ hoặc layout khác | Kiểm tra release/UI feature |
| Đường găng không liên tục | Thiếu span hoặc quan hệ parent-child | Kiểm tra sampling và context propagation |
| Span con bắt đầu trước parent | Clock skew hoặc instrumentation timestamp sai | Kiểm tra đồng bộ clock |
| Span duration lớn nhưng không nằm trên đường găng | Nhánh chạy song song và kết thúc sớm | So sánh interval với nhánh găng |
| Đường găng thay đổi giữa trace | Workload, fan-out, retry hoặc scheduling khác nhau | So sánh nhiều trace cùng điều kiện |
| Async span không được nối vào chuỗi | Quan hệ dùng span link hoặc context khác | Kiểm tra link và semantics workflow |
| Critical path ngắn hơn request wall time | Missing spans, gap hoặc root timing không đầy đủ | Kiểm tra trace completeness và root span |

Nếu UI không tính đường găng, có thể dựng đồ thị từ span timestamps và quan hệ dependency. Với workflow bất đồng bộ, cần xác định rõ mục tiêu là latency của request đồng bộ hay thời gian hoàn thành toàn workflow trước khi nối các span qua links.

## 17. Lưu trữ và chia sẻ trace đã tải

File trace ngoại tuyến có thể tồn tại lâu hơn retention của Jaeger storage. Điều này hữu ích cho điều tra sự cố nhưng cũng tạo thêm bản sao dữ liệu cần quản lý.

Một quy trình lưu trữ nên quy định:

- Thư mục hoặc kho lưu trữ được phép.
- Nhóm người có quyền đọc.
- Thời gian lưu và thời điểm xóa.
- Quy tắc mã hóa khi lưu/truyền.
- Cách redaction trước khi chia sẻ.
- Cách liên kết file với incident/change ticket.
- Cách ghi nhận phiên bản Jaeger và thời điểm export.

Không gửi trace thô qua dịch vụ chia sẻ cá nhân hoặc đính kèm vào issue công khai. Nếu người nhận cần truy cập dữ liệu đầy đủ, cấp quyền qua hệ thống được phê duyệt hoặc tạo bản export đã kiểm duyệt.

## 18. Kiểm soát hiệu năng khi xem và tải trace lớn

Trace có hàng nghìn span hoặc nhiều attributes/events có thể làm JSON viewer chậm và tạo file lớn. Để giảm tác động:

- Thu hẹp time range khi tìm trace.
- Tránh tải lặp lại cùng một trace lớn.
- Dùng collapse/expand để tập trung vào vùng cần đọc.
- Tải file một lần rồi phân tích ngoại tuyến nếu được phép.
- Đặt timeout phù hợp với kích thước response.
- Kiểm tra memory của browser khi mở JSON lớn.
- Dùng API client có streaming/download support nếu contract và công cụ cho phép.

Nếu UI tải toàn bộ JSON vào memory, browser có thể chậm hoặc tab bị reload. Đừng coi lỗi render là bằng chứng storage mất trace; thử truy vấn trace ID hoặc tải bằng client phù hợp trong môi trường được phép.

## 19. Các quyết định tùy biến UI cần thống nhất

Đội nền tảng nên thống nhất hành vi và cách hỗ trợ người dùng:

| Quyết định | Câu hỏi cần chốt |
|---|---|
| JSON view | Hiển thị raw API response hay representation đã chuẩn hóa? |
| Default expansion | Resource, scope hay span nào được mở sẵn? |
| Copy | Copy field, span hay toàn trace? |
| Download | Xuất toàn trace hay phần đang chọn? |
| Filename | Có chứa trace ID và environment không? |
| Critical path | Có bật mặc định hay người dùng tự bật? |
| Highlight | Làm sao phân biệt span trên đường găng với span khác? |
| Large traces | Có giới hạn hoặc cảnh báo kích thước không? |
| Redaction | Field nào cần ẩn trước khi chia sẻ? |
| Access control | Ai được phép tải dữ liệu trace? |

Nếu tùy biến frontend, không thay đổi semantics API chỉ để đáp ứng layout. Giữ logic parse/schema tách khỏi presentation để UI có thể nâng cấp mà không làm sai dữ liệu. Kiểm thử trên các trace có fan-out, nested spans, events, links và nhiều resource groups.

## 20. Checklist sử dụng trong production

Trước khi phân tích hoặc tải trace, xác nhận:

- Đã chọn đúng trace ID, service và environment.
- Jaeger release cùng UI/API version đã được ghi nhận.
- JSON view được hiểu là representation hiển thị, không mặc định là raw HTTP payload.
- Resource, scope, span, event, link và status được kiểm tra khi cần.
- Timestamp và ID được đọc theo đúng schema.
- File download là JSON hợp lệ, không rỗng và chứa đúng phạm vi trace.
- File được lưu ở vị trí có quyền truy cập phù hợp.
- Dữ liệu nhạy cảm được kiểm tra và redaction trước khi chia sẻ.
- Critical path được diễn giải cùng parent-child dependency và span timing.
- Span cha/con không bị cộng duration trùng lặp.
- Fan-out, async links, retry và clock skew được xem xét.
- Kết luận latency được đối chiếu với metrics/logs/profiling.
- So sánh trước/sau dựa trên nhiều trace và workload tương đương.

## 21. Nguyên tắc cần nhớ

- Timeline cho thấy quan hệ và thời gian; JSON giúp kiểm tra field; download giữ bản trace để dùng ngoại tuyến.
- Tùy chọn hiển thị không sửa trace trong storage và không tự ẩn dữ liệu trong file export.
- Cấu trúc JSON, nút download và vị trí critical path phụ thuộc Jaeger UI/API release.
- API response phải được lấy theo OpenAPI contract đúng phiên bản; không đoán endpoint.
- Kiểm tra file tải xuống bằng cách parse JSON và xác nhận trace ID cùng số span.
- Trace export có thể chứa URL, SQL, exception và identifiers; lưu/chia sẻ theo chính sách dữ liệu.
- Critical path là chuỗi dependency quyết định wall-clock latency, không phải span dài nhất hay tổng mọi duration.
- Với các nhánh song song, thời gian thường phụ thuộc nhánh hoàn tất muộn nhất.
- Span links, async work, missing spans và clock skew có thể làm cách diễn giải đường găng phức tạp.
- Dùng critical path để chọn nơi điều tra, sau đó xác minh nguyên nhân bằng attributes, events, metrics, logs và profiling.
- So sánh nhiều trace tương đương trước khi kết luận một thay đổi đã cải thiện latency.

Quản lý JSON view, tải trace và critical path giúp chuyển từ quan sát tổng quan sang bằng chứng có thể kiểm tra. Hãy xác nhận đúng trace và phiên bản UI/API, giữ nguyên bản export, bảo vệ dữ liệu nhạy cảm và đọc đường găng theo quan hệ phụ thuộc cùng thời gian thực. Khi kết hợp ba cách nhìn với metrics và logs, nhóm có thể xác định nhánh chi phối độ trễ, lưu lại trace để tái hiện và chia sẻ kết quả điều tra một cách có kiểm soát.
