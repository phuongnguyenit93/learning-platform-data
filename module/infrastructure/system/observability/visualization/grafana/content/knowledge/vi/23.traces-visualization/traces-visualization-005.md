# Nhận diện span lỗi, lời gọi chậm và khoảng chờ

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cấu trúc **trace**, **root span**, **child span**, quan hệ parent/child, span events và links trong một request đi qua nhiều services.
- Đọc các thuộc tính quan trọng của span: service, operation/name, kind, start time, duration, status, attributes và exception events.
- Phân biệt **span lỗi**, **trace có lỗi**, **HTTP status code**, exception event và trạng thái UNSET; không kết luận một span thành công chỉ vì không có cờ ERROR.
- Nhận diện lời gọi chậm bằng duration, loại span (client/server/internal), service, route, dependency và ngưỡng phù hợp.
- Phân biệt **span duration** với **trace duration**, thời gian inclusive với phần công việc không được bao phủ bởi child spans, và hiểu vai trò của critical path.
- Đọc waterfall để tìm khoảng chờ, queue delay, network/dependency latency, đoạn code chưa được instrument và các spans chạy song song.
- Viết TraceQL để tìm spans lỗi, spans chậm, exception events và quan hệ giữa service gọi với dependency lỗi.
- Dùng Grafana Explore/Tempo trace view, Search query builder, span filters và critical path để điều tra một trace cụ thể.
- Liên kết trace với metrics Prometheus và logs Loki, đồng thời nhận biết giới hạn do sampling, retention, instrumentation, quyền và dữ liệu đến muộn.
- Ghi kết luận có bằng chứng: span nào lỗi/chậm, nằm trên đường găng hay không, khoảng chờ có thể do đâu và điều gì vẫn chưa xác định.

## 1. Trace kể lại hành trình của một request

Trong hệ thống phân tán, một request có thể đi qua API gateway, checkout service, payment service, database và message broker. Một dòng log đơn lẻ thường không cho biết toàn bộ chuỗi phụ thuộc. **Distributed tracing** ghi lại các đơn vị công việc trong một trace để người vận hành thấy request đi qua đâu, mỗi bước bắt đầu/kết thúc khi nào và có lỗi gì.

Ví dụ request tạo đơn hàng:

~~~text
Browser
  └── API Gateway
        └── Checkout service
              ├── Auth service
              ├── Inventory service
              └── Payment service
                    └── Payment database
~~~

Một **trace** thường được nhận diện bằng Trace ID và gồm một hoặc nhiều **spans**. Mỗi span đại diện một operation trong một khoảng thời gian. Spans liên hệ với nhau bằng parent/child relationship hoặc links; cùng nhau mô tả đường đi của request hoặc công việc bất đồng bộ liên quan.

<AsyncImage query="distributed tracing trace spans waterfall timeline parent child spans observability diagram" aspectRatio="16:9" width="100%" />

### 1.1. Thành phần của span

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Trace ID** | Định danh trace xuyên services | Một request tạo đơn |
| **Span ID** | Định danh một operation trong trace | Lời gọi POST /charge |
| **Parent Span ID** | Span cha trực tiếp, nếu có | Checkout là cha của Payment client span |
| **Name** | Tên operation | POST /api/checkout |
| **Start time** | Thời điểm span bắt đầu | 13:00:00.100 |
| **Duration** | Thời gian từ start đến end của span | 850 ms |
| **Kind** | Vai trò của span | SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER |
| **Status** | Kết quả theo instrumentation | OK, ERROR hoặc UNSET |
| **Attributes** | Thuộc tính key/value của span | HTTP method, route, status code |
| **Events** | Sự kiện có timestamp bên trong span | exception, checkpoint |
| **Links** | Liên hệ với spans khác không nhất thiết là cha/con | Trace producer liên kết công việc consumer |

Trace view của Grafana thường cho phép chọn một span để xem các thuộc tính, events, links và các thông tin liên quan. **Resource attributes** mô tả nguồn phát span, chẳng hạn service name, service version, host hoặc deployment environment; **span attributes** mô tả operation cụ thể.

### 1.2. Root span và child span

Root span là span gốc của một trace. Nó thường biểu diễn request đầu vào hoặc operation bắt đầu một luồng công việc. Child spans mô tả những bước con được instrument.

~~~text
Trace: request checkout
Root: HTTP POST /checkout (SERVER)
  ├── validate-cart (INTERNAL)
  ├── inventory.reserve (CLIENT)
  └── payment.authorize (CLIENT)
        └── SQL INSERT payment (CLIENT)
~~~

Một trace không nhất thiết chỉ có một service hoặc một loại span. Trong trường hợp bất đồng bộ, công việc tiếp tục ở consumer có thể được nối bằng **span links** thay vì một cây parent/child đơn giản. Không ép mọi quan hệ thành cây khi mô hình tracing thực tế dùng links.

## 2. Đọc waterfall trong Grafana

Trong Grafana Explore với Tempo data source, khi mở một trace, trace view thường trình bày:

- Header với Trace ID, root/service, operation và tổng duration.
- Danh sách hoặc timeline spans theo quan hệ cha/con.
- Thanh thời gian cho từng span.
- Dấu hiệu trạng thái lỗi, duration và span kind.
- Chi tiết span, attributes, events và links khi chọn một hàng.
- Bộ lọc theo service, span name, status, duration hoặc tags.

Tên và bố cục UI thay đổi theo phiên bản Grafana. Các khái niệm về span/timing vẫn cần được đọc theo dữ liệu trace đã thu thập.

### 2.1. Ví dụ waterfall

Giả sử trace có root span dài 900 ms:

| Span | Kind | Offset từ đầu trace | Duration | Quan sát |
| --- | --- | ---: | ---: | --- |
| HTTP POST /checkout | SERVER | 0 ms | 900 ms | Root request |
| validate-cart | INTERNAL | 20 ms | 30 ms | Xử lý trong checkout |
| inventory.reserve | CLIENT | 80 ms | 220 ms | Gọi inventory |
| payment.authorize | CLIENT | 330 ms | 480 ms | Gọi payment |
| SQL INSERT payment | CLIENT | 360 ms | 390 ms | Database call bên trong payment |
| build-response | INTERNAL | 820 ms | 40 ms | Hoàn thiện response |

Mô hình timeline:

~~~text
0 ms                                                               900 ms
Root checkout  [------------------------------------------------------]
validate          [--]
inventory             [--------]
payment                         [------------------]
SQL                               [---------------]
build-response                                                   [--]
~~~

Các spans có thể chồng thời gian. SQL là child của payment trong ví dụ, nên khoảng 390 ms của SQL **nằm bên trong** 480 ms của payment. Không cộng 480 + 390 để kết luận payment mất 870 ms.

### 2.2. Span duration và trace duration

Hai đại lượng cần phân biệt:

- **Span duration:** thời gian của một operation, tính từ start đến end của chính span.
- **Trace duration:** khoảng từ thời điểm bắt đầu sớm nhất đến kết thúc muộn nhất của các spans thuộc trace, thường đại diện thời gian end-to-end quan sát được.

Trong TraceQL:

- `duration` là alias của **span:duration**.
- `span:duration` đo một span.
- `trace:duration` đo toàn trace, dựa trên khoảng thời gian bao phủ các spans.

Ví dụ:

~~~traceql
{ duration > 500ms }
~~~

