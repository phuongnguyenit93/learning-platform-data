# Phân biệt thời lượng span với thời gian toàn yêu cầu

## 1. Mục tiêu: một request có nhiều span, nhưng chỉ có một khoảng chờ đầu-cuối

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trong chương **Hiển thị trace**, bài này làm rõ một khác biệt quan trọng khi đọc trace waterfall: **thời lượng của một span mô tả một thao tác được instrument; thời gian toàn yêu cầu mô tả khoảng thời gian của thao tác đầu-cuối được quan sát**.

Một request checkout có thể đi qua gateway, ứng dụng checkout, dịch vụ thanh toán và database. Trace của request đó chứa nhiều spans: một span nhận HTTP request, một span gọi payment service, một span xử lý ở payment, một span truy vấn database. Mỗi span có thời điểm bắt đầu/kết thúc riêng. Chúng có thể **lồng nhau hoặc chạy chồng lấn**, nên cộng thời lượng của tất cả spans không cho ra thời gian người dùng chờ.

Ví dụ, một request mất **950 ms** từ client bắt đầu gửi đến khi client nhận phản hồi. Trong đó:
- Client span bao trùm khoảng 950 ms.
- Server span checkout xử lý trong khoảng 800 ms.
- Các spans DB, payment và cache nằm bên trong, có thể chồng thời gian.
- Tổng duration của các spans con cộng lại có thể lớn hơn 800 ms vì có fan-out/parallel calls hoặc các spans lồng nhau.

Nếu nhìn vào một span DB 150 ms rồi kết luận toàn request mất 150 ms, ta bỏ qua thời gian còn lại ở queue, ứng dụng, network, xử lý khác và các dependencies.

Sau bài học, bạn có thể:
1. Định nghĩa **span, trace, root span, parent/child span và request**.
2. Tính duration một span từ timestamp bắt đầu và kết thúc; phân biệt elapsed time với CPU time.
3. Giải thích trace/request envelope và vì sao **không cộng duration của mọi spans** để tính end-to-end latency.
4. Phân biệt **inclusive duration** và **self/exclusive time**, kể cả khi child spans chạy song song.
5. Đối chiếu **client span, server span, internal span và dependency span** để chọn đúng boundary đo.
6. Đọc waterfall trong Grafana Tempo, nhận biết overlap, gaps, retries và missing spans.
7. Hiểu ảnh hưởng của **sampling, context propagation, async links, clock skew và retention**.
8. Dùng TraceQL và liên kết Prometheus/Loki để kiểm tra request chậm, không suy diễn từ một trace thành toàn bộ traffic.

> **Phạm vi:** Ví dụ dùng OpenTelemetry-style spans và Grafana Tempo. Tên thuộc tính, span kinds, giao diện trace view và cách hiển thị trace duration có thể thay đổi theo instrumentation, phiên bản Grafana/Tempo và datasource. Hãy xác minh trace thật trước khi dùng một giá trị để đối chiếu SLO.

## 2. Các khái niệm: request, trace và span không đồng nghĩa

| Khái niệm | Ý nghĩa | Ví dụ checkout |
| --- | --- | --- |
| **Request** | Một lần gọi nghiệp vụ/giao thức từ góc nhìn được chọn | `POST /checkout` từ client |
| **Span** | Một đơn vị công việc có start time, end time, context và attributes | `checkout handler`, `SELECT orders`, `call payment` |
| **Trace** | Tập spans được liên kết bằng trace context để mô tả một hành trình xử lý | Hành trình từ client qua checkout tới payment/DB |
| **Root span** | Span ở gốc cây parent-child của trace; không có parent span trong cây đó | Client request hoặc server request tùy instrumentation |
| **Parent span** | Span sinh ra/ngữ cảnh trực tiếp của một span khác | Checkout handler là parent của DB call |
| **Child span** | Span được tạo trong ngữ cảnh của parent | `SELECT orders` là child của handler |
| **Span link** | Liên kết một span với span context khác mà không biểu diễn quan hệ parent-child | Consumer span liên kết với producer span của message |

Một **request** có thể tương ứng với một trace, nhưng không phải mọi trace đều đại diện đúng một HTTP request:
- Một trace có thể đại diện workflow nhiều bước.
- Một request có thể không được trace đầy đủ do sampling, propagation lỗi hoặc instrumentation thiếu.
- Một trace có thể có các spans từ nhiều services.
- Một hoạt động bất đồng bộ có thể tạo trace/segment mới được liên kết bằng span links.
- Một service có thể tạo nhiều spans cho một request, nhưng không phải span nào cũng là một request.

Do đó, trước khi so duration, hãy xác định **đối tượng đo**: HTTP request, transaction, job, message, RPC call hay span nội bộ.

## 3. Thời lượng một span được tính như thế nào?

Một span thường có:
- `start_time`: thời điểm bắt đầu.
- `end_time`: thời điểm kết thúc.
- `duration`: hiệu hai timestamp theo đơn vị thời gian.

```text
span_duration = end_time - start_time
```

Ví dụ:

```text
start_time = 14:10:00.100
end_time   = 14:10:00.250
duration   = 150 ms
```

