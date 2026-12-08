# Đánh giá chi phí dựng trace lớn trên query service và trình duyệt

Một trace lớn có thể làm chậm cả Jaeger Query service lẫn trình duyệt của người điều tra. Query service phải tìm và đọc span từ storage, giải mã dữ liệu, tập hợp chúng thành một trace và tạo response. Trình duyệt tiếp tục tải payload, phân tích JSON, dựng quan hệ cha-con, tính vị trí hiển thị và render timeline hoặc graph. Vì vậy, một truy vấn có thể trả lời chậm dù storage vẫn hoạt động, hoặc backend trả nhanh nhưng tab trình duyệt tăng memory và không phản hồi.

Với Jaeger v2, cần đánh giá toàn bộ chi phí từ truy vấn đến giao diện. Không dùng riêng số lượng span làm thước đo: hai trace có cùng số span nhưng khác kích thước attributes, events, links, độ sâu cây hoặc fan-out có thể có chi phí rất khác. Bài viết này xây dựng mô hình đo, cách tạo workload đại diện, cách profiling backend và browser, cùng các biện pháp giới hạn và tối ưu mà không làm sai ý nghĩa trace.

## 1. Trace lớn tạo chi phí ở những đâu?

Một trace thường gồm nhiều span liên kết bằng trace ID, span ID và parent span ID. Mỗi span có thể chứa resource attributes, span attributes, events, links, status và timestamps. Khi số span hoặc payload tăng, chi phí xuất hiện ở nhiều tầng:

~~~text
Browser / Jaeger UI
  | 1. Gửi truy vấn theo trace ID
  v
Ingress / Query service
  | 2. Xác thực, kiểm tra request và điều phối
  v
Storage backend
  | 3. Tìm index và đọc span/documents
  v
Query service
  | 4. Decode, nhóm span, dựng trace response
  v
Network
  | 5. Truyền payload tới trình duyệt
  v
Browser
  | 6. Parse, tạo model, dựng quan hệ và layout
  v
UI
     7. Render timeline, graph, attributes và events
~~~

Mỗi bước có thể trở thành nút thắt. Query service có thể bị giới hạn bởi storage I/O, CPU giải mã, memory để giữ kết quả hoặc bandwidth. Browser có thể bị giới hạn bởi parse JSON, cấp phát object, tính layout, số node DOM, xử lý event và memory của tab.

Đánh giá cần đo riêng:

- Thời gian Query service xử lý request.
- Thời gian storage đọc dữ liệu.
- Kích thước response sau serialization và compression.
- Thời gian truyền response.
- Thời gian browser parse và tạo model.
- Thời gian dựng graph/timeline và render lần đầu.
- Memory peak ở Query service và browser.
- Khả năng tương tác sau khi trace đã hiển thị.

## 2. Những yếu tố làm trace trở nên đắt

Số span là yếu tố dễ nhìn thấy nhất nhưng chưa đủ để dự báo chi phí.

| Đặc điểm trace | Ảnh hưởng backend | Ảnh hưởng trình duyệt |
|---|---|---|
| Số span lớn | Nhiều bản ghi phải đọc, decode và serialize | Nhiều hàng, node và quan hệ cần dựng |
| Attributes nhiều hoặc giá trị dài | Tăng bytes đọc, cấp phát và response size | Tăng parse time, memory và nội dung hiển thị |
| Nhiều events | Payload lớn và nhiều nested objects | Event list dài, panel chi tiết nặng |
| Nhiều links | Tăng dữ liệu và quan hệ cần giữ | Tăng chi phí hiển thị/điều hướng nếu UI trình bày links |
| Trace có fan-out cao | Có thể đọc nhiều span từ nhiều service | Graph nhiều nhánh, khó bố trí |
| Cây span sâu | Cần giữ quan hệ cha-con và thứ tự | Timeline nhiều tầng và thao tác cuộn sâu |
| Nhiều service | Có thể truy vấn nhiều phân vùng/index tùy backend | Legend, service grouping và màu sắc phức tạp |
| Payload có chuỗi lớn | Tăng I/O, decode và serialize | Chuỗi chiếm memory, panel attributes khó render |