Truy vấn tìm các spans có duration lớn hơn 500 ms.

~~~traceql
{ trace:duration > 2s }
~~~

Truy vấn tìm traces có tổng khoảng thời gian lớn hơn 2 giây. Không dùng hai truy vấn này thay thế nhau: một trace có thể dài vì nhiều spans tuần tự, dù không span riêng lẻ nào dài 2 giây; ngược lại một span dài có thể nằm trong trace có duration gần bằng span đó.

### 2.3. Parent duration không phải tổng child durations

Một span cha thường bao trùm nhiều child spans. Child có thể:

- Chạy tuần tự.
- Chạy song song.
- Chồng lấn một phần.
- Không được instrument.
- Nằm trong một luồng bất đồng bộ được liên kết bằng span links.

Do đó:

~~~text
Parent duration ≠ tổng duration của tất cả child spans
~~~

Với các child chạy song song, tổng duration của chúng có thể lớn hơn duration của parent. Với child chạy tuần tự, tổng duration có thể nhỏ hơn parent vì còn thời gian xử lý không instrument, scheduling, serialization, chờ queue hoặc các khoảng trống khác. Chỉ đọc waterfall và quan hệ thật, không suy ra self-time bằng phép trừ đơn giản khi child chồng lấn hoặc thiếu spans.

## 3. Nhận diện span lỗi

Một span có thể mang **status** và attributes mô tả kết quả. Trong OpenTelemetry, status phổ biến gồm:

- **UNSET:** instrumentation chưa đặt status rõ ràng.
- **OK:** operation được đánh dấu thành công.
- **ERROR:** operation được đánh dấu lỗi.

UNSET **không đồng nghĩa với OK**. Nhiều instrumentation chỉ đặt ERROR khi gặp lỗi, để trạng thái thành UNSET trong trường hợp bình thường. Cũng có thư viện hoặc pipeline không ghi status như kỳ vọng.

### 3.1. Status ERROR

Trong TraceQL, có thể tìm spans có status lỗi:

~~~traceql
{ status = error }
~~~

Lọc lỗi của một service:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Trong TraceQL, truy vấn chọn các spans phù hợp trong trace và trả về spanset/trace liên quan. Khi mở trace, hãy xem span nào thực sự khớp điều kiện và quan hệ với root span.

### 3.2. HTTP status code

Span có thể có attribute HTTP status code. Tên attribute phụ thuộc semantic conventions và phiên bản instrumentation:

- Convention cũ thường dùng `http.status_code`.
- Convention mới có thể dùng `http.response.status_code`.

Ví dụ với attribute cũ:

~~~traceql
{ span.http.status_code >= 500 }
~~~

Ví dụ với convention mới:

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Không giả định mọi trace đều có cả hai field. Kiểm tra span details hoặc autocomplete trong TraceQL editor để xác nhận tên field thật. HTTP 4xx có thể là lỗi theo góc nhìn người dùng nhưng không nhất thiết là lỗi server; cần hiểu semantics của endpoint.

### 3.3. Exception events

OpenTelemetry có thể ghi exception như một **span event**, với các attributes như:

- `exception.type`.
- `exception.message`.
- `exception.stacktrace`.

Trong TraceQL, event scope dùng để truy vấn các event attributes:

~~~traceql
{ event.exception.message != nil }
~~~

Tìm exception theo loại:

~~~traceql
{ event.exception.type = "TimeoutException" }
~~~

Tìm spans được đánh dấu lỗi và có exception message:

~~~traceql
{ status = error && event.exception.message != "" }
~~~

Exception event và span status là hai khía cạnh khác nhau. Một instrumentation có thể ghi exception event nhưng quên đặt span status ERROR; ngược lại span có status ERROR nhưng không có exception event. Kiểm tra cả hai.

### 3.4. Status và HTTP response không phải lúc nào cũng khớp

Một client span có thể báo lỗi do timeout trong khi server span không nhận được request. Một server span có thể trả HTTP 500 nhưng client span bị kết thúc sớm. Một child span thất bại có thể được retry thành công và root span cuối cùng được đánh dấu OK.

Vì vậy, không chỉ tìm một trường status. Hãy đối chiếu:

1. Span kind: SERVER, CLIENT, INTERNAL, PRODUCER hoặc CONSUMER.
2. Span status: ERROR/OK/UNSET.
3. HTTP/RPC status code nếu có.
4. Exception events và message.
5. Parent/root status.
6. Các spans retry hoặc fallback trong cùng trace.

## 4. Nhận diện lời gọi chậm

**Lời gọi chậm** là operation có span duration cao so với mục tiêu, baseline hoặc phân phối bình thường của chính operation đó. Không có một ngưỡng chung cho mọi hệ thống.

Một span 400 ms có thể bình thường với một tác vụ batch, nhưng rất chậm với một lần đọc cache vốn thường mất 2 ms. So sánh trong cùng service, operation, span kind và workload.

### 4.1. Tìm span vượt ngưỡng

TraceQL có thể lọc spans theo duration:

~~~traceql
{ duration > 500ms }
~~~

Tìm lời gọi chậm của checkout:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Tìm operation cụ thể:

~~~traceql
{ span.http.url = "/api/checkout" && duration > 2s }
~~~

Tên attribute route/URL phụ thuộc instrumentation. Nếu instrumentation dùng `span.http.route` hoặc field khác, thay bằng attribute đã được ghi. Duration là duration của **span được chọn**, không mặc định là tổng thời gian request.

### 4.2. Chọn ngưỡng dựa trên baseline

Có thể bắt đầu bằng các phân vị:

- p50: trải nghiệm điển hình.
- p90/p95: vùng chậm hơn phần lớn request.
- p99: phần đuôi chậm, hữu ích khi điều tra tail latency.

Một span duration lớn hơn 500 ms không tự có nghĩa là vi phạm SLO. Cần biết operation có deadline, timeout hoặc latency objective nào; so sánh theo endpoint và tải tương đương.

### 4.3. Không chỉ nhìn Mean

Giả sử thời gian của 100 requests:

~~~text
95 requests: 100 ms
4 requests:  250 ms
1 request:   5 s
~~~

Mean khoảng 149 ms nhưng p99 có thể phản ánh request 5 giây. Một dashboard chỉ hiển thị mean có thể che mất tail latency.

Trace search thường giúp mở từng trace cụ thể; để theo dõi percentile ở quy mô lớn, dùng metrics latency/histogram được tạo từ instrumentation hoặc pipeline span metrics phù hợp. Không tính p95 toàn hệ thống bằng cách lấy trung bình p95 của từng trace hay từng pod.

## 5. Span chậm có phải nguyên nhân của request chậm?

Không phải span nào có duration lớn cũng kéo dài end-to-end latency.

Một child span có thể chạy song song với một child khác. Nếu nó kết thúc trước khi critical path hoàn tất, việc giảm duration của nó có thể không làm request nhanh hơn.

### 5.1. Critical path

**Critical path** là chuỗi công việc phụ thuộc dài nhất quyết định thời gian hoàn thành end-to-end của trace. Grafana trace view có thể làm nổi bật spans nằm trên critical path theo khả năng của phiên bản.

Ví dụ:

~~~text
Root checkout: 900 ms
  ├── cache lookup: 80 ms ─────────┐
  ├── inventory call: 250 ms ──────┤ chạy song song
  └── payment call: 700 ms ────────┘
       └── database: 500 ms
