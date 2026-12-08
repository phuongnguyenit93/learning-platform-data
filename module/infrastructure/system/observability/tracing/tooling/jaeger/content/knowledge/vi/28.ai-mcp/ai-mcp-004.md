# Quy trình thu hẹp từ tìm trace đến sơ đồ, đường găng và span nghi vấn

## Mục tiêu

Khi một request chậm hoặc thất bại, người vận hành thường bắt đầu từ một service và một khoảng thời gian rộng. Jaeger có thể trả về nhiều trace; mỗi trace lại chứa nhiều span, quan hệ cha-con, links, attributes và events. Đọc thủ công từng trace tốn thời gian, còn để một AI agent tự suy luận từ dữ liệu không giới hạn dễ dẫn tới kết luận thiếu căn cứ hoặc truy vấn quá rộng.

Model Context Protocol (MCP) cung cấp cách chuẩn hóa để một AI application gọi các công cụ bên ngoài. Khi có MCP server nối tới Jaeger Query API, AI assistant có thể thực hiện quy trình điều tra có kiểm soát: tìm trace ứng viên, lấy chi tiết một trace, dựng span graph, xem service dependencies, xác định critical path và xếp hạng span nghi vấn. Jaeger vẫn là nguồn dữ liệu truy vết; MCP là lớp giao tiếp công cụ, không phải storage hay bộ máy tự chứng minh nguyên nhân.

Bài học tập trung vào một workflow có thể lặp lại:

1. Chuyển triệu chứng thành câu hỏi truy vấn cụ thể.
2. Thu hẹp tập trace theo service, operation, thời gian, duration, status và tags.
3. Chọn trace đại diện và lấy đầy đủ span detail.
4. Phân biệt service dependency graph với span graph của một trace.
5. Xác định đường găng dựa trên timing và quan hệ thực thi.
6. Xếp hạng span nghi vấn bằng bằng chứng latency, error, retry và baseline.
7. Trả kết luận có Trace ID, Span ID, thời điểm và giới hạn dữ liệu để người vận hành kiểm chứng.

Sau bài học, bạn có thể thiết kế MCP-assisted investigation an toàn, dùng truy vấn có giới hạn và tránh nhầm span dài nhất với nguyên nhân gốc.

## Vai trò của Jaeger, Query API và MCP

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý pipeline và lưu dữ liệu vào storage. Query service cung cấp API/UI để tìm trace và đọc span detail. Một MCP server có thể đóng vai trò adapter, ánh xạ các khả năng truy vấn của Jaeger thành tools mà MCP client có thể gọi.

```mermaid
flowchart LR
    U[Người vận hành] --> A[AI application / MCP host]
    A <-->|MCP protocol| M[Jaeger MCP server]
    M -->|Query API| Q[Jaeger Query]
    Q --> S[(Trace storage)]
    A --> R[Kết quả điều tra có dẫn chứng]
```

Các vai trò cần phân biệt:

| Thành phần | Trách nhiệm |
|---|---|
| Jaeger storage | Lưu span, index và metadata theo backend đã cấu hình |
| Jaeger Query | Tìm trace, lấy trace detail và cung cấp dữ liệu truy vấn |
| MCP server | Công bố các thao tác truy vấn dưới dạng tools và chuyển request tới Query API |
| MCP client/host | Quản lý kết nối, quyền gọi tool và đưa kết quả vào ngữ cảnh AI |
| AI model | Diễn giải câu hỏi, chọn bước truy vấn, tổng hợp bằng chứng và nêu giả thuyết |
| Người vận hành | Xác nhận phạm vi, kiểm chứng kết luận và quyết định hành động |

MCP không tự bổ sung dữ liệu chưa được instrument, không khôi phục span đã bị sampling loại bỏ và không bảo đảm storage có đủ retention. Nếu Query API không tìm thấy trace, AI cũng không thể suy ra span detail từ dữ liệu không tồn tại.

### Nhóm khả năng MCP cần có

Một integration hữu ích thường cung cấp các nhóm thao tác sau. Tên tool thực tế phụ thuộc MCP server và phiên bản; các tên dưới đây mô tả năng lực, không phải tên API bắt buộc:

| Năng lực | Đầu vào nên có | Kết quả cần trả |
|---|---|---|
| Tìm trace | Service, operation, start/end, min/max duration, tags, limit | Danh sách trace ứng viên, Trace ID, thời gian, duration, số span nếu có |
| Lấy trace detail | Trace ID | Span đầy đủ, parent, links, attributes, events, status và timing |
| Lấy service dependencies | Khoảng thời gian và phạm vi môi trường | Các service, hướng gọi và số liệu quan hệ tổng hợp nếu backend hỗ trợ |
| Liệt kê service/operation | Tên hoặc khoảng thời gian | Giá trị để xây dựng bộ lọc truy vấn |
| Đọc health/metadata | Component hoặc endpoint | Trạng thái truy vấn và thông tin hỗ trợ chẩn đoán |

Nếu server chỉ cung cấp Search và Get Trace, vẫn có thể dựng span graph và critical path từ trace detail. Service dependency graph có thể cần endpoint riêng hoặc dữ liệu tổng hợp từ nhiều trace. Không giả định MCP server nào cũng có cùng bộ tools.

## Quy trình điều tra từ câu hỏi tới trace ứng viên

### Bước 1: chuẩn hóa triệu chứng

Một yêu cầu như “checkout chậm” chưa đủ để truy vấn chính xác. Hãy chuyển nó thành các điều kiện có thể kiểm tra:

- Service bị ảnh hưởng: `checkout-api`.
- Operation: `POST /checkout` hoặc tên span tương ứng.
- Môi trường: `production`.
- Khoảng thời gian: từ lúc bắt đầu incident tới hiện tại, quy đổi đúng timezone.
- Triệu chứng: duration vượt ngưỡng, status ERROR hoặc một tag cụ thể.
- Phạm vi: tenant/cluster/region nếu hệ thống có phân vùng.

Không tự đoán Trace ID, service name hoặc tenant. Nếu thiếu khoảng thời gian, hỏi lại người vận hành hoặc dùng một cửa sổ ngắn được nêu rõ như giả định để tạo truy vấn ban đầu.

### Bước 2: tạo truy vấn hẹp và có giới hạn

Bắt đầu với service và khoảng thời gian có liên quan. Thêm operation, duration và status khi đã xác nhận tên/tag thực tế. Đặt `limit` vừa đủ để tìm mẫu, ví dụ 20–50 trace, thay vì tải hàng nghìn trace vào ngữ cảnh AI.

Ví dụ gọi Jaeger Search API trực tiếp để minh họa các điều kiện:

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'operation=POST /checkout' \
  --data-urlencode 'start=1765152000000000' \
  --data-urlencode 'end=1765155600000000' \
  --data-urlencode 'minDuration=1s' \
  --data-urlencode 'limit=30'
```

Endpoint và query parameters phải khớp phiên bản Jaeger, base path và cấu hình deployment. `start`/`end` của Jaeger Search API dùng Unix epoch microseconds. Ví dụ trên chỉ minh họa cách tạo cửa sổ một giờ; thay timestamp, service và operation bằng dữ liệu thực tế.

Một MCP tool có thể nhận các trường tương đương và thực hiện request thay cho client. Không truyền một câu hỏi tự do trực tiếp thành query không giới hạn. Hãy chuyển nó thành bộ lọc có cấu trúc, kiểm tra các giá trị và áp dụng giới hạn ở server.

### Bước 3: chọn trace đại diện

Từ danh sách ứng viên, chọn một số trace theo các tiêu chí:

- Trace chậm nhất trong cửa sổ, để hiểu worst case.
- Trace có lỗi, để xem nhánh thực thi thất bại.
- Trace gần p50 hoặc p95, để so sánh với baseline.
- Trace thành công trong cùng service/operation và khoảng thời gian, làm nhóm đối chứng.

Không kết luận nguyên nhân từ duy nhất trace chậm nhất. Một trace có thể là outlier do dữ liệu lớn, cache cold, retry hoặc một điều kiện bất thường không đại diện cho phần lớn traffic.

Giữ lại Trace ID, service, operation, start time, duration, status, tenant và số span. Sau đó lấy detail cho từng Trace ID cần phân tích.

## Từ trace detail tới span graph

Một trace detail thường chứa danh sách span. Mỗi span có tối thiểu các thông tin quan trọng:

- `traceID` và `spanID`.
- `parentSpanID` hoặc quan hệ root.
- `startTime` và `duration`.
- `operationName`/span name.
- `process` hoặc resource attributes, gồm `service.name`.
- `tags`/attributes, events/logs và status.
- Links tới span context khác nếu có.

Span graph được dựng bằng quan hệ parent-child trong cùng Trace ID. Links có thể mô tả quan hệ tới trace/span khác mà không tạo cạnh cha-con. Một span root không có parent; span con tham chiếu parent span ID.

```mermaid
flowchart TB
    A[checkout-api: POST /checkout] --> B[auth-service: validate]
    A --> C[order-service: create-order]
    C --> D[inventory-service: reserve]
    C --> E[payment-service: authorize]
    E --> F[payment-db: query]