Một trace có 5.000 span và mỗi span chứa vài attributes ngắn có thể nhẹ hơn trace 1.000 span với event payload lớn và stack trace dài. Do đó, cần đo cả số span, số byte và cấu trúc dữ liệu.

## 3. Mô hình chi phí end-to-end

Thời gian người dùng chờ có thể phân rã thành:

\[
T_{total} =
T_{queue} + T_{storage} + T_{decode} + T_{assemble}
+ T_{serialize} + T_{network} + T_{browser}
\]

Trong đó:

- T_queue: thời gian chờ ở ingress, worker pool hoặc Query service.
- T_storage: thời gian index lookup và đọc span.
- T_decode: giải mã dữ liệu từ storage.
- T_assemble: nhóm span, sắp xếp và liên kết parent/child.
- T_serialize: tạo response JSON hoặc payload giao thức.
- T_network: truyền response tới browser.
- T_browser: parse, dựng model, layout và render.

Đây là mô hình phân tích, không phải công thức latency chính xác của mọi backend. Một số bước có thể chồng lấp hoặc được cache. Cần dùng trace/profile/metrics để xác định thời gian thực tế.

Chi phí bộ nhớ cũng xuất hiện ở nhiều nơi:

- Storage backend giữ page cache, index và buffer.
- Query service giữ dữ liệu đọc được, đối tượng span và response buffer.
- Proxy có thể buffer request/response.
- Browser giữ raw response, object graph, state UI và DOM/layout structures.

Khi một response 20 MB được parse, memory browser có thể tăng nhiều hơn 20 MB do object overhead, string representation, arrays và dữ liệu UI phát sinh. Không dùng một hệ số cố định; đo heap thực tế trên browser và workload cụ thể.

## 4. Đo kích thước trace thay vì chỉ đếm span

Đối với mỗi trace mẫu, thu thập:

- Tổng số span.
- Tổng số service và operation.
- Tổng số attributes, events và links.
- Kích thước trung bình và lớn nhất của attribute value.
- Tổng kích thước response không nén.
- Kích thước truyền qua mạng sau compression nếu có.
- Độ sâu cây lớn nhất và số child span lớn nhất của một parent.
- Số span không có parent trong payload hoặc có quan hệ không đầy đủ.

Có thể phân nhóm trace theo percentile kích thước:

| Nhóm | Tiêu chí gợi ý |
|---|---|
| Nhỏ | Gần percentile thấp của workload thực |
| Điển hình | Xung quanh p50 |
| Lớn | p90 hoặc p95 theo span count/response bytes |
| Rất lớn | p99 hoặc trace vượt giới hạn vận hành |

Không đặt ngưỡng span count chung cho mọi hệ thống. Một backend có thể xử lý nhiều span nhỏ nhanh hơn ít span chứa payload lớn. Hãy theo dõi đồng thời span count và response bytes.

## 5. Chi phí tại Query service

Khi nhận yêu cầu lấy trace, Query service cần xác định dữ liệu trong storage. Backend có thể lưu span theo document, row, partition hoặc cấu trúc khác. Query service thực hiện index lookup, đọc các bản ghi liên quan, giải mã và chuyển về mô hình trace phục vụ UI.

Các điểm gây chậm thường gặp:

- Index lookup không chọn lọc hoặc index thiếu.
- Trace phân tán trên nhiều shard/partition hoặc segment.
- Storage có disk latency cao hoặc cache miss.
- Query service phải đọc lượng lớn document/span.
- Decode/transform tốn CPU.
- Memory pressure hoặc garbage collection tăng.
- Serialize response lớn.
- Nhiều truy vấn trace lớn đồng thời làm cạn worker/connections.

Tách thời gian storage khỏi thời gian Query service nếu backend có metrics tương ứng. Nếu storage latency thấp nhưng Query request vẫn chậm, profile CPU, allocation, decode và serialization. Nếu storage latency cao, kiểm tra backend index, shard/partition, disk, cache và concurrency.

## 6. Chi phí dựng trace trong Query service

Sau khi đọc dữ liệu, Query service cần trả các span với định danh và quan hệ đủ để UI hiển thị. Những công việc có thể bao gồm:

- Chuyển đổi kiểu dữ liệu từ storage model sang trace model.
- Gom span theo trace ID.
- Giữ resource/service metadata.
- Bảo toàn parent span ID, events, links và status.
- Sắp xếp hoặc chuẩn hóa dữ liệu theo thời gian.
- Serialize response và xử lý lỗi một phần.

Với N span, các bước duyệt tuyến tính thường có chi phí tăng theo N, nhưng một số bước phụ thuộc cấu trúc quan hệ, sorting và implementation. Ví dụ, sort span theo timestamp thường có chi phí xấp xỉ N log N; việc dựng map span ID có thể gần tuyến tính khi hash lookup phù hợp. Không giả định thuật toán nội bộ của Jaeger v2 chỉ từ mô hình này; dùng profiling trên phiên bản thực tế để xác định.

Các trace có timestamp không nhất quán, parent span bị thiếu hoặc dữ liệu bất thường có thể làm logic xử lý phức tạp hơn. Query service không nên phải sửa semantics của trace để làm giao diện đẹp hơn; kiểm tra instrumentation và collector trước khi áp dụng transform.

## 7. Chi phí response và network

Response lớn làm tăng:

- Thời gian serialize ở Query service.
- CPU để nén nếu bật compression.
- Băng thông giữa Query service và ingress.
- Buffer memory tại proxy.
- Thời gian tải trên mạng người dùng.
- Thời gian browser parse.

Đo cả response bytes và transfer size. Compression có thể giảm bandwidth nhưng tiêu tốn CPU ở cả phía nén và giải nén. Với response chủ yếu là JSON keys lặp lại, compression thường có lợi; tuy nhiên cần benchmark với dữ liệu thật và concurrency thực tế.

Kiểm tra reverse proxy/gateway:

- Response buffering có giới hạn không?
- Có timeout thấp hơn thời gian Query service xử lý trace lớn không?
- Có giới hạn response size hoặc upstream buffer không?
- Compression có được bật đúng và không nén hai lần không?
- Connection timeout và idle timeout có phù hợp không?
- Có cắt response khi client tải chậm không?

Một HTTP 502 hoặc 504 khi mở trace lớn có thể đến từ gateway timeout dù Query service vẫn tiếp tục xử lý. Đối chiếu access log của proxy với Query logs và storage metrics để xác định tầng gây lỗi.

## 8. Chi phí trong trình duyệt

Sau khi tải response, browser phải biến payload thành cấu trúc có thể tương tác. Các công việc có thể gồm:

1. Nhận bytes và giải nén nếu response compressed.
2. Parse JSON thành object.
3. Tạo map span ID và tra parent-child relationship.
4. Nhóm span theo service, operation hoặc process.
5. Tính vị trí thời gian trên timeline.
6. Tạo graph hoặc cấu trúc hiển thị quan hệ.
7. Render hàng, node, label, tooltip và panel chi tiết.
8. Giữ state phục vụ filter, collapse, sort và selection.

Browser memory không chỉ là raw response. Object graph, các map/index phụ, component state, DOM nodes và layout cache có thể làm heap tăng đáng kể. Trace quá lớn có thể khiến tab lag, tăng garbage collection, mất tương tác hoặc bị browser tab discard.

Các dấu hiệu:

- Network request hoàn tất nhanh nhưng UI còn spinner lâu.
- CPU tab tăng cao sau khi response tải xong.
- Heap tăng mạnh khi mở trace.
- Scroll hoặc expand/collapse span bị giật.
- Tab báo page unresponsive hoặc bị crash.
- Trace hiển thị nhưng panel attributes/events phản hồi chậm.

## 9. Timeline và graph có chi phí khác nhau

Timeline thể hiện thời gian bắt đầu/kết thúc và quan hệ lồng nhau. Graph thể hiện quan hệ giữa span, service hoặc dependency tùy chế độ xem. Cấu trúc cây sâu gây khó đọc timeline; fan-out lớn gây nhiều node/edge trên graph.

Chi phí layout graph có thể phụ thuộc số node, số cạnh và thuật toán bố trí. Một số thuật toán layout có thể tăng nhanh hơn tuyến tính khi graph dày hoặc có nhiều giao cắt. Đây là đặc điểm của bài toán visualization nói chung; không suy ra Jaeger UI đang dùng một thuật toán cụ thể nếu chưa profile source/build tương ứng.