~~~

Nếu inventory kết thúc sau 250 ms còn payment kéo dài 700 ms, payment có khả năng nằm trên critical path. Tối ưu inventory từ 250 ms xuống 100 ms có thể **không giảm** tổng thời gian request nếu payment vẫn chi phối.

### 5.2. Dùng critical path để ưu tiên

Trong Grafana, trace view có thể hiển thị phần critical path trên duration bar hoặc cung cấp bộ lọc **Show critical path only**. Giao diện và thuật toán highlight phụ thuộc phiên bản.

Khi dùng:

1. Xác định root span và trace duration.
2. Xem spans được highlight trên critical path.
3. Kiểm tra duration, kind, service và parent/child.
4. So với các spans chậm nhưng không nằm trên critical path.
5. Đối chiếu nhiều traces tương tự trước khi kết luận tối ưu ở đâu.

Critical path giúp ưu tiên điều tra, nhưng không tự xác định nguyên nhân gốc. Span chậm trên critical path có thể do dependency, queue, CPU scheduling, network, lock contention hoặc thời gian chờ bên ngoài.

## 6. Nhận diện khoảng chờ trong waterfall

**Khoảng chờ (wait/gap)** là thời gian mà trace timeline cho thấy một operation cha đang mở nhưng không có child span giải thích phần thời gian tương ứng, hoặc có một đoạn giữa hai operations. Nó là một **dấu hiệu cần điều tra**, không phải một loại span tự động được ghi nhận.

Ví dụ:

~~~text
Root checkout: 900 ms
  validate-cart:       0–40 ms
  inventory.reserve:  80–250 ms
  payment.authorize: 400–700 ms
  build-response:    820–860 ms

Các khoảng chưa có child span rõ:
  40–80 ms
  250–400 ms
  700–820 ms
  860–900 ms
~~~

Các khoảng này có thể bao gồm:

- Code nội bộ chưa được instrument.
- Chờ connection pool, thread pool hoặc lock.
- Scheduling/GC pause.
- Chờ queue hoặc message broker.
- Network/setup/serialization nằm ngoài span con.
- Một operation bất đồng bộ được nối bằng links hoặc trace khác.
- Instrumentation thiếu hoặc bị sampling/mất spans.

### 6.1. Khoảng trống không tự chứng minh thread đang idle

Một parent span kéo dài 900 ms nhưng chỉ có child span dài 700 ms không có nghĩa thread “ngủ” 200 ms. Có thể code thực thi trong parent không tạo child span, có nhiều công việc chồng lấn, hoặc spans không được thu thập đầy đủ.

Không tính:

~~~text
Parent duration - tổng child durations = chính xác thời gian chờ
~~~

vì child có thể overlap và các spans có thể không bao phủ mọi hoạt động.

### 6.2. Phân biệt chờ queue và chờ dependency

Nếu trace có span PRODUCER gửi message và span CONSUMER xử lý sau đó, độ trễ giữa hai spans có thể liên quan queue delay. Nhưng cần xác minh:

- Có event enqueue/publish timestamp không?
- Consumer span có start time thật không?
- Có link nối producer và consumer không?
- Clock hai services có đồng bộ không?
- Có thời gian retry/redelivery không?

Một khoảng thời gian giữa producer và consumer có thể phản ánh queue wait, nhưng cũng có thể là scheduling, batching, delivery retries hoặc clock skew.

### 6.3. Async links không phải parent-child

Trong xử lý bất đồng bộ, span consumer có thể có **link** tới span producer thay vì parent ID trực tiếp. Trace view có thể hiển thị các mối liên hệ này theo UI/version. Nếu chỉ nhìn cây parent-child, người điều tra có thể bỏ qua công việc liên quan nằm ở trace khác.

Khi điều tra, xem mục Links trong span details và tìm trace/span được liên kết nếu có quyền.

## 7. Phân biệt span kind: SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER

Span kind giúp hiểu operation đang đại diện vai trò gì trong giao tiếp.

| Kind | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **SERVER** | Nhận và xử lý request từ bên ngoài hoặc service khác | HTTP POST /checkout |
| **CLIENT** | Gọi một dependency hoặc remote service | Checkout gọi Payment API |
| **INTERNAL** | Công việc nội bộ trong process | validate-cart |
| **PRODUCER** | Phát message/event | Publish order-created |
| **CONSUMER** | Nhận/xử lý message/event | Worker xử lý order-created |

Một HTTP request có thể có client span ở service gọi và server span ở service nhận. Cả hai cùng mô tả hai phía của một lời gọi; **không cộng duration của chúng** để suy ra thời gian mạng, vì chúng có thể gần như bao phủ cùng một khoảng và clock/propagation có thể khác.

### 7.1. Tìm lời gọi client chậm

TraceQL:

~~~traceql
{ span:kind = client && duration > 300ms }
~~~

Tìm client spans chậm trong checkout:

~~~traceql
{ resource.service.name = "checkout" && span:kind = client && duration > 300ms }
~~~

Nếu muốn biết dependency nào, xem span name, server/resource attributes, peer/service attributes và các tags thực tế được instrument. Không giả định mọi trace đều có `peer.service` hoặc cùng một convention.

### 7.2. Tìm consumer xử lý chậm

~~~traceql
{ span:kind = consumer && duration > 1s }
~~~

Consumer span dài có thể do xử lý CPU, gọi dependency, chờ lock hoặc thao tác I/O. Cần xem child spans/events/attributes trước khi gán nguyên nhân.

## 8. Nhận diện lỗi từ nhiều dấu hiệu

Một span có thể bị xem là lỗi bởi status ERROR, HTTP 5xx, RPC status hoặc exception event. Các dấu hiệu này có thể không đồng nhất nếu instrumentation thiếu.

### 8.1. Bảng đối chiếu lỗi

| Dấu hiệu | Điều có thể nói | Điều không thể kết luận ngay |
| --- | --- | --- |
| Span status ERROR | Instrumentation đánh dấu operation lỗi | Toàn request chắc chắn thất bại |
| HTTP 500 trên server span | Endpoint trả HTTP 500 | Client đã nhận đúng response đó |
| HTTP 504 trên client span | Client ghi nhận gateway timeout | Dependency gốc chắc chắn xử lý lỗi |
| Exception event | Có exception được ghi trong span | Span status luôn là ERROR |
| Span status UNSET | Không có status rõ ràng | Operation chắc chắn thành công |
| Child span lỗi, root span OK | Một operation con lỗi nhưng request cuối có thể đã fallback/retry thành công | Trace hoàn toàn không có vấn đề |
| Root span ERROR | Operation gốc được đánh dấu lỗi | Đã xác định được service gây lỗi đầu tiên |

### 8.2. Retry có thể làm trace vừa có lỗi vừa thành công

~~~text
checkout root: OK
  ├── payment attempt 1: ERROR (timeout)
  ├── payment attempt 2: ERROR (timeout)
  └── payment attempt 3: OK
~~~

Request cuối có thể thành công nhưng đã chậm và gây áp lực lên dependency. Nếu chỉ tìm root spans ERROR, bạn có thể bỏ qua trace này. Tìm child spans ERROR và duration lớn giúp nhận diện retry/fallback.

### 8.3. HTTP 4xx và 5xx

