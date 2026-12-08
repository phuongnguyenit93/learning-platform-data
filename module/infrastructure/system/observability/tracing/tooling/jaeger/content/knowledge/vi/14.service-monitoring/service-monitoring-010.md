# Ảnh hưởng của sampling, loại span và quy ước trạng thái lỗi đến RED

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này giải thích vì sao các chỉ số RED được tạo từ span có thể thay đổi đáng kể theo sampling, loại span được đưa vào phép đếm và quy ước đánh dấu lỗi. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong pipeline Collector, lưu trữ và cung cấp khả năng truy vấn. Trong nhiều kiến trúc, một nhánh telemetry còn chuyển span thành metrics để hiển thị request rate, error rate và duration. Các chỉ số này chỉ đáng tin khi pipeline đếm đúng loại thao tác, hiểu rõ trạng thái span và biết dữ liệu đã bị sampling ở đâu.

RED gồm **Rate**, **Errors** và **Duration**. Nếu đếm cả span CLIENT lẫn SERVER như hai request độc lập, một lần gọi giữa hai service có thể bị tính hai lần. Nếu chỉ tính trace đã được lấy mẫu, rate và histogram duration có thể không còn đại diện cho toàn bộ traffic. Nếu instrumentation không đánh dấu lỗi theo một quy ước nhất quán, error rate có thể thấp giả tạo hoặc tăng do các kết quả nghiệp vụ vốn được xem là bình thường. Bài học này trình bày cách đọc và thiết kế pipeline để tránh các sai lệch đó.

## 1. RED được tạo từ span như thế nào

RED là bộ chỉ số vận hành thường dùng để theo dõi một service hoặc operation:

- **Rate:** số thao tác được ghi nhận trong một đơn vị thời gian.
- **Errors:** số thao tác thất bại hoặc tỷ lệ thao tác được phân loại là lỗi.
- **Duration:** thời lượng của thao tác, thường được biểu diễn bằng histogram và các phân vị như p50, p95, p99.

Khi metrics được tạo từ trace, một thành phần như OpenTelemetry Collector span metrics connector nhận span và chuyển chúng thành số đếm cùng histogram. Các chiều thường dùng để phân nhóm gồm service name, span name, span kind và status code. Tên metric và nhãn chính xác phụ thuộc phiên bản connector, exporter và cấu hình.

Một bảng RED cần làm rõ đơn vị đang đếm:

| Chỉ số | Câu hỏi cần xác định |
|---|---|
| Request rate | Đếm request đến service, lời gọi đi ra hay cả hai? |
| Error rate | Thế nào được coi là lỗi: status ERROR, mã HTTP, mã RPC hay kết quả nghiệp vụ? |
| Duration | Đo thời lượng server xử lý, client chờ phản hồi hay span nội bộ? |
| Phạm vi | Theo service, operation, span kind, môi trường hay dependency? |
| Nguồn dữ liệu | Metrics được tạo từ toàn bộ span hay chỉ span còn lại sau sampling/filter? |

Một biểu đồ có thể hiển thị một con số rate nhưng không nói rõ nó đếm SERVER, CLIENT hay cả hai. Trước khi so sánh service hoặc kết luận một thay đổi là regression, hãy xác minh chiều span và quy tắc tạo metric.

## 2. Span kind quyết định ý nghĩa của một lần đếm

OpenTelemetry định nghĩa span kind để mô tả vai trò của span trong giao tiếp. Các loại thường gặp:

| Span kind | Vai trò | Ví dụ |
|---|---|---|
| SERVER | Nhận và xử lý một request từ bên ngoài service | HTTP server nhận POST /orders |
| CLIENT | Gửi request tới service hoặc dependency khác | HTTP client gọi payment-service |
| PRODUCER | Tạo hoặc gửi message | Service publish sự kiện order.created |
| CONSUMER | Nhận và xử lý message | Worker tiêu thụ order.created |
| INTERNAL | Thao tác nội bộ trong một service | Tính phí, kiểm tra quy tắc nghiệp vụ |

