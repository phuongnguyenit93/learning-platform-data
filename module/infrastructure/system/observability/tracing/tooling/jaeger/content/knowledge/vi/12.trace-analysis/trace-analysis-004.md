# Đối chiếu thời lượng toàn trace với thời lượng từng span

Khi phân tích trace trong Jaeger v2, con số thời lượng ở phần tổng quan không trả lời được mọi câu hỏi về hiệu năng. Một trace mô tả toàn bộ hành trình của request phân tán; mỗi span mô tả thời gian của một thao tác cụ thể trong hành trình đó. Các span có thể chạy tuần tự, lồng nhau hoặc song song. Vì vậy, thời lượng toàn trace, thời lượng root span, thời lượng span dài nhất và tổng thời lượng của tất cả span là những đại lượng khác nhau.

Đối chiếu đúng các đại lượng này giúp xác định request chậm vì một dependency, vì nhiều thao tác tuần tự, vì chờ đợi giữa các bước hay vì công việc bất đồng bộ tiếp tục sau khi span cha kết thúc. Bài viết hướng dẫn cách đọc timeline, tính các khoảng thời gian, nhận diện overlap và critical path, rồi dùng các sai khác để khoanh vùng nguyên nhân trong Jaeger.

## 1. Ba loại thời lượng cần phân biệt

### Thời lượng của một span

Mỗi span có thời điểm bắt đầu và kết thúc. Duration của span là hiệu giữa hai mốc:

\[
\text{Span duration} = \text{end time} - \text{start time}
\]

Ví dụ, một span bắt đầu lúc 10:00:00.100 và kết thúc lúc 10:00:00.180 có duration 80 ms. Duration này bao gồm thời gian thao tác span đại diện đang diễn ra, kể cả thời gian chờ I/O hoặc dependency nếu instrumentation đặt span bao quanh thao tác đó. Nó không nhất thiết là CPU time.

### Khoảng thời gian bao phủ toàn trace

Để phân tích toàn bộ dữ liệu span đang có, có thể tính khoảng thời gian bao phủ (trace time envelope) từ thời điểm bắt đầu sớm nhất đến thời điểm kết thúc muộn nhất:

\[
\text{Trace envelope} =
\max(\text{end time của các span}) -
\min(\text{start time của các span})
\]

Đại lượng này mô tả khoảng thời gian đồng hồ bao phủ tất cả span quan sát được trong trace. Nó có thể lớn hơn duration của root span nếu một span bất đồng bộ kết thúc sau root, hoặc nếu root span không có trong dữ liệu. Nếu root span có mặt, khoảng bao phủ của toàn bộ trace không thể ngắn hơn khoảng của root span vì root cũng là một phần của tập span.

Giao diện Jaeger hiển thị thời lượng trace theo cách trình bày của phiên bản UI và dữ liệu truy vấn. Khi cần so sánh chính xác, hãy kiểm tra start/end time của các span trong trace thay vì giả định nhãn Duration luôn đồng nghĩa với root span duration. Phân biệt rõ giá trị hiển thị của UI với phép tính envelope mà nhóm đang dùng trong báo cáo.

### Tổng thời lượng của tất cả span

Tổng duration của span là phép cộng duration của từng span:

\[
\text{Sum of span durations} = \sum_{i=1}^{n}\text{duration}(span_i)
\]

Đây là tổng thời gian thao tác được ghi nhận trên các span. Khi nhiều span chạy song song hoặc lồng nhau, các khoảng thời gian bị chồng lấp và được cộng nhiều lần. Vì vậy, tổng duration có thể lớn hơn rất nhiều so với thời gian đồng hồ của toàn trace. Không dùng tổng duration của span như thời gian người dùng đã chờ request hoàn tất.

## 2. Root span, span con và thời lượng toàn trace

Root span thường đại diện cho thao tác cấp cao nhất được instrumentation ghi nhận, chẳng hạn request HTTP vào một dịch vụ. Các span con mô tả những công việc bên trong như gọi service khác, truy vấn database, đọc cache hoặc publish message.

Ví dụ:

~~~text
checkout-api  SERVER  POST /checkout  [0 ms ---------------- 100 ms]
  ├─ auth-service  CLIENT               [5 ms -- 20 ms]
  ├─ inventory     CLIENT               [20 ms -------- 75 ms]
  └─ payment       CLIENT                [30 ms ----------- 90 ms]
       └─ database CLIENT                  [40 ms -- 55 ms]
