# Đọc dòng thời gian (timeline) và biểu đồ Gantt của các span

Một trace trong Jaeger mô tả hành trình của một request qua nhiều service và thao tác. Khi mở trace, người vận hành thường cần trả lời ba câu hỏi: thao tác nào bắt đầu trước, thao tác nào chạy đồng thời và khoảng thời gian nào làm request hoàn tất chậm. Dòng thời gian (timeline) và biểu đồ dạng Gantt/waterfall giúp trả lời các câu hỏi này bằng cách đặt từng span lên cùng một trục thời gian.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, lưu các span trong trace storage và cung cấp giao diện truy vấn để phân tích. Mỗi span có thời điểm bắt đầu, thời điểm kết thúc hoặc duration, cùng quan hệ parent-child, attributes, events và status. Khi đọc timeline, cần kết hợp vị trí thanh span, độ dài thanh và cấu trúc quan hệ; chỉ nhìn thanh dài nhất hoặc cộng duration của tất cả span thường dẫn đến kết luận sai.

## 1. Timeline và biểu đồ Gantt thể hiện điều gì?

Timeline hiển thị các span theo thời gian tương đối trong một trace. Biểu đồ dạng Gantt biểu diễn mỗi span bằng một thanh ngang:

- Vị trí bắt đầu của thanh cho biết span bắt đầu ở thời điểm nào so với đầu trace.
- Chiều dài thanh biểu diễn khoảng thời gian span tồn tại.
- Các thanh nằm trên cùng trục giúp nhìn thấy span lồng nhau, span song song và khoảng chờ.
- Cấu trúc cây span cho biết quan hệ cha-con; vị trí ngang chỉ cho biết thời gian, không tự xác định quan hệ nhân quả.
- Màu sắc hoặc dấu hiệu trạng thái trong giao diện có thể giúp nhận biết span lỗi, nhưng cần đọc status và attributes để xác nhận nguyên nhân.

Một trace thường có root span đại diện cho request hoặc công việc gốc. Các span con mô tả những thao tác được thực hiện bên trong, chẳng hạn gọi service khác, truy vấn cơ sở dữ liệu hoặc xử lý nghiệp vụ. Root span thường có khoảng thời gian bao phủ phần lớn hành trình; các span con nằm bên trong hoặc có thể chồng lấn khi công việc chạy song song.

## 2. Đọc trục thời gian và duration

Khi mở một trace, Jaeger thường hiển thị tổng thời gian của trace và các span theo thứ tự thời gian. Mốc bắt đầu của trace là điểm tham chiếu để hiểu offset của các span khác.

Ví dụ, nếu trace bắt đầu lúc `10:00:00.000` và một span bắt đầu lúc `10:00:00.120`, offset của span đó là 120 ms. Nếu span kết thúc lúc `10:00:00.370`, duration là 250 ms.

\[
\text{offset} = \text{span start} - \text{trace start}
\]

\[
\text{duration} = \text{span end} - \text{span start}
\]

Duration là thời gian trôi qua (wall-clock elapsed time) của thao tác, không phải thời gian CPU mà thread đã thực thi. Một span HTTP client có duration 500 ms có thể bao gồm thời gian chờ network, queue, server xử lý và chờ response. Một span database có duration dài có thể phản ánh thời gian chờ connection pool, network hoặc database engine tùy vị trí instrumentation.