Duration thường biểu diễn **elapsed/wall-clock time** mà thao tác span bao phủ. Nó có thể bao gồm:
- Thời gian CPU thực thi.
- Thời gian chờ thread/worker.
- Thời gian chờ network hoặc database.
- Thời gian chờ lock, semaphore, queue hoặc dependency.
- Scheduling delay trong khoảng start/end.

Vì vậy, **span duration không phải CPU time**. Một DB client span kéo dài 150 ms có thể chủ yếu là thời gian chờ database/network, không phải ứng dụng dùng CPU 150 ms.

### 3.1. Span duration không phải timestamp kết thúc

Nếu span bắt đầu lúc 14:10:00.100 và kết thúc 14:10:00.250, thì:
- Start time là 14:10:00.100.
- End time là 14:10:00.250.
- Duration là 150 ms.

Đặt marker ở end time không có nghĩa thao tác mất 14:10:00.250. Khi xem waterfall, độ dài thanh span thể hiện duration; vị trí ngang biểu diễn thời điểm tương đối trong trace.

### 3.2. Đơn vị phải nhất quán

Trace UI có thể hiển thị `150 ms`, `0.15 s` hoặc định dạng rút gọn. Khi so với Prometheus histogram:
- `http_request_duration_seconds` thường có đơn vị **seconds**.
- Attribute hoặc log field có thể ghi `duration_ms` là **milliseconds**.
- Span timestamps thường được lưu ở độ phân giải cao; UI chọn đơn vị hiển thị.

Đừng so `0.15` giây với `150` mili giây như hai giá trị khác nhau. Đọc unit và tên field trước khi kết luận.

## 4. Thời gian toàn yêu cầu được xác định từ đâu?

Với một trace đầy đủ, có một root span đại diện đúng thao tác đầu-cuối đang quan tâm, **duration của root span thường là cách đo gần nhất với khoảng thời gian của thao tác đó**.

Ví dụ:
- Client root span bắt đầu khi client bắt đầu request và kết thúc khi nhận response.
- Server span bắt đầu khi server nhận request và kết thúc khi server hoàn tất xử lý response.
- Client span có thể dài hơn server span vì còn thời gian network, gateway/queue hoặc xử lý phía client.

Một trace viewer cũng có thể biểu diễn **trace envelope** — khoảng từ span sớm nhất bắt đầu đến span muộn nhất kết thúc trong dữ liệu trace hiện có. Trong trace một root span đầy đủ bao trùm các spans con, envelope thường trùng hoặc gần duration root span. Nếu root span thiếu hoặc trace chỉ có một phần, envelope hiển thị chỉ là khoảng của **các spans được lưu**, không bảo đảm toàn bộ thời gian người dùng chờ.

### 4.1. Trace duration không phải tổng duration các spans

Nếu spans con lồng nhau, parent duration đã bao gồm thời gian các children chạy bên trong. Cộng cả parent và children sẽ đếm cùng một khoảng nhiều lần.

```text
Không dùng:
trace_duration = SUM(all_span_durations)

Nên xác định:
request_duration = duration của span đại diện request
hoặc
trace_envelope = latest_observed_end - earliest_observed_start
khi phải mô tả phạm vi spans hiện có.
```

**Chọn đúng root/boundary trước khi đọc duration.** Không phải mọi trace viewer hay instrumentation đều có cùng root span semantics; hãy mở span details và kiểm tra parent, kind, timestamps.

## 5. Ví dụ: client request 950 ms, server xử lý 800 ms

Giả sử một lần checkout có các mốc thời gian tương đối so với lúc client bắt đầu:

| Span | Kind | Bắt đầu | Kết thúc | Duration |
| --- | --- | ---: | ---: | ---: |
| Client `POST /checkout` | CLIENT, root | 0 ms | 950 ms | **950 ms** |
| Server `POST /checkout` | SERVER | 50 ms | 850 ms | **800 ms** |
| Checkout handler | INTERNAL | 60 ms | 830 ms | **770 ms** |
| Auth check | INTERNAL | 70 ms | 130 ms | 60 ms |
| DB query | CLIENT | 180 ms | 330 ms | 150 ms |
| Call payment | CLIENT | 360 ms | 780 ms | 420 ms |
| Payment handler | SERVER | 390 ms | 740 ms | 350 ms |
| Payment DB query | CLIENT | 450 ms | 650 ms | 200 ms |

Ở đây:
- **Thời gian client end-to-end được quan sát:** 950 ms.
- **Thời gian server checkout:** 800 ms.
- **Thời gian checkout handler:** 770 ms.
- **Thời gian payment call:** 420 ms.
- **Thời gian payment DB query:** 200 ms.

Không cộng 950 + 800 + 770 + 60 + 150 + 420 + 350 + 200 để ra thời gian request. Các khoảng parent-child lồng nhau đã được tính nhiều lần.

### 5.1. Timeline minh họa

```mermaid
flowchart LR
    C["Client root: 0–950 ms"] --> S["Checkout server: 50–850 ms"]
    S --> H["Handler: 60–830 ms"]
    H --> A["Auth: 70–130 ms"]
    H --> D["DB query: 180–330 ms"]
    H --> P["Payment client: 360–780 ms"]
    P --> PS["Payment server: 390–740 ms"]
    PS --> PD["Payment DB: 450–650 ms"]
```