HTTP 4xx có thể phản ánh lỗi đầu vào hoặc từ chối hợp lệ theo nghiệp vụ; không phải mọi 4xx đều là server fault. HTTP 5xx thường là tín hiệu server-side failure nhưng vẫn cần phân biệt nơi phát sinh response.

Với gRPC, status code nằm trong semantic attributes tương ứng, ví dụ `rpc.grpc.status_code` ở một số instrumentation. Tên và kiểu dữ liệu phải được kiểm tra trên spans thật.

### 8.4. Lỗi ở client và server có thể khác nhau

Client span timeout có thể ERROR, trong khi server span:

- Không tồn tại vì request chưa đến server.
- Bắt đầu nhưng hoàn tất sau khi client timeout.
- Trả 200 nhưng response đến quá muộn.
- Không được ghi vì server instrumentation thiếu.

Đừng dùng một phía của lời gọi để kết luận toàn bộ đường truyền.

## 9. TraceQL: truy vấn span lỗi, chậm và exception

TraceQL là ngôn ngữ truy vấn trace trong Tempo. Truy vấn dùng spanset expressions và có thể kết hợp filter, quan hệ cấu trúc và pipeline aggregation.

### 9.1. Tìm tất cả spans lỗi

~~~traceql
{ status = error }
~~~

Tìm spans lỗi trong checkout:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

### 9.2. Tìm span có HTTP status 5xx

~~~traceql
{ span.http.status_code >= 500 }
~~~

Hoặc nếu instrumentation dùng convention mới:

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Attribute phải tồn tại trong trace. Dùng autocomplete/Search query builder để khám phá tên và scope thực tế; tên attribute phân biệt chữ hoa/chữ thường.

### 9.3. Tìm span duration lớn

~~~traceql
{ duration > 1s }
~~~

Tìm span lớn hơn 500 ms của một route:

~~~traceql
{ span.http.url = "/api/checkout" && duration > 500ms }
~~~

Nếu instrumentation dùng `span.http.route` thay cho `span.http.url`, thay bằng attribute đã được ghi. Duration là duration của **span được chọn**, không mặc định là tổng thời gian request.

### 9.4. Tìm trace có end-to-end duration dài

~~~traceql
{ trace:duration > 2s }
~~~

Trace-level intrinsic này khác với `duration` của span. Nếu percentile latency không khớp kỳ vọng, kiểm tra xem query đang dùng span duration hay trace duration.

### 9.5. Tìm exception event

~~~traceql
{ event.exception.message != nil }
~~~

Tìm loại exception:

~~~traceql
{ event.exception.type = "TimeoutException" }
~~~

### 9.6. Kết hợp lỗi và duration

~~~traceql
{ resource.service.name = "payment" && status = error && duration > 500ms }
~~~

Truy vấn giúp thu hẹp spans payment vừa lỗi vừa chậm. Nếu không có kết quả, mở rộng query từng bước để xác định điều kiện nào loại bỏ dữ liệu.

### 9.7. Tìm quan hệ frontend gọi database bị lỗi

~~~traceql
{ resource.service.name = "frontend" } >> { resource.service.name = "database" && status = error }
~~~

Toán tử descendant `>>` giúp tìm trace có span thuộc frontend và descendant span thuộc database thỏa điều kiện lỗi. Quan hệ phải có trong trace structure; nếu propagation hoặc instrumentation bị thiếu, query có thể không tìm thấy dù request thực tế gọi dependency.

## 10. Tìm khoảng chờ và những span thiếu

Không có một TraceQL query chung có thể tự chứng minh “đây là thời gian thread chờ”. TraceQL tìm spans và quan hệ/attributes; **khoảng trống trên waterfall là bằng chứng cần giải thích**, không phải metric wait-time đã được instrument.

### 10.1. Bắt đầu từ parent span dài

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Mở trace, chọn root/server span dài, sau đó xem:

- Các child spans bắt đầu/kết thúc ở đâu.
- Child có overlap hay tuần tự.
- Parent có events tại những khoảng trống không.
- Span attributes có queue, retry, lock hoặc dependency metadata không.
- Links có trỏ tới spans ở trace khác không.

### 10.2. Khoảng chờ giữa các child

~~~text
Parent: 0 ms ------------------------------------------ 900 ms
Child A: 50 ms ---- 150 ms
                    <--- gap --->
Child B:                         400 ms ----- 700 ms
~~~

Khoảng 150–400 ms chưa có child span trong ví dụ. Có thể là:

- Code nội bộ không được instrument.
- Chờ một resource trước khi gọi child tiếp theo.
- Một event/operation không tạo span.
- Work được thực hiện trong thread khác hoặc trace khác.
- Spans bị thiếu do instrumentation/sampling.

Để xác định, cần thêm attributes/events/logs/metrics hoặc instrument các bước nội bộ. Không đặt tên khoảng trống là queue wait nếu chưa có bằng chứng.

### 10.3. Chờ queue

Với producer/consumer:

~~~text
Producer span: publish message
       │
       └── link/message context
               [queue wait]
                       │
                       ▼
                 Consumer span: process message
~~~

Nếu có timestamps publish/enqueue và consumer start, có thể ước lượng queue delay khi đồng hồ và semantics timestamp phù hợp. Nếu chỉ có producer và consumer spans, khoảng cách thời gian còn có thể bao gồm scheduling, batching, delivery retries hoặc clock skew.

### 10.4. Chờ lock hoặc connection pool

Một operation cha có thể kéo dài nhưng child DB call chỉ bắt đầu muộn. Có thể cần instrumentation riêng cho:

- Thời gian lấy connection từ pool.
- Thời gian chờ semaphore/lock.
- Queue wait của executor.
- Thời gian scheduling trước khi handler bắt đầu.

Nếu không có span/event/metric đo các khoảng này, waterfall chỉ cho biết **có thời gian chưa được giải thích**, không cho biết chính xác cơ chế.

## 11. Span events và links cung cấp thêm ngữ cảnh

### 11.1. Events

Span events là những bản ghi gắn với vòng đời của span, có timestamp, name và attributes. Ví dụ:

~~~text
Span: payment.authorize (480 ms)
  event: retry scheduled          +120 ms
  event: exception               +280 ms
  event: fallback selected        +410 ms
~~~

Events giúp thấy mốc thời gian bên trong span mà không cần tạo một span con cho từng checkpoint. Nếu cần truy vấn event attributes trong TraceQL, dùng scope `event`, ví dụ:

~~~traceql
{ event.name = "exception" }
~~~

Tên event phụ thuộc instrumentation; không giả định mọi exception đều mang tên `exception` nếu pipeline đã chuẩn hóa khác.

### 11.2. Links

Links biểu diễn mối liên hệ giữa spans không nằm trực tiếp trong cùng parent-child tree. Chúng hữu ích cho:

- Message producer → consumer.
- Fan-out/fan-in jobs.
- Batch processing.
- Công việc bắt nguồn từ một request nhưng chạy ở trace riêng.

Khi mở span details, kiểm tra links và Trace ID/Span ID liên quan nếu được hiển thị. Một child không xuất hiện dưới root có thể là do mô hình link/async chứ không nhất thiết instrumentation mất.

### 11.3. Exception event không thay thế stack trace đầy đủ

Attributes `exception.type`, `exception.message` và `exception.stacktrace` có thể bị thiếu hoặc rút gọn theo policy. Kiểm tra logs tương ứng trong Loki khi cần stack trace chi tiết; dùng trace ID/request ID thực để tương quan, không tìm kiếm bằng giá trị giả.