~~~

Trong ví dụ, root span kéo dài 100 ms. Các span con có duration lần lượt 15 ms, 55 ms, 60 ms và 15 ms. Tổng duration của năm span là 245 ms, nhưng khoảng thời gian đồng hồ của trace chỉ là 100 ms vì các thao tác con chạy chồng lấp bên trong request.

Root span duration hữu ích để đánh giá thời gian thao tác ở ranh giới dịch vụ. Các span con giúp giải thích thời gian đó được sử dụng ở đâu. Tuy nhiên, root span không nhất thiết bao phủ mọi công việc bất đồng bộ được khởi chạy từ request. Nếu tác vụ con tiếp tục sau khi root kết thúc, trace envelope sẽ dài hơn root span duration.

Không phải trace nào cũng có root span trong dữ liệu quan sát. Span gốc có thể bị sampling hoặc filter loại bỏ, instrumentation có thể bắt đầu ở giữa luồng, hoặc dữ liệu đến từ một hệ thống upstream không được instrument. Trong trường hợp đó, đừng gọi span bắt đầu sớm nhất là root nếu quan hệ parent không xác nhận điều đó.

## 3. Vì sao tổng duration có thể lớn hơn thời lượng trace?

Trong một request phân tán, nhiều dependency thường được gọi đồng thời. Ví dụ, dịch vụ checkout gọi inventory và promotion song song. Người dùng chỉ phải chờ đến khi nhánh cần thiết hoàn tất, nhưng mỗi span vẫn ghi toàn bộ thời gian riêng của nó.

~~~text
Thời gian (ms)  0       20       40       60       80      100
                |--------|--------|--------|--------|--------|
Root request    [--------------------------------------------]
Inventory           [------------------------]
Promotion              [------------------------------]
Risk check       [-------------]
~~~

Nếu inventory mất 60 ms, promotion mất 70 ms và risk check mất 25 ms, tổng thời gian thao tác con là 155 ms. Nếu cả ba chạy song song và root kết thúc khi nhánh cuối cùng hoàn tất, thời gian chờ của request có thể xấp xỉ 70 ms cộng overhead, chứ không phải 155 ms.

Ngược lại, nếu các thao tác chạy tuần tự, tổng thời gian trên đường thực thi có thể gần bằng tổng duration của chúng:

~~~text
Root request    [--------------------------------------------]
Validate        [------]
Inventory              [------------]
Payment                            [----------------]
Persist                                              [------]
~~~

Khi phân tích, hãy xem timeline và quan hệ phụ thuộc thay vì cộng duration một cách máy móc. Cùng một tổng duration span có thể tương ứng với request nhanh nhờ chạy song song hoặc request chậm vì các thao tác diễn ra nối tiếp.

## 4. Ví dụ tính toán từ một trace

Giả sử một trace có các span sau. Thời gian được biểu diễn tương đối so với lúc bắt đầu root span:

| Span | Bắt đầu (ms) | Kết thúc (ms) | Duration (ms) |
|---|---:|---:|---:|
| checkout (root) | 0 | 100 | 100 |
| auth call | 5 | 20 | 15 |
| inventory call | 20 | 75 | 55 |
| payment call | 30 | 90 | 60 |
| database query | 40 | 55 | 15 |

Từ bảng này:

- Root span duration: 100 ms.
- Trace envelope: 100 - 0 = 100 ms.
- Span dài nhất: payment call, 60 ms.
- Tổng duration của mọi span: 100 + 15 + 55 + 60 + 15 = 245 ms.
- Tổng duration của các span con: 145 ms.

Kết quả 245 ms không có nghĩa request kéo dài 245 ms. Các span con chạy trong khoảng root 100 ms và có nhiều đoạn chồng lấp. Đây là tổng công việc được ghi nhận trên các span, không phải thời gian đồng hồ đã trôi qua.

### Thời gian riêng của parent (exclusive/self time)

Để ước lượng thời gian trong parent không được bao phủ bởi các span con trực tiếp, hãy lấy duration parent trừ đi **hợp của các khoảng thời gian con** nằm trong parent. Không trừ tổng duration từng child một vì các child có thể overlap.

Trong ví dụ, các child trực tiếp bao phủ:

- auth: 5–20 ms.
- inventory: 20–75 ms.
- payment: 30–90 ms.

Hợp các khoảng này là 5–90 ms, có độ dài 85 ms. Self time ước lượng của checkout là 100 - 85 = 15 ms. Khoảng 40–55 ms của database nằm bên trong payment nên không được trừ lần thứ hai khỏi parent checkout.

Phép tính này chỉ hữu ích khi quan hệ parent-child và timestamp đáng tin cậy, đồng thời tập span con quan sát được tương đối đầy đủ. Nếu span bị sampling, filter hoặc thiếu instrumentation, self time có thể bao gồm cả thời gian thực tế đã dành cho công việc không được ghi lại.

## 5. Đọc timeline trong Jaeger UI

Khi mở một trace trong Jaeger UI, hãy kiểm tra tổng quan trước rồi đi xuống từng span:

1. Ghi trace ID, service và operation của trace.
2. Ghi thời lượng trace được UI hiển thị và thời điểm bắt đầu.
3. Xác định root span dựa trên quan hệ parent, không chỉ dựa vào tên.
4. Đọc duration của root span và span dài nhất.
5. Quan sát vị trí bắt đầu/kết thúc của từng span trên timeline.
6. Tìm các khoảng overlap, khoảng trống và span kết thúc sau parent.
7. Mở chi tiết span để xem kind, status, attributes, events và links.
8. Đối chiếu timestamp với log hoặc metric nếu cần.

Timeline thường biểu diễn vị trí span tương đối với mốc bắt đầu của trace. Thanh span dài thể hiện duration; vị trí ngang thể hiện thời điểm bắt đầu. Các thanh nằm trên cùng khoảng ngang có thể chạy đồng thời. Một span con bắt đầu muộn hơn parent và kết thúc trước parent là cấu trúc thường gặp ở lời gọi đồng bộ.

Tên service và operation giúp xác định tầng nào thực hiện công việc. Span kind cũng cung cấp ngữ cảnh: SERVER thường đại diện xử lý request ở phía nhận; CLIENT thường đại diện lời gọi ra dependency. Một span CLIENT dài có thể bao gồm thời gian chờ mạng, server xử lý và chờ response, không chỉ thời gian CPU ở client.

## 6. Tìm bottleneck từ chênh lệch thời lượng

Không nên chỉ chọn span có duration lớn nhất rồi kết luận đó là bottleneck. Cần xem span nằm trên đường phụ thuộc nào, có overlap với nhánh khác hay không và có nằm trên critical path hay không.

| Quan sát | Cách diễn giải ban đầu | Kiểm tra tiếp |
|---|---|---|
| Một span con gần bằng duration root | Thao tác đó có thể chi phối thời gian request | Kiểm tra dependency latency, retries và server span tương ứng |
| Nhiều span con dài nhưng overlap mạnh | Có thể là fan-out song song | Xác định nhánh kết thúc cuối cùng và dependency thực sự chặn response |
| Các span con nối tiếp nhau | Có thể là chuỗi dependency tuần tự | Cộng thời gian trên đường phụ thuộc và kiểm tra bước chờ giữa chúng |
| Root dài nhưng các span con ngắn | Có thời gian chưa được instrument hoặc parent tự xử lý/chờ | Kiểm tra code nghiệp vụ, queue, lock, CPU và instrumentation coverage |
| Trace envelope dài hơn root | Có span bắt đầu sớm hơn hoặc kết thúc muộn hơn root | Kiểm tra async work, span links, missing root và clock skew |
| Tổng duration lớn hơn trace envelope nhiều | Có overlap hoặc span lồng nhau | Không dùng tổng duration làm latency người dùng |
| Có khoảng trống giữa các span | Có thể có thời gian chờ hoặc thiếu span | Kiểm tra instrumentation, queue, propagation và sampling |

### Critical path

Critical path là đường phụ thuộc quyết định thời gian hoàn tất của một công việc. Trong một trace có nhiều nhánh song song, nhánh kết thúc muộn nhất thường chi phối thời gian hoàn tất nếu tất cả nhánh đều cần hoàn thành trước khi trả response. Nhưng không phải mọi span dài đều nằm trên critical path: một nhánh có thể chạy song song và hoàn tất sớm hơn nhánh khác.

Để tìm critical path:

- Dựng quan hệ phụ thuộc từ parent-child, links và luồng nghiệp vụ.
- Xác định thao tác nào phải hoàn tất trước khi thao tác tiếp theo bắt đầu.
- Với các nhánh song song, xác định nhánh kết thúc cuối cùng mà parent phải chờ.
- Kiểm tra retry, timeout và queueing trên nhánh đó.
- Xác nhận ứng dụng có thực sự chờ span đó trước khi hoàn tất request hay không.

Trace chỉ phản ánh các quan hệ đã được instrumentation ghi lại. Nếu code dùng callback hoặc message queue nhưng không truyền context, đồ thị span có thể không biểu diễn đầy đủ quan hệ phụ thuộc. Khi đó, cần kết hợp log, metric và kiến thức về luồng ứng dụng.

## 7. Phân biệt thời gian xử lý, thời gian chờ và CPU time

Duration của span là thời gian đồng hồ từ start tới end. Nó có thể chứa nhiều thành phần:

- Thời gian CPU thực thi.
- Thời gian chờ network hoặc database.
- Thời gian chờ connection pool hoặc thread pool.
- Thời gian chờ lock, semaphore hoặc rate limiter.
- Thời gian retry hoặc backoff nếu span bao quanh toàn bộ thao tác.
- Thời gian chờ response từ một service khác.

Vì vậy, span 500 ms không đồng nghĩa ứng dụng dùng 500 ms CPU. Để hiểu nguyên nhân, xem attributes và events của span, span CLIENT/SERVER tương ứng ở service bên kia, và metric hệ thống như CPU, thread pool, connection pool hoặc database latency.

Ví dụ, một CLIENT span gọi database mất 400 ms. Server span ở database chỉ mất 40 ms. Phần chênh có thể do network, queue trước database, pool acquisition, serialization hoặc thời gian response quay lại. Nếu instrumentation có span riêng cho việc lấy connection và query, timeline sẽ giúp phân rã các thành phần đó.

Không suy luận chính xác thời gian CPU từ duration của trace. Cần profiler hoặc metric CPU để đo CPU time.

## 8. Span bất đồng bộ có thể vượt ra ngoài root span

Một request có thể khởi chạy công việc nền rồi trả response trước khi công việc nền hoàn tất. Ví dụ, dịch vụ checkout trả HTTP response sau khi ghi đơn hàng nhưng publish event hoặc gửi email tiếp tục chạy bất đồng bộ.

~~~text
checkout root       [0 ms -------------------- 80 ms]
persist order          [10 ms ------ 40 ms]
publish event            [20 ms ------------------------------- 140 ms]
send notification                            [70 ms ----------- 125 ms]
~~~

Trong ví dụ, root span kết thúc ở 80 ms nhưng publish event kết thúc ở 140 ms. Trace envelope là 140 ms nếu tất cả span trên thuộc cùng trace và được lưu. Đây không nhất thiết là lỗi: root mô tả thời gian trả response, còn span bất đồng bộ mô tả công việc tiếp tục sau đó.

Nếu muốn biểu diễn quan hệ công việc nền, có thể dùng span links khi phù hợp với mô hình OpenTelemetry thay vì tạo parent-child không đúng ngữ nghĩa. Link thể hiện quan hệ giữa các span/trace mà không khẳng định span này là con trực tiếp của span kia.

Khi đối chiếu trace duration và root duration, cần hỏi mục tiêu đo là gì:

- Thời gian người dùng chờ response: thường xem server/root span ở ranh giới request.
- Thời gian toàn bộ công việc liên quan hoàn tất: xem trace envelope hoặc các span nền.
- Thời gian một dependency: xem span CLIENT/SERVER tương ứng.
- Thời gian xử lý nội bộ của service: xem root span và các khoảng không được child span bao phủ, với lưu ý về instrumentation đầy đủ.

## 9. Clock skew và timestamp không nhất quán

Span của các service khác nhau được tạo trên các máy khác nhau. Nếu đồng hồ lệch, timeline có thể thể hiện child bắt đầu trước parent hoặc span kết thúc sau một khoảng không hợp lý. Khi tính trace envelope, một timestamp sai có thể làm thời lượng toàn trace phình lớn hoặc đảo thứ tự các bước.

Dấu hiệu cần chú ý:

- Span con có start time sớm hơn parent rõ rệt dù luồng code không thể xảy ra như vậy.
- Một span có duration âm hoặc cực lớn.
- Trace envelope lớn hơn nhiều so với thời gian request ghi trong log.
- Các span ở một node có độ lệch tương tự nhau.
- Timestamp trace khác log theo một offset cố định.

Hãy kiểm tra NTP/time synchronization trên host và node, timezone của ứng dụng, cách tạo timestamp và độ chính xác của log. Timestamp OTLP biểu diễn một thời điểm tuyệt đối; timezone chủ yếu ảnh hưởng cách hiển thị, còn clock skew ảnh hưởng giá trị thời điểm được ghi. Không cộng/trừ offset thủ công vào span để làm timeline trông hợp lý khi chưa tìm được nguồn sai lệch.

## 10. Thiếu span làm sai phép đối chiếu

Trace có thể không đầy đủ vì:

- Head sampling loại trace ở SDK.
- Tail sampling quyết định loại trace hoặc nhận thiếu span trước thời điểm quyết định.
- Filter processor loại một số span.
- Exporter queue đầy hoặc request bị từ chối.
- Context propagation bị đứt giữa service hoặc qua message broker.
- Một service chưa được instrument.
- Storage retention hoặc indexing làm một phần dữ liệu không còn truy vấn được.

Nếu thiếu span con, khoảng trống trong root có thể bị hiểu nhầm là thời gian xử lý nội bộ. Nếu thiếu root, trace envelope chỉ mô tả phần span còn lại. Nếu thiếu span ở nhánh chậm, critical path suy ra từ trace có thể sai.

Trước khi so sánh thời lượng, xác nhận trace có đủ các service/span cần thiết. Đối chiếu số span, service name, parent span ID, links, status và exporter/processor metrics. Một trace nhìn có vẻ ngắn không nhất thiết là request nhanh; có thể dữ liệu chậm đã bị sampling hoặc thất lạc.

## 11. Quy trình phân tích một trace chậm

Thực hiện theo thứ tự sau:

1. Tìm trace bằng service, operation, time range hoặc trace ID.
2. Ghi lại thời lượng trace được UI hiển thị và timestamp của các span.
3. Xác định root span và ghi duration riêng.
4. Liệt kê các span con quan trọng: service, operation, kind, start, end, duration và status.
5. Xác định span dài nhất và các span overlap.
6. Nhận diện chuỗi thao tác tuần tự và các nhánh song song.
7. Xác định nhánh cuối cùng mà request phải chờ; kiểm tra critical path.
8. So sánh span CLIENT với SERVER tương ứng để phân tách network/queue và xử lý phía server.
9. Kiểm tra self time của parent bằng hợp các khoảng child trực tiếp, tránh trừ trùng phần overlap.
10. Kiểm tra span bất đồng bộ kết thúc sau root, clock skew và dữ liệu bị thiếu.
11. Đối chiếu log, metric hoặc profiler trước khi kết luận nguyên nhân.
12. Ghi trace ID, các duration và giả thuyết bottleneck vào incident note.

Một bảng phân tích có thể dùng:

| Trường | Giá trị cần ghi |
|---|---|
| Trace ID | ID của trace đang phân tích |
| Service/operation gốc | Root operation nếu có |
| Trace envelope | Max end - min start của các span quan sát được |
| Root duration | End - start của root span |
| Longest span | Span có duration lớn nhất |
| Sum span durations | Tổng duration của các span, có thể tính trùng overlap |
| Critical path | Chuỗi phụ thuộc chi phối thời gian hoàn tất |
| Async spans | Span liên quan kết thúc sau root |
| Missing data | Service/span dự kiến nhưng không có |
| Clock confidence | Đánh giá đồng hồ và timestamp |

## 12. Ví dụ chẩn đoán: root chậm nhưng dependency không dài

Giả sử root span của POST /checkout kéo dài 900 ms. Các span con quan sát được:

| Span | Duration |
|---|---:|
| Validate request | 25 ms |
| Inventory call | 110 ms |
| Payment call | 180 ms |
| Database write | 45 ms |

Tổng duration span con là 360 ms, thấp hơn root 900 ms. Không nên kết luận hệ thống xử lý nội bộ mất đúng 540 ms chỉ bằng phép trừ này. Cần xem timeline để biết các span con có overlap không, có khoảng chờ trước khi gọi dependency không và instrumentation có bỏ sót thao tác nào không.