Đối với HTTP request A gọi B, instrumentation thường tạo một span CLIENT ở A và một span SERVER ở B. Hai span này mô tả hai phía của cùng một lần giao tiếp. Nếu dashboard cộng tất cả span CLIENT và SERVER vào một request rate chung, một lời gọi có thể được tính thành hai thao tác. Con số đó có thể phù hợp nếu đang đo tổng số span giao tiếp, nhưng không phải số request đến service B.

Với RED theo service, một cách phân chia thường hữu ích là:

- Dùng SERVER span để đo request đến service.
- Dùng CLIENT span riêng để đo lời gọi dependency đi ra.
- Theo dõi PRODUCER và CONSUMER như các hoạt động messaging riêng, với định nghĩa rate phù hợp.
- Không đưa mọi INTERNAL span vào request count ở cấp service; dùng chúng khi cần phân tích operation nội bộ.

Đây là quy ước thiết kế metrics, không phải yêu cầu rằng mọi dashboard đều phải lọc đúng một loại span. Nếu mục tiêu là đo outbound dependency latency, CLIENT span chính là dữ liệu cần xem. Nếu muốn đo tải xử lý message, CONSUMER span có thể là đơn vị phù hợp. Quan trọng là đặt tên biểu đồ và đơn vị sao cho không trộn các loại hoạt động khác nhau.

## 3. Đếm trùng khi kết hợp CLIENT và SERVER

Giả sử checkout-api nhận 1.000 request/giây. Mỗi request gọi payment-service đúng một lần. Nếu cả hai service được instrument:

- checkout-api phát 1.000 SERVER span/giây cho request đến.
- checkout-api phát 1.000 CLIENT span/giây cho lời gọi payment.
- payment-service phát 1.000 SERVER span/giây cho request nhận được.

Nếu cộng cả ba nhóm thành một con số rate duy nhất, dashboard có thể hiển thị 3.000 span/giây. Đây không phải 3.000 request nghiệp vụ độc lập; đó là ba góc nhìn instrument của 1.000 request và một lần gọi dependency trên mỗi request.

| Phạm vi đếm | Rate trong ví dụ | Ý nghĩa |
|---|---:|---|
| checkout-api SERVER | 1.000/s | Request vào checkout |
| checkout-api CLIENT | 1.000/s | Lời gọi từ checkout tới payment |
| payment-service SERVER | 1.000/s | Request vào payment |
| Tổng ba nhóm | 3.000 span/s | Số span thuộc ba nhóm, không phải số request độc lập |

Cũng không nên loại bỏ một phía khỏi mọi phân tích. SERVER span giúp đo thời gian service nhận request xử lý; CLIENT span giúp đo thời gian phía gọi chờ dependency. Chênh lệch giữa hai phía có thể chỉ ra thời gian truyền mạng, proxy hoặc các bước nằm ngoài span server, nhưng cần hiểu instrumentation và thời điểm bắt đầu/kết thúc của từng span.

Với messaging, một message có thể tạo PRODUCER span và CONSUMER span. Đây là hai giai đoạn khác nhau, có thể cách nhau một khoảng thời gian trong queue. Cộng hai loại span thành request rate HTTP sẽ trộn request đồng bộ với công việc bất đồng bộ và làm sai ý nghĩa biểu đồ.

## 4. INTERNAL span và rủi ro phóng đại request rate

Một request server có thể chứa nhiều INTERNAL span:

~~~text
checkout-api SERVER: POST /orders
├── validate-order INTERNAL
├── calculate-tax INTERNAL
├── reserve-inventory INTERNAL
└── persist-order INTERNAL
~~~

Nếu span metrics đếm tất cả span kind, một request có thể đóng góp năm lần vào tổng calls: một SERVER span và bốn INTERNAL span. Khi số bước instrument thay đổi sau một lần release, request rate tổng hợp có thể tăng dù traffic thực tế không đổi.