Sơ đồ cho thấy **cấu trúc cha-con**, còn bảng phía trên cung cấp các khoảng thời gian cụ thể. Khoảng trống giữa các child spans không nhất thiết là “thời gian không làm gì”; có thể là code nội bộ chưa được instrument, xử lý CPU, scheduling, chờ queue hoặc thao tác đồng bộ khác.

## 6. Inclusive duration và self/exclusive time

**Inclusive duration** của một span là toàn bộ khoảng start-to-end của span đó, kể cả thời gian các child spans chạy bên trong.

**Self/exclusive time** cố gắng mô tả phần thời gian của span không được bao phủ bởi các child spans trực tiếp, theo cách tính của công cụ. Trong cây span được instrument đầy đủ và các khoảng con nằm trong parent:

```text
self_time ≈ parent_span_interval
            - union(intervals_of_direct_child_spans)
```

Điểm quan trọng là dùng **union của các khoảng child**, không cộng duration child một cách mù quáng khi chúng chạy song song.

Ví dụ parent handler dài 800 ms:
- Child A chạy từ 100 đến 400 ms: 300 ms.
- Child B chạy từ 250 đến 550 ms: 300 ms.
- Hai children chồng nhau 150 ms.
- Tổng duration children là 600 ms, nhưng hợp các khoảng children chỉ dài 450 ms.
- Phần thời gian ngoài hai child intervals là 800 − 450 = **350 ms**.

```text
parent inclusive duration = 800 ms
sum(child durations)       = 300 + 300 = 600 ms
union(child intervals)     = 450 ms
exclusive/self time        = 800 - 450 = 350 ms
```

Nếu lấy `800 − 600 = 200 ms`, ta đánh giá thấp self time vì đã trừ phần overlap hai lần.

### 6.1. Self time không tự bằng CPU time

350 ms ngoài child intervals có thể chứa:
- Code đồng bộ chưa tạo span con.
- Chờ thread, lock hoặc event loop.
- Xử lý CPU.
- Chờ một dependency chưa được instrument.
- Khoảng trống do trace thiếu spans.

Do đó, **self time là thời gian không được giải thích bởi các child spans được tính**, không phải số mili giây CPU process thực sự tiêu thụ.

### 6.2. Parent và child không phải lúc nào cũng lồng hoàn hảo

Trong xử lý đồng bộ, child thường bắt đầu và kết thúc trong khoảng parent. Với async work, callback, message processing hoặc context propagation không đúng, child có thể xuất hiện ngoài khoảng parent, hoặc được liên kết bằng **span link** thay vì parent-child. Khi đó không áp dụng máy móc công thức self time; đọc cấu trúc trace và semantics của instrumentation.

## 7. Client span và server span: chọn đúng ranh giới đo

Một lời gọi HTTP qua network có thể tạo:
- **CLIENT span** ở bên gọi.
- **SERVER span** ở bên nhận.

CLIENT span bao trùm thời gian caller chờ lời gọi hoàn tất. SERVER span bao trùm thời gian server xử lý request theo boundary của instrumentation.

```mermaid
sequenceDiagram
    participant C as Client service
    participant G as Gateway
    participant S as Checkout server
    C->>G: HTTP request
    Note over C: CLIENT span bắt đầu
    G->>S: Forward request
    Note over S: SERVER span bắt đầu khi nhận
    S-->>G: Response
    Note over S: SERVER span kết thúc
    G-->>C: Response
    Note over C: CLIENT span kết thúc khi caller nhận response
```

Client duration có thể lớn hơn server duration vì:
- Network/connection setup hoặc gateway forwarding.
- Queueing trước khi server handler bắt đầu.
- Response transfer/streaming.
- Retry logic ở client.
- Các bước ở client trước/sau remote call.

### 7.1. So sánh với metric latency nào?

| Metric | Span phù hợp hơn để so | Điều kiện |
| --- | --- | --- |
| Client-side request latency | CLIENT span | Cùng client operation, retry semantics, route và boundary |
| Server HTTP request duration | SERVER span | Cùng thời điểm nhận/hoàn tất và cùng cách tính timeout |
| DB client latency | DB CLIENT span | Cùng operation và endpoint |
| End-to-end user journey | Client/root workflow span hoặc RUM metric | Có bao gồm các bước người dùng thực sự chờ |
| Gateway latency | Gateway SERVER/CLIENT span tùy điểm đo | Phải biết gateway đo trước hay sau upstream |

Không so p95 metric server với duration client span của một trace rồi kết luận metrics sai. Hai số có thể đúng vì **đang đo hai đoạn khác nhau**.

### 7.2. Root span phụ thuộc cách instrument

Root span của trace có thể là client span, server span hoặc span workflow. Nếu client instrumentation không có, root có thể bắt đầu ở server; khi đó trace duration **không chứa thời gian trước khi server nhận request**.

Tên `root` chỉ nói vị trí trong cây parent-child; nó không bảo đảm span đó đại diện trải nghiệm người dùng. Kiểm tra `span.kind`, operation name, attributes và nơi instrumentation bắt đầu/kết thúc.

## 8. Async, messaging và span links

Không phải mọi công việc đều nằm trong một chuỗi request đồng bộ. Ví dụ:
1. API nhận yêu cầu thanh toán.
2. API ghi message vào queue rồi trả response.
3. Consumer lấy message sau vài giây.
4. Consumer xử lý và gọi database.
5. Một worker khác phát event hoàn tất.

