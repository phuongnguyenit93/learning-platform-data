# Quan sát trace bằng đồ thị, flame graph và bảng thống kê

Một trace có thể chứa hàng chục hoặc hàng nghìn span qua nhiều service. Timeline cho biết span bắt đầu và kết thúc khi nào, nhưng khi trace lớn hoặc có nhiều nhánh song song, chỉ nhìn danh sách span sẽ khó nhận ra cấu trúc tổng thể. Đồ thị, flame graph và bảng thống kê cung cấp các góc nhìn bổ sung: đồ thị làm rõ quan hệ, flame graph giúp nhận diện nhánh chiếm thời gian, còn bảng thống kê hỗ trợ so sánh và sắp xếp các span theo thuộc tính.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, lưu dữ liệu trong trace storage và cung cấp khả năng truy vấn, hiển thị. Những cách trực quan hóa này giúp phân tích dữ liệu đã được thu thập; chúng không thay thế instrumentation, sampling hoặc kiểm tra chất lượng trace. Cần hiểu chính xác mỗi hình đang biểu diễn một trace, quan hệ giữa các service hay dữ liệu tổng hợp qua nhiều trace, vì ba phạm vi đó dẫn đến cách diễn giải khác nhau.

## 1. Ba góc nhìn bổ sung cho nhau

| Góc nhìn | Đơn vị quan sát | Câu hỏi chính |
|---|---|---|
| Đồ thị (graph) | Span trong một trace hoặc quan hệ giữa các service qua nhiều trace | Các thao tác/service liên kết với nhau như thế nào? |
| Flame graph | Cấu trúc phân cấp và thời lượng của các span trong trace, nếu giao diện hỗ trợ | Nhánh nào chiếm nhiều thời gian và span nào nằm sâu trong nhánh đó? |
| Bảng thống kê | Danh sách span hoặc số liệu được nhóm/tổng hợp | Span nào có duration, số lần xuất hiện, lỗi hoặc thuộc tính đáng chú ý? |

Không nên coi ba góc nhìn là ba cách hiển thị tương đương. Đồ thị nhấn mạnh topology; flame graph nhấn mạnh cấu trúc lồng nhau và phần thời gian; bảng thống kê nhấn mạnh giá trị định lượng và khả năng lọc/sắp xếp. Phân tích tốt thường chuyển qua lại giữa chúng rồi mở chi tiết span để xác minh.

## 2. Đồ thị của một trace: node và edge

Trace graph biểu diễn các span như node và quan hệ giữa chúng như edge. Trong mô hình parent-child, edge nối span cha với span con. Root span thường là node gốc; các node phía dưới mô tả những thao tác được gọi trong quá trình xử lý.

Ví dụ một request tạo đơn hàng:

```mermaid
flowchart TD
    A[POST /orders\n gateway SERVER] --> B[POST /orders\n order-service SERVER]
    B --> C[reserve inventory\n inventory CLIENT]
    B --> D[calculate price\n pricing CLIENT]
    B --> E[authorize payment\n payment CLIENT]
    E --> F[SELECT payment\n payment-db CLIENT]
```

Trong đồ thị:

- **Node** thường đại diện cho một span, có thể kèm service, operation, kind hoặc status.
- **Edge** thường biểu diễn parent-child; cần đọc legend của giao diện để biết edge có biểu diễn link hoặc loại quan hệ khác hay không.
- **Node root** giúp xác định request hoặc công việc khởi đầu.
- **Nhánh** thể hiện các thao tác con hoặc dependency được gọi trong cùng trace.
- **Node lỗi** có thể được tô màu hoặc đánh dấu, nhưng cần mở span để đọc status và error attributes.

Đồ thị hữu ích khi trace có fan-out, nhiều tầng service hoặc nhiều span cùng tên. Nó cho phép nhận ra một request đi qua service nào và span nào là cha của thao tác đang điều tra.

### Đừng nhầm trace graph với service dependency graph

Hai loại đồ thị thường được gọi chung là “service graph”, nhưng phạm vi khác nhau:

| Đặc điểm | Trace graph | Service dependency graph |
|---|---|---|
| Phạm vi | Một trace cụ thể | Nhiều trace trong một khoảng thời gian |
| Node | Thường là span | Thường là service hoặc operation được tổng hợp |
| Edge | Quan hệ parent-child hoặc link giữa span | Quan hệ gọi giữa service |
| Mục tiêu | Điều tra một request | Hiểu topology và xu hướng dependency |
| Dữ liệu cần | Trace và span đã lưu | Thường cần dữ liệu tổng hợp/service graph metrics |

Một trace có thể cho thấy `order-service` gọi `payment-service` trong một request. Service dependency graph tổng hợp nhiều trace có thể cho biết tần suất gọi, tỷ lệ lỗi hoặc latency giữa hai service trong một khoảng thời gian. Đồ thị dependency thường cần metrics/service graph pipeline hoặc nguồn dữ liệu phù hợp; không nên giả định chỉ cần mở một trace là có đủ thống kê tổng hợp.

## 3. Cách đọc graph để tìm dependency bất thường

Khi xem trace graph, hãy đi từ root đến các node liên quan:

1. Xác định root span và service nhận request đầu tiên.
2. Lần theo edge để hiểu các service hoặc thao tác được gọi.
3. Tìm node có status lỗi, duration lớn hoặc attributes bất thường.
4. Xác định node đó thuộc nhánh nào và parent nào đã gọi nó.
5. Mở span tương ứng để xem timestamp, duration, kind, status, events và attributes.
6. So sánh với trace thành công hoặc trace cùng operation để xác định cấu trúc có khác biệt không.

Ví dụ, nếu nhiều trace lỗi đều có node `payment-service` với status `ERROR`, trong khi trace thành công không có lỗi ở nhánh này, đó là dấu hiệu cần kiểm tra dependency thanh toán. Tuy nhiên, một node lỗi không tự chứng minh service đó là nguyên nhân gốc: lỗi có thể được truyền từ downstream khác hoặc do timeout từ caller. Cần mở span và đọc error details.

Đồ thị cũng giúp nhận ra các mẫu cấu trúc như một service được gọi lặp lại, một nhánh có nhiều tầng trung gian hoặc một vòng gọi bất thường. Đối chiếu span ID, parent span ID và operation name trước khi kết luận có recursion hay duplicate instrumentation.

## 4. Flame graph biểu diễn thời gian như thế nào?

Flame graph là cách trình bày phân cấp các thao tác dưới dạng những khối xếp chồng. Trong góc nhìn dựa trên trace, các khối có thể tương ứng với span và quan hệ lồng nhau; độ rộng hoặc vị trí được diễn giải theo quy ước của giao diện, thường nhằm làm nổi bật phần thời gian mà một nhánh chiếm trong trace.

Khi đọc flame graph của trace:

- Bắt đầu từ root hoặc khối đại diện cho toàn bộ request.
- Đi xuống các khối con để xác định thao tác nào nằm trong thời gian của parent.
- Quan sát khối rộng hoặc kéo dài để tìm nhánh đáng chú ý.
- So sánh khối con với parent để tránh cộng trùng thời gian lồng nhau.
- Chọn khối để mở span tương ứng và xem duration/attributes chính xác.

**Flame graph của trace không đồng nghĩa với CPU profiling flame graph.** Profiling flame graph thường tổng hợp stack samples và độ rộng biểu diễn số mẫu hoặc tỷ trọng CPU time. Flame graph dựa trên trace biểu diễn các span và thời gian/quan hệ trong request. Một span HTTP kéo dài có thể chủ yếu chờ network hoặc dependency; nó không chứng minh thread đã tiêu thụ CPU trong toàn bộ khoảng đó.

Giao diện Jaeger và các bản dựng UI có thể khác nhau về việc cung cấp flame graph, tên tab, cách tính độ rộng và tương tác. Nếu phiên bản đang dùng không có flame graph tích hợp, có thể dùng trace graph/timeline hoặc một công cụ trực quan hóa tương thích; cần ghi rõ nguồn dữ liệu và semantics thay vì coi mọi flame graph có cùng ý nghĩa.