Điều này cũng ảnh hưởng duration. Histogram của tất cả span trộn thời gian xử lý request với thời lượng các bước nội bộ. Một p95 tổng hợp không còn trả lời rõ request đến service mất bao lâu hay một hàm nội bộ mất bao lâu.

Hãy chọn phạm vi theo câu hỏi:

- Theo dõi tải vào service: nhóm SERVER span theo service và operation.
- Theo dõi dependency: nhóm CLIENT span theo service gọi, peer và operation.
- Theo dõi xử lý message: nhóm CONSUMER span; có thể theo dõi PRODUCER riêng để đo phát message.
- Theo dõi bước nghiệp vụ: nhóm INTERNAL span theo tên operation có tập giá trị hữu hạn.

Không dùng span name động chứa ID đơn hàng, user ID hoặc giá trị request tùy ý làm chiều metric. Cardinality tăng có thể làm metrics backend tốn bộ nhớ và truy vấn chậm. Dùng tên operation ổn định cùng các thuộc tính có tập giá trị nhỏ.

## 5. Sampling làm sai lệch RED ra sao

Sampling quyết định trace hoặc span nào được giữ để gửi tiếp. Nếu metrics được tạo từ dữ liệu đã sampling, RED phản ánh tập span còn lại chứ không nhất thiết phản ánh toàn bộ request thực tế.

Có ba trường hợp cần phân biệt:

**Head sampling tại SDK**

SDK quyết định khi trace bắt đầu. Nếu một trace không được chọn, các span của trace đó thường không được export. Span metrics phía Collector không thể đếm những span chưa từng tới Collector. Khi dùng head sampling xác suất, số đếm từ span có thể thấp hơn traffic thật theo tỷ lệ sampling.

**Probabilistic sampling tại Collector**

Span đã được gửi qua mạng tới Collector, nhưng processor chọn một phần để chuyển tiếp. Nếu span metrics connector chỉ nhận dữ liệu sau processor này, metrics phản ánh phần đã chọn. Nếu mục tiêu là RED cho toàn bộ traffic, cần thiết kế nhánh metrics nhận dữ liệu trước bước sampling hoặc tạo RED metrics độc lập.

**Tail sampling**

Collector chờ span để quyết định giữ trace dựa trên lỗi, latency hoặc policy khác. Nếu metrics được tạo từ trace đã qua tail sampling, phân phối sẽ bị thiên lệch theo chính sách. Ví dụ policy ưu tiên trace lỗi và trace chậm sẽ làm error rate và latency trong tập được giữ cao hơn traffic thực.

Không nên coi metrics từ trace được sampling là metrics RED đầy đủ nếu chưa hiệu chỉnh và xác minh phương pháp. Head sampling ngẫu nhiên có thể hỗ trợ ước lượng số lượng trong một số trường hợp, nhưng việc nhân ngược theo tỷ lệ không khôi phục chính xác mọi histogram, không bù được sampling không ngẫu nhiên và không xử lý được các policy khác nhau theo service.

## 6. Đặt nhánh RED trước bước loại trace

Nếu cần RED đại diện cho toàn bộ traffic, hãy tạo metrics từ luồng span đầy đủ trước processor loại bỏ trace, hoặc instrument metrics trực tiếp trong ứng dụng. Có thể hình dung hai nhánh dữ liệu:

~~~text
Ứng dụng
   |
   | OTLP spans
   v
OpenTelemetry Collector
   |
   +----> Nhánh metrics đầy đủ
   |         |
   |         v
   |    Span metrics connector
   |         |
   |         v
   |    Metrics backend
   |
   +----> Nhánh trace
             |
             v
        Sampling / filtering
             |
             v
        Jaeger v2 trace storage
             |
             v
        Jaeger Query / UI
~~~