Nếu consumer span được tạo sau khi producer span đã kết thúc, việc biểu diễn nó như child chạy đồng thời trong request có thể không đúng semantics. **Span link** có thể liên kết consumer với producer/message context mà không ép quan hệ parent-child.

Vì vậy:
- API response time có thể chỉ là thời gian **enqueue/accept**, không phải thời gian thanh toán hoàn tất.
- Workflow duration từ producer tới consumer có thể dài hơn trace root của HTTP request.
- Nếu trace được tách thành nhiều trace/segments, cần link/context để nối điều tra.
- Không cộng durations các spans consumer, worker và API thành một latency request nếu mục tiêu nghiệp vụ không định nghĩa như vậy.

**Xác định câu hỏi trước:** bạn đang đo HTTP response, thời gian message nằm trong queue, thời gian consumer xử lý hay toàn bộ business workflow?

## 9. Fan-out, parallel calls và retries làm tổng span duration lớn hơn wall-clock time

Một request có thể gọi ba dependencies đồng thời:
- Inventory: 300 ms.
- Pricing: 250 ms.
- Promotions: 400 ms.

Nếu cả ba bắt đầu gần như cùng lúc, thời gian chờ của parent có thể khoảng **400 ms** (cộng thêm overhead), không phải 950 ms. Cộng duration các child là 950 ms, nhưng chúng chạy song song.

Retries cũng cần phân biệt:
- Client span bao trùm **toàn bộ retry operation** có thể dài 900 ms.
- Ba attempt spans có duration 200, 250, 180 ms, tổng 630 ms.
- Các khoảng backoff giữa attempts có thể chiếm phần còn lại.
- Nếu attempts chồng lấn do hedging, tổng durations còn có thể lớn hơn wall-clock đáng kể.

Một trace có nhiều spans `HTTP GET` không tự nghĩa là nhiều requests người dùng độc lập; chúng có thể là retries/attempts của cùng một operation.

### 9.1. Đếm requests khác đếm spans

Nếu một request tạo 12 spans, một truy vấn đếm 12 spans **không phải** 12 HTTP requests. Khi xây metrics hoặc dashboard:
- Đếm request từ metric ở đúng boundary.
- Dùng root/client/server spans phù hợp khi truy vấn traces.
- Phân biệt spans của retries, DB calls, cache calls và middleware.
- Không tính throughput bằng tổng số spans.

## 10. Trace duration trong Tempo: đọc trace envelope có điều kiện

Trong Grafana Tempo trace view, người học có thể thấy:
- Trace ID.
- Danh sách spans và quan hệ parent-child.
- Service/operation, span kind.
- Start time, duration, status, attributes.
- Waterfall/timeline.
- Các liên kết tới logs/metrics nếu cấu hình.

Một trace hoàn chỉnh có root span bao trùm workflow thường cho một khoảng tổng thể dễ đọc. Tuy nhiên, **cách UI tính hoặc hiển thị trace duration phụ thuộc trace structure và phiên bản**. Khi root span bị thiếu, viewer có thể chỉ có khoảng từ span sớm nhất tới span muộn nhất được lưu.

Ví dụ:
- Span A: 14:10:00.000–14:10:00.800.
- Span B: 14:10:00.100–14:10:00.300.
- Span C: 14:10:00.500–14:10:00.950.

Trace envelope quan sát được là 950 ms (từ 0 đến 950 ms), dù span A chỉ dài 800 ms và tổng durations A+B+C là 1.550 ms.

**Không gọi envelope là user end-to-end time** nếu thiếu client span hoặc operation gốc không đại diện user journey.

## 11. Missing spans và partial traces: khoảng quan sát có thể ngắn hơn thực tế

Một trace có thể không đầy đủ do:
- Sampling loại bỏ trace hoặc một phần spans theo cơ chế thu thập.
- Collector/exporter mất dữ liệu hoặc queue bị quá tải.
- Service chưa instrument hoặc không propagate trace context.
- Một dependency không hỗ trợ tracing.
- Retention đã xóa một phần dữ liệu.
- Query/search chưa trả đầy đủ do giới hạn hoặc lỗi.
- Trace bị tách vì message/async context không được liên kết.

Khi thiếu span:
- Parent duration vẫn có thể bao gồm thời gian thực hiện dependency nhưng không có child để giải thích.
- Trace envelope có thể không phản ánh toàn bộ thao tác nếu root/đầu/cuối bị mất.
- “Không thấy DB span” không chứng minh request không gọi DB.
- Một trace có duration 300 ms không chứng minh mọi request cùng loại đều dưới 300 ms.

**Đọc trạng thái completeness** nếu backend/UI cung cấp; nếu không, ghi rõ trace là bằng chứng từ **mẫu đã lưu**.

## 12. Sampling: trace chậm nhìn thấy được không phải phân phối toàn traffic

Distributed tracing thường dùng sampling để kiểm soát lượng dữ liệu:
- Head sampling quyết định sớm dựa trên thông tin ban đầu.
- Tail sampling có thể giữ trace dựa trên tiêu chí sau khi thấy kết quả, nếu pipeline hỗ trợ.
- Sampling có thể ưu tiên lỗi hoặc trace chậm, tùy policy.
- Một số traces bị loại, một số được giữ.