Timeline cũng có thể tốn kém khi UI tạo một DOM element cho từng span hoặc phải tính toán nhiều hàng. Nếu giao diện hỗ trợ virtualization hoặc collapse groups, chúng có thể giảm số phần tử cần render cùng lúc. Kiểm tra behavior của đúng Jaeger UI version; không giả định mọi phiên bản có virtualization.

## 10. Đánh giá theo workload có kiểm soát

Tạo một bộ trace tổng hợp có cấu trúc khác nhau:

| Workload | Đặc điểm | Mục tiêu |
|---|---|---|
| A | Nhiều span nhỏ, cây nông | Đo chi phí theo span count |
| B | Ít span hơn nhưng nhiều attributes/events | Đo chi phí payload |
| C | Cây sâu, nhiều parent-child levels | Đo timeline và quan hệ |
| D | Fan-out rộng, nhiều service | Đo graph/layout |
| E | Một số span có attribute value dài | Đo serialize, network và browser memory |
| F | Trace lớn được truy vấn đồng thời | Đo contention và throughput |

Giữ các biến khác ổn định:

- Cùng phiên bản Jaeger v2 và storage backend.
- Cùng cấu hình Query service, proxy và browser.
- Cùng mức tải nền và dataset.
- Cùng network path.
- Cùng browser version, máy và giới hạn tài nguyên.

Chạy nhiều lần, bỏ qua lần đầu nếu có cold cache và ghi riêng kết quả cold/warm. Không so sánh một lần chạy trên máy developer với một lần chạy trên node production khác cấu hình.

## 11. Các chỉ số cần ghi trong benchmark

### Backend

- Query request count và error rate.
- Query latency p50/p95/p99.
- Storage read latency và số document/row đọc nếu backend cung cấp.
- CPU time, heap/RSS và allocation rate.
- Garbage collection pause/time.
- Active requests và concurrency.
- Response bytes, compression ratio và serialization duration nếu có.
- Timeout, cancellation và proxy upstream errors.

### Browser

- Navigation/request start và response end.
- Response transfer size và decoded size.
- Parse/long-task duration.
- Main-thread blocking time.
- Heap size trước và sau khi mở trace.
- DOM node count nếu phù hợp.
- Thời gian tới lần render hữu ích đầu tiên.
- Interaction latency khi scroll, filter, collapse hoặc chọn span.

### Người dùng

- Thời gian từ click tới khi thấy trace có thể đọc được.
- Thời gian tới khi chọn được span và mở panel chi tiết.
- Tỷ lệ truy vấn lớn timeout hoặc tab không phản hồi.
- Số lần phải tải lại trang.

Không chỉ đo thời gian HTTP request. Với người dùng, trace chỉ sẵn sàng khi giao diện hiển thị và tương tác được.

## 12. Profiling Query service

Thực hiện profiling trong staging hoặc môi trường được kiểm soát:

1. Chọn trace ID đại diện cho workload nhỏ, điển hình và rất lớn.
2. Ghi baseline query latency, CPU và memory.
3. Gửi một truy vấn đơn để xác định cost không có contention.
4. Profile CPU để tìm decode, transform, sorting hoặc serialization hotspots.
5. Profile heap/allocation để phát hiện object được tạo lặp hoặc giữ quá lâu.
6. Tăng concurrency từ từ và quan sát queue, storage connections và memory.
7. So sánh response size và storage read metrics.
8. Lặp lại sau mỗi thay đổi cấu hình hoặc phiên bản.

Nếu Jaeger v2 build có pprof hoặc endpoint profiling khác, chỉ bật trong môi trường kiểm soát, giới hạn network access và tắt sau khi thu thập. Không expose profiling endpoint ra Internet hoặc mạng người dùng. Tên endpoint và khả năng bật profile phụ thuộc distribution.

Phân biệt memory leak với memory peak hợp lệ. Một request trace lớn có thể làm heap tăng tạm thời rồi giảm sau GC; leak thể hiện xu hướng retained heap tăng qua nhiều chu kỳ tương tự. Dùng heap profile và nhiều lần lặp để xác nhận.

## 13. Profiling trình duyệt

Dùng Browser Developer Tools với một trace mẫu:

- **Network:** xem request duration, response size, compression và waterfall.
- **Performance:** ghi profile lúc mở trace, parse, layout và tương tác.
- **Memory:** chụp heap snapshot trước/sau, kiểm tra retained objects.
- **Rendering:** quan sát long tasks, layout và paint nếu công cụ hỗ trợ.
- **Console:** kiểm tra lỗi parse, render hoặc request bị hủy.

Thực hiện cùng một trace trên một máy tham chiếu có cấu hình đã biết. Đóng các tab nặng khác và lặp lại vài lần. Nếu network nhanh nhưng main thread bận, tối ưu payload hoặc rendering; nếu network chậm, kiểm tra Query service, compression và đường truyền.

Không gửi heap snapshot chứa trace production hoặc dữ liệu nhạy cảm ra ngoài môi trường được phép. Snapshot có thể chứa URL, user ID, exception, SQL và attributes của span.

## 14. Ví dụ đo response bằng curl

Có thể đo thời gian và kích thước phản hồi HTTP từ môi trường có quyền truy cập:

~~~bash
curl -sS -o /tmp/trace-response.json \
  -w 'status=%{http_code} total=%{time_total}s size=%{size_download}B starttransfer=%{time_starttransfer}s\n' \
  'https://jaeger.example.internal/trace/TRACE_ID'

wc -c /tmp/trace-response.json
~~~

URL trên chỉ minh họa cách đo một request HTTP. Route Query/API thực tế phải được lấy từ đúng Jaeger UI/API version; một số UI route trả HTML thay vì trace JSON. Để đo Query response, gọi đúng endpoint truy vấn được triển khai và dùng trace ID mẫu. Nếu endpoint yêu cầu authentication, dùng credential an toàn trong môi trường test, không ghi token vào command history.

curl đo thời gian HTTP từ client command-line, không đo thời gian parse và render browser. Để tách server processing khỏi network, cần đối chiếu Query service metrics/logs, proxy timing và browser performance profile.

## 15. Kiểm soát truy vấn và giới hạn kích thước

Trace lớn có thể tiêu thụ tài nguyên bất thường hoặc được dùng để gây quá tải Query service. Cần có giới hạn ở nhiều lớp:

- Giới hạn concurrency của truy vấn nặng.
- Timeout và cancellation cho request.
- Giới hạn response bytes hoặc giới hạn kết quả nếu API/backend hỗ trợ.
- Rate limit theo user/tenant.
- Giới hạn thời gian truy vấn và filter tìm kiếm.
- Hạn chế số trace trả về trong search result.
- Bảo vệ Query service khỏi client tải lại trace liên tục.

Không giả định Jaeger v2 có một tham số chung để giới hạn số span trong một trace response. Khả năng và tên cấu hình phụ thuộc Query service, storage plugin và phiên bản. Nếu không có giới hạn native, đặt quota hoặc admission control ở gateway/application layer; tránh cắt ngẫu nhiên một trace mà không thông báo vì sẽ làm sai quan hệ.

## 16. Tối ưu dữ liệu ở nguồn

Cách hiệu quả nhất để giảm chi phí dựng trace là tránh tạo payload không cần thiết:

- Không đưa nội dung request/response lớn vào span attributes.
- Tránh lưu SQL statement đầy đủ hoặc dữ liệu nhạy cảm.
- Chuẩn hóa route và operation name.
- Giới hạn số events cho vòng lặp hoặc batch lớn.
- Dùng span links khi mô hình công việc phù hợp thay vì tạo một cây parent-child giả tạo.
- Tạo span cho đơn vị công việc có ý nghĩa, không tạo span cho từng thao tác rất nhỏ nếu không cần.
- Dùng sampling policy phù hợp với mục tiêu điều tra và chi phí.

Không xóa span chỉ để làm trace nhỏ hơn nếu chúng cần thiết để xác định latency hoặc lỗi. Giữ span quan trọng ở ranh giới service, dependency và thao tác có ý nghĩa; giảm dữ liệu dư thừa trong attributes/events.

## 17. Sampling và giới hạn của trace lớn

Sampling giảm số trace được lưu nhưng làm thay đổi tập dữ liệu có thể truy vấn. Head sampling quyết định sớm ở SDK; tail sampling có thể giữ trace theo điều kiện sau khi Collector đã nhận các span cần thiết. Chọn sampling cần cân nhắc:

- Trace lỗi và latency cao có được giữ đủ không?
- Có giữ các request hiếm nhưng quan trọng không?
- Trace lớn có bị giới hạn hoặc từ chối ở tầng nào không?
- Tail sampler có đủ memory và decision wait time cho trace nhiều span không?
- Các span cùng trace có được route tới đúng sampler instance không?

Sampling không phải cơ chế thay thế giới hạn response hoặc bảo vệ Query service. Nó kiểm soát dữ liệu được giữ từ nguồn; một trace đã được giữ vẫn có thể rất lớn. Với trace đặc biệt lớn, cần quy tắc instrumentation, quota và truy vấn riêng.

## 18. Cache và truy vấn lặp

Cache ở storage, Query service, proxy hoặc browser có thể làm lần truy vấn lặp nhanh hơn, nhưng cache behavior phụ thuộc implementation và cấu hình. Không giả định Jaeger UI hoặc Query service cache toàn bộ trace theo mặc định.

Khi benchmark, phân biệt:

- Cold query: cache chưa có dữ liệu.
- Warm query: storage/page cache hoặc cache tầng khác đã được làm nóng.
- Concurrent query: nhiều người dùng mở cùng hoặc các trace lớn khác nhau.

Nếu thêm cache ở proxy, cân nhắc quyền truy cập và tenant. Không cache response trace nhạy cảm ở shared cache mà không có cache key và authorization semantics đúng. Trace data có thể bị xóa theo retention; cache không được làm người dùng thấy dữ liệu đã hết quyền hoặc đã bị xóa.

## 19. Tối ưu ở browser và UX

Nếu browser là nút thắt:

- Giảm payload bằng cách loại attributes/events dư thừa tại nguồn.
- Dùng grouping/collapse nếu UI version hỗ trợ.
- Chỉ mở panel chi tiết cho span đang chọn thay vì render mọi attribute cùng lúc.
- Ưu tiên virtualization cho danh sách dài nếu UI hỗ trợ.
- Tránh tạo graph chi tiết khi người dùng chỉ cần timeline.
- Hiển thị cảnh báo trace rất lớn và thời gian tải dự kiến dựa trên số đo.
- Cung cấp link tới span hoặc time range khi giao diện hỗ trợ, thay vì bắt người dùng mở mọi phần cùng lúc.

Các đề xuất về virtualization, lazy rendering và collapse phụ thuộc khả năng UI cụ thể. Nếu Jaeger UI hiện tại không hỗ trợ, không giả định có thể bật bằng một config flag. Có thể cần nâng cấp phiên bản hoặc đóng góp thay đổi riêng; trước hết đo bottleneck để tránh tối ưu nhầm.

## 20. Kiểm thử tải và xác định ngưỡng vận hành

Thiết kế benchmark theo từng cấp:

1. Tăng span count nhưng giữ payload/span cố định.
2. Tăng attributes/events nhưng giữ span count cố định.
3. Tăng fan-out và depth.
4. Tăng số người dùng truy vấn đồng thời.
5. Thử cold và warm storage.
6. Thử network latency/bandwidth khác nhau.
7. Thử browser trên máy tham chiếu yếu và mạnh.
8. Đo p50/p95/p99, memory peak, timeout và lỗi.

Xác định giới hạn dựa trên SLO truy vấn và tài nguyên:

- Query service p95 dưới mục tiêu.
- Browser first-useful-render dưới mục tiêu.
- Memory peak không gây OOM hoặc tab unresponsive.
- Storage latency không ảnh hưởng ingest.
- Query concurrency không làm ingestion queue tăng bất thường.
- Tỷ lệ timeout/error ở mức chấp nhận.

Không đặt một giới hạn trace size chỉ dựa vào kết quả trên laptop developer. Dùng môi trường gần production, workload đại diện và capacity thực tế.

## 21. Chẩn đoán theo triệu chứng