Sơ đồ thể hiện nguyên tắc tách mục tiêu: metrics có thể nhận đầy đủ span để đo RED; trace storage có thể nhận tập trace đã sampling để quản lý chi phí. Cấu hình Collector thực tế phải bảo đảm receiver được nối tới các traces pipeline cần thiết và span metrics connector nhận dữ liệu ở đúng vị trí.

Một kiến trúc khác là instrument RED metrics trực tiếp trong ứng dụng bằng OpenTelemetry Metrics API, trong khi tracing dùng sampling độc lập. Cách này giúp request count và duration histogram không phụ thuộc việc một trace có được giữ hay không. Cần tránh phát metrics trùng từ cả application instrumentation và span metrics connector rồi cộng chúng như cùng một nguồn.

Nếu head sampling diễn ra ngay tại SDK, Collector không thể tạo metrics từ những span không được gửi. Khi cần metrics toàn bộ traffic, hãy instrument metrics ở ứng dụng hoặc điều chỉnh chiến lược lấy mẫu/thu thập để có một luồng metrics không bị head sampling. Việc bật span metrics connector phía Collector không tự khôi phục dữ liệu đã bị loại tại nguồn.

## 7. Quy ước trạng thái span và định nghĩa Errors

OpenTelemetry span status có ba trạng thái:

| Status | Ý nghĩa |
|---|---|
| UNSET | Chưa đặt trạng thái; là trạng thái mặc định |
| OK | Thao tác được đánh dấu thành công một cách tường minh |
| ERROR | Thao tác được đánh dấu thất bại |

UNSET không đồng nghĩa với lỗi. Nó cũng không nhất thiết là bằng chứng nghiệp vụ thành công; chỉ có nghĩa instrumentation chưa đặt status rõ ràng. Nhiều span thành công vẫn để UNSET theo quy ước OpenTelemetry. Vì vậy, error metric thường cần dựa trên status ERROR hoặc quy tắc mapping được cấu hình, chứ không được coi mọi status khác OK là lỗi.

Span có thể ghi exception event nhưng không phải mọi exception đều đồng nghĩa thao tác thất bại. Exception được bắt và xử lý thành công có thể chỉ là một sự kiện nội bộ. Ngược lại, một thao tác thất bại có thể không phát exception, chẳng hạn trả về kết quả lỗi theo nghiệp vụ. Hãy thiết kế instrumentation để status và thuộc tính phản ánh đúng kết quả mà hệ thống muốn đo.

Đối với metric error rate, cần ghi rõ mẫu số là gì. Ví dụ:

\[
\text{Error rate} =
\frac{\text{Số thao tác được phân loại là lỗi}}
{\text{Tổng số thao tác trong cùng phạm vi}}
\times 100\%
\]

Tử số và mẫu số phải dùng cùng loại span, cùng service/operation, cùng time range và cùng điều kiện lọc. Nếu tử số đếm span SERVER status ERROR nhưng mẫu số đếm cả CLIENT, SERVER và INTERNAL, tỷ lệ sẽ không có ý nghĩa.

## 8. HTTP và RPC: mã giao thức không phải một quy tắc lỗi duy nhất

Với HTTP, mã trạng thái cần được diễn giải theo vai trò của span và semantics đang dùng. Một response 4xx có thể là kết quả từ chối hợp lệ theo góc nhìn server, nhưng là phản hồi lỗi của lời gọi từ góc nhìn client. Một response 5xx thường biểu thị lỗi phía server và là tín hiệu lỗi cho request. Quy ước cụ thể của instrumentation cần được kiểm tra theo phiên bản semantic conventions và thư viện.

Một số tình huống:

| Tình huống | Diễn giải thường gặp | Điều cần xác minh |
|---|---|---|
| Server trả 2xx | Request được xử lý theo giao thức thành công | Nghiệp vụ có thực sự thành công không |
| Server trả 4xx | Request không hợp lệ hoặc bị từ chối; thường không phải lỗi vận hành của server | Có cần tính vào SLO lỗi của client/API không |
| Server trả 5xx | Server không xử lý được request | Span status và error metric có được đặt đúng không |
| Client nhận 4xx | Lời gọi phía client không đạt kết quả mong muốn | Quy ước client span có đánh dấu ERROR không |
| Client timeout hoặc lỗi kết nối | Lời gọi dependency thất bại | Exception/status có được ghi nhận nhất quán không |