Nếu chỉ giữ traces lỗi/chậm, p95 từ những trace tìm được **không đại diện p95 toàn traffic**. Nếu sampling ngẫu nhiên, kết quả vẫn có sai số và cần số mẫu đủ lớn; nếu sampling theo policy, bias còn có thể rõ hơn.

**Latency SLO nên dựa trên metrics/histograms được instrument đầy đủ và có semantics phù hợp**, còn traces giúp giải thích đường đi của các requests mẫu.

## 13. Clock skew: waterfall có thể lệch dù span durations riêng vẫn hợp lý

Span timestamps thường được ghi bởi clocks của các processes/hosts khác nhau. Nếu đồng hồ giữa các nodes không đồng bộ:
- Parent span có thể hiển thị bắt đầu sau child span.
- Child có thể trông như bắt đầu trước parent.
- Khoảng network/wait suy ra từ timestamp chéo máy có thể âm hoặc vô lý.
- Trace envelope từ timestamp sớm nhất/muộn nhất có thể bị kéo rộng/hẹp.

Một span được bắt đầu và kết thúc trong cùng process thường có thể có duration hữu ích ngay cả khi clock của host lệch so với host khác; nhưng clock step hoặc timestamp instrumentation sai vẫn có thể làm duration của chính span bị sai.

Khi thấy thanh child lệch ra ngoài parent:
1. Kiểm tra host/service tạo span.
2. Xác minh NTP/clock synchronization.
3. Xem timestamp và duration raw của từng span.
4. Kiểm tra async link/context và việc tạo span sau khi parent kết thúc.
5. Đừng tự sửa timestamp trong dashboard để che clock skew.

**Không suy network latency bằng cách trừ timestamp giữa hai host** nếu chưa biết clock skew và semantics của hai spans.

## 14. Đọc waterfall trong Grafana Tempo theo thứ tự

Khi mở một trace:
1. Xác định **trace ID** và service/operation chính.
2. Tìm root span hoặc span đại diện boundary cần đo.
3. Đọc start/end/duration của root.
4. Quan sát các spans con và service names.
5. Tìm spans dài bất thường hoặc các nhánh chạy song song.
6. Kiểm tra **span kind** (CLIENT/SERVER/INTERNAL/PRODUCER/CONSUMER) để hiểu thao tác.
7. Mở attributes/events/status của span có duration lớn.
8. So với siblings/requests khác nếu có mẫu.
9. Dùng links tới logs/metrics để xác minh.
10. Ghi kết luận theo đúng scope: **một trace**, một request hay toàn service.

Waterfall là biểu diễn **trục thời gian và cấu trúc spans**. Thanh dài nhất có thể là root span hoặc một dependency; không tự có nghĩa nó tiêu thụ nhiều CPU nhất. Một span DB dài 500 ms có thể là bottleneck đáng điều tra, nhưng cần xem đó là wait time, query execution, network hoặc pool acquisition.

### 14.1. Các khoảng trống trong waterfall

Khoảng trống giữa spans có thể là:
- Code nội bộ chưa instrument.
- Scheduling/queue wait.
- Work đồng bộ không tạo child spans.
- Thời gian truyền dữ liệu/response.
- Thiếu spans do sampling/collector.
- Clock skew.

Đừng tự gán mọi khoảng trống thành “CPU processing”. Nếu cần CPU time, dùng profiling/runtime metrics phù hợp.

## 15. Span kind và attributes giúp xác định duration thuộc thao tác nào

OpenTelemetry thường phân biệt các span kinds:

| Span kind | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **INTERNAL** | Công việc nội bộ trong process | Handler, validation, business logic |
| **SERVER** | Nhận và xử lý request ở server | HTTP server operation |
| **CLIENT** | Gọi một remote service/dependency | HTTP client, database client |
| **PRODUCER** | Gửi message/event | Publish message vào queue |
| **CONSUMER** | Nhận/xử lý message/event | Worker xử lý message |

Attributes có thể cho biết:
- `service.name`, `deployment.environment.name`.
- HTTP method, route, response status.
- `db.system`, operation/statement đã được redact phù hợp.
- Messaging system/destination.
- Error/status, retry attempt, peer/service endpoint.

Tên attribute có thể thay đổi theo semantic conventions và phiên bản instrumentation. **Đừng dựa vào một attribute giả định** nếu Explore/Tempo không cho thấy nó có trong spans thật.

## 16. TraceQL: tìm trace theo service và duration

Với Tempo datasource trong Grafana Explore, TraceQL có thể tìm traces phù hợp điều kiện. Ví dụ tìm trace có service checkout và duration lớn hơn 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Tìm span server thuộc checkout theo route, nếu spans có attributes tương ứng:

```traceql
{ resource.service.name = "checkout" && span.kind = "server" && span.http.route = "/checkout" }
```

Tìm spans có duration lớn hơn 1 giây trong service payment:

```traceql
{ resource.service.name = "payment" && duration > 1s }
```

**Cần phân biệt query scope:** TraceQL filter có thể trả traces chứa span phù hợp; tùy biểu thức và cách query, kết quả không phải một bảng percentile tổng traffic. Mở từng trace để xem root span và quan hệ parent-child. Kiểm tra tên resource/span attributes thực tế, phiên bản TraceQL và time range.