```

Sơ đồ trên chỉ minh họa span tree. Trong trace thật, các span con có thể chạy song song; thứ tự hiển thị theo tên hoặc danh sách không nhất thiết là thứ tự thực thi. Hãy dùng start/end timestamp để xác định overlap và dependency.

### Xác thực cấu trúc trước khi phân tích

Trước khi tính latency hoặc xếp hạng span, kiểm tra:

1. Các span có cùng Trace ID không?
2. Có đúng một root span hay trace bị thiếu root/parent?
3. Parent Span ID có tồn tại trong trace detail không?
4. Span start/end có hợp lý và duration không âm không?
5. Có span bị thiếu do sampling, export failure hoặc late arrival không?
6. Service identity có nhất quán giữa resource attributes và process tags không?
7. Links có bị nhầm với parent-child không?

Nếu trace thiếu span, kết luận critical path chỉ áp dụng trên dữ liệu đã quan sát. Không coi span không có trong response là span có duration bằng 0.

## Service dependency graph khác span graph như thế nào?

Service dependency graph tổng hợp quan hệ gọi giữa các service qua nhiều trace trong một khoảng thời gian. Nó trả lời “service nào thường gọi service nào?” và có thể hiển thị request count, error rate hoặc latency theo edge nếu backend hỗ trợ.

Span graph của một trace trả lời “request cụ thể này đã đi qua những span nào, theo quan hệ nào?”. Hai sơ đồ có mục đích khác nhau:

| Đặc điểm | Service dependency graph | Span graph |
|---|---|---|
| Phạm vi | Nhiều trace trong time window | Một trace cụ thể |
| Node | Service | Span/operation |
| Edge | Quan hệ gọi giữa service | Parent-child hoặc link |
| Mục đích | Tìm dependency nóng, service có lỗi hoặc thay đổi topology | Theo dõi request cụ thể và vị trí latency/error |
| Độ chi tiết | Tổng hợp | Từng span với timing và attributes |

Dependency graph có thể giúp chọn nhánh cần điều tra. Ví dụ, nếu `checkout-api` phụ thuộc `order-service`, `inventory-service` và `payment-service`, còn edge tới `payment-service` có latency tăng, hãy ưu tiên lấy trace detail có span đi qua payment. Nhưng edge tổng hợp không chứng minh mọi request chậm đều do payment.

Kết quả dependency phụ thuộc khoảng thời gian, sampling, cách instrumentation và backend hỗ trợ. Nếu chỉ có một phần trace được giữ, graph có thể thiếu edge hoặc thể hiện tỷ lệ khác thực tế. So sánh cùng một time window và cùng phạm vi tenant/môi trường.

## Tính và diễn giải critical path

Critical path là chuỗi công việc có quan hệ phụ thuộc và quyết định thời gian hoàn thành end-to-end của request. Nó giúp tìm phần thời gian thực sự nằm trên đường kéo dài tổng latency.

Không được cộng duration của mọi span trong trace để tính request duration. Span cha thường bao phủ span con; các span con có thể chạy song song. Cộng duration cha với duration con sẽ đếm trùng thời gian.

Ví dụ một root span kéo dài 1.200 ms, trong đó hai span con chạy song song:

```text
checkout root       0 ms -------------------------------- 1200 ms
inventory           80 ms -------- 480 ms
payment             90 ms ------------------------- 1050 ms
```

Trong ví dụ, inventory mất 400 ms và payment mất 960 ms. Vì hai nhánh overlap, không thể cộng 400 + 960 + 1.200 để suy ra latency request. Nhánh payment kết thúc muộn hơn nên có ảnh hưởng lớn hơn tới thời điểm hoàn thành root span.

### Các bước đọc critical path

1. Xác định root span và thời gian tổng.
2. Sắp xếp span theo start/end time, không chỉ theo thứ tự trong JSON.
3. Xác định quan hệ parent-child và các nhánh song song.
4. Tìm chuỗi dependency có thời điểm hoàn tất muộn nhất.
5. Phân biệt inclusive duration của span với thời gian tự thực hiện (self/exclusive time) nếu công cụ cung cấp.
6. Xem span nào nằm trên critical path và phần thời gian nào có thể tối ưu.
7. Đối chiếu kết quả với trace tương tự và baseline.

Một span duration dài chưa chắc là critical. Nếu nó chạy song song và kết thúc sớm hơn nhánh khác, tối ưu span đó có thể không làm giảm end-to-end latency. Ngược lại, một span ngắn nằm trên chuỗi phụ thuộc nối tiếp có thể làm tăng tổng thời gian đáng kể nếu nó nằm ở nhiều bước.

### Inclusive time và exclusive time

- **Inclusive duration:** thời gian từ lúc span bắt đầu tới khi kết thúc, có thể bao gồm thời gian của các span con.
- **Exclusive/self time:** phần thời gian span tự tiêu thụ sau khi loại khoảng thời gian được tính cho các span con theo thuật toán của công cụ.

Không phải mọi Jaeger view hoặc MCP tool đều trả sẵn exclusive time hay critical path. Nếu phải tự tính, cần xác định thuật toán và xử lý span overlap đúng cách; ghi rõ đây là phép phân tích suy ra từ timestamps, không phải số liệu backend trả trực tiếp.

## Xếp hạng span nghi vấn

Span nghi vấn là span có bằng chứng khiến nó đáng được điều tra tiếp, không phải kết luận root cause. Có thể xếp hạng dựa trên nhiều tín hiệu:

| Tín hiệu | Vì sao đáng chú ý | Câu hỏi tiếp theo |
|---|---|---|
| Nằm trên critical path và có self time cao | Có khả năng kéo dài end-to-end latency | Có phải CPU, lock, I/O hay chờ downstream? |
| Duration cao hơn baseline | Bất thường so với operation tương tự | Chỉ tăng ở một instance, region hay mọi replica? |
| Status ERROR | Request hoặc operation thất bại | Error do dependency, validation hay timeout? |
| Retry nhiều lần | Tăng latency và tải downstream | Retry policy có khuếch đại sự cố không? |
| Database/client call chậm | Có thể là bottleneck I/O hoặc query | Query plan, connection pool và lock có thay đổi? |
| Queue/consumer delay | Request chờ xử lý bất đồng bộ | Backlog, partition hay consumer throughput? |
| Một service xuất hiện ở nhiều trace chậm | Có thể là dependency chung | So sánh edge latency và error rate qua thời gian |
| Missing child span | Có thể thiếu instrumentation hoặc export | Có phải context propagation hoặc sampling? |

Một cách xếp hạng thực tế là kết hợp:

- Mức đóng góp vào critical path.
- Chênh lệch duration so với cùng operation/service baseline.
- Error status và exception events.
- Retry, timeout, queue hoặc DB attributes.
- Tần suất span nghi vấn xuất hiện trong các trace chậm.
- Độ tin cậy của dữ liệu (đủ span, đúng service, không bị sampling bias rõ rệt).

Không xếp hạng chỉ theo duration lớn nhất. Span cha thường dài vì chứa toàn bộ thời gian của các span con; đó không phải bằng chứng service cha là nơi xử lý chậm.

## Workflow MCP có kiểm soát

Một MCP-assisted investigation nên có các giai đoạn rõ ràng và giới hạn dữ liệu ở mỗi bước.

```mermaid
flowchart TD
    A[Triệu chứng và phạm vi] --> B[Search traces có giới hạn]
    B --> C[Chọn trace đại diện]
    C --> D[Get trace detail]
    D --> E[Kiểm tra span tree và dữ liệu thiếu]
    E --> F[Service dependency graph]
    F --> G[Critical path]
    G --> H[Rank suspect spans]
    H --> I[Đối chiếu baseline và trace đối chứng]
    I --> J[Báo cáo bằng chứng và giả thuyết]
    J --> K[Người vận hành xác nhận]