## 12. Phân tích waterfall bằng một tình huống checkout

**Bối cảnh giả định:** Dashboard báo p95 latency checkout tăng. Một trace mẫu có:

| Span | Service | Kind | Duration | Status |
| --- | --- | --- | ---: | --- |
| POST /checkout | checkout | SERVER | 1.800 ms | OK |
| validate-cart | checkout | INTERNAL | 40 ms | OK |
| reserve-stock | inventory | CLIENT | 150 ms | OK |
| authorize-payment | payment | CLIENT | 1.400 ms | ERROR |
| SQL SELECT payment | payment-db | CLIENT | 1.250 ms | OK |
| build-response | checkout | INTERNAL | 60 ms | OK |

Trace này có root status OK nhưng một child payment span ERROR. Có thể request đã fallback hoặc retry thành công sau lần gọi lỗi; cần xem các spans khác và response cuối.

### 12.1. Đặt câu hỏi trước khi kết luận

1. Root duration 1.800 ms có đại diện end-to-end request không?
2. Payment client span 1.400 ms có nằm trên critical path không?
3. SQL span 1.250 ms là child của payment hay một call độc lập?
4. Payment span ERROR do timeout, HTTP status hay exception event?
5. Root OK vì retry/fallback hay vì status không được propagate?
6. Có khoảng chờ trước khi payment bắt đầu hoặc sau khi DB hoàn tất không?

### 12.2. Đối chiếu TraceQL

Tìm spans lỗi:

~~~traceql
{ resource.service.name = "payment" && status = error }
~~~

Tìm spans dài hơn một giây:

~~~traceql
{ resource.service.name = "payment" && duration > 1s }
~~~

Tìm trace có root service checkout và tổng duration trên một giây:

~~~traceql
{ trace:rootService = "checkout" && trace:duration > 1s }
~~~

Tên root service phải có trong trace và đúng với resource metadata đã ghi. Nếu query không trả kết quả, kiểm tra data source, time range, attribute names và quyền.

### 12.3. Mở logs và metrics

Prometheus có thể cho thấy rate/latency của payment tăng trong cùng khoảng. Ví dụ, nếu hệ thống có counter HTTP với các labels tương ứng:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service="payment",
      status=~"5.."
    }[5m]
  )
)
~~~

Query này cho tốc độ HTTP 5xx theo service ở các bước đánh giá; nó không trả lời nguyên nhân vì sao payment chậm. Loki có thể cung cấp message timeout/connection pool:

~~~logql
{service_name="payment",environment="production"} |= "timeout"
~~~

Nếu log chứa trace ID, dùng liên kết hoặc query phù hợp để mở trace tương ứng. Tên metric, labels và log stream labels ở trên chỉ là ví dụ; phải xác minh schema thật. Sau đó mới đưa ra giả thuyết như DB chậm, pool cạn hoặc dependency timeout.

**Một trace mẫu không đủ chứng minh mọi request bị lỗi theo cùng cách.** Lấy thêm traces đại diện, bao gồm request thành công và thất bại, trước khi xác định nguyên nhân phổ biến.

## 13. Tìm kiếm trong Grafana Explore với Tempo

Trong Grafana Explore:

1. Chọn **Tempo data source** đúng môi trường/tenant.
2. Chọn chế độ **Search/TraceQL** hoặc query builder phù hợp với phiên bản.
3. Đặt time range bao phủ sự cố.
4. Bắt đầu bằng service/status/duration filter.
5. Chạy query, xem danh sách traces/spans phù hợp.
6. Mở một trace và kiểm tra waterfall, root, child, events, links.
7. Thêm điều kiện dần dần; nếu không có kết quả, mở rộng query để tìm điều kiện sai.

### 13.1. Search query builder và TraceQL editor

**Search query builder** hữu ích cho bộ lọc thông dụng như service name, span name, status, duration và tags. **TraceQL editor** phù hợp với điều kiện kết hợp, descendant/ancestor relationships và pipeline expressions phức tạp hơn.

Ví dụ query builder có thể tạo:

~~~traceql
{ resource.service.name = "frontend" && status = error }
~~~

Khi chuyển sang editor, kiểm tra scope attribute. `resource.service.name` là resource attribute; `span.http.status_code` là span attribute; `status` là intrinsic status của span.

### 13.2. Lọc spans trong trace view

Sau khi mở một trace, Grafana có thể cho lọc theo:

- Service name.
- Span name.
- Status.
- Duration.
- Tags/attributes.
- Critical path, nếu phiên bản hỗ trợ.

Span filters thay đổi **những spans đang được hiển thị/nhấn mạnh** trong trace view. Chúng không có nghĩa các spans khác đã bị xóa khỏi trace lưu ở Tempo.

### 13.3. Nếu query không có kết quả

Thử theo thứ tự:

1. Mở rộng time range.
2. Xác nhận Tempo data source/tenant.
3. Kiểm tra service name đúng chính tả và phân biệt chữ hoa/thường.
4. Bỏ điều kiện duration/status rồi thêm lại từng cái.
5. Dùng autocomplete hoặc Search builder để xem attribute keys/values có thật.
6. Kiểm tra TraceQL syntax, dấu ngoặc và scope.
7. Kiểm tra sampling, retention, ingestion và permissions.

Không kết luận service chưa tạo trace chỉ vì một query có tên attribute sai hoặc time range quá hẹp.

## 14. Những lỗi khi đọc span duration

### 14.1. Cộng parent và child

Nếu parent là 900 ms, child DB 600 ms và child payment 200 ms nằm bên trong parent, cộng 900 + 600 + 200 thành 1.700 ms là đếm trùng thời gian. Nếu muốn end-to-end latency, xem trace duration/root span phù hợp.

### 14.2. Cộng các spans song song

Hai child spans cùng chạy song song, mỗi span 500 ms, có thể chỉ chiếm 500 ms của timeline. Cộng chúng thành 1 giây sẽ không phải thời gian chờ của người dùng.

### 14.3. So sánh span khác loại

So một span INTERNAL 300 ms với một span CLIENT 300 ms không tự cho biết operation nào bất thường. CLIENT có thể bao gồm network và remote processing; INTERNAL có thể là CPU/local work. So sánh theo span name/kind và baseline tương ứng.

### 14.4. Span dài nhưng không nằm trên critical path

Một child xử lý nền chạy song song có thể dài hơn các span khác nhưng kết thúc trước khi root hoàn tất. Giảm duration của nó có thể không cải thiện latency người dùng.

### 14.5. Clock skew

Span timestamps giữa các services có thể bị ảnh hưởng bởi clock lệch. Trace context truyền Trace ID/Span ID nhưng không tự đồng bộ đồng hồ máy. Khi timeline có thứ tự không hợp lý, kiểm tra clock synchronization và instrumentation timestamps trước khi kết luận call bắt đầu trước khi được gọi.

### 14.6. Partial traces và missing spans

Một trace thiếu spans có thể do:

- Một service chưa instrument hoặc không propagate context.
- Collector/exporter bị lỗi hoặc queue/drop.
- Sampling chỉ giữ một phần traces.
- Span đến muộn hoặc bị mất.
- Retention/tenant/query limits.
- Instrumentation tạo span ở trace khác hoặc dùng links.

Waterfall không đầy đủ có thể làm một khoảng chờ trông dài hơn thực tế. Cần kiểm tra telemetry pipeline và so với logs/metrics.