Đừng dùng riêng thuộc tính HTTP status code để thay thế hoàn toàn span status mà không có quy ước. Một số hệ thống có thể lọc lỗi theo status code, một số dùng status ERROR, một số kết hợp cả hai. Hãy chọn một định nghĩa và ghi rõ để tránh error rate khác nhau giữa dashboard.

Với RPC, status code của giao thức thường là tín hiệu quan trọng. Các mã kết quả khác OK có thể được đánh dấu là lỗi theo semantics của RPC instrumentation. Tuy nhiên, vẫn cần phân biệt lỗi hạ tầng với kết quả nghiệp vụ được mô hình hóa bằng response bình thường. Đối chiếu status span với thuộc tính mã RPC và log ứng dụng khi cần.

## 9. Lỗi kỹ thuật và kết quả nghiệp vụ

Không phải mọi kết quả nghiệp vụ không như mong muốn đều là lỗi vận hành. Ví dụ, một yêu cầu thanh toán bị từ chối do không đủ điều kiện có thể là kết quả nghiệp vụ dự kiến. Nếu API trả response có ý nghĩa theo hợp đồng, việc đánh dấu span ERROR có thể làm error rate hạ tầng tăng dù hệ thống đang hoạt động đúng.

Ngược lại, nếu một thao tác bắt buộc không hoàn tất do timeout ở payment provider, đó thường là lỗi kỹ thuật cần phản ánh trong RED.

Có thể biểu diễn riêng hai lớp kết quả:

- **Status span:** phản ánh thao tác kỹ thuật có thất bại theo quy ước tracing hay không.
- **Business outcome attribute:** phản ánh kết quả nghiệp vụ đã chuẩn hóa, ví dụ approved, declined, rejected hoặc pending.

Ví dụ:

~~~java
span.setAttribute("app.payment.outcome", "declined");

// Chỉ đặt ERROR nếu thao tác thất bại theo định nghĩa vận hành.
// Một kết quả decline hợp lệ có thể vẫn là kết quả nghiệp vụ bình thường.
~~~

Đừng dùng giá trị có cardinality cao như mã đơn hàng, email hoặc thông tin thẻ làm metric dimension. Thuộc tính nghiệp vụ cần được chuẩn hóa thành tập giá trị hữu hạn và tuân thủ chính sách dữ liệu. Nếu dashboard cần đo tỷ lệ thanh toán bị từ chối, hãy tạo metric nghiệp vụ riêng thay vì ép tất cả kết quả decline vào error rate kỹ thuật.

## 10. Cấu hình span metrics và bộ lọc span

Một cấu hình span metrics minh họa có thể chọn các chiều như service name, span name, span kind và status code. Tên component và trường cấu hình phụ thuộc phiên bản Collector distribution:

~~~yaml
connectors:
  span_metrics:
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
~~~

Đây là cấu hình minh họa về chiều dữ liệu và histogram. Cần kiểm tra schema của connector đang triển khai; một số phiên bản dùng tên component, cách cấu hình histogram hoặc thuộc tính dimension khác. Đừng sao chép nguyên cấu hình vào Jaeger v2 mà chưa kiểm tra component có được build trong distribution và pipeline đã nối đúng hay chưa.

Khi thiết kế dimensions:

- Dùng service.name và span.name để phân nhóm theo service và operation.
- Dùng span.kind để tách request đến, dependency đi ra và messaging.
- Dùng status code để phân tích lỗi theo quy ước.
- Chỉ thêm thuộc tính nghiệp vụ có tập giá trị nhỏ và có nhu cầu truy vấn.
- Tránh ID duy nhất, URL có path động, user ID và giá trị tự do làm dimension.