Các nguyên nhân có thể:

- Request chờ thread pool hoặc connection pool trước khi span con được tạo.
- Code thực hiện công việc nội bộ chưa instrument.
- Có retry hoặc backoff không được biểu diễn bằng span riêng.
- Một lời gọi dependency bị thiếu do context propagation hoặc sampling.
- Root span bao gồm thời gian serialize response hoặc chờ một tác vụ nền.

Kiểm tra log theo trace ID, thread pool metrics, connection pool metrics và code path trước khi chọn biện pháp tối ưu.

## 13. Ví dụ chẩn đoán: tổng span duration lớn nhưng request vẫn nhanh

Giả sử root span kéo dài 120 ms và có bốn span con chạy song song, mỗi span mất 80–100 ms. Tổng duration của root và các span con có thể vượt 400 ms, nhưng request chỉ mất 120 ms vì các nhánh chạy đồng thời.

Trong trường hợp này, tối ưu nhánh dài nhất có thể giảm latency nếu nhánh đó nằm trên critical path. Tối ưu một nhánh ngắn hơn đã hoàn tất sớm có thể giảm tổng công việc nhưng không thay đổi thời gian response. Nếu mục tiêu là giảm chi phí backend hoặc tài nguyên, tổng duration span vẫn có ích; nếu mục tiêu là giảm latency người dùng, cần tập trung vào critical path.

## 14. Các lỗi diễn giải thường gặp

| Cách hiểu sai | Vì sao sai | Cách đọc đúng |
|---|---|---|
| Tổng duration span là thời gian request | Span có thể chạy song song và lồng nhau | Dùng root duration hoặc trace envelope theo mục tiêu đo |
| Span dài nhất luôn là bottleneck | Span có thể nằm ngoài critical path | Kiểm tra dependency và thao tác mà parent thực sự chờ |
| Root duration luôn bằng trace duration | Span async có thể kết thúc sau root; root cũng có thể thiếu | So sánh timestamp của toàn bộ span và root riêng |
| Parent duration trừ tổng child duration là self time | Child overlap khiến phần thời gian bị trừ nhiều lần | Trừ hợp các khoảng child trực tiếp giao với parent |
| Duration là CPU time | Duration bao gồm network, queue và I/O wait | Dùng profiler/CPU metrics để đo CPU |
| Trace ngắn chứng minh request nhanh | Có thể thiếu span hoặc bị sampling | Xác nhận trace completeness và sampling |
| Timeline đảo thứ tự chứng minh lỗi ứng dụng | Clock skew có thể làm timestamp lệch | Kiểm tra đồng hồ và propagation trước |

## 15. Checklist trước khi kết luận bottleneck

- Đã xác định đúng trace ID và time range.
- Đã phân biệt trace envelope, root duration và sum of span durations.
- Đã xác định root span theo parent relationship.
- Đã xem timeline để nhận diện overlap và thao tác tuần tự.
- Đã kiểm tra span dài nhất có nằm trên critical path hay không.
- Đã phân biệt CLIENT span và SERVER span của dependency.
- Đã xem xét async spans kết thúc sau root.
- Đã kiểm tra self time bằng hợp khoảng child, không cộng trừ duration đơn giản.
- Đã xác minh sampling, filter và trace completeness.
- Đã kiểm tra clock skew và độ chính xác timestamp.
- Đã đối chiếu log, metrics hoặc profiler trước khi đề xuất tối ưu.

## 16. Kết luận

Thời lượng toàn trace, root span duration và tổng duration của từng span trả lời các câu hỏi khác nhau. Trace envelope mô tả khoảng thời gian đồng hồ bao phủ các span quan sát được; root span thường phản ánh thao tác ở ranh giới request; tổng duration span thể hiện tổng thời gian các thao tác được ghi lại và có thể đếm trùng phần chạy song song hoặc lồng nhau.

Khi phân tích Jaeger, hãy kết hợp số liệu tổng quan với timeline và quan hệ span. Xác định overlap, chuỗi tuần tự, critical path, self time, công việc bất đồng bộ và khả năng thiếu dữ liệu trước khi kết luận bottleneck. Đối chiếu trace với log, metric và profiler để chuyển từ quan sát thời lượng sang nguyên nhân có thể hành động.