## 15. Sampling, retention và tính đại diện

Distributed tracing thường dùng sampling để kiểm soát lượng spans. Tùy chính sách head/tail sampling, một trace có thể được giữ hoặc bỏ theo xác suất/điều kiện. Vì vậy:

- Số traces tìm thấy không nhất thiết là tổng số requests.
- Một số loại request/error có thể bị sampling bỏ nếu chính sách không ưu tiên chúng.
- Tail sampling có thể giữ trace dựa trên trạng thái/duration nếu pipeline hỗ trợ và cấu hình đúng.
- Retention giới hạn thời gian có thể truy vấn.
- Search limits và backend performance có thể giới hạn kết quả trả về.

Khi dùng trace để phân tích p95/p99, xác minh sampling strategy và nguồn tính percentile. Không suy percentile tổng thể từ một tập trace search bị giới hạn hoặc thiên lệch.

### 15.1. TraceQL search count không phải request count

TraceQL trả spansets và traces liên quan điều kiện. Một trace có nhiều spans; query có thể chọn nhiều spans từ một trace. Nếu cần số traces, dùng chế độ/aggregation đúng và kiểm tra semantics của query. Không đếm rows hiển thị rồi gọi là tổng requests.

### 15.2. Metrics từ traces

Tempo hỗ trợ TraceQL metrics trong các phiên bản/kiểu backend phù hợp; pipeline metrics-generator/span metrics cũng có thể tạo metrics từ spans. Cần phân biệt:

- Query tìm traces cụ thể.
- Metrics được tạo từ tập spans.
- Metrics HTTP request được instrument trực tiếp.

Mỗi nguồn có sampling, retention, aggregation và semantics khác nhau. Xác nhận pipeline đã bật và metric thực sự tồn tại trước khi dùng trong dashboard.

## 16. Liên kết trace với logs và metrics

Một trace hữu ích nhất khi có thể chuyển sang log và metric cùng service/time range.

### 16.1. Trace to logs

Grafana có thể hỗ trợ liên kết từ span/trace sang logs qua data source configuration, derived fields hoặc data links theo phiên bản. Một cấu hình thường cần:

- Trace ID được ghi vào log field, ví dụ `trace_id`.
- Loki data source đúng.
- Derived field hoặc link mapping đúng regex/field.
- URL/target query giữ trace ID và time range cần thiết.

Ví dụ log JSON:

~~~json
{
  "timestamp": "2026-12-08T13:00:00.100Z",
  "level": "ERROR",
  "service": "payment",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "authorization timed out"
}
~~~

Trace ID phải là ID thực được truyền qua instrumentation. Không hardcode ID minh họa vào production link.

### 16.2. Metrics to traces bằng exemplars

Prometheus histograms hoặc metrics phù hợp có thể cung cấp exemplars chứa trace ID nếu instrumentation, exporter, backend và Grafana được cấu hình. Khi người dùng chọn điểm trên đồ thị, exemplar có thể mở trace tương ứng.

Exemplars là mẫu liên kết; không phải mọi điểm metric đều có trace ID và không phải mọi request đều được sample. Không suy rằng thiếu exemplar nghĩa là không có trace.

### 16.3. Giữ đúng thời gian và service

Khi chuyển từ metrics sang logs/traces, truyền:

- Time range hoặc khoảng gần timestamp đang chọn.
- Service, environment, cluster/namespace nếu có.
- Trace ID hoặc span ID thực khi có.
- Data source/tenant đích.

Không mở rộng link sang toàn bộ tenant chỉ vì query không giữ được biến nguồn. Quyền của người dùng phải được áp dụng ở dashboard/data source/backend.

## 17. Dashboard theo dõi span lỗi và lời gọi chậm

Một dashboard trace-oriented nên bắt đầu từ các tín hiệu tổng hợp, sau đó drilldown vào traces cụ thể.

### 17.1. Bố cục gợi ý

~~~text
Trace health – Production
  Environment | Service | Cluster | Time range

  [Request rate] [Error rate] [p95 latency] [Trace ingestion health]

  [Error spans by service]
  [Slow traces / trace duration distribution]

  [Selected traces]
  [Links to Loki logs and Prometheus metrics]
~~~

Các panels có thể dùng metrics được tạo từ instrumentation/span metrics hoặc backend metrics. Nếu chỉ có TraceQL search, nêu rõ kết quả là **traces tìm thấy theo query**, không phải toàn bộ requests.

### 17.2. Phân biệt span duration và trace duration trên panel

Đặt title cụ thể:

- “Span duration > 500 ms” cho lời gọi/operation.
- “Trace duration > 2 s” cho end-to-end trace.
- “Error spans by service” cho số spans lỗi được query.
- “Sampled traces found” nếu đang đếm kết quả search có sampling.

Không dùng title chung “Latency” nếu người xem không biết nó là span hay trace duration.

### 17.3. Không biến một trace search thành alert toàn cục

TraceQL search có thể phục vụ điều tra. Đối với cảnh báo vận hành liên tục, thường cần metrics có semantics và độ phủ phù hợp, cùng alert rule có ngưỡng/cửa sổ rõ. TraceQL metrics hoặc span metrics có thể phù hợp khi pipeline được thiết kế, nhưng phải kiểm tra giới hạn, độ trễ và sampling.

## 18. Quy trình điều tra một trace lỗi/chậm

1. Bắt đầu từ alert hoặc dashboard metrics: service, route, time range và mức tác động.
2. Mở Explore với Tempo data source/tenant đúng.
3. Tìm traces trong time range, lọc theo service và status/duration.
4. Chọn trace đại diện; ghi Trace ID và root service/name.
5. Đọc root span duration và trace duration.
6. Tìm spans status ERROR, HTTP/RPC status và exception events.
7. Đọc span kind và service để phân biệt lời gọi client/server/internal.
8. Xem waterfall và critical path nếu có.
9. Đánh dấu spans chậm trên critical path và các spans chậm nhưng ngoài critical path.
10. Tìm khoảng trống chưa có child span; coi là vùng cần instrument/đối chiếu, không gọi ngay là queue wait.
11. Xem span events, links và attributes liên quan.
12. Mở logs Loki theo trace ID/service/time range.
13. Đối chiếu metrics Prometheus về error rate/latency/traffic trong cùng khoảng.
14. So thêm traces thành công và thất bại để kiểm tra giả thuyết.
15. Ghi kết luận, bằng chứng và phần chưa xác định.

~~~mermaid
flowchart TD
    A["Prometheus: error rate / latency tăng"] --> B["Chọn service, route và time range"]
    B --> C["Tempo: tìm trace lỗi hoặc chậm"]
    C --> D["Đọc root, child spans và critical path"]
    D --> E["Loki: tìm logs theo service và trace ID"]
    E --> F["Đối chiếu exception, events và dependency"]
    F --> G["Ghi bằng chứng, giả thuyết và phần chưa xác định"]
~~~

### 18.1. Mẫu ghi nhận

~~~text
Trace ID:
Time range:
Environment / tenant:
Root service / operation:
Trace duration:
Root span status:

Span đáng chú ý:
  Service:
  Span name:
  Kind:
  Duration:
  Status:
  HTTP/RPC code:
  Exception event:
  Parent / links:
  Critical path: YES / NO / UNKNOWN