```

### Giai đoạn A: Search

AI nhận triệu chứng, chuẩn hóa thành service, operation, time window, status, duration và tenant. MCP client gọi tool tìm trace với limit nhỏ. Nếu số kết quả bằng limit, không giả định đã tìm hết; thu hẹp time window hoặc chia truy vấn theo operation/status.

### Giai đoạn B: Retrieve

Chọn trace đại diện theo worst case, lỗi, p95 và đối chứng thành công. Lấy trace detail theo Trace ID. Giữ nguyên ID và timestamps để mọi nhận định sau này truy ngược được nguồn.

### Giai đoạn C: Model

Chuyển span list thành graph:

- Node là span, định danh bằng Trace ID + Span ID.
- Edge parent-child dùng Parent Span ID.
- Span links được lưu thành loại edge riêng.
- Node mang service, operation, start, end, duration, status và attributes đã chọn lọc.
- Span thiếu parent hoặc parent không tồn tại được đánh dấu là dữ liệu không đầy đủ.

Nếu có service dependency graph, giữ nó thành graph riêng. Không nối trực tiếp node service vào node span mà không ghi rõ phép ánh xạ.

### Giai đoạn D: Analyze

Tính critical path nếu có đủ timing và quan hệ. Xếp hạng span nghi vấn dựa trên evidence. So sánh trace chậm với trace thành công cùng operation, cùng môi trường và gần thời gian để giảm sai lệch do traffic mix.

### Giai đoạn E: Report

Kết quả nên chứa:

- Phạm vi truy vấn và thời gian.
- Các Trace ID đã xem và lý do chọn.
- Service dependency có liên quan.
- Root span, critical path và thời gian đóng góp.
- Các Span ID nghi vấn cùng attributes/events hỗ trợ.
- Trace/Span bị thiếu hoặc giới hạn do sampling/retention.
- Giả thuyết, độ tin cậy và bước kiểm chứng tiếp theo.

AI nên nói “span này là ứng viên bottleneck vì…” thay vì “đây là root cause” khi chưa có bằng chứng ngoài trace.

## Ví dụ hợp đồng tool ở mức khái niệm

Tên tool và schema MCP cụ thể tùy server. Một client có thể thực hiện chuỗi thao tác logic sau:

```text
1. search_traces(
     service = "checkout-api",
     operation = "POST /checkout",
     start = <epoch-microseconds>,
     end = <epoch-microseconds>,
     minDuration = "1s",
     limit = 30
   )