| Thuộc tính | Ý nghĩa khi đọc timeline |
|---|---|
| Start time | Thời điểm span bắt đầu |
| End time | Thời điểm span kết thúc |
| Duration | Khoảng thời gian span tồn tại |
| Offset | Khoảng cách từ đầu trace đến thời điểm span bắt đầu |
| Parent span | Span cha trong cấu trúc trace |
| Span kind | Vai trò như `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Status | Kết quả span, ví dụ `OK`, `ERROR` hoặc `UNSET` |

Không nên suy ra duration từ độ rộng nhìn bằng mắt nếu giao diện đang zoom hoặc thu gọn trục. Dùng duration hiển thị trong chi tiết span để so sánh chính xác.

## 3. Ví dụ đọc một trace dạng Gantt

Giả sử một request tạo đơn hàng đi qua gateway, order service, inventory service và payment service. Dữ liệu minh họa:

| Span | Service | Parent | Offset | Duration | Khoảng tương đối |
|---|---|---|---:|---:|---|
| `POST /orders` | gateway | — | 0 ms | 900 ms | 0–900 ms |
| `POST /orders` | order-service | gateway | 30 ms | 820 ms | 30–850 ms |
| `reserve inventory` | inventory-service | order-service | 150 ms | 210 ms | 150–360 ms |
| `calculate price` | pricing-service | order-service | 155 ms | 105 ms | 155–260 ms |
| `authorize payment` | payment-service | order-service | 420 ms | 370 ms | 420–790 ms |
| `SELECT payment` | payment-db | payment-service | 500 ms | 220 ms | 500–720 ms |

Biểu diễn giản lược:

```text
Thời gian (ms)  0       150       300       450       600       750       900
                |---------|---------|---------|---------|---------|---------|
gateway         [==========================================================]
order-service     [=======================================================]
inventory              [=================]
pricing                [========]
payment                                      [==============================]
payment-db                                        [==================]
```

Từ timeline có thể quan sát:

- Request hoàn tất sau khoảng 900 ms.
- `order-service` bao phủ phần lớn thời gian xử lý của request.
- Inventory và pricing bắt đầu gần như cùng lúc; chúng có thể chạy song song.
- Payment bắt đầu sau hai thao tác trên, nên có vẻ là giai đoạn tuần tự tiếp theo.
- Truy vấn payment database nằm bên trong khoảng thời gian payment service xử lý.

Biểu đồ chỉ gợi ý nơi cần điều tra. Để khẳng định inventory và pricing thực sự chạy song song, cần xác minh quan hệ parent-child, timestamps và cách ứng dụng thực hiện lời gọi. Hai span chồng thời gian nhưng không có quan hệ nhân quả trực tiếp có thể là hai công việc độc lập.

## 4. Quan hệ parent-child và cách đọc các thanh lồng nhau

Trong distributed tracing, parent-child thể hiện quan hệ giữa thao tác được gọi và thao tác gọi nó. Span cha thường bao phủ một phần hoặc toàn bộ thời gian của span con. Ví dụ, server span của `POST /orders` có thể là parent của các span gọi inventory, pricing và payment.

Khi đọc cây span:

1. Bắt đầu từ root span để hiểu request hoặc công việc gốc.
2. Mở các span con để xem service, operation và duration.
3. Đi sâu vào span con dài hoặc có lỗi để tìm thao tác gây chậm.
4. So sánh khoảng thời gian của child với parent để hiểu phần thời gian đã được sử dụng.
5. Kiểm tra span kind để phân biệt thao tác nhận request với lời gọi ra ngoài.

Một span con dài không nhất thiết là nguyên nhân duy nhất làm parent chậm. Parent có thể thực hiện thêm công việc trước và sau child, hoặc có nhiều child chạy đồng thời. Nếu parent kéo dài 900 ms và có hai child lần lượt 300 ms, 400 ms nhưng chồng nhau 250 ms, không thể cộng duration child rồi kết luận tổng thời gian là 700 ms hay 950 ms. Cần đọc vị trí thực tế trên timeline.

Span link là một dạng liên kết khác parent-child. Với công việc bất đồng bộ, consumer có thể tạo một trace hoặc span mới và liên kết với context của message bằng link. Khi đó các span có thể liên quan về nghiệp vụ nhưng không nằm trong cùng một cây cha-con. Timeline của một trace không nhất thiết hiển thị toàn bộ công việc liên quan nếu chúng được mô hình hóa bằng trace riêng và link.

## 5. Nhận biết xử lý tuần tự và song song

Timeline giúp phân biệt các kiểu thực thi thường gặp:

**Tuần tự:** span B bắt đầu sau khi span A kết thúc. Đây có thể là chuỗi dependency: xác thực, truy vấn dữ liệu rồi gọi thanh toán.

**Song song:** span B và C có khoảng thời gian chồng nhau. Ứng dụng có thể gửi hai lời gọi downstream đồng thời rồi chờ cả hai hoàn tất.

**Lồng nhau:** span con bắt đầu và kết thúc bên trong khoảng của span cha. Đây là dạng thường gặp khi parent chờ một lời gọi đồng bộ hoặc một thao tác được instrument trong cùng context.

**Chờ hoặc idle gap:** giữa hai span có khoảng trống. Khoảng trống có thể là logic ứng dụng chưa được instrument, queue wait, scheduler delay, thread pool wait hoặc thời gian chuẩn bị request.

```mermaid
flowchart TD
    A[Nhận request] --> B[Kiểm tra đơn hàng]
    B --> C[Đọc tồn kho]
    B --> D[Tính giá]
    C --> E[Chờ cả hai kết quả]
    D --> E
    E --> F[Ủy quyền thanh toán]
    F --> G[Trả response]