Nếu cần RED theo request đến service, hãy lọc hoặc tách metric theo SERVER span. Nếu cần dependency RED, tạo nhóm riêng theo CLIENT span và peer/service đích. Với messaging, tách producer và consumer để không trộn thời điểm publish với thời gian xử lý message. Với INTERNAL span, tạo metric riêng cho các bước nghiệp vụ quan trọng thay vì cộng vào request rate.

## 11. Ví dụ sai lệch RED do sampling và span kind

Giả sử checkout-api nhận 10.000 request/giây. Mỗi request tạo một SERVER span và gọi payment-service một lần, tạo thêm một CLIENT span. Payment-service phát một SERVER span cho mỗi lời gọi. Trong luồng đầy đủ:

| Nhóm span | Số span/giây |
|---|---:|
| checkout SERVER | 10.000 |
| checkout CLIENT | 10.000 |
| payment SERVER | 10.000 |

Nếu metrics đếm cả ba nhóm như cùng một request rate, dashboard có thể hiển thị 30.000 calls/giây. Nếu SDK head sampling chỉ giữ 10% trace và span metrics được tạo sau sampling, các con số quan sát có thể gần 1.000 span/giây ở mỗi nhóm, tùy cách lấy mẫu và lưu lượng. Dashboard khi đó không thể coi 1.000 là toàn bộ request thật.

Giả sử 2% request thanh toán thực sự gặp timeout. Nếu sampling ngẫu nhiên giữ 10%, số span lỗi quan sát được cũng giảm theo kỳ vọng; tỷ lệ lỗi có thể gần đúng hơn khi mẫu đủ lớn và quyết định sampling độc lập với lỗi. Nhưng nếu tail sampling chỉ giữ trace có lỗi và trace chậm, error rate trong tập được giữ sẽ cao hơn nhiều so với traffic thực. Không thể dùng tỷ lệ trên tập tail-sampled như error rate tổng thể.

Thiết kế tốt hơn:

1. Tạo RED metrics từ luồng span đầy đủ hoặc từ OpenTelemetry Metrics API trong ứng dụng.
2. Đếm SERVER span của checkout để đo request vào checkout.
3. Đếm CLIENT span riêng để đo lời gọi từ checkout tới payment.
4. Đếm SERVER span của payment để đo request vào payment.
5. Dùng status/error mapping thống nhất và metric nghiệp vụ riêng cho kết quả decline.
6. Dùng sampling cho trace storage theo ngân sách, giữ trace có giá trị điều tra.
7. So sánh RED metrics đầy đủ với trace mẫu để tìm nguyên nhân, không dùng trace sample làm mẫu số mặc định.

## 12. Chẩn đoán khi RED không khớp với thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Request rate tăng sau khi thêm instrumentation | INTERNAL span hoặc CLIENT span bị cộng vào SERVER count | Nhóm theo span.kind và operation |
| Rate thấp hơn access log hoặc gateway | Head sampling hoặc processor loại span trước span metrics | Kiểm tra sampling tại SDK và thứ tự pipeline |
| Error rate gần 0 dù log có nhiều lỗi | Status không được đặt ERROR, chỉ ghi exception event hoặc mapping sai | Đối chiếu status.code, HTTP/RPC status và log |
| Error rate cao bất thường | Đếm cả client và server, hoặc coi mọi 4xx là server error | Tách loại span và xác minh quy ước mã giao thức |
| Error rate thay đổi sau khi bật tail sampling | Metrics được tạo từ tập trace ưu tiên lỗi/latency | Đưa metrics branch ra trước tail sampling hoặc dùng metrics độc lập |
| Duration p95 giảm sau sampling | Histogram chỉ chứa một tập span khác với traffic đầy đủ | Kiểm tra vị trí tạo histogram và loại span |
| Latency dependency cao hơn latency server | Client span bao gồm thời gian mạng và chờ phía nhận | So sánh CLIENT và SERVER span tương ứng |
| Một request được đếm nhiều lần | CLIENT/SERVER/INTERNAL hoặc producer/consumer bị gộp | Xác định đơn vị đo cho từng dashboard |