| Triệu chứng | Nút thắt có thể | Cách xác minh |
|---|---|---|
| Query service phản hồi chậm, CPU cao | Decode, assemble hoặc serialize | CPU profile và Query latency |
| Storage read latency cao | Index, shard, disk hoặc backend saturation | Storage metrics và query profile |
| Query service memory tăng mạnh | Trace object/response buffer lớn hoặc concurrency cao | Heap profile, RSS và active requests |
| HTTP 504 khi mở trace lớn | Query vượt gateway timeout | So sánh upstream timing và Query logs |
| Network tải nhanh nhưng UI treo | Browser parse/layout/render | Performance profile và long tasks |
| Tab crash hoặc memory cao | Object graph/DOM quá lớn | Heap snapshot và browser task manager |
| Graph chậm nhưng timeline ổn | Fan-out/edge layout tốn kém | So sánh trace topology và chế độ view |
| Trace có ít span nhưng response lớn | Attributes/events chứa payload dài | Đo response bytes và phân tích span fields |
| Chỉ chậm khi nhiều người dùng | Query concurrency hoặc storage contention | Load test và connection/queue metrics |
| Trace không đầy đủ sau khi giới hạn | Cắt payload hoặc filter sai | So sánh span count/parent IDs trước và sau |

Khi điều tra, giữ trace ID test, thời gian, Jaeger version, backend, response bytes, browser version và profile. Không đưa raw production trace hoặc heap snapshot chứa dữ liệu nhạy cảm vào nơi chia sẻ không được phép.

## 22. Quy trình đánh giá một trace lớn

1. Chọn trace đại diện và xác nhận không chứa dữ liệu nhạy cảm ngoài phạm vi test.
2. Ghi span count, service count, events, links, attributes và response bytes.
3. Đo query latency và storage read latency.
4. Đo CPU, heap/RSS và allocation của Query service.
5. Đo response transfer size và thời gian qua proxy.
6. Mở trace trong browser tham chiếu và ghi parse/render duration.
7. Ghi heap peak và thời gian tới tương tác hữu ích đầu tiên.
8. Lặp lại với trace nhỏ, điển hình và rất lớn.
9. Thử concurrency để tìm điểm degradation.
10. Xác định ngưỡng và hành động: tối ưu nguồn, tăng capacity, giới hạn concurrency hoặc cải thiện UX.

Lưu kết quả theo phiên bản Jaeger, Collector, storage và browser. Sau khi nâng cấp, chạy lại cùng workload để biết hiệu năng thay đổi do release hay do dữ liệu.

## 23. Checklist production

Trước khi cho phép truy vấn trace lớn trong production:

- Có số đo span count và response bytes, không chỉ trace count.
- Query service có dashboard latency, CPU, memory và concurrency.
- Storage read latency và backend saturation được theo dõi.
- Proxy timeout/response size phù hợp với SLO.
- Browser profile đã được thử trên trace lớn đại diện.
- Có giới hạn concurrency, timeout và rate limit phù hợp.
- Không cắt span tùy tiện làm hỏng quan hệ trace.
- Attributes/events lớn và dữ liệu nhạy cảm được kiểm soát ở nguồn.
- Sampling policy giữ lại dữ liệu cần thiết cho điều tra.
- Có cảnh báo khi Query service hoặc browser-facing request timeout tăng.
- Có quy trình benchmark sau khi nâng cấp Jaeger hoặc storage.
- Có runbook phân biệt backend bottleneck, network bottleneck và browser bottleneck.

## 24. Kết luận

Chi phí dựng trace lớn không chỉ nằm ở storage hoặc số span. Query service phải đọc, decode, tập hợp và serialize dữ liệu; network phải truyền response; browser phải parse, dựng quan hệ, tính layout và render giao diện. Payload nhiều attributes/events, cây sâu, fan-out rộng và truy vấn đồng thời đều có thể làm tăng latency hoặc memory.

Với Jaeger v2, hãy đo riêng từng tầng bằng trace mẫu có cấu trúc đại diện. Dùng metrics và profiling để phân biệt storage, Query service, network và browser; kiểm soát dữ liệu dư thừa ở nguồn, sampling và concurrency; chỉ áp dụng giới hạn hoặc tối ưu UI khi đã xác minh bottleneck. Mục tiêu là giữ trace đủ thông tin để điều tra trong khi thời gian truy vấn và trải nghiệm người dùng vẫn nằm trong ngân sách vận hành.