Khoảng chờ chưa giải thích:
  Timeline interval:
  Parent span:
  Child spans xung quanh:
  Giả thuyết:
  Bằng chứng cần thêm:

Metrics/logs liên quan:
Kết luận:
Giới hạn (sampling/partial trace/retention):
~~~

## 19. Tình huống thực tế: checkout chậm do payment

**Bối cảnh giả định:** p95 checkout tăng từ 350 ms lên 1,8 giây. Metrics cho thấy payment dependency có latency tăng. Một trace mẫu:

~~~text
POST /checkout (checkout SERVER)       1.8 s
  validate-cart (checkout INTERNAL)    40 ms
  reserve-stock (inventory CLIENT)     150 ms
  payment.authorize (payment CLIENT)   1.4 s ERROR
    SQL INSERT (payment-db CLIENT)     1.25 s
  build-response (checkout INTERNAL)  60 ms
~~~

### Bước 1 — Xác nhận trace duration

Root/server span kéo dài 1,8 giây. Không cộng các child durations vào 1,8 giây vì SQL nằm trong payment span và các operation có thể chồng lấn.

### Bước 2 — Tìm span lỗi

~~~traceql
{ resource.service.name = "payment" && status = error }
~~~

Mở span payment và xem exception event/status code. Nếu lỗi là timeout, xác định timeout xảy ra ở client hay server.

### Bước 3 — Xác định lời gọi chậm

~~~traceql
{ resource.service.name = "payment" && duration > 1s }
~~~

Kiểm tra SQL child span chiếm phần lớn payment duration và có nằm trên critical path không. Nếu có, DB là nơi cần điều tra tiếp, nhưng vẫn chưa chứng minh DB là root cause; có thể connection pool hoặc network ở phía payment.

### Bước 4 — Tìm khoảng chờ

Nếu payment span bắt đầu muộn sau inventory, xem thời gian giữa các spans và parent events. Không gán khoảng đó là queue wait nếu không có queue instrumentation.

### Bước 5 — Đối chiếu logs

Tìm log có cùng trace ID trong Loki, xem thông điệp timeout, retry và connection pool. Nếu logs có nhiều entries lặp, xác định duplicate trước khi đếm số lần lỗi.

### Bước 6 — So metrics và nhiều traces

Đối chiếu latency histogram/RED metrics của payment và DB, error rate, throughput. Mở thêm traces bình thường để so khác biệt. Nếu trace search chỉ có mẫu, ghi rõ sampling.

**Kết luận có căn cứ:** “Trace này cho thấy payment client span kéo dài 1,4 giây, được đánh dấu ERROR; SQL child span chiếm khoảng 1,25 giây và nằm trên đường xử lý request. Cần kiểm tra thêm connection pool, DB và network để xác định nguyên nhân gốc.”

## 20. Lỗi thường gặp khi đọc traces

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng span duration như trace duration | Đánh giá sai latency end-to-end | Chọn đúng intrinsic `duration` hoặc `trace:duration` |
| Cộng parent và child durations | Đếm trùng thời gian | Đọc waterfall/critical path |
| Mean của p95 các pods | Percentile service sai | Tổng hợp histogram/phân phối đúng |
| Coi UNSET là OK | Bỏ qua instrumentation thiếu status | Kiểm tra HTTP/RPC codes và events |
| Chỉ tìm root span ERROR | Bỏ qua child failure và retry | Tìm error spans ở mọi service |
| Thấy HTTP 500 ở client span rồi kết luận server nào lỗi | Nhầm phía gọi/nhận | Đối chiếu client/server spans và attributes |
| Span dài nhưng ngoài critical path | Ưu tiên tối ưu sai | Xem critical path và nhiều traces |
| Gọi khoảng trống là queue wait | Kết luận không có bằng chứng | Kiểm tra events, links, queue metrics |
| Tính self-time bằng parent trừ tổng children | Sai khi spans overlap/thiếu | Dùng timeline và instrumentation |
| Không kiểm tra span kind | Nhầm client/server duration | Đọc kind và peer/service attrs |
| TraceQL attribute sai scope | Query rỗng | Kiểm tra `resource.`, `span.`, `event.` |
| Dùng HTTP attribute cũ trong trace mới | Không match | Kiểm tra `http.status_code` và `http.response.status_code` |
| Regex TraceQL tưởng unanchored | Match ít hơn dự kiến | Viết regex có `.*` khi cần match substring |
| Đếm traces tìm thấy làm request count | Sai do spans/ sampling/limits | Dùng metrics request có semantics |
| Dựa vào một trace mẫu | Kết luận quá rộng | So nhiều traces thành công/thất bại |
| Không kiểm tra sampling/retention | Bỏ qua trace bị thiếu | Xác minh pipeline và sampling policy |
| Không kiểm tra clock skew | Timeline có thứ tự bất thường | Kiểm tra đồng bộ thời gian |
| Dùng trace ID giả trong link | Drilldown không hoạt động | Dùng ID thực từ span/log/exemplar |
| Cho rằng thiếu child span nghĩa là không có operation | Bỏ qua uninstrumented/async work | Xem links và pipeline instrumentation |
| Không kiểm tra query time range/tenant | Query không thấy trace cần thiết | Mở rộng range và xác nhận data source |

## 21. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana có Tempo data source và quyền Explore. Tốt nhất có traces từ ứng dụng lab đã instrument OpenTelemetry. Nếu chưa có trace thực, học viên có thể đọc trace mẫu được cung cấp trong môi trường học, nhưng phải ghi rõ phần không kiểm chứng được trên backend.

### Phần A — Nhận diện cấu trúc trace

1. Mở Explore và chọn Tempo data source đúng.
2. Chọn một trace có root span HTTP.
3. Ghi Trace ID, root service/name, trace duration và root span status.
4. Chọn ba child spans; ghi span ID, parent ID, kind, start, duration và status.
5. Xem resource attributes, span attributes, events và links.
6. Xác định spans nào thuộc parent-child tree và spans nào được nối bằng links.

### Phần B — Tìm spans lỗi

7. Chạy TraceQL:

   ~~~traceql
   { status = error }
   ~~~

8. Giới hạn theo service:

   ~~~traceql
   { resource.service.name = "checkout" && status = error }
   ~~~

9. Tìm HTTP 5xx với attribute tồn tại trong dữ liệu:

   ~~~traceql
   { span.http.status_code >= 500 }
   ~~~

10. Nếu trace dùng convention mới, thử `span.http.response.status_code`.
11. Tìm exception event và so với span status.
12. Kiểm tra một trace có child ERROR nhưng root OK; giải thích retry/fallback có thể tạo tình huống này như thế nào.

### Phần C — Tìm lời gọi chậm

13. Chạy:

   ~~~traceql
   { duration > 500ms }
   ~~~

14. Chạy:

   ~~~traceql
   { trace:duration > 2s }
   ~~~

15. So kết quả hai truy vấn và chỉ ra vì sao chúng không tương đương.
16. Lọc client spans:

   ~~~traceql
   { span:kind = client && duration > 300ms }
   ~~~

17. Mở trace và xác định span nào nằm trên critical path nếu UI hỗ trợ.
18. Ghi một span chậm ngoài critical path và giải thích vì sao tối ưu nó chưa chắc giảm latency end-to-end.

### Phần D — Khoảng chờ và async