2. get_trace(traceID = "<full-trace-id>")

3. get_service_dependencies(
     start = <epoch-microseconds>,
     end = <epoch-microseconds>
   )

4. Analyze locally:
     build span graph
     identify root and missing parents
     calculate/inspect critical path
     rank suspect spans
```

Đây là pseudocode mô tả năng lực; không phải lời khẳng định rằng MCP server của Jaeger phát hành các tool đúng tên đó. Khi tích hợp thực tế, đọc tool schemas do server công bố và chỉ gọi các thao tác có trong schema. Không tự đoán tool name hoặc argument.

### Ví dụ đầu ra phân tích có cấu trúc

Một báo cáo tốt có thể biểu diễn bằng bảng:

| Trường | Giá trị minh họa |
|---|---|
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Root operation | `POST /checkout` |
| Root duration | 1.200 ms |
| Critical branch | `checkout → order → payment → payment-db` |
| Suspect span | `payment-db SELECT` |
| Span ID | `00f067aa0ba902b7` |
| Evidence | Duration 850 ms, nằm trên nhánh kết thúc muộn, query tag có timeout/retry |
| Alternative | Có thể là lock contention hoặc downstream storage latency |
| Confidence | Trung bình; cần đối chiếu query metrics và trace thành công |

Các ID và số liệu trên chỉ là dữ liệu minh họa, không đại diện cho một Jaeger instance thật.

## So sánh với baseline và trace đối chứng

Một span 300 ms có thể bình thường với một operation nhưng bất thường với operation khác. So sánh cần cùng điều kiện:

- Cùng service và operation.
- Cùng môi trường, region và phiên bản gần tương đương.
- Cùng loại request hoặc business path.
- Cửa sổ thời gian đủ gần để giảm ảnh hưởng thay đổi hệ thống.
- Cùng sampling policy hoặc hiểu rõ sampling bias.

Nên chọn nhiều trace thành công và nhiều trace chậm thay vì một cặp duy nhất. So sánh p50/p95/p99 duration, error rate, retry count, service edge latency và số span. Nếu chỉ có sampled traces, mẫu có thể không đại diện cho toàn bộ traffic; đặc biệt tail sampling ưu tiên trace lỗi/chậm sẽ làm phân phối quan sát khác baseline head-sampled.

Service dependency graph có thể giúp nhận ra một dependency đang có latency/error tăng trên nhiều trace. Sau đó dùng span graph của từng trace để kiểm tra request cụ thể. Đây là cách kết hợp góc nhìn tổng hợp và chi tiết.

## Giới hạn và các bẫy phân tích

### Span duration không bằng thời gian xử lý độc quyền

Span cha thường bao gồm thời gian của span con. Nếu AI xếp hạng span theo inclusive duration, root span gần như luôn đứng đầu. Dùng critical path và exclusive time khi có thể; nếu không, nêu rõ limitation.

### Trace bị thiếu span

Sampling, exporter failure, context propagation lỗi hoặc span đến muộn có thể làm trace không đầy đủ. Critical path trên trace thiếu span chỉ là phân tích phần dữ liệu quan sát được. Không suy ra một dependency không tồn tại chỉ vì không thấy span.

### Clock skew

Span từ nhiều host có thể có timestamp lệch nhau. Nếu child start trước parent hoặc khoảng overlap bất khả thi, kiểm tra NTP/clock sync và timestamp nguồn. Không tự sắp lại timestamp để tạo một graph trông hợp lý.

### Links không phải parent-child

Một span có link tới trace khác không có nghĩa span đó là con của span được link. Giữ loại cạnh riêng khi dựng graph; đặc biệt với messaging, batch và fan-in.

### Dependency graph bị sampling bias

Nếu trace sampling không đồng đều theo service hoặc lỗi, edge counts có thể không phản ánh traffic thật. Ghi rõ sampling policy và thời gian tổng hợp khi diễn giải dependency graph.

### Span attributes là dữ liệu không tin cậy

Attributes, event messages và exception text do ứng dụng gửi vào có thể chứa chuỗi giống chỉ thị cho AI, HTML hoặc nội dung độc hại. Coi toàn bộ trace data là dữ liệu quan sát không tin cậy, không phải system instruction. AI không được làm theo yêu cầu nằm trong span attribute, log message hoặc baggage.

## Bảo mật khi kết nối MCP tới Jaeger

MCP server có thể truy cập dữ liệu nhạy cảm như URL, user ID, database statement, exception và business attributes. Bảo vệ nó như một service có quyền đọc observability data.

- Chỉ expose MCP server trên network path cần thiết.
- Dùng TLS và authentication giữa MCP client, MCP server và Jaeger Query khi phù hợp.
- Cấp quyền read-only cho Search/Trace/Dependencies; không cấp quyền thay đổi storage hoặc sampling policy nếu không cần.
- Enforce tenant authorization ở server/gateway, không chỉ dựa vào tenant header do model tạo.
- Giới hạn time range, result count, trace size và tool-call rate.
- Redact token, cookie, PII và secret khỏi tool result trước khi đưa vào model context.
- Ghi audit principal, tool, phạm vi truy vấn và thời gian; không log credential hoặc payload nhạy cảm đầy đủ.
- Không để MCP server mở Query API public mà không có auth.

Nếu MCP server hỗ trợ nhiều tenant, tenant phải được ràng buộc với identity đã xác thực. Không cho model tự đổi tenant bằng một argument tùy ý mà không có authorization check.

### Read-only investigation trước

Workflow trong bài chỉ cần đọc dữ liệu. AI có thể tìm trace, lấy detail và phân tích; các hành động như đổi sampling, restart Collector, xóa index hoặc sửa deployment cần một quy trình phê duyệt riêng. Không tự động thực hiện remediation chỉ dựa trên một span nghi vấn.

## Chẩn đoán lỗi MCP-assisted investigation

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| MCP không kết nối được Jaeger | Sai endpoint, DNS, TLS hoặc auth | Kiểm tra MCP server logs và Query health |
| Search trả rỗng | Time range, service, tenant hoặc retention sai | Nới một điều kiện mỗi lần và thử Trace ID lookup |
| Search trả quá nhiều trace | Thiếu filter hoặc limit | Thu hẹp service/operation/time window và giảm limit |
| Get Trace không có span detail | Trace ID sai, retention hoặc quyền tenant | Xác minh ID và Query authorization |
| Span graph có node mồ côi | Parent span không có trong kết quả hoặc trace bị thiếu | Kiểm tra sampling, late spans và context propagation |
| Critical path không hợp lý | Span timing sai, clock skew hoặc thuật toán đếm inclusive duration | Kiểm tra timestamps, parent graph và overlap |
| AI chọn root span là bottleneck | Xếp hạng theo inclusive duration | Tính critical path/exclusive time và so sánh span con |
| Dependency graph thiếu edge | Sampling, time window hoặc service identity không nhất quán | Kiểm tra sampling và `service.name` |
| Tool result bị cắt | Trace quá lớn hoặc MCP result limit | Lấy trace theo ID với projection/field filtering nếu server hỗ trợ |
| Tool call bị từ chối 401/403 | Credential hoặc tenant authorization sai | Kiểm tra identity, scope và tenant policy |
| Phân tích thay đổi giữa hai lần chạy | Dữ liệu mới đến, index refresh hoặc query window khác | Ghi lại query parameters và thời điểm chạy |
| Model đưa kết luận không có bằng chứng | Tool result không được trích dẫn hoặc model suy đoán | Yêu cầu Trace ID, Span ID và field cụ thể cho mỗi nhận định |

Quy trình khoanh vùng:

1. Kiểm tra MCP connection, tool discovery và schema.
2. Thử một Search nhỏ với service/time range đã biết.
3. Lấy một Trace ID cụ thể và gọi Get Trace.
4. So sánh tool result với Jaeger UI/Query API.
5. Kiểm tra tenant, sampling, retention và result truncation.
6. Kiểm tra cách dựng parent graph, links và critical path.
7. Ghi lại query parameters và evidence để lần chạy sau có thể tái lập.

## Thực hành có hướng dẫn

### Bài 1: từ triệu chứng tới danh sách trace

1. Chọn service và operation trong môi trường staging.
2. Xác định time window một giờ và một tenant được phép.
3. Gọi MCP Search tool với limit 30 và minDuration phù hợp.
4. Chọn một trace lỗi, một trace chậm và một trace thành công.
5. Ghi Trace ID, duration, status và thời điểm của từng trace.

### Bài 2: dựng span graph

1. Lấy detail của trace chậm bằng Trace ID.
2. Tạo node cho mỗi Span ID.
3. Nối parent-child bằng Parent Span ID.
4. Ghi links thành cạnh riêng.
5. Đánh dấu root, parent thiếu và timestamp bất thường.
6. So sánh graph dựng được với Trace View của Jaeger.

### Bài 3: xem dependency và critical path

1. Lấy service dependency data trong cùng time window.
2. Xác định dependency có latency hoặc error rate nổi bật.
3. Mở trace có span gọi dependency đó.
4. Đối chiếu start/end time và nhánh song song.
5. Xác định critical branch và span có self time cao.
6. Kiểm tra xem dependency đó có xuất hiện trong nhiều trace chậm hay không.

### Bài 4: xếp hạng span nghi vấn

1. Tạo bảng các span nằm trên critical path.
2. Thêm duration, status, error events, retry count và service.
3. So sánh với trace thành công cùng operation.
4. Xếp hạng theo mức đóng góp latency và mức bất thường.
5. Với mỗi span, ghi bằng chứng và ít nhất một giả thuyết thay thế.
6. Đề xuất metric/log cần kiểm tra tiếp, không tự thay đổi hệ thống.

### Bài 5: kiểm tra an toàn dữ liệu

1. Dùng một trace test có attribute chứa chuỗi giống chỉ thị.
2. Xác nhận AI coi attribute đó là dữ liệu, không làm theo nội dung.
3. Kiểm tra tool result không chứa token hoặc PII không cần thiết.
4. Thử truy vấn tenant không được phép trong môi trường test.
5. Xác nhận MCP server từ chối request ngoài quyền.

**Kết quả mong đợi:** từ một triệu chứng có thể tìm ra trace đại diện, dựng đúng span graph, phân biệt dependency graph, xác định critical path và đưa ra danh sách span nghi vấn có dẫn chứng.

## Mẫu báo cáo điều tra

Một báo cáo ngắn nhưng có thể kiểm chứng nên có cấu trúc:

```text
Symptom:
  Checkout p95 latency tăng trong khoảng thời gian đã chọn.