```

Nếu timeline cho thấy hai span downstream chạy song song, tổng thời gian request thường chịu ảnh hưởng của nhánh hoàn tất muộn hơn, cộng thêm phần xử lý trước/sau. Đây là lý do duration của từng span không thể cộng trực tiếp để ra latency tổng.

## 6. Tìm phần đóng góp vào latency và critical path

Khi request chậm, mục tiêu là tìm chuỗi thao tác quyết định thời điểm request có thể hoàn tất. Critical path là chuỗi công việc phụ thuộc nhau mà độ trễ của chúng chi phối thời điểm kết thúc. Nó không đơn giản là span có duration lớn nhất và cũng không phải tổng duration của mọi span.

Ví dụ, hai lời gọi inventory và pricing chạy song song trong 300 ms và 100 ms. Nếu payment chỉ bắt đầu sau khi cả hai xong, inventory là nhánh chi phối thời điểm bước tiếp theo bắt đầu. Nếu payment mất 500 ms sau đó, critical path có thể đi qua inventory rồi payment. Một span database 200 ms nằm bên trong payment không được cộng thêm vào payment duration nếu đã nằm trong khoảng thời gian đó.

Quy trình phân tích:

1. Xác định latency tổng của root span.
2. Tìm các span con có duration lớn và khoảng thời gian nằm trên đường phụ thuộc đến lúc request kết thúc.
3. Xem span nào bắt đầu muộn do phải chờ một thao tác trước đó.
4. Kiểm tra các nhánh song song và nhánh hoàn tất cuối cùng.
5. Mở span dài để xác định thời gian bị tiêu tốn ở network, database, queue hay xử lý ứng dụng qua attributes/events/logs.
6. So sánh nhiều trace cùng operation để phân biệt bottleneck thường xuyên với một request bất thường.

Jaeger hiển thị các span và thời gian; người phân tích cần suy luận critical path dựa trên dependency và semantics của ứng dụng. Một span dài có thể nằm ngoài critical path nếu công việc đó chạy song song và hoàn tất trước nhánh khác.

## 7. Dùng attributes, events và status để giải thích thanh span

Độ dài thanh cho biết thời gian, nhưng không cho biết nguyên nhân. Cần mở chi tiết span và xem metadata:

- HTTP method, route, response status và URL đã chuẩn hóa.
- Database system, operation, query summary hoặc thuộc tính an toàn đã được phép thu thập.
- Messaging destination, consumer group và message processing metadata.
- `service.name`, `service.version`, environment, namespace và Pod.
- Span status và error type.
- Events đánh dấu các mốc bên trong span, ví dụ retry, timeout hoặc exception.

Ví dụ một client span có duration 650 ms và status `ERROR`. Attributes có thể cho biết HTTP response code là 504; event exception có thể nêu timeout khi gọi upstream. Khi đó timeline xác định vị trí và khoảng thời gian, còn attributes/events giúp hiểu điều gì đã xảy ra.

Không đưa token, mật khẩu, nội dung request nhạy cảm hoặc thông tin cá nhân vào span chỉ để giải thích timeline. Dùng operation name, route template, error type và mã tương quan an toàn.

## 8. Clock skew có thể làm timeline trông bất thường

Các service thường chạy trên nhiều máy hoặc container host. Timestamp của span được tạo theo đồng hồ hệ thống tại nơi instrumentation chạy. Nếu đồng hồ giữa các node lệch nhau, span con có thể trông như bắt đầu trước parent hoặc kết thúc sau parent dù quan hệ gọi thực tế không như vậy.

Các dấu hiệu có thể gồm:

- Child span bắt đầu trước timestamp của parent.
- Một span con có vẻ nằm ngoài khoảng thời gian của span cha.
- Hai service có thứ tự thời gian không hợp lý so với log hoặc sự kiện nghiệp vụ.
- Một khoảng âm hoặc độ lệch lớn khi so sánh các timestamp qua host.

Khi nghi ngờ clock skew:

1. Kiểm tra đồng bộ thời gian trên node/VM bằng dịch vụ NTP hoặc cơ chế đồng bộ của nền tảng.
2. So sánh timestamp span với log có timestamp từ cùng host.
3. Xác định span được tạo ở service nào và node nào qua resource attributes.
4. Không kết luận thứ tự nhân quả chỉ từ vị trí ngang nếu đồng hồ có thể lệch.
5. Sửa đồng bộ thời gian và thu trace mới để xác minh.

Clock skew không làm thay đổi trace ID hoặc parent span ID, nhưng có thể khiến timeline gây hiểu nhầm về thứ tự và duration tương đối giữa các service.

## 9. Phân tích span bất đồng bộ và message queue

Với HTTP/gRPC đồng bộ, client thường chờ server phản hồi nên span có thể lồng nhau theo parent-child. Với message queue, producer gửi message rồi kết thúc; consumer có thể xử lý sau đó trên một worker khác.

Trong mô hình bất đồng bộ:

- Producer span mô tả việc gửi message.
- Consumer span mô tả việc nhận và xử lý message.
- Context có thể được truyền trong message headers.
- Consumer có thể tạo span mới và liên kết với producer context bằng span link.
- Thời gian nằm giữa producer và consumer có thể là thời gian chờ trong broker, nhưng chỉ đo được chính xác nếu instrumentation ghi nhận các mốc phù hợp.

Không nên kỳ vọng mọi consumer span nằm bên trong producer span trên cùng một cây. Nếu producer và consumer thuộc trace khác nhau, timeline của một trace riêng sẽ không hiển thị toàn bộ hành trình. Cần dùng trace link, correlation ID hoặc truy vấn theo message metadata để kết nối quá trình.

## 10. Quy trình đọc timeline trong Jaeger

Khi mở một trace trong Jaeger UI, có thể thực hiện theo trình tự:

1. **Xác định root span:** đọc service, operation, thời gian tổng và status.
2. **Quan sát toàn bộ waterfall:** nhận biết span nào kéo dài, span nào bắt đầu muộn và các khoảng thời gian chồng lấn.
3. **Mở cây span:** xác định parent-child, service và span kind.
4. **Tìm nhánh chi phối latency:** lần theo dependency và thao tác mà request phải chờ.
5. **Mở chi tiết span:** xem attributes, events, status và error information.
6. **So sánh với trace khác:** dùng cùng service/operation và khoảng thời gian tương tự để xác định bất thường.
7. **Đối chiếu log/metric:** dùng trace ID, span ID, service và timestamp để kiểm tra lỗi hoặc xu hướng tương ứng.

Tên nút, cách thu gọn cây, màu sắc và bố cục cụ thể có thể khác giữa các phiên bản Jaeger UI. Nguyên tắc phân tích vẫn là kết hợp timestamp, duration, quan hệ span và dữ liệu chi tiết.

## 11. Ví dụ điều tra request chậm

Giả sử dashboard cho thấy p95 của `POST /orders` tăng từ 400 ms lên 1,2 giây. Mở một trace đại diện trong Jaeger:

- Root span `POST /orders` có duration 1.250 ms.
- Span gọi inventory mất 180 ms.
- Span tính giá mất 90 ms và chạy song song với inventory.
- Span gọi payment bắt đầu sau khi hai thao tác trên hoàn tất, mất 850 ms.
- Bên trong payment có span database 600 ms.

Timeline gợi ý payment là nhánh chi phối latency. Vì database span nằm trong khoảng payment span, không cộng 600 ms thêm vào 850 ms. Mở chi tiết payment và database span để xem connection wait, query duration, response code và event. Nếu nhiều trace cho thấy cùng mẫu, đây có thể là bottleneck thường xuyên; nếu chỉ một trace, kiểm tra liệu đó có phải một lần retry hoặc sự cố upstream riêng lẻ.

Sau khi xác định giả thuyết, so sánh metric p95/p99 của payment và database, log theo trace ID và các trace trước/sau lần triển khai. Timeline giúp định vị đoạn chậm; metric cho thấy mức độ phổ biến; log cung cấp bằng chứng sự kiện cụ thể.

## 12. Lỗi thường gặp khi diễn giải Gantt/timeline

| Cách đọc sai | Vì sao sai | Cách đọc đúng |
|---|---|---|
| Span dài nhất luôn là nguyên nhân gốc | Span đó có thể chạy song song và không chi phối thời điểm kết thúc | Xem dependency và critical path |
| Cộng duration của mọi span để ra request latency | Span cha bao phủ span con; các span có thể chồng lấn | Dùng root duration và timeline thực tế |
| Hai thanh chồng nhau nghĩa là có quan hệ parent-child | Chồng thời gian không tự tạo quan hệ nhân quả | Kiểm tra parent span ID và span link |
| Child bắt đầu trước parent nghĩa là ứng dụng gọi sai thứ tự | Có thể do clock skew giữa host | Kiểm tra đồng bộ thời gian và context |
| Khoảng trống giữa hai span luôn là lỗi | Có thể là queue wait, xử lý chưa instrument hoặc thời gian ứng dụng chờ | Kiểm tra instrumentation, events và log |
| Màu đỏ tự cho biết nguyên nhân | Màu chỉ là dấu hiệu trạng thái hoặc quy ước UI | Mở span, đọc status, attributes và events |
| Producer và consumer phải nằm trên cùng cây | Async flow có thể dùng span link và trace riêng | Kiểm tra message propagation và links |

## 13. Thực hành tốt

- Bắt đầu từ root span và tổng duration trước khi đi sâu vào child span.
- Dùng start offset, duration và parent-child để đọc timeline; không chỉ dựa vào độ dài thanh bằng mắt.
- Tách thời gian tuần tự và song song; không cộng duration của các span chồng lấn.
- Tìm critical path dựa trên dependency và thao tác mà request phải chờ.
- Mở attributes, events và status để giải thích nguyên nhân của span dài hoặc lỗi.
- Chuẩn hóa `service.name`, `service.version`, route và resource attributes để so sánh trace giữa các phiên bản.
- Đồng bộ đồng hồ giữa node; lưu ý clock skew khi timestamp con/cha trông bất thường.
- Với messaging bất đồng bộ, dùng propagation và span links đúng semantics thay vì ép mọi quan hệ thành parent-child.
- So sánh nhiều trace cùng operation và kết hợp metric/log để xác nhận bottleneck.
- Không đưa dữ liệu nhạy cảm vào span attributes hoặc events để phục vụ điều tra.

## 14. Tóm tắt

Timeline và biểu đồ Gantt/waterfall đặt các span trên cùng trục thời gian. Vị trí ngang cho biết start offset, chiều dài thanh biểu diễn duration, còn cây span và parent ID cho biết quan hệ cha-con. Khi đọc, cần phân biệt thao tác tuần tự, song song, lồng nhau và khoảng chờ; không cộng duration của các span chồng lấn để suy ra latency tổng.

Để tìm nguyên nhân request chậm, bắt đầu từ root span, lần theo nhánh chi phối critical path, mở span dài để xem attributes/events/status rồi đối chiếu metric và log. Hãy chú ý clock skew giữa host và mô hình bất đồng bộ dùng span links. Trong Jaeger v2, việc kết hợp timeline với ngữ cảnh span giúp chuyển từ quan sát “request chậm” sang xác định service và thao tác cụ thể cần điều tra.