19. Chọn parent span dài có khoảng trống giữa các child spans.
20. Ghi mốc start/end và spans trước/sau khoảng trống.
21. Nêu ít nhất ba giả thuyết: code chưa instrument, chờ resource, queue/scheduling hoặc missing spans.
22. Xem events/links và attributes để kiểm tra giả thuyết.
23. Nếu có producer/consumer, tìm links và so thời gian publish với consumer start.
24. Không ghi “queue wait” là kết luận nếu chưa có bằng chứng.

### Phần E — Tương quan metrics và logs

25. Dùng Prometheus để so error rate/latency cùng service/time range.
26. Dùng Loki tìm log cùng trace ID nếu được instrument.
27. Mở trace từ log hoặc exemplar nếu datasource integration hỗ trợ.
28. Ghi rõ metrics, log lines và traces có thể có sampling/coverage khác nhau.

### Bảng nghiệm thu

| Kiểm tra | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| Trace anatomy | Trace ID, root/child, parent/links được xác định | PASS / FAIL / NOT TESTED |
| Span status | ERROR/OK/UNSET được phân biệt | PASS / FAIL / NOT TESTED |
| HTTP/RPC status | Attribute name/scope thực tế được xác minh | PASS / FAIL / NOT TESTED |
| Exception events | Event và status được đối chiếu | PASS / FAIL / NOT TESTED |
| Span duration | Query duration theo span | PASS / FAIL / NOT TESTED |
| Trace duration | Query trace:duration theo trace | PASS / FAIL / NOT TESTED |
| Critical path | Span chậm trên/ngoài critical path được phân biệt | PASS / FAIL / NOT TESTED |
| Waiting gaps | Ghi giả thuyết, không kết luận vượt bằng chứng | PASS / FAIL / NOT TESTED |
| TraceQL | Query đúng syntax/scope và có kết quả phù hợp | PASS / FAIL / NOT TESTED |
| Logs/metrics | Liên kết đúng service/time/trace ID | PASS / FAIL / NOT TESTED |
| Sampling/retention | Giới hạn coverage được ghi rõ | PASS / FAIL / NOT TESTED |

## 22. Câu hỏi tự đánh giá

### Câu 1

Trace duration là 2 giây, nhưng không span riêng lẻ nào dài hơn 800 ms. Có mâu thuẫn không?

**Gợi ý:** Không. Nhiều spans có thể chạy tuần tự, tạo tổng khoảng thời gian dài hơn mỗi span riêng.

### Câu 2

Một child span kéo dài 700 ms nhưng nằm ngoài critical path. Có chắc tối ưu nó làm request nhanh hơn không?

**Gợi ý:** Không. Nếu child chạy song song và hoàn tất trước đường găng, giảm duration có thể không đổi end-to-end latency.

### Câu 3

Span status UNSET có nghĩa thành công không?

**Gợi ý:** Không. UNSET nghĩa là status chưa được đặt rõ; cần kiểm tra code, exception events và instrumentation.

### Câu 4

Root span OK nhưng một child span ERROR. Điều gì có thể xảy ra?

**Gợi ý:** Retry/fallback có thể khiến request cuối thành công dù một attempt hoặc dependency call đã lỗi.

### Câu 5

Parent span 900 ms, tổng child durations 1.100 ms. Có bất khả thi không?

**Gợi ý:** Không. Child spans có thể chạy song song hoặc chồng lấn; không cộng duration để suy ra trace time.

### Câu 6

Waterfall có khoảng trống 200 ms giữa hai child spans. Có thể kết luận queue wait không?

**Gợi ý:** Không. Cần queue attributes/events, producer-consumer links hoặc metrics; khoảng trống cũng có thể là code chưa instrument hoặc scheduling.

### Câu 7

TraceQL `{ duration > 1s }` và `{ trace:duration > 1s }` khác nhau thế nào?

**Gợi ý:** Cái đầu lọc span duration; cái sau lọc tổng khoảng thời gian của trace.

### Câu 8

Một query tìm 50 traces. Có thể kết luận chỉ có 50 requests không?

**Gợi ý:** Không. Sampling, retention, time range, search limits và traces có nhiều spans ảnh hưởng kết quả.

## 23. Checklist trước khi bàn giao điều tra

- [ ] Đã chọn đúng Tempo data source, tenant và time range.
- [ ] Đã ghi Trace ID, root service/name và trace duration.
- [ ] Đã phân biệt resource attributes với span attributes.
- [ ] Đã kiểm tra parent/child và span links.
- [ ] Đã đọc span kind để xác định client/server/internal/producer/consumer.
- [ ] Đã phân biệt ERROR, OK, UNSET, HTTP/RPC status và exception events.
- [ ] Đã kiểm tra cả root span và child spans, kể cả retry/fallback.
- [ ] Đã phân biệt `duration`/`span:duration` với `trace:duration`.
- [ ] Đã so span duration với baseline của cùng operation.
- [ ] Đã xem critical path trước khi ưu tiên lời gọi chậm.
- [ ] Không cộng parent/child durations hoặc spans song song để tính latency.
- [ ] Khoảng trống được ghi là giả thuyết cho tới khi có bằng chứng wait/queue.
- [ ] Đã kiểm tra events, links và async relationships.
- [ ] TraceQL attribute scope/tên field đã được xác minh từ trace thật.
- [ ] HTTP convention cũ/mới đã được phân biệt.
- [ ] Đã đối chiếu logs Loki và metrics Prometheus khi có.
- [ ] Trace ID và data links dùng giá trị thực, không hardcode.
- [ ] Đã ghi giới hạn sampling, retention, ingestion và search limits.
- [ ] Kết luận tách rõ bằng chứng, giả thuyết và việc cần kiểm tra tiếp.

## 24. Tài liệu tham khảo

- [Grafana: Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/) — trace view, span details, events, links, critical path và trace-to-logs.
- [Grafana: TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/) — truy vấn span lỗi, span chậm, exception và service.
- [Grafana Tempo: Construct TraceQL queries](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/) — scopes, intrinsics, span duration và trace duration.
- [Grafana: Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/) — service, status, duration và HTTP attribute filters.
- [Grafana: Span filters](https://grafana.com/docs/grafana/latest/datasources/tempo/span-filters/) — lọc spans trong trace view và critical path.

Tên menu, khả năng UI, schema attributes và syntax có thể thay đổi theo phiên bản. Hãy ưu tiên autocomplete/query builder và span details từ Tempo data source đang dùng.

## 25. Ghi nhớ

**Trace duration cho biết hành trình end-to-end; span duration cho biết thời gian của một operation.** Span lỗi có thể nằm dưới một root span cuối cùng thành công do retry/fallback. Span chậm chưa chắc làm request chậm nếu nó không nằm trên critical path. Một khoảng trống giữa các child spans chỉ là thời gian chưa được giải thích; muốn gọi đó là queue wait, lock wait hay network delay cần events, links, metrics hoặc instrumentation bổ sung.

Khi điều tra bằng Grafana Tempo, hãy đọc root/child spans, kind, status, attributes, events và links; dùng TraceQL để tìm lỗi, duration và quan hệ giữa các services; sau đó đối chiếu Prometheus metrics và Loki logs theo cùng trace ID/time range. Luôn ghi giới hạn do sampling, retention, partial traces và clock skew. **Một waterfall là bằng chứng về những spans đã được thu thập, không phải bản ghi hoàn hảo của mọi hoạt động trong hệ thống.**