### 16.1. Query duration không thay thế histogram

TraceQL giúp tìm **mẫu traces đã lưu** theo điều kiện. Prometheus histogram giúp tính phân phối latency theo instrumentation/traffic được thu thập. Một query TraceQL `duration > 500ms` không tự cho biết “bao nhiêu phần trăm mọi requests chậm hơn 500ms” nếu trace sampling không đại diện đầy đủ.

## 17. So sánh span duration với Prometheus request latency

Một histogram HTTP server có thể đo request duration và xuất classic series:
- `http_server_request_duration_seconds_bucket`
- `http_server_request_duration_seconds_sum`
- `http_server_request_duration_seconds_count`

Tên cụ thể tùy instrumentation/semantic convention. Ví dụ p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

Để so một trace với metric:
1. Chọn **SERVER span** tương ứng request ở cùng service.
2. Xác nhận metric histogram đo cùng boundary start/end.
3. Dùng cùng service, environment, route/status nếu labels có.
4. Xem khoảng thời gian metric window bao phủ trace timestamp.
5. Nhớ p95 là phân vị của nhiều observations; duration một span là **một quan sát cụ thể**.

Nếu metric đo từ gateway còn span đo handler, chênh lệch có thể là hợp lý. Nếu histogram ghi seconds nhưng span viewer hiển thị ms, chuyển đơn vị trước khi so.

### 17.1. Không so một trace với p95 như hai đại lượng cùng loại

Ví dụ trace cụ thể có root duration 900 ms, còn p95 service trong 5 phút là 450 ms. Điều đó có nghĩa trace này chậm hơn ngưỡng p95 trong cửa sổ; không chứng minh p95 query sai. Ngược lại, một trace 200 ms cũng không chứng minh service p95 dưới 200 ms.

## 18. Liên kết log và trace: dùng trace ID có thật

Logs Loki có thể chứa `trace_id`/`span_id`; Grafana có thể cấu hình derived fields hoặc correlation links để mở trace tương ứng. Ví dụ JSON log:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment provider timeout",
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

LogQL tìm logs lỗi (labels giả định):

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

TraceQL tìm traces checkout dài hơn 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Để correlation đáng tin:
- Trace ID phải được tạo và propagate qua service boundaries.
- Log entry phải ghi cùng trace ID, đúng format.
- Loki/Tempo datasources và tenant phải truy cập được.
- Derived field/data link phải được cấu hình đúng.
- Time range phải tính tới ingest lag và clock skew.

Không tạo link Tempo từ một log chỉ có `request_id` nếu chưa có mapping sang trace ID. Không đưa raw token hoặc dữ liệu nhạy cảm vào URL.

## 19. Những trường hợp span duration và request duration lệch nhau hợp lý

| Tình huống | Span có thể đo | Request/operation có thể đo | Vì sao lệch |
| --- | --- | --- | --- |
| Client/server | SERVER 800 ms | CLIENT 950 ms | Network/gateway/client overhead |
| DB call | DB CLIENT 150 ms | HTTP request 950 ms | Chỉ một phần request là DB |
| Parallel dependencies | Mỗi child 300–400 ms | Parent 400–500 ms | Các calls chạy chồng |
| Retry | Một attempt 200 ms | Client operation 900 ms | Nhiều attempts và backoff |
| Async queue | Consumer processing 400 ms | Business workflow 5 s | Queue wait và thời gian giữa producer/consumer |
| Missing instrumentation | Child span 100 ms | Parent 800 ms | Phần công việc còn lại chưa được instrument |
| Partial trace | Spans đã lưu 300 ms | Request thật 900 ms | Root/đầu/cuối hoặc spans bị thiếu |
| Streaming response | Server span đến lúc handler trả | Client chờ đến khi stream kết thúc | Boundary kết thúc khác nhau |
| Clock skew | Timestamp chéo host lệch | Envelope hiển thị sai | Đồng hồ không đồng bộ |

Chênh lệch không tự chứng minh bug. Trước hết, xác định **các phép đo có cùng semantics hay không**.

## 20. Case study: tổng span durations là 3,7 giây nhưng request chỉ mất 950 ms

Một dashboard checkout có trace:
- Root client span: 950 ms.
- Server checkout span: 800 ms.
- Handler span: 770 ms.
- Auth child: 60 ms.
- DB child: 150 ms.
- Payment client span: 420 ms.
- Payment server span: 350 ms.
- Payment DB child: 200 ms.

Nếu cộng tất cả durations, ta có:

```text
950 + 800 + 770 + 60 + 150 + 420 + 350 + 200
= 3 700 ms
```

Tổng này **không phải request duration**. Các spans bao phủ những đoạn thời gian lồng nhau. Trace envelope của ví dụ là 950 ms từ client root start tới client root end.

### 20.1. Câu hỏi điều tra

- Client root span có bắt đầu ở thời điểm người dùng khởi tạo request không?
- Server span có bắt đầu khi request tới checkout server không?
- Payment span 420 ms nằm trong server handler 770 ms hay có overlap với công việc khác?
- Payment server span 350 ms là child/remote span của client call hay chỉ liên kết theo cách khác?
- DB span 200 ms nằm trong payment server span hay có overlap?
- Có retry hoặc queue wait nào chưa được instrument?