Khi số liệu không khớp, kiểm tra theo thứ tự: loại span, bộ lọc operation, status mapping, sampling ở SDK, processor trong Collector, vị trí span metrics connector và metrics backend. Đối chiếu với access log, gateway metrics hoặc application metrics độc lập để xác định chênh lệch xuất phát từ traffic thật hay cách tạo RED.

## 13. Quy trình thiết kế RED đáng tin cậy

1. Xác định câu hỏi: đo request vào service, dependency đi ra, message hay bước nghiệp vụ.
2. Chọn span kind phù hợp; không cộng CLIENT, SERVER, PRODUCER, CONSUMER và INTERNAL thành một request rate.
3. Định nghĩa error theo service và giao thức; phân biệt status ERROR với kết quả nghiệp vụ.
4. Chọn nguồn metrics: application metrics hoặc span metrics từ luồng span đầy đủ.
5. Nếu dùng Collector span metrics, đặt connector ở nhánh không bị sampling/drop trước khi tạo RED đầy đủ.
6. Dùng histogram duration có bucket phù hợp với SLO và vùng đuôi.
7. Giới hạn dimensions để tránh cardinality cao.
8. Giữ sampling trace độc lập với yêu cầu đo RED; nếu metrics bắt buộc lấy từ sampled span, ghi rõ đây là số liệu mẫu/ước lượng và đánh giá bias.
9. So sánh request rate với gateway/access log và kiểm tra error rate bằng một số tình huống thành công, lỗi giao thức và kết quả nghiệp vụ.
10. Mở trace đại diện trong Jaeger v2 để điều tra nguyên nhân sau khi RED chỉ ra service hoặc operation bất thường.

## 14. Checklist kiểm tra sampling, span kind và error mapping

- [ ] Đã xác định RED được tạo từ application metrics hay span metrics.
- [ ] Đã ghi rõ đơn vị của request rate và phạm vi service/operation.
- [ ] SERVER span được dùng phù hợp để đo request vào service.
- [ ] CLIENT span được tách riêng để đo dependency đi ra.
- [ ] PRODUCER và CONSUMER được phân tích như hoạt động messaging riêng.
- [ ] INTERNAL span không bị cộng vào request rate nếu không đúng mục tiêu.
- [ ] Đã xác định sampling diễn ra ở SDK, Collector hay cả hai.
- [ ] Metrics RED nhận dữ liệu trước bước sampling/drop nếu cần đại diện toàn bộ traffic.
- [ ] Không dùng tail-sampled trace để suy ra error rate hoặc latency tổng thể.
- [ ] UNSET không bị tự động coi là ERROR.
- [ ] HTTP status được diễn giải theo phía client/server và quy ước instrumentation.
- [ ] RPC status, exception event và span status được đối chiếu.
- [ ] Kết quả nghiệp vụ được tách khỏi lỗi kỹ thuật khi cần.
- [ ] Histogram và dimensions phù hợp với SLO, operation và giới hạn cardinality.
- [ ] RED được đối chiếu với gateway/application metrics và trace mẫu trong Jaeger v2.

RED đáng tin cậy phụ thuộc vào việc đo đúng loại thao tác, giữ được phân phối đại diện và định nghĩa lỗi nhất quán. Hãy tách span theo vai trò CLIENT/SERVER/messaging/internal, tạo metrics từ luồng dữ liệu phù hợp với mục tiêu sampling, và phân biệt status lỗi kỹ thuật với kết quả nghiệp vụ. Khi đó, RED giúp xác định nơi cần điều tra; trace trong Jaeger v2 cung cấp ngữ cảnh chi tiết để giải thích điều gì đã xảy ra.