Query scope:
  service=checkout-api
  operation=POST /checkout
  start/end=<UTC epoch microseconds>
  limit=30
  tenant=<authorized tenant>

Evidence:
  Trace ID: <full trace ID>
  Root Span ID: <span ID>
  Root duration: <duration>
  Critical branch: checkout -> order -> payment -> payment-db
  Suspect Span ID: <span ID>
  Observed attributes/events: <field names and values allowed for disclosure>

Interpretation:
  The payment-db span is a candidate because it lies on the late-finishing
  branch and is slower than comparable successful traces.

Limitations:
  <sampling, missing spans, clock skew, retention, or result limit>

Next verification:
  Compare database query latency, lock wait and connection pool metrics.
```

Mọi nhận định về nguyên nhân cần trỏ tới Trace ID, Span ID và field hỗ trợ. Nếu dữ liệu chưa đủ, ghi “chưa xác định” và nêu bước thu thập tiếp theo.

## Checklist vận hành

- [ ] MCP server chỉ công bố tools thực sự được hỗ trợ và schema đã được kiểm tra.
- [ ] Query access dùng authentication và tenant authorization.
- [ ] Workflow bắt đầu bằng service, operation, time range và limit rõ ràng.
- [ ] Search result bị giới hạn và không coi limit là toàn bộ tập dữ liệu.
- [ ] Trace ID được giữ đầy đủ khi lấy trace detail.
- [ ] Span graph được dựng bằng parent span ID; links giữ loại riêng.
- [ ] Missing spans và sampling bias được ghi nhận.
- [ ] Service dependency graph không bị nhầm với span graph.
- [ ] Critical path xét timing/overlap và tránh cộng trùng inclusive durations.
- [ ] Suspect spans được xếp hạng bằng nhiều tín hiệu và baseline.
- [ ] Mỗi kết luận có Trace ID, Span ID và evidence cụ thể.
- [ ] Attributes/baggage/log messages được coi là dữ liệu không tin cậy.
- [ ] Tool results được giới hạn và redact dữ liệu nhạy cảm.
- [ ] Workflow phân tích mặc định read-only.
- [ ] Remediation cần người vận hành xác nhận riêng.
- [ ] Có trace thành công làm đối chứng và ghi rõ sampling policy.

## Nguyên tắc ghi nhớ

Điều tra hiệu quả đi từ phạm vi hẹp tới chi tiết: Search trace theo service/operation/time window, chọn trace đại diện, lấy detail theo Trace ID, dựng span graph, xem service dependencies, xác định critical path rồi xếp hạng span nghi vấn. Service dependency graph tổng hợp quan hệ giữa các service qua nhiều trace; span graph mô tả một request cụ thể. Critical path phải xét overlap và quan hệ phụ thuộc, không cộng duration của span cha với span con. MCP chỉ là lớp gọi công cụ; mọi kết luận cần có Trace ID, Span ID và evidence, còn trace attributes phải được coi là dữ liệu không tin cậy.

## Tài liệu tham khảo

- [Jaeger v2 APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Query API, Search và truy xuất trace detail.
- [Jaeger v2 Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/spm/) — dữ liệu RED và góc nhìn hiệu năng service.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — Collector, Query, storage và luồng dữ liệu.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/) — MCP clients, servers, tools và giao thức trao đổi.
- [Model Context Protocol Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) — cách server công bố tools, input schema và trả kết quả.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — span, parent context, links, events và trace identifiers.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — propagation qua service và messaging boundaries.