### 20.2. Cách báo cáo chính xác

Không ghi “trace duration 3,7 giây”. Báo:
- **Client-observed operation:** 950 ms.
- **Checkout server processing:** 800 ms.
- **Payment client call:** 420 ms.
- **Payment server span:** 350 ms.
- **Payment DB span:** 200 ms.

Sau đó nêu spans lồng nhau/overlap và những khoảng chưa instrument. Nếu cần đo toàn bộ business workflow đến khi payment consumer hoàn tất, phải định nghĩa **workflow duration** riêng thay vì lấy tổng durations.

## 21. Thực hành: đọc một trace và xác định đúng latency boundary

Làm trong **Grafana/Tempo sandbox hoặc trace mẫu được phép truy cập**. Không suy diễn từ trace production nhạy cảm nếu không có quyền.

### Bước 1 — Chọn trace

Mở Explore, chọn Tempo datasource và tìm một trace của service checkout theo thời gian/trace ID. Nếu chưa có dữ liệu, dùng trace demo có spans cha-con.

### Bước 2 — Xác định root

Ghi:
- Trace ID.
- Root span name.
- Root span kind.
- Start time, end time và duration.
- Resource service name/environment nếu có.

Giải thích root span có đại diện client request, server request hay workflow nội bộ.

### Bước 3 — Chọn các child spans

Ghi tối thiểu:
- Một INTERNAL span.
- Một CLIENT span.
- Một SERVER span ở dependency nếu có.
- Một DB span nếu trace có.

Với từng span, ghi start/end/duration và parent ID. Không cộng durations.

### Bước 4 — Đọc waterfall

Tìm:
- Spans lồng nhau.
- Spans chạy song song/overlap.
- Khoảng trống không có spans.
- Retry attempts.
- Span kết thúc ngoài parent (nếu có) và nguyên nhân khả dĩ.

Tính trace envelope từ earliest start/latest end của spans được hiển thị; so với root span duration và giải thích khác biệt nếu có.

### Bước 5 — Tính inclusive và self time

Chọn parent có ít nhất hai children. Vẽ interval start/end, tính **union của child intervals**, rồi ước lượng self time. Nếu children overlap, không lấy tổng durations để trừ. Ghi rõ đây là phép tính dựa trên các child spans hiển thị.

### Bước 6 — So với metric

Mở dashboard Prometheus, chọn cùng service/environment và khoảng thời gian chứa trace. So server span với histogram server request duration; so client span với client metric nếu có. Đảm bảo unit và boundary giống nhau.

### Bước 7 — Tìm log liên quan

Nếu spans/logs có trace ID, mở Loki logs qua link/derived field hoặc query. Xác minh log entry thuộc đúng service, environment, trace ID và time window.

### Bước 8 — Thử trace thiếu spans

Tìm một trace chỉ có một service hoặc thiếu dependency spans. Nêu ít nhất hai lý do có thể: chưa instrument, context propagation, sampling, collector loss hoặc retention. Không kết luận dependency không được gọi.

### Bước 9 — Ghi kết quả

Viết một đoạn ngắn gồm:
- Request/client duration.
- Server duration.
- Dependency spans đáng chú ý.
- Overlap/parallelism/retries.
- Missing instrumentation/sampling caveats.
- Metric/log evidence đã đối chiếu.

## 22. Bảng chẩn đoán khi duration không khớp

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Tổng durations spans lớn hơn request duration | Parent-child lồng nhau, parallel spans | Đọc waterfall và intervals |
| Root duration ngắn hơn user wait | Root bắt đầu ở server, thiếu client/network/queue span | Kiểm tra root kind và instrumentation boundary |
| Server span ngắn hơn client span | Network, gateway, queue, response transfer hoặc client overhead | So timestamps và span kinds |
| Child span bắt đầu trước parent | Clock skew, async context, parent sai hoặc instrumentation | Xem raw timestamps, links và host clocks |
| Không thấy DB span nhưng request chậm | DB chưa instrument, sampling, propagation hoặc collector loss | Kiểm tra instrumentation và logs |
| Trace envelope dài hơn root span | Span ngoài root interval, async links hoặc root thiếu | Xem earliest/latest span và trace structure |
| TraceQL tìm được vài trace chậm, p95 metric bình thường | Trace sample không đại diện, một outlier hoặc khác boundary | So histogram, sampling và time range |
| Metric p95 lớn hơn mọi trace tìm thấy | Sampling, time window, service scope hoặc trace search limit | Xác minh query, coverage, time range |
| DB span 500 ms nhưng CPU thấp | Chủ yếu là wait/network/lock hoặc DB execution | Xem DB metrics và span events |
| Span duration âm/0 bất thường | Clock/timestamp instrumentation sai hoặc dữ liệu hỏng | Kiểm tra start/end raw và SDK/exporter |
| Retry spans nhiều nhưng root chỉ 1 request | Một request có nhiều attempts | Phân biệt attempt count với request count |
| Consumer span không nằm trong producer root | Async message, span links hoặc trace tách | Kiểm tra messaging context và links |
| Trace ID trong log không mở được Tempo | Sai ID format, datasource, tenant hoặc retention | Kiểm tra derived field và trace tồn tại |
| Waterfall gap lớn | Công việc chưa instrument, queue wait hoặc spans thiếu | Đối chiếu metrics/logs/profiling |
| Root span không có parent | Có thể là root thực hoặc propagation bị đứt | Xem entry point và trace context |