## 5. Dùng flame graph để tìm nhánh chiếm thời gian

Giả sử root span `POST /orders` kéo dài 1.200 ms. Hai nhánh inventory và pricing chạy song song; inventory mất 250 ms, pricing mất 120 ms. Sau khi cả hai hoàn tất, payment chạy 800 ms. Flame graph có thể làm nổi bật nhánh payment là phần chiếm tỷ trọng lớn trong request.

Một cách phân tích:

1. Xác định tổng duration của root span.
2. Nhìn các nhánh con để tìm phần chiếm nhiều thời gian nhất.
3. Xác định nhánh đó có nằm trên critical path hay chạy song song và hoàn tất sớm.
4. Mở span dài để tách thời gian chờ network, database, queue hoặc xử lý ứng dụng.
5. So sánh nhiều trace để biết đây là vấn đề thường xuyên hay một request bất thường.

Không nên chỉ chọn khối rộng nhất rồi kết luận đó là bottleneck. Một nhánh dài có thể chạy song song và kết thúc trước nhánh khác; một span con có thể nằm hoàn toàn trong duration của parent. Critical path phụ thuộc quan hệ và thứ tự thực thi, không chỉ phụ thuộc kích thước khối.

## 6. Bảng thống kê span giúp trả lời điều gì?

Bảng thống kê có thể hiển thị từng span hoặc dữ liệu đã được nhóm theo service/operation. Với danh sách span của một trace, các cột hữu ích gồm:

| Cột | Ý nghĩa |
|---|---|
| Service | Service phát ra span |
| Operation/Span name | Tên thao tác |
| Span kind | `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Start time/offset | Thời điểm hoặc độ lệch so với đầu trace |
| Duration | Thời gian span tồn tại |
| Status | `OK`, `ERROR` hoặc `UNSET` |
| Parent span ID | Span cha, nếu có |
| Tags/attributes | Metadata để lọc hoặc giải thích hành vi |

Với dữ liệu tổng hợp qua nhiều trace, bảng có thể có số lần gọi, error rate, average hoặc percentile duration. Các số liệu này cần được tính từ tập trace đủ đại diện hoặc từ metrics/service graph backend. Không phải mọi bảng trong Jaeger UI đều cung cấp thống kê tổng hợp p95/p99; khả năng cụ thể phụ thuộc phiên bản, loại bảng và nguồn dữ liệu được kết nối.

## 7. Sắp xếp và lọc bảng để tìm span đáng chú ý

Khi có nhiều span, hãy dùng các cột để ưu tiên điều tra:

- Sắp xếp duration giảm dần để tìm span dài.
- Lọc status `ERROR` để tập trung vào span lỗi.
- Nhóm theo service hoặc operation để tìm service có nhiều span chậm.
- Lọc span kind `CLIENT` để xem dependency gọi ra ngoài.
- So sánh start offset để phát hiện thao tác bắt đầu muộn.
- Lọc theo route, version hoặc environment nếu attributes đã được chuẩn hóa.

Ví dụ bảng rút gọn:

| Service | Operation | Kind | Duration | Status |
|---|---|---|---:|---|
| order-service | `POST /orders` | SERVER | 1.200 ms | OK |
| inventory-service | `reserve` | CLIENT | 250 ms | OK |
| pricing-service | `calculate` | CLIENT | 120 ms | OK |
| payment-service | `authorize` | CLIENT | 800 ms | ERROR |
| payment-db | `SELECT payment` | CLIENT | 610 ms | ERROR |

Trong ví dụ, payment và database là các span cần mở trước. Nhưng duration 610 ms của database nằm bên trong khoảng 800 ms của payment; không cộng chúng thành 1.410 ms. Bảng giúp tìm ứng viên, còn timeline và graph giúp xác định quan hệ và mức đóng góp vào latency.

## 8. Thống kê theo một trace và thống kê qua nhiều trace

Hai loại thống kê này trả lời các câu hỏi khác nhau:

**Trong một trace:** đếm span, phân bố span theo service, duration từng span, số span lỗi, độ sâu cây và các nhánh. Đây là cách hiểu một request cụ thể.

**Qua nhiều trace:** số request, số lần gọi service, error rate, latency distribution và xu hướng theo thời gian. Đây là cách hiểu hành vi hệ thống trong một khoảng thời gian.

Trace storage thường tối ưu cho việc lưu và truy vấn trace; metrics backend thường phù hợp hơn để tính toán time series, histogram và percentile trên lượng request lớn. Nếu cần bảng thống kê p95/p99 theo service, hãy xác định nguồn dữ liệu, cửa sổ thời gian, sampling bias và cách tính percentile. Không nên lấy một số ít trace được sampling rồi coi percentile của chúng là latency distribution chính xác của toàn bộ traffic.

## 9. Sampling ảnh hưởng đến đồ thị và bảng thống kê

Các góc nhìn chỉ có thể hiển thị dữ liệu đã được thu thập và lưu. Head sampling có thể bỏ toàn bộ trace trước khi gửi đến Jaeger; tail sampling hoặc filter trong Collector có thể loại trace/span trước exporter. Vì vậy:

- Đồ thị có thể thiếu một service dù service đó thực sự tham gia request.
- Flame graph có thể thiếu nhánh hoặc thể hiện thời gian không đầy đủ.
- Bảng thống kê span có thể đếm ít hơn số thao tác thực tế.
- Thống kê qua nhiều trace có thể bị thiên lệch nếu sampling không đồng đều theo service, route hoặc loại request.

Khi so sánh số liệu, cần ghi nhận sampling policy, tỷ lệ sampling và khoảng thời gian. Nếu dùng tail sampling ưu tiên trace lỗi, tập trace lưu trữ không còn là mẫu ngẫu nhiên của traffic; error rate tính từ trace đã lưu có thể cao hơn error rate thực tế. Dùng metrics độc lập để đo tỷ lệ lỗi tổng thể.

## 10. Quy trình kết hợp graph, flame graph và bảng thống kê

Một quy trình điều tra có thể thực hiện theo thứ tự:

1. **Chọn trace:** tìm theo service, operation, thời gian, duration hoặc trace ID.
2. **Đọc graph:** xác định root, dependency, nhánh lỗi và quan hệ parent-child.
3. **Đọc flame graph:** nhận diện nhánh chiếm thời gian và xem nó có nằm trên critical path không.
4. **Mở bảng span:** sắp xếp theo duration, lọc error và so sánh service/operation.
5. **Mở chi tiết span:** đọc attributes, events, status, parent ID và resource attributes.
6. **Đối chiếu nhiều trace:** xác nhận vấn đề có lặp lại ở cùng operation hoặc version không.
7. **Đối chiếu metrics/logs:** xác định phạm vi ảnh hưởng và sự kiện cụ thể cùng trace ID.

Ví dụ, graph cho thấy payment-service là dependency của order-service; flame graph cho thấy nhánh payment chiếm phần lớn thời gian; bảng span cho thấy `authorize` có status `ERROR` và duration cao. Mở span đó để đọc response code, error type và events; sau đó tìm log theo trace ID và kiểm tra metrics của payment-service. Ba góc nhìn cùng hỗ trợ một giả thuyết, nhưng nguyên nhân vẫn cần được xác minh bằng dữ liệu chi tiết.

## 11. Các giới hạn khi diễn giải trực quan hóa

| Dấu hiệu | Kết luận không nên vội đưa ra | Điều cần xác minh |
|---|---|---|
| Node lớn hoặc nổi bật | Service đó chắc chắn là nguyên nhân gốc | Node đại diện span hay service; kích thước biểu diễn duration, count hay metric nào |
| Hai node nối nhau | Có quan hệ parent-child trực tiếp | Edge là parent, link hay dependency tổng hợp |
| Khối flame graph rộng | Thread tiêu thụ CPU trong toàn khoảng | View dựa trên trace hay profiler; độ rộng có semantics gì |
| Duration lớn nhất đứng đầu bảng | Đây là critical path | Span có chạy song song và kết thúc trước nhánh khác không |
| Bảng có ít span | Ứng dụng tạo ít span | Sampling, filter, exporter drops hoặc thiếu instrumentation |
| Service graph không có dependency | Service không gọi nhau | Khoảng thời gian, metrics/service graph pipeline và sampling có đủ dữ liệu không |
| Error rate trong trace cao | Toàn hệ thống có error rate tương ứng | Trace có được tail-sample ưu tiên lỗi hay không; đối chiếu metrics backend |

Giao diện trực quan hóa có thể thay đổi theo phiên bản Jaeger v2/UI, backend và tính năng được bật. Khi viết runbook hoặc so sánh ảnh chụp giữa các môi trường, cần ghi rõ phiên bản và loại view đang sử dụng.

## 12. Ví dụ điều tra dependency chậm

Giả sử p95 của `POST /orders` tăng sau một lần triển khai. Người vận hành mở một trace đại diện:

- Trace graph cho thấy order-service gọi inventory, pricing và payment.
- Flame graph cho thấy nhánh payment chiếm phần lớn khoảng thời gian request.
- Bảng span xếp `payment-service.authorize` và `payment-db.SELECT` ở đầu theo duration.
- Chi tiết span cho thấy payment có status `ERROR`, response code 504 và event timeout.

Tiếp theo, so sánh trace của phiên bản trước và sau triển khai, kiểm tra log theo trace ID và xem metrics latency/error rate của payment. Nếu nhiều trace cùng có mẫu này, giả thuyết dependency payment chậm được củng cố. Nếu chỉ một trace có vấn đề, kiểm tra retry, một instance cụ thể hoặc sự cố tạm thời.

Không nên cộng duration của payment và database nếu database span nằm bên trong payment span. Cũng không nên kết luận toàn bộ traffic lỗi chỉ từ trace được giữ nếu policy sampling ưu tiên lỗi.

## 13. Thực hành tốt

- Xác định rõ đang xem trace graph, service dependency graph hay một view tổng hợp khác.
- Dùng graph để hiểu quan hệ và topology; kiểm tra parent span ID/span link trước khi suy luận nhân quả.
- Dùng flame graph để định vị nhánh chiếm thời gian, nhưng phân biệt trace flame graph với CPU profiling flame graph.
- Dùng bảng để sắp xếp duration, lọc lỗi và so sánh service/operation; mở chi tiết span để xác nhận.
- Không cộng duration của span lồng nhau hoặc chồng lấn để tính latency tổng.
- Đánh giá critical path dựa trên dependency và thứ tự thực thi, không chỉ dựa vào node/khối lớn nhất.
- Ghi nhận sampling policy khi diễn giải thống kê; dùng metrics backend cho tỷ lệ và percentile của toàn traffic.
- Chuẩn hóa `service.name`, `service.version`, route và resource attributes để nhóm dữ liệu nhất quán.
- Đối chiếu trace với logs/metrics qua trace ID, span ID, service và khoảng thời gian.
- Kiểm tra tính năng trực quan hóa có trong phiên bản Jaeger UI đang triển khai; không giả định mọi bản dựng có cùng tab hoặc cùng semantics.

## 14. Tóm tắt

Đồ thị, flame graph và bảng thống kê cung cấp ba góc nhìn khác nhau khi phân tích trace. Trace graph làm rõ node span và quan hệ parent-child; service dependency graph tổng hợp quan hệ giữa service qua nhiều trace. Flame graph giúp nhận diện nhánh và phần thời gian chiếm ưu thế, nhưng không nên nhầm với CPU profiling flame graph. Bảng thống kê hỗ trợ lọc, sắp xếp và so sánh span hoặc số liệu đã tổng hợp.

Hãy bắt đầu bằng graph để hiểu cấu trúc, dùng flame graph để tìm nhánh cần điều tra, rồi dùng bảng và chi tiết span để xác nhận duration, status, attributes và events. Luôn xét sampling, độ đầy đủ của trace và nguồn dữ liệu thống kê. Trong Jaeger v2, kết hợp các góc nhìn này với metrics và logs giúp chuyển từ một hình ảnh tổng quan sang bằng chứng cụ thể về dependency hoặc thao tác gây chậm.