## 23. Checklist trước khi dùng trace duration để báo cáo latency

- [ ] Tôi xác định **đối tượng đo** là HTTP request, RPC, job, message hay workflow.
- [ ] Tôi biết span nào là **root span** và root có đúng boundary nghiệp vụ không.
- [ ] Tôi phân biệt **span duration**, **root duration** và **trace envelope**.
- [ ] Tôi không cộng durations của parent và children để tính end-to-end latency.
- [ ] Tôi hiểu child spans có thể **lồng nhau hoặc chạy song song**.
- [ ] Khi tính self time, tôi dùng union các child intervals; không trừ tổng duration khi overlap.
- [ ] Tôi không gọi self time là CPU time.
- [ ] Tôi phân biệt CLIENT và SERVER span, hiểu network/gateway/queue overhead.
- [ ] Tôi xem span kind, attributes, status, parent IDs và links.
- [ ] Tôi biết async consumer/producer có thể được nối bằng span links.
- [ ] Tôi kiểm tra retry attempts và fan-out trước khi diễn giải số spans.
- [ ] Tôi xem xét missing spans, sampling, propagation, collector loss và retention.
- [ ] Tôi kiểm tra clock skew khi waterfall có timestamps chéo host bất thường.
- [ ] Tôi chuyển đổi units seconds/ms đúng.
- [ ] Khi so với Prometheus, metric histogram và span có cùng boundary, labels và time window.
- [ ] Tôi không coi traces đã sampled là phân phối đầy đủ để tính SLO/p95.
- [ ] Logs Loki và Tempo được correlation bằng trace ID thật, đúng tenant/quyền.
- [ ] Kết luận ghi rõ phạm vi: một trace, một request hay toàn service.

## 24. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — công thức:** Một span bắt đầu lúc 14:00:00.100 và kết thúc 14:00:00.250. Duration là bao nhiêu? Nó có phải CPU time không?

**Câu hỏi 2 — nested spans:** Root span dài 950 ms, server span dài 800 ms và ba spans con lần lượt 150, 420, 350 ms. Vì sao tổng các con số không phải request duration?

**Câu hỏi 3 — boundary:** Vì sao client span có thể dài 950 ms trong khi server span chỉ dài 800 ms? Khi so với server HTTP histogram nên chọn span nào?

**Câu hỏi 4 — overlap:** Parent span dài 800 ms có hai children cùng chạy 300 ms, overlap 150 ms. Union child intervals dài bao nhiêu và self time xấp xỉ bao nhiêu?

**Câu hỏi 5 — async:** API trả response sau khi enqueue message; consumer xử lý xong 5 giây sau. API root span có đo hết workflow không? Span link giúp điều gì?

**Câu hỏi 6 — sampling:** Vì sao 20 traces tìm được trong Tempo không đủ để nói p95 toàn service là 400 ms?

**Câu hỏi 7 — clock skew:** Child span hiển thị bắt đầu trước parent span trên host khác. Nêu các nguyên nhân cần kiểm tra trước khi kết luận parent-child instrumentation sai.

**Câu hỏi 8 — metric correlation:** Một trace root 900 ms, p95 server metric 450 ms. Hai giá trị có mâu thuẫn không? Cần kiểm tra gì?

### 24.1. Đáp án định hướng

1. Duration = **150 ms**. Đây là elapsed time của thao tác span, có thể gồm CPU, waiting và I/O; không phải CPU time.
2. Parent/child intervals lồng nhau và có thể overlap; cộng duration đếm cùng khoảng nhiều lần. Request duration cần chọn root/client span đại diện boundary.
3. Client span có thể bao gồm network/gateway/queue/response overhead. So server histogram với **SERVER span** cùng boundary.
4. Hai children tổng 600 ms nhưng union là **450 ms** vì overlap 150 ms; self time xấp xỉ **800 − 450 = 350 ms**.
5. API root span thường đo thời gian nhận/enqueue/ack, không đo consumer hoàn tất. Span link liên hệ producer/consumer context mà không giả vờ consumer chạy lồng trong API request.
6. Traces có sampling, retention, search limits và không nhất thiết chọn ngẫu nhiên; p95 từ mẫu traces không đại diện toàn bộ requests nếu thiếu coverage/weighting.
7. Clock skew/NTP, async work, parent context sai, instrumentation tạo span sau parent end, hoặc timestamp ingest/display; xem raw timestamps, host clocks và links.
8. Không nhất thiết. Root trace có thể là client boundary còn metric là server boundary; kiểm tra span kind, metric definition, units, labels, window và trace sampling.

**Ghi nhớ:** **span duration là thời gian của một thao tác được instrument; request duration là thời gian của một operation đầu-cuối được xác định rõ boundary**. Trong Grafana Tempo, hãy tìm đúng root/client/server span, đọc quan hệ parent-child và các khoảng overlap, rồi đối chiếu metrics và logs cùng scope. Một trace giúp giải thích một hành trình đã quan sát; nó không tự đại diện toàn bộ traffic hoặc thay thế histogram latency.

