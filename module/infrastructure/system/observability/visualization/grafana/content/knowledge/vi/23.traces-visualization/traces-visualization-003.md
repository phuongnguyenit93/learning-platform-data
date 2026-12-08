# Đọc dòng thời gian cùng quan hệ cha con của các span

Dashboard checkout cho thấy p95 latency tăng từ 320 ms lên 1,8 s. Một trace được mở trong Grafana Tempo có thời lượng 1,84 s. Dòng thời gian hiển thị gateway, checkout, inventory, database và payment. Người trực thấy span database chỉ kéo dài 70 ms, nhưng chưa biết vì sao request mất gần hai giây. Nếu chỉ tìm span có duration lớn nhất, họ có thể điều tra nhầm operation; nếu đọc **vị trí, độ dài, quan hệ cha con và phần chồng lấn** của các spans, họ có thể lần theo đường thực thi và tìm đúng đoạn đang chi phối latency.

**Trace** cho biết một thao tác logic đi qua những thành phần nào. **Span** ghi lại một operation cụ thể. Trace view của Grafana đặt các spans trên một trục thời gian và biểu diễn quan hệ cha con, giúp người xem nhận ra thứ tự, thời gian chờ, công việc song song và các nhánh có lỗi. Mục tiêu của bài học là đọc được cấu trúc này, phân biệt thời lượng của một span với thời lượng toàn trace, và dùng thông tin đó để điều tra sự cố.

Bài học thuộc chương **Hiển thị trace** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung tập trung vào **dòng thời gian và quan hệ cha con của spans**, đặc biệt trong Grafana Explore/Tempo.

Sau bài học, bạn có thể:

- Giải thích Trace ID, Span ID, root span, parent span, child span, span link và span event.
- Đọc waterfall/timeline: vị trí bắt đầu, duration, khoảng chờ, overlap và nhánh thực thi.
- Phân biệt duration của span, duration của trace và critical path.
- Nhận ra một trace fragment khi parent/root span bị thiếu, spans bị sampling hoặc export không đầy đủ.
- Đọc span name, kind, status, resource attributes, span attributes, events và links.
- Dùng Trace view, minimap, span filters và node graph trong Grafana.
- Viết TraceQL để tìm traces có lỗi, latency cao, một service/operation cụ thể và quan hệ descendant/child.
- Kết hợp trace với metrics, logs và annotations để kiểm chứng giả thuyết.
- Hoàn thành bài lab đọc waterfall và xác định nhánh ảnh hưởng end-to-end latency.

## 1. Trace và span: hai khái niệm phải hiểu trước khi đọc timeline

### 1.1. Trace mô tả một thao tác xuyên hệ thống

Một distributed trace là tập hợp các spans liên quan đến cùng một thao tác logic. Thao tác có thể đi qua nhiều process, service và network boundary, ví dụ:

```text
Client
  → API gateway
  → checkout
      → inventory
          → database
      → payment
  → response
```

Các spans trong cùng trace chia sẻ **Trace ID**. Mỗi span có **Span ID** riêng. Dựa trên Span ID và Parent Span ID, backend tracing dựng lại quan hệ cha con. Trace view là cách trình bày các spans đã thu thập được; trace không nhất thiết là một object đơn lẻ được ứng dụng gửi nguyên khối lên backend.

### 1.2. Span ghi lại một operation

Một span đại diện cho một đơn vị công việc được instrument, ví dụ:

- Một HTTP server nhận và xử lý request.
- Một HTTP client gọi service khác.
- Một truy vấn database.
- Một bước validate dữ liệu.
- Một message được publish hoặc consume.
- Một tác vụ nền hoặc một stage trong workflow.

Span thường chứa:

| Thành phần | Ý nghĩa khi đọc trace |
| --- | --- |
| Trace ID | Nhóm span vào đúng distributed trace |
| Span ID | Định danh span hiện tại |
| Parent Span ID | Định danh span trực tiếp gây ra span này; rỗng với root |
| Name | Tên operation, ví dụ `GET /api/orders/{id}` |
| Kind | Vai trò như server, client, producer, consumer, internal |
| Start timestamp | Thời điểm operation bắt đầu |
| End timestamp | Thời điểm operation kết thúc |
| Duration | End trừ Start |
| Status | Unset, Ok hoặc Error theo dữ liệu tracing |
| Attributes | Thuộc tính của operation, ví dụ HTTP method/status hoặc database system |
| Events | Mốc xảy ra bên trong thời gian sống của span |
| Links | Tham chiếu tới các span khác có quan hệ nhân quả |
| Resource | Thực thể phát sinh span, ví dụ service, process, container hoặc host |

Một span chỉ mô tả điều instrumentation quan sát được. Nó không tự điều khiển operation, không chứng minh nguyên nhân gốc và không bảo đảm mọi sub-operation đều đã được ghi lại.

### 1.3. Root span và trace duration

**Root span** là span không có parent. Trong một trace hoàn chỉnh được tạo theo mô hình OpenTelemetry thông thường, root span là ancestor chung của các spans còn lại.

Tuy nhiên, dữ liệu thu thập có thể thiếu root do sampling, mất dữ liệu, query giới hạn hoặc export chậm. Một span có Parent Span ID trỏ tới một span không tồn tại trong kết quả là dấu hiệu trace fragment; đừng đổi nó thành root chỉ vì parent không hiện trên màn hình.

Phân biệt hai đại lượng:

\[
\text{Span duration}=\text{Span end}-\text{Span start}
\]

\[
\text{Trace duration}=\max(\text{span end})-\min(\text{span start})
\]

Trong TraceQL, `span:duration` đo thời lượng một span; `trace:duration` đo khoảng bao trùm các spans trong trace. Hai giá trị có thể khác nhau, nhất là khi trace bất đồng bộ, thiếu root hoặc có spans kéo dài ngoài khoảng của root.

### 1.4. Ví dụ Trace ID và Span ID

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

Span:
  service.name = checkout
  name         = POST /api/orders
  span_id      = 00f067aa0ba902b7
  parent_id    = [none]

Child span:
  service.name = inventory
  name         = GET /stock/{sku}
  span_id      = 00f067aa0ba902b8
  parent_id    = 00f067aa0ba902b7
```

Hai spans có cùng Trace ID nhưng Span ID khác nhau. Parent ID của child bằng Span ID của parent. Từ quan hệ này, Grafana có thể hiển thị child được thụt vào dưới parent.

## 2. Quan hệ cha con: cách đọc cây thực thi

### 2.1. Parent-child thể hiện quan hệ trực tiếp

Một span có **không quá một parent** và có thể có nhiều children. Quan hệ parent-child được ghi ở span con thông qua Parent Span ID:

- Parent và child cùng Trace ID.
- Child có Span ID mới.
- Parent Span ID của child trỏ tới Span ID của parent.
- Parent không chứa danh sách đầy đủ các children; consumer phải ghép các spans đã nhận.

Sơ đồ ví dụ:

```mermaid
flowchart TD
    A["gateway: HTTP server span<br/>root"] --> B["checkout: HTTP server"]
    B --> C["checkout: validate order"]
    B --> D["checkout: reserve inventory"]
    D --> E["inventory: HTTP server"]
    E --> F["inventory: database query"]
    B --> G["checkout: authorize payment"]
```

Gateway là root trong ví dụ. Checkout tạo các child spans; nhánh inventory đi tiếp qua service inventory và database. Mỗi nhánh biểu diễn một operation, không phải một dòng log.

### 2.2. Cây quan hệ không phải thứ tự thời gian đơn giản

Thứ tự hiển thị theo cây parent-child giúp đọc cấu trúc, nhưng không có nghĩa mọi child chạy lần lượt từ trên xuống dưới. Hai children của checkout có thể chạy song song:

```text
checkout
  ├─ reserve inventory ──────────────┐
  └─ authorize payment ──────────────┤
                                     └─ checkout tổng hợp kết quả
```

Nếu hai spans chồng thời gian, đó có thể là concurrency hợp lệ. Không cộng duration của các nhánh song song để suy ra thời lượng request.

### 2.3. Span links không phải parent-child

Một span có thể có **links** tới một hoặc nhiều spans khác. Link thể hiện mối liên hệ nhân quả không phù hợp với mô hình một parent duy nhất:

- Một consumer xử lý batch message có thể link tới nhiều producer spans.
- Một tác vụ async có thể bắt đầu trace mới nhưng giữ link về span đã tạo job.
- Một workflow có thể liên kết các traces độc lập theo correlation nghiệp vụ.

Link không tự làm hai spans thuộc cùng Trace ID, không thay Parent Span ID và không tạo thêm một nhánh con trong cây. Grafana có thể hiển thị link trong span details; cần mở link để hiểu quan hệ bổ sung.

### 2.4. Quan hệ thời gian có thể khác quan hệ nhân quả

Parent-child mô tả operation nào trực tiếp gây ra operation khác. Timestamp mô tả khoảng thời gian được quan sát. Với async work, child có thể hoàn tất sau khi parent kết thúc; với clock skew giữa các hosts, remote child có thể trông như bắt đầu trước parent.

Vì vậy:

- Dùng Parent Span ID/links để hiểu cấu trúc nhân quả.
- Dùng timestamps để đọc khoảng thời gian quan sát.
- Không suy ra sai quan hệ chỉ từ vị trí thanh bar.
- Kiểm tra đồng bộ đồng hồ và instrumentation khi thứ tự thời gian bất thường.

## 3. Đọc dòng thời gian (waterfall) trong Grafana

### 3.1. Một thanh span biểu diễn điều gì?

Trong Trace view, mỗi hàng là một span. Thanh duration của span được đặt theo thời điểm bắt đầu tương đối với đầu trace và có chiều rộng tương ứng duration:

- **Vị trí trái/phải:** span bắt đầu sớm hay muộn.
- **Chiều dài thanh:** span kéo dài bao lâu.
- **Độ thụt vào:** quan hệ phân cấp cha con.
- **Tên service/operation:** thành phần và công việc đang thực hiện.
- **Màu/status:** trạng thái span theo dữ liệu và theme/phiên bản giao diện.

Một minh họa giản lược:

```text
Thời gian từ 0 ms đến 420 ms  ────────────────────────────────────────>

gateway     [======================================================] 420 ms
  checkout    [==================================================]   388 ms
    validate  [=====]                                                35 ms
    inventory      [====================]                           140 ms
      database        [=======]                                      50 ms
    payment                           [===================]          150 ms
```

Các thanh chỉ là minh họa về vị trí và độ dài. Một thanh con có thể bắt đầu sau parent; nhiều siblings có thể chồng nhau. Không đọc indentation như thể đó là thang thời gian.

### 3.2. Minimap giúp nhìn tổng thể và phóng to

**Minimap** hiển thị bản thu nhỏ của toàn bộ timeline. Kéo vùng chọn trên minimap để zoom vào một khoảng nhỏ hơn; timeline chính được cập nhật theo vùng đã chọn. Khi đã zoom, dùng Reset selection để quay về toàn trace.

Nên dùng minimap khi:

- Trace có hàng trăm hoặc hàng nghìn spans.
- Nhiều operation rất ngắn nằm gần nhau.
- Cần quan sát một giai đoạn nhỏ quanh error event.
- Muốn so sánh vị trí của một span với toàn bộ request.

Zoom chỉ thay cách xem timeline, không thay đổi dữ liệu span gốc.

### 3.3. Đọc theo thứ tự từ root tới nhánh cần điều tra

Quy trình đọc nhanh:

1. Nhìn header: trace ID, root span name, trace duration và metadata.
2. Xác định root span và tổng khoảng thời gian request.
3. Mở children để thấy service/operation kế tiếp.
4. Tìm spans có duration dài, status Error hoặc event exception.
5. So sánh vị trí bắt đầu/kết thúc và các spans chồng lấn.
6. Chọn span để mở details; kiểm tra attributes, events và links.
7. Lần theo parent lên và children xuống để hiểu operation nằm trong ngữ cảnh nào.
8. Đối chiếu critical path và metrics/logs trước khi kết luận.

Đừng bắt đầu bằng cách chỉ sort các span theo duration lớn nhất. Một span dài có thể chạy song song với nhánh không ảnh hưởng thời gian hoàn thành; một span ngắn nhưng nằm trên critical path có thể tạo ra bottleneck quan trọng.

### 3.4. Một ví dụ đọc timeline

Trace checkout có số liệu giả định:

| Span | Start tương đối | Duration | Quan hệ |
| --- | ---: | ---: | --- |
| gateway HTTP server | 0 ms | 420 ms | Root |
| checkout HTTP server | 12 ms | 388 ms | Child gateway |
| validate order | 20 ms | 35 ms | Child checkout |
| inventory client | 65 ms | 140 ms | Child checkout |
| inventory server | 72 ms | 128 ms | Child inventory client |
| database query | 100 ms | 50 ms | Child inventory server |
| payment client | 150 ms | 150 ms | Child checkout |

Trong ví dụ:

- Database query 50 ms nằm trong inventory server 128 ms; không phải toàn bộ 128 ms là thời gian database.
- Inventory và payment bắt đầu ở những thời điểm khác nhau; nếu chúng chồng lấn, checkout có thể chờ nhánh hoàn tất muộn hơn.
- Gateway kéo dài 420 ms, checkout kéo dài 388 ms; phần chênh có thể là gateway overhead/response handling, nhưng phải xem instrumentation trước khi gán nguyên nhân.
- Trace duration 420 ms trong ví dụ này vì khoảng bao trùm các spans từ 0 đến 420 ms.

Số liệu là giả định phục vụ học tập, không đại diện một hệ thống thực.

## 4. Duration, overlap và critical path

### 4.1. Duration của span không phải duration của request

Một trace gồm nhiều spans; tổng duration của các spans có thể lớn hơn duration toàn trace vì spans chồng lấn hoặc lồng nhau. Ví dụ hai nhánh chạy đồng thời, mỗi nhánh kéo dài 300 ms, có thể hoàn tất trong khoảng 320 ms nếu chúng bắt đầu gần nhau:

```text
time ───────────────────────────────────────────────>
parent request [==================================] 320 ms
inventory         [===============================] 300 ms
payment           [===============================] 300 ms
```

Tổng 300 + 300 = 600 ms không phải latency end-to-end. Người dùng chờ tới khi nhánh cần thiết cuối cùng hoàn tất, không phải chờ tổng số CPU-time của tất cả nhánh cộng lại.

### 4.2. Inclusive và exclusive time

Khi đọc cây spans, cần phân biệt:

- **Inclusive duration:** toàn bộ thời gian span tồn tại, có thể bao gồm thời gian thực hiện các child operations.
- **Exclusive/self time:** phần thời gian được quy cho span sau khi loại phần thời gian con theo một phương pháp tính cụ thể.

Không phải mọi Trace view đều hiển thị một cột exclusive time. Nếu Grafana/Tempo không cung cấp số liệu này, không tự lấy `parent duration - sum(child durations)` rồi gọi là self time, vì children có thể chồng lấn, lồng nhau, không phủ hết parent hoặc có clock skew.

Ví dụ:

| Span | Inclusive duration | Children |
| --- | ---: | --- |
| checkout | 388 ms | validate 35 ms, inventory 140 ms, payment 150 ms |

Tổng duration children là 325 ms, nhưng không thể khẳng định checkout self time = 63 ms nếu chưa biết các children chạy song song hay chồng nhau và có bao phủ cùng khoảng thời gian không.

### 4.3. Critical path

**Critical path** là chuỗi công việc phụ thuộc quyết định thời gian hoàn thành end-to-end của trace. Các spans nằm ngoài đường găng có thể quan trọng về tài nguyên hoặc lỗi, nhưng không nhất thiết làm tăng latency cuối cùng nếu chúng không nằm trên đường hoàn thành bị chi phối.

Trong Grafana Trace view hiện hành, phần span duration bar có thể làm nổi bật đoạn thuộc critical path bằng màu đậm hơn. Highlight này dựa trên thuật toán **CRISP (Critical Path for Service Performance)**. Người xem có thể bật **Show critical path only** trong Span filters để tập trung vào những spans ảnh hưởng end-to-end latency.

Không đồng nhất:

- Span có duration lớn nhất.
- Span có status Error.
- Span nằm trên critical path.

Một span dài nhất có thể chạy song song và không quyết định thời gian kết thúc. Một span error rất ngắn vẫn có thể gây request thất bại. Critical path là thông tin về ảnh hưởng tới thời gian hoàn tất, không phải bằng chứng đầy đủ về mức độ nghiệp vụ hoặc nguyên nhân lỗi.

### 4.4. Phân tích một nhánh chậm

Giả sử trace dài 1,84 s, các nhánh:

| Nhánh | Duration | Quan sát |
| --- | ---: | --- |
| validate | 25 ms | Nhanh |
| inventory | 1,62 s | Client call chờ lâu |
| payment | 240 ms | Chạy song song |
| database trong inventory | 1,48 s | Span con dài và nằm trên đường hoàn tất |

Điều tra hợp lý:

1. Xem span inventory client: kind, status, peer service, timeout/retry attributes.
2. Mở child inventory server để xác nhận thời gian ở service đích.
3. Mở database span để kiểm tra operation, query tags và duration.
4. Đối chiếu logs trong cùng time range và trace ID.
5. So metrics database/connection pool/queue để xác minh phạm vi.

Không kết luận database là nguyên nhân chỉ từ tên span hoặc duration. Span có thể bao gồm chờ connection, network, retry hoặc thời gian ở middleware.

## 5. Đọc span details: status, attributes, events và links

Khi chọn một hàng trong timeline, Grafana mở phần **Span details**. Đây là nơi kiểm tra bằng chứng cụ thể thay vì chỉ nhìn màu hoặc độ dài thanh.

### 5.1. Span name và kind

Span name nên mô tả một **loại operation** có ý nghĩa, ví dụ `GET /api/orders/{id}` hoặc `SELECT orders`, không phải một request instance riêng lẻ. ID duy nhất, order ID hoặc customer ID nên là attribute nếu chính sách dữ liệu cho phép, không nên đưa vào span name làm tăng cardinality.

Span kind cho biết vai trò operation:

| Kind | Ý nghĩa thường gặp | Ví dụ |
| --- | --- | --- |
| Server | Nhận và xử lý request từ caller | HTTP server nhận request checkout |
| Client | Gọi một dependency bên ngoài | checkout gọi inventory |
| Producer | Gửi message/task | publish event lên queue |
| Consumer | Nhận/xử lý message/task | worker consume event |
| Internal | Operation nội bộ trong process | validate, serialize, tính giá |
| Unspecified | Không phân loại cụ thể | instrumentation chưa gán kind |

Một cặp client/server span ở hai service thường mô tả hai đầu của một lời gọi qua network. Không cộng duration của cả hai như hai lần latency người dùng phải chờ; chúng thường là hai góc nhìn của cùng một request hop.

### 5.2. Span status

OpenTelemetry định nghĩa status span gồm:

- **Unset:** chưa đặt status rõ ràng.
- **Ok:** operation được đánh dấu thành công.
- **Error:** operation được đánh dấu lỗi.

Status Error là tín hiệu quan trọng nhưng không phải mọi lỗi đều tự động được đánh dấu đúng. Một span có HTTP 500 nhưng status Unset có thể do instrumentation chưa map status; một status Error có thể mô tả lỗi nghiệp vụ hoặc lỗi transport tùy ứng dụng.

Đọc status cùng:

- HTTP/RPC status code.
- Exception event.
- Error type/message attributes.
- Span name/kind.
- Parent và child spans.

Không kết luận toàn request thất bại chỉ vì một child span Error; cần kiểm tra retry/fallback và status của root/server span.

### 5.3. Span attributes và resource attributes

**Span attributes** mô tả operation cụ thể, ví dụ:

```text
http.request.method = POST
http.response.status_code = 504
server.address = inventory.internal
db.system = postgresql
db.operation.name = SELECT
```

**Resource attributes** mô tả thực thể phát ra spans, ví dụ:

```text
service.name = checkout
service.version = 2.4.1
deployment.environment.name = production
service.namespace = ecommerce
```

Phân biệt hai nhóm:

| Câu hỏi | Nơi xem |
| --- | --- |
| Span này gọi HTTP method nào? | Span attributes |
| Response trả mã gì? | Span attributes |
| Span do service nào phát ra? | Resource attributes |
| Version nào đang chạy? | Resource attributes |
| Host/container/namespace nào tạo span? | Resource attributes |

Tên attribute có thể khác giữa instrumentation hoặc phiên bản semantic conventions. Hãy xem attributes thật của span trước khi viết TraceQL, không giả định mọi hệ thống đều ghi cùng key.

### 5.4. Events: mốc bên trong span

**Span event** là một sự kiện có timestamp nằm trong vòng đời span, ví dụ:

- `exception` khi một exception được ghi nhận.
- `message` hoặc checkpoint nội bộ.
- Một mốc retry bắt đầu.
- Một sự kiện nghiệp vụ đáng chú ý.

Event không phải child span và không có duration riêng theo mô hình event cơ bản. Nó đánh dấu **một thời điểm** và có thể mang attributes mô tả.

Ví dụ:

```text
Span: inventory lookup (1.62 s)
  0 ms     start
  810 ms   event: retry scheduled
  1,400 ms event: exception
  1,620 ms end
```

Nếu event exception xuất hiện gần cuối span, nó gợi ý thời điểm lỗi được ghi nhận; cần kiểm tra event attributes và logs để biết exception cụ thể.

### 5.5. Links trong Span details

Links có thể dẫn tới spans cùng trace hoặc trace khác. Chúng hữu ích với message queues, batch jobs, fan-in/fan-out và các luồng async. Khi thấy link:

1. Xem Trace ID và Span ID đích.
2. Đọc attributes của link nếu có.
3. Xác định link thể hiện producer, consumer hay quan hệ nghiệp vụ nào.
4. Mở trace đích trong đúng datasource/tenant.

Không diễn giải link như child span; link bổ sung một quan hệ vào đồ thị nhân quả rộng hơn.

## 6. Trace view trong Grafana Explore

### 6.1. Mở một trace cụ thể

Trong Grafana:

1. Chọn **Explore** từ menu.
2. Chọn Tempo datasource đúng environment/tenant.
3. Dùng **Search** để lọc theo service, span name, status, duration hoặc tags; hoặc mở tab **TraceQL** để viết truy vấn.
4. Chọn một trace trong kết quả để mở Trace view.
5. Có thể tra cứu trực tiếp bằng Trace ID trong TraceQL editor nếu đã biết ID.

Search query builder phù hợp để khám phá và tạo bộ lọc nhanh. TraceQL editor phù hợp khi cần structural operators, aggregations hoặc biểu thức phức tạp hơn.

### 6.2. Các vùng chính của Trace view

| Vùng giao diện | Nội dung | Cách dùng |
| --- | --- | --- |
| Header | Root span name, Trace ID và metadata | Xác nhận đúng trace |
| Search trong trace | Tìm/highlight spans theo nội dung | Tìm service, operation hoặc tag |
| Minimap | Timeline thu nhỏ | Zoom vào khoảng cần điều tra |
| Timeline | Hàng spans, service, operation, duration bars | Đọc quan hệ và thời gian |
| Span details | Attributes, resource attributes, events, links | Xác minh bằng chứng |
| Span filters | Lọc service, span name, duration, tags, status | Thu hẹp trace lớn |
| Node graph | Đồ thị spans/quan hệ nếu datasource trả đúng cấu trúc | Xem kết nối trực quan |

### 6.3. Chọn một span và mở details

Click bất kỳ vị trí nào trên hàng span để mở details. Hãy đọc theo thứ tự:

1. Service và operation name.
2. Span kind, status và duration.
3. Parent/child context trong timeline.
4. Span attributes và resource attributes.
5. Events, đặc biệt exception.
6. Links tới các spans khác.
7. Liên kết logs/metrics nếu đã cấu hình.

Không chỉ dựa vào màu thanh. Status, attributes và events là dữ liệu cần đối chiếu để giải thích tại sao span chậm hoặc lỗi.

### 6.4. Span filters

Thanh **Filters** phía trên timeline cho phép lọc các spans đang hiển thị. Các loại filter thường có:

- Service name.
- Span name.
- Duration với đơn vị ns, us, ms, s, m, h.
- Status: ok, error, unset.
- Kind: server, client, producer, consumer, internal.
- Tags, process tags hoặc log fields có trong trace.
- Text search.

Có thể bật **Show matches only** để ẩn các spans không khớp. Nếu giữ Show all spans, Grafana vẫn hiển thị toàn bộ cây và highlight các spans match. Khi trace có hàng nghìn spans, dùng filter giúp tập trung nhưng nên bật lại tất cả spans để kiểm tra context trước khi kết luận.

### 6.5. Các quick filters

Một số phiên bản Grafana cung cấp các quick filter:

| Quick filter | Ý nghĩa |
| --- | --- |
| Errors | Chọn spans có status Error |
| High latency | Chọn nhóm spans chậm nhất trong trace theo ngưỡng percentile của giao diện |
| Critical path | Highlight spans thuộc đường găng |

High latency quick filter có thể dùng ngưỡng p90 của trace, không phải một ngưỡng latency SLO cố định. Kiểm tra mô tả trên UI/version thực tế trước khi dùng nó làm tiêu chí pass/fail.

### 6.6. Node graph và service graph khác nhau

**Node graph của một trace** hiển thị spans hoặc quan hệ spans trong trace hiện tại nếu datasource trả dữ liệu đúng định dạng và tính năng được bật.

**Service graph** tổng hợp quan hệ giữa các services và thường thể hiện RED metrics (request rate, error rate, duration) từ nhiều spans. Nó giúp thấy dependency nào có tỷ lệ lỗi/latency cao trên diện rộng.

Không nhầm node graph của một trace với service graph của toàn hệ thống. Một trace đơn lẻ có thể không đủ dữ liệu để đánh giá dependency health toàn cục.

## 7. TraceQL: tìm traces theo spans và quan hệ

TraceQL là ngôn ngữ truy vấn của Tempo. Truy vấn chọn spansets trong từng trace, sau đó có thể lọc tiếp bằng pipeline. Các biểu thức trong ngoặc nhọn `{}` chọn các spans khớp điều kiện; spanset operators cho phép kết hợp nhiều nhóm spans.

### 7.1. Tìm trace có span lỗi

```traceql
{ resource.service.name = "checkout" && status = error }
```

Truy vấn tìm các traces có span Error phát ra từ service checkout. Nếu không có kết quả, kiểm tra resource attribute thật và xem status có được instrument hay không.

### 7.2. Tìm traces có duration toàn trace cao

```traceql
{ trace:duration > 1s }
```

`trace:duration` đo khoảng bao trùm toàn trace. Dùng nó để tìm request có end-to-end duration cao.

### 7.3. Tìm spans đơn lẻ kéo dài

```traceql
{ span:duration > 500ms && span:kind = client }
```

Truy vấn chọn các client spans dài hơn 500 ms. Đây là duration của span, không phải latency của toàn trace.

### 7.4. Tìm HTTP 5xx

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

Attribute HTTP có thể khác theo instrumentation/semantic conventions. Xem Span details để xác nhận key, kiểu số/string và scope trước khi dùng query trong dashboard.

### 7.5. Tìm một operation cụ thể

```traceql
{ resource.service.name = "checkout" && name = "POST /api/orders" }
```

Chỉ định service và operation name để tránh match nhầm một span cùng tên ở service khác.

### 7.6. Tìm descendant có lỗi dưới service checkout

```traceql
{ resource.service.name = "checkout" } >> { status = error }
```

Toán tử `>>` tìm spans ở phía phải là **descendants** của spans ở phía trái. Structural operators trong TraceQL trả về spans khớp ở vế phải; cần hiểu điều này khi đọc kết quả.

### 7.7. Tìm child trực tiếp

```traceql
{ resource.service.name = "checkout" } > { span.db.system = "postgresql" }
```

Toán tử `>` tìm spans phía phải là **direct children** của spans phía trái. Nếu database span nằm sâu hơn một lớp (ví dụ qua repository/client span), query này không match; dùng `>>` khi muốn mọi descendants.

### 7.8. Tìm trace có HTTP operation và database span

```traceql
{ resource.service.name = "checkout" && name = "POST /api/orders" }
&&
{ span.db.system = "postgresql" }
```

Hai spansets có thể match trên hai spans khác nhau trong cùng trace. Điều này khác với đặt cả hai điều kiện trong một cặp `{}`: khi đó tất cả điều kiện phải cùng đúng trên một span.

### 7.9. Tìm exception event

```traceql
{ event.exception.message != nil }
```

Truy vấn này tìm spans có event attribute exception message. Nếu instrumentation dùng key khác, hãy xem event details và điều chỉnh.

### 7.10. Tìm trace theo Trace ID

```traceql
{ trace:id = "4bf92f3577b34da6a3ce929d0e0e4736" }
```

Đây là ví dụ tìm một trace đã biết. Có thể nhập Trace ID trực tiếp trong TraceQL editor; cần chọn đúng Tempo datasource và time range bao phủ thời điểm trace được ingest.

### 7.11. Toán tử cấu trúc thường dùng

| Toán tử | Nghĩa | Kết quả |
| --- | --- | --- |
| `>>` | Descendant | Spans bên phải là hậu duệ của span bên trái |
| `<<` | Ancestor | Spans bên phải là tổ tiên của span bên trái |
| `>` | Child | Spans bên phải là con trực tiếp |
| `<` | Parent | Spans bên phải là parent trực tiếp |
| `~` | Sibling | Spans bên phải có ít nhất một sibling khớp vế trái |
| `&&` | Logical AND giữa spansets | Cả hai nhóm điều kiện đều có match trong trace |
| `||` | Logical OR giữa spansets | Một trong các nhóm điều kiện có match |

Các toán tử `&>>`, `&<<`, `&>`, `&<`, `&~` là nhóm union structural trả về spans match ở cả hai phía. Các toán tử phủ định như `!>>`, `!<` có thể được đánh dấu experimental và có thể tạo false positives; không dùng làm logic production nếu chưa kiểm chứng trên phiên bản Tempo đang triển khai.

### 7.12. Search builder hay TraceQL editor?

| Công cụ | Khi nên dùng |
| --- | --- |
| Search query builder | Khám phá nhanh theo service, span name, status, duration và tags; không cần nhớ cú pháp |
| TraceQL editor | Truy vấn có structural operators, nhiều spansets, aggregations hoặc pipeline |
| Trace ID lookup | Mở một trace đã biết ID để đọc timeline |

Search builder tạo TraceQL phía sau các lựa chọn. Có thể xem query được sinh ra rồi chuyển sang editor để chỉnh sửa. Mọi truy vấn đều bị giới hạn bởi time range đang chọn và quyền của Tempo datasource.

### 7.13. TraceQL trả kết quả không có nghĩa trace mới nhất

Tempo search có thể trả về các kết quả phù hợp đầu tiên trong quá trình tìm song song, không nhất thiết là traces mới nhất. Khi điều tra sự cố đang diễn ra, kiểm tra time range và thứ tự kết quả; nếu phiên bản hỗ trợ query hint `most_recent=true`, có thể dùng nó theo tài liệu Tempo và đánh giá chi phí truy vấn trước khi áp dụng.

## 8. Dùng Traces visualization trong dashboard

### 8.1. Một panel Traces hiển thị một trace traversal

Grafana có visualization **Traces** để nhúng trace vào dashboard. Visualization này hiển thị một trace traversal dựa trên Trace ID trong TraceQL hoặc dashboard variable. Nó phù hợp khi muốn ghim một trace cụ thể vào một dashboard điều tra.

Ví dụ biến dashboard:

```text
Variable name: traceId
Type: Custom
Value: [Trace ID do người dùng chọn/nhập]
```

Query của panel có thể dùng biến Trace ID:

```traceql
${traceId}
```

Tên biến trong dashboard và cú pháp interpolation cần khớp với cấu hình panel. Không giả định một Trace ID cố định là dashboard tổng quan; trace panel là góc nhìn sâu vào một request.

### 8.2. Bảng kết quả TraceQL và trace panel

Một dashboard điều tra có thể kết hợp:

| Panel | Mục tiêu |
| --- | --- |
| Table từ TraceQL | Liệt kê các traces match điều kiện lỗi/latency |
| Traces visualization | Hiển thị waterfall của trace được chọn qua Trace ID |
| Time series metrics | Đối chiếu traffic, error rate, latency quanh sự kiện |
| Logs panel | Xem logs theo service/time/trace ID |

Data link từ bảng kết quả có thể truyền trường `traceID` vào dashboard variable `traceId`, rồi panel Traces dùng biến đó để render trace đã chọn. Kiểm tra field name thật trong kết quả query và test link sau khi lưu dashboard.

### 8.3. Panel filters và initial state

Span filters options của Traces visualization có thể đặt trạng thái filter ban đầu, ví dụ:

```text
service.name = checkout
duration > 100ms
status = error
```

Các filter giúp mở trace ở trạng thái tập trung, nhưng dashboard description nên nói rõ spans đang bị lọc. Khi cần đọc toàn bộ quan hệ cha con, người xem phải có thể bật Show all spans hoặc xóa filters.

### 8.4. Không dùng panel Traces thay cho service graph

Panel Traces hiển thị một trace traversal. Service graph hoặc dashboard RED tổng hợp nhiều traces để quan sát dependency health, request rate, error rate và duration theo service. Dùng đúng visualization với câu hỏi:

- “Request này đã đi qua đâu?” → Traces panel/Trace view.
- “Service nào có nhiều lỗi trong 15 phút?” → RED metrics/service graph.
- “Những traces nào có span lỗi từ inventory?” → TraceQL Table/Search.

## 9. Từ timeline tới logs, metrics và annotations

### 9.1. Trace → logs

Khi một span dài hoặc có Error, link **Logs for this span** có thể mở Loki trong Explore với query/time window tương ứng nếu Tempo Trace to logs đã được cấu hình. Đối chiếu:

- Span start/end timestamps.
- Trace ID và Span ID.
- Service name, namespace, environment.
- Log timestamp và event message.
- Retry/timeout/error fields.

Nếu link chỉ lọc theo thời gian, kết quả có thể chứa logs của requests khác. Kiểm tra filter Trace ID/Span ID và tag mapping trước khi coi logs là thuộc đúng trace.

### 9.2. Metrics → trace

Prometheus exemplars có thể gắn Trace ID với một điểm metric. Khi datasource và exemplars được cấu hình, người trực có thể mở trace từ spike trên Time series. Đây là liên kết metric-to-trace; không cần biến Trace ID thành Prometheus label có cardinality cao.

### 9.3. Trace → metrics

Trace-to-metrics links có thể mở query metrics quanh service/span đang chọn. Dùng để kiểm tra xem một span chậm có trùng với:

- Tăng request rate.
- Tăng error rate.
- Saturation của CPU, memory, connection pool.
- Queue depth hoặc database latency.

Một trace đơn lẻ giúp nêu giả thuyết; metrics tổng hợp giúp kiểm tra phạm vi và xu hướng.

### 9.4. Annotations và deploy markers

Đặt annotation deploy/rollback/maintenance trên dashboard metrics cạnh trace timeline hoặc link điều tra giúp so thời điểm thay đổi. Annotation là **mốc ngữ cảnh**, không chứng minh deploy gây lỗi. Đối chiếu nhiều traces, logs, metrics và thời gian rollout trước khi kết luận.

## 10. Chất lượng trace: khi cây spans không đầy đủ hoặc thời gian bất thường

### 10.1. Trace fragment và missing spans

Trace view chỉ có thể hiển thị những spans Tempo đã nhận, lưu và trả về. Một trace có thể thiếu:

- Root span.
- Parent span được tham chiếu.
- Một child span hoặc cả một nhánh.
- Events/attributes do giới hạn instrumentation/export.
- Spans trong một service do sampling hoặc exporter lỗi.

Nguyên nhân thường gặp:

1. Sampling không chọn mọi spans/trace.
2. Collector hoặc exporter drop spans, queue đầy hoặc gửi thất bại.
3. Backend giới hạn kích thước trace, số spans hoặc payload.
4. Retention đã xóa một phần dữ liệu.
5. Trace đang diễn ra, một số spans chưa kết thúc hoặc chưa export.
6. Query/time range chỉ trả một phần dữ liệu.

Một span con có Parent Span ID nhưng parent không có trong kết quả là bằng chứng trace fragment. Ngược lại, nhìn thấy mọi parent không chứng minh trace hoàn chỉnh: spans không chứa danh sách tất cả children dự kiến.

### 10.2. Propagation và export là hai việc khác nhau

Service có thể truyền SpanContext hợp lệ sang downstream nhưng không export span đầy đủ của chính nó. Downstream vẫn tạo span cùng Trace ID và Parent Span ID tham chiếu tới span không có trong Tempo. Vì vậy:

- Có cùng Trace ID không chứng minh tất cả spans đã được lưu.
- Một parent ID không tìm thấy không nhất thiết do Grafana dựng cây sai.
- Cần kiểm tra propagation, SDK sampling, exporter và Collector.

### 10.3. Clock skew giữa các hosts

Spans ở nhiều process có thể dùng đồng hồ hệ thống lệch nhau. Một child remote có thể xuất hiện như bắt đầu trước parent hoặc kết thúc sau parent. Khi thấy điều bất thường:

- Kiểm tra NTP/clock synchronization trên các nodes.
- So timestamp với logs và metrics cùng host.
- Xem đây là lỗi quan sát thời gian cho tới khi có bằng chứng khác.
- Không tự sửa timestamp bằng cách thay Parent Span ID hoặc đổi thứ tự spans.

Quan hệ parent-child đến từ IDs; vị trí thời gian đến từ timestamps. Hai lớp thông tin bổ sung cho nhau.

### 10.4. Span quá dài hoặc trace duration khác root duration

Nếu span bất đồng bộ tiếp tục sau khi root kết thúc, hoặc một span có timestamp nằm ngoài root, trace duration theo khoảng bao trùm mọi spans có thể lớn hơn duration root. Cần xác định:

- Đây có phải async operation được link vào trace?
- Span có được tạo từ remote clock không?
- Root có kết thúc quá sớm do instrumentation không?
- Query có chứa spans của nhiều operation cùng trace?
- Trace có fragment hoặc dữ liệu sai timestamp?

Không lấy duration của root làm chuẩn tuyệt đối nếu trace có spans ngoài root; đối chiếu định nghĩa end-to-end của use case.

### 10.5. Status Error không được ghi hoặc bị ghi sai

Nếu HTTP status 500 nhưng span status Unset:

- Kiểm tra instrumentation có map status code sang span status không.
- Kiểm tra semantic conventions và phiên bản SDK.
- Xem exception event hoặc status attributes riêng.

Nếu span status Error nhưng request thành công do retry:

- Xem root/server span.
- Kiểm tra các attempt spans và retry events.
- Xem span cuối cùng và response thực tế.

Không coi một span Error là toàn bộ request thất bại, cũng không coi root Unset là request chắc chắn thành công.

### 10.6. Instrumentation quá ít hoặc quá nhiều

**Thiếu spans:** không thấy database/client call, không thể xác định đoạn chờ; cần instrument các operation quan trọng.

**Quá nhiều spans:** trace rất lớn, khó đọc, tốn ingest/storage/query. Tập trung vào boundaries có ý nghĩa, tránh tạo span cho mọi hàm nhỏ không mang giá trị điều tra.

**Tên span có cardinality cao:** không đưa request ID, user ID, order ID hoặc giá trị động vào span name. Dùng tên operation ổn định và attributes có chọn lọc.

**Thiếu resource attributes:** khó lọc service/version/environment; chuẩn hóa resource attributes theo conventions phù hợp.

### 10.7. Sampling và trace không đại diện mọi request

Nếu tracing sampling chỉ lưu một tỷ lệ requests, một trace đơn lẻ có thể không đại diện mọi traffic. Khi điều tra:

- Kiểm tra sampling policy và sample rate.
- Dùng metrics tổng hợp để đánh giá mức độ ảnh hưởng.
- Không dùng một trace thành công để phủ nhận error rate đang tăng.
- Không dùng một trace lỗi để kết luận tất cả requests lỗi.

Trace là bằng chứng chi tiết cho những operation được ghi lại; metrics cung cấp bức tranh tổng hợp.

### 10.8. Dữ liệu nhạy cảm trong attributes

Span attributes có thể chứa URL, query, user metadata hoặc payload. Trước khi đưa trace vào dashboard chia sẻ:

- Không ghi secrets, access tokens, passwords hoặc session cookies.
- Giảm hoặc che PII/customer identifiers theo chính sách.
- Hạn chế URL/query chứa dữ liệu cá nhân.
- Bảo vệ quyền truy cập Tempo và link liên quan.
- Đặt retention phù hợp với yêu cầu vận hành và dữ liệu.

## 11. Chẩn đoán lỗi khi đọc timeline

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Explore không trả traces | Sai time range, datasource hoặc trace chưa ingest | Thử query rộng `{}` trong khoảng gần đây và xác minh UID/tenant |
| Trace ID mở được nhưng chỉ có một span | Sampling, export drop, trace fragment hoặc instrumentation ít | Kiểm tra parent ID, collector logs và sampling |
| Tất cả spans hiện cùng cấp, không có indentation | Parent Span ID thiếu/sai hoặc Trace IDs không khớp | Kiểm tra traceID/spanID/parentSpanID trong payload |
| Node graph không hiển thị | Node graph chưa bật hoặc trace thiếu parent-child IDs | Kiểm tra datasource settings và span identifiers |
| Child bắt đầu trước parent | Clock skew hoặc timestamp instrumentation sai | Kiểm tra đồng bộ đồng hồ và timestamps ở từng host |
| Child kết thúc sau parent | Async work, clock skew hoặc parent kết thúc sớm | Kiểm tra operation semantics và instrumentation |
| Trace duration khác root duration | Span nằm ngoài khoảng root hoặc trace fragment | So min start/max end của mọi spans với root |
| Span dài nhưng không thấy child | Operation chờ network/queue hoặc child không instrument/export | Xem attributes, events, logs và propagation |
| Nhiều spans duration ngắn nhưng trace dài | Gaps/chờ không được instrument, async delays hoặc missing spans | Kiểm tra khoảng trống trên timeline và logs |
| Span status Error nhưng request thành công | Retry/fallback hoặc status mapping không đúng | Xem root span, các attempts và response cuối |
| HTTP 5xx nhưng status Unset | SDK/instrumentation chưa map status | Đọc status code attributes và kiểm tra instrumentation |
| Span name thay đổi theo từng request | Đưa ID động vào name | Chuẩn hóa operation name, chuyển ID sang attribute phù hợp |
| Trace có quá nhiều spans | Over-instrumentation hoặc batch/fan-out lớn | Dùng filters, xem child count, đánh giá sampling/instrumentation |
| TraceQL lọc nhầm service | Dùng span attribute thay vì resource attribute hoặc ngược lại | Kiểm tra scope và field thật trong Span details |
| Query `>` không tìm thấy DB span | DB span không phải child trực tiếp | Dùng `>>` nếu muốn descendants, kiểm tra cây thực tế |
| Query `>>` trả spans không mong muốn | Selector vế trái quá rộng hoặc hiểu sai structural semantics | Thu hẹp service/name và nhớ kết quả là vế phải |
| Query duration không khớp latency dashboard | Dùng span duration thay trace duration hoặc ngược lại | So `span:duration` và `trace:duration` |
| Không thấy traces mới nhất | Tempo search trả first N matches, không nhất thiết newest | Thu hẹp time range hoặc dùng hint most_recent nếu hỗ trợ |
| High latency filter đánh dấu quá nhiều spans | Quick filter dùng percentile trong trace, không phải SLO | Đọc ngưỡng UI và dùng TraceQL duration threshold rõ |
| Critical path highlight không giống span dài nhất | Critical path xét quan hệ phụ thuộc, không chỉ duration | Đọc chuỗi spans phụ thuộc và overlap |
| Span events không hiện | Instrumentation không ghi events hoặc query/payload bị giới hạn | Xem span payload và SDK instrumentation |
| Trace links mở sai logs | Tag mapping, time shift hoặc tenant sai | Kiểm tra Tempo Trace to logs và Loki datasource |
| Trace query chậm hoặc quá nhiều kết quả | Time range rộng, filters thiếu, cardinality/tag search | Bắt đầu rộng trong khoảng ngắn rồi thêm filters |
| Không autocomplete TraceQL tags | Backend/schema không hỗ trợ tag enumeration hoặc time range không có data | Kiểm tra Tempo storage backend, tags range và datasource |

### 11.1. Quy trình kiểm tra theo lớp

1. **Datasource:** đúng Tempo UID, tenant và quyền đọc?
2. **Time range:** có bao phủ thời điểm trace được ingest?
3. **Trace identity:** Trace ID có đúng format và trace có tồn tại?
4. **Structure:** spanID/parentSpanID có đủ để dựng cây?
5. **Timing:** timestamp, timezone, clock skew và duration có hợp lý?
6. **Instrumentation:** name/kind/status/attributes/events có được ghi đúng?
7. **Sampling/export:** có dropped spans, retention hoặc queue errors?
8. **Query:** đúng resource/span scope và structural operator?
9. **Visualization:** filters, Show matches only, critical path và minimap đang ở trạng thái nào?
10. **Correlation:** logs/metrics có cùng service, trace ID và time context?

Đổi một yếu tố mỗi lần, lưu Trace ID và query có thể tái hiện vấn đề, rồi mới mở rộng điều tra.

## 12. Tình huống điều tra: tìm nhánh chi phối latency checkout

**Kịch bản giả định:** dashboard metrics cho thấy p95 checkout tăng lên 1,8 s. Người trực mở một trace có duration 1,84 s và thấy các spans sau:

| Span | Start | Duration | Status | Quan hệ |
| --- | ---: | ---: | --- | --- |
| gateway HTTP server | 0 ms | 1.840 ms | Unset | Root |
| checkout HTTP server | 12 ms | 1.810 ms | Unset | Child gateway |
| validate order | 20 ms | 25 ms | Ok | Child checkout |
| inventory client | 45 ms | 1.620 ms | Error | Child checkout |
| inventory server | 55 ms | 1.570 ms | Error | Child inventory client |
| database query | 120 ms | 1.480 ms | Error | Child inventory server |
| payment client | 100 ms | 240 ms | Ok | Child checkout |

Đây là dữ liệu minh họa. Các mốc thời gian và trạng thái cần được xác nhận từ trace thật trong lab.

### 12.1. Đọc cây và waterfall

1. Root gateway kéo dài 1.840 ms, đây là khoảng bao trùm của trace trong ví dụ.
2. Checkout kéo dài gần hết thời gian root.
3. Inventory client/server chiếm một nhánh dài 1.620/1.570 ms.
4. Database query là child của inventory server, kéo dài 1.480 ms.
5. Payment chỉ kéo dài 240 ms và chạy đồng thời với inventory.

Nhìn vào overlap, payment hoàn tất sớm hơn nhiều so với inventory. Nhánh inventory có vẻ chi phối thời gian checkout hoàn tất. Critical path highlight có thể giúp tập trung vào chuỗi phụ thuộc này.

### 12.2. Mở Span details

Chọn database span và kiểm tra:

- Span name, kind và status.
- Database system, operation, peer/address nếu được ghi.
- Exception event/message.
- Resource service/version.
- Parent inventory server và child/related spans.

Sau đó chọn inventory client span, xem timeout/retry attributes và status code. So sánh hai đầu client/server để nhận biết thời gian chờ nằm phía caller, network hay service đích.

### 12.3. Dùng TraceQL để tìm traces tương tự

Tìm checkout traces có duration cao:

```traceql
{ trace:rootService = "gateway" && trace:duration > 1s }
```

Tìm trace có checkout và descendant lỗi:

```traceql
{ resource.service.name = "checkout" } >> { status = error }
```

Tìm child database trực tiếp của inventory (chỉ khi đúng cấu trúc):

```traceql
{ resource.service.name = "inventory" } > { span.db.system = "postgresql" }
```

Đây là ví dụ cú pháp; thay service names và attributes theo dữ liệu thật. Nếu DB span không phải child trực tiếp của inventory span, dùng descendant operator và kiểm tra cây.

### 12.4. Đối chiếu logs và metrics

Mở Loki trong khoảng quanh trace và lọc theo Trace ID/Span ID nếu đã cấu hình correlation. Tìm exception hoặc timeout message. Đồng thời mở Prometheus metrics để so:

- Database query latency.
- Connection pool saturation.
- Inventory request rate/error rate.
- Queue depth hoặc dependency timeout count.

Nếu metrics toàn service bình thường nhưng một trace chậm, có thể là request cá biệt, hot key, tenant hoặc dữ liệu đầu vào đặc biệt. Nếu nhiều traces cùng chậm và metrics tăng tương ứng, phạm vi có thể rộng hơn.

### 12.5. Kết luận có căn cứ

Nhận định phù hợp:

> “Trace mẫu có duration 1,84 s. Nhánh inventory chiếm phần lớn khoảng thời gian; database child span kéo dài 1,48 s và được đánh dấu Error. Payment hoàn tất sớm hơn và không nằm trên phần chi phối end-to-end latency trong trace này. Cần đối chiếu logs và metrics của inventory/database để xác định lý do chậm.”

Nhận định chưa được chứng minh:

> “Database chắc chắn là nguyên nhân duy nhất và mọi request checkout đều bị ảnh hưởng.”

Một trace giúp tìm đường thực thi của một request. Muốn kết luận phạm vi, cần nhiều traces, metrics tổng hợp và logs liên quan.

## 13. Bài thực hành: đọc waterfall và quan hệ cha con

### Mục tiêu và điều kiện lab

Trong một Grafana lab được phép:

- Mở một trace Tempo đã ingest.
- Xác định root span, parent-child hierarchy và các nhánh song song.
- Đọc start time, duration, status, attributes, events và links.
- Dùng minimap, filters và critical path để thu hẹp điều tra.
- Chạy TraceQL tìm error/slow spans và descendant relationships.
- Đối chiếu một trace với logs/metrics nếu các datasource đã được cấu hình.

**Không tạo sự cố trên production để thực hành.** Nếu lab chưa có traces thực, có thể dùng bộ dữ liệu mô tả dưới đây để tính tay và đánh dấu phần giao diện là **SIMULATED/NOT_VERIFIED**. Không tuyên bố một trace mẫu đã tồn tại trong Tempo nếu chưa tìm thấy Trace ID thật.

### Bộ dữ liệu đối chứng

Trace checkout giả định:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Trace duration: 420 ms

Span A: gateway HTTP server
  span_id: A
  parent: none
  start: 0 ms
  duration: 420 ms

Span B: checkout HTTP server
  span_id: B
  parent: A
  start: 12 ms
  duration: 388 ms

Span C: validate order
  span_id: C
  parent: B
  start: 20 ms
  duration: 35 ms

Span D: inventory client
  span_id: D
  parent: B
  start: 65 ms
  duration: 140 ms

Span E: inventory server
  span_id: E
  parent: D
  start: 72 ms
  duration: 128 ms

Span F: database query
  span_id: F
  parent: E
  start: 100 ms
  duration: 50 ms

Span G: payment client
  span_id: G
  parent: B
  start: 215 ms
  duration: 150 ms
```

Đây là bộ số giả định để kiểm tra quan hệ và phép tính. Trace ID cùng Span IDs chỉ là ví dụ; không có nghĩa chúng đã được ingest vào lab.

### Phần A — Xác minh datasource và chọn trace

1. Ghi Grafana version, Tempo datasource name/UID, tenant và time range.
2. Mở Explore và chọn đúng Tempo datasource.
3. Chạy Search builder với service name của lab hoặc dùng TraceQL editor.
4. Nếu đã biết Trace ID thật, tìm trực tiếp trace đó.
5. Ghi Trace ID, root span name và trace duration từ header.
6. Nếu không có kết quả, thử query rộng trong một time range ngắn; xác minh ingestion, tenant và time range.
7. Đánh dấu NOT_VERIFIED nếu lab chưa có trace phù hợp.

### Phần B — Đọc cây parent-child

8. Tìm root span và xác nhận Parent Span ID của root rỗng.
9. Mở children của root; ghi service name, operation name và Span ID.
10. Chọn một child; xác nhận Parent Span ID của child trỏ tới Span ID của parent.
11. Lần theo nhánh inventory tới database.
12. Xác định payment là sibling của inventory client dưới checkout.
13. Kiểm tra mọi spans có cùng Trace ID trong cây parent-child.
14. Ghi nhận span links nếu có; phân biệt link với child relationship.
15. Nếu parent không hiện, kiểm tra trace fragment/sampling/export trước khi kết luận dữ liệu sai.

### Phần C — Đọc waterfall và duration

16. Xác định start time tương đối và duration của root.
17. So sánh thời lượng inventory client/server/database.
18. Tìm các spans bắt đầu cùng khoảng thời gian; ghi nhánh nào overlap.
19. Tính trace duration bằng max end trừ min start trên bộ dữ liệu mẫu.
20. So sánh trace duration với root span duration.
21. Tính tổng duration của hai nhánh song song và giải thích vì sao không cộng chúng thành latency end-to-end.
22. Dùng minimap zoom vào khoảng inventory; sau đó reset để xem toàn trace.
23. Ghi lại một khoảng trống đáng chú ý trên timeline và giả thuyết có thể giải thích nó.

### Phần D — Đọc Span details

24. Chọn span inventory client; ghi kind, status, attributes và resource attributes.
25. Chọn database span; kiểm tra database system, operation, peer và duration.
26. Mở Events và tìm exception/retry event nếu có.
27. Mở Links và xác định trace/span đích nếu có.
28. Xác minh status Error bằng attributes/events hoặc logs; không chỉ dựa vào màu.
29. Ghi rõ những fields chưa có trong instrumentation và tác động tới khả năng điều tra.

### Phần E — Filters, critical path và TraceQL

30. Dùng filter Service name để chỉ tập trung vào inventory.
31. Dùng Duration > 100ms để thu hẹp spans chậm.
32. Bật Errors quick filter nếu có span status Error.
33. Bật Critical path và so sánh với span có duration lớn nhất.
34. Thử Show matches only rồi bật lại toàn bộ spans để kiểm tra context.
35. Chạy TraceQL tìm traces có trace duration cao.
36. Chạy TraceQL tìm descendant Error dưới checkout.
37. Thử toán tử direct child và descendant; ghi vì sao kết quả khác nhau.
38. Xác nhận field scope resource/span/event theo dữ liệu thật.

### Phần F — Liên kết tín hiệu và bàn giao

39. Mở Logs for this span nếu Trace to logs đã được cấu hình; xác minh Trace ID/service/time.
40. Mở metrics liên quan nếu có; so request rate, error rate và latency trong cùng khoảng.
41. So annotations deploy/rollback nếu có; coi đó là mốc ngữ cảnh.
42. Ghi giả thuyết về nhánh chậm và các bằng chứng đã xác minh.
43. Ghi các giới hạn: missing spans, sampling, clock skew, retention, tenant hoặc chưa có dữ liệu.
44. Hoàn thành phiếu kết quả bên dưới với PASS, FAIL hoặc NOT_VERIFIED.

### Phiếu kết quả

| Hạng mục | Ghi nhận |
| --- | --- |
| Grafana version / Tempo datasource UID | … |
| Tenant / time range | … |
| Trace ID | … |
| Root span / trace duration | … |
| Số spans quan sát được | … |
| Parent-child hierarchy | PASS / FAIL / NOT_VERIFIED |
| Có missing parent/child? | … |
| Span có duration dài nhất | … |
| Nhánh critical path | … |
| Nhánh chạy song song/overlap | … |
| Span status / error events | … |
| Resource và span attributes | … |
| Links giữa spans/traces | … |
| TraceQL query và kết quả | … |
| Logs/metrics correlation | PASS / FAIL / NOT_VERIFIED |
| Sampling/clock skew/retention limits | … |
| Kết luận điều tra | … |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học xác định đúng root và ít nhất hai cấp parent-child; đọc đúng start/duration; nhận ra overlap và không cộng duration song song; phân biệt span duration với trace duration; dùng filters/TraceQL để tìm nhánh liên quan; và ghi rõ những giới hạn dữ liệu chưa thể xác minh.

## 14. Câu hỏi tự kiểm tra

**1. Trace và span khác nhau thế nào?**  
Trace là tập hợp các spans liên quan tới cùng một thao tác logic; span ghi lại một operation cụ thể trong thao tác đó.

**2. Các spans trong cùng một trace chia sẻ định danh nào?**  
Chia sẻ **Trace ID**; mỗi span có Span ID riêng.

**3. Root span được nhận diện bằng điều kiện nào?**  
Root span không có Parent Span ID.

**4. Parent-child relationship được ghi ở đâu?**  
Span con ghi Parent Span ID trỏ tới Span ID của parent. Parent không chứa danh sách children đầy đủ.

**5. Vì sao một trace có thể thiếu root span?**  
Sampling, export/drop, retention, query giới hạn hoặc dữ liệu đến trễ có thể khiến root không có trong tập spans đang xem.

**6. Span link có giống child span không?**  
Không. Link biểu diễn quan hệ nhân quả bổ sung; nó không thay Parent Span ID và có thể nối các spans thuộc các traces khác nhau.

**7. Một thanh span dài hơn có luôn ảnh hưởng latency end-to-end nhiều hơn không?**  
Không. Nó có thể chạy song song hoặc ngoài critical path; cần xem quan hệ phụ thuộc và thời gian hoàn tất.

**8. Vì sao không cộng duration của mọi spans để tính request latency?**  
Vì spans lồng nhau hoặc chạy song song; tổng duration có thể lớn hơn khoảng thời gian thực người dùng chờ.

**9. Span duration được tính thế nào?**  
End timestamp trừ Start timestamp của span.

**10. Trace duration được tính thế nào trong TraceQL?**  
Khoảng max(end timestamp) trừ min(start timestamp) của các spans trong trace; nó có thể khác root span duration.

**11. Span event khác child span ra sao?**  
Event là mốc có timestamp bên trong span; child span là một operation riêng có duration và quan hệ parent-child.

**12. Span status Unset có nghĩa operation chắc chắn thành công không?**  
Không. Unset nghĩa status chưa được đặt rõ; cần kiểm tra status code, events và instrumentation.

**13. Span có status Error có chứng minh toàn request thất bại không?**  
Không. Có thể có retry/fallback; cần kiểm tra root span và kết quả cuối.

**14. Span attributes và resource attributes khác nhau thế nào?**  
Span attributes mô tả operation cụ thể; resource attributes mô tả service/process/host phát ra span.

**15. Minimap trong Trace view dùng để làm gì?**  
Hiển thị timeline thu nhỏ và cho phép zoom vào một khoảng thời gian nhỏ hơn mà không thay đổi dữ liệu trace.

**16. Critical path có phải luôn là span dài nhất không?**  
Không. Critical path là chuỗi công việc phụ thuộc quyết định thời gian hoàn thành end-to-end; một span dài chạy song song có thể nằm ngoài đường găng.

**17. Toán tử TraceQL `>` và `>>` khác nhau thế nào?**  
`>` chọn direct child spans; `>>` chọn mọi descendants ở các cấp sâu hơn.

**18. Query `{ trace:duration > 1s }` khác `{ span:duration > 1s }` thế nào?**  
Một query lọc thời lượng toàn trace; query còn lại lọc từng span. Không dùng thay thế cho nhau.

**19. Vì sao TraceQL query không trả trace mới nhất dù có kết quả phù hợp?**  
Tempo search có thể trả về first N results từ tìm kiếm song song thay vì sắp xếp theo mới nhất. Cần xem time range và tùy phiên bản dùng hint `most_recent=true` nếu phù hợp.

**20. Khi một child xuất hiện trước parent trên timeline, nên kết luận điều gì?**  
Chưa kết luận quan hệ sai. Kiểm tra clock skew, timestamp instrumentation, async semantics và parent identifiers; quan hệ nhân quả dựa trên IDs.

## 15. Tài liệu tham khảo và giới hạn phiên bản

Các tài liệu chính thức để đối chiếu Trace view, TraceQL và mô hình span:

1. [Grafana — Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/): header, minimap, timeline, critical path, span details, events, links, filters, trace-to-logs và node graph.
2. [Grafana Tempo — Construct a TraceQL query](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/): spansets, field scopes, duration intrinsics, structural operators, aggregators và query examples.
3. [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/): Search builder, service/span/status/duration filters, tags và kết quả TraceQL.
4. [Grafana — Write TraceQL queries with the editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): mở TraceQL editor, truy vấn theo Trace ID và autocomplete.
5. [Grafana — Span filters](https://grafana.com/docs/grafana/latest/datasources/tempo/span-filters/): filter theo service, span name, duration, status, tags, Errors, High latency và Critical path.
6. [Grafana — Traces visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/traces/): nhúng một trace traversal trong dashboard và dùng Trace ID variable.
7. [Grafana Tempo — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): Tempo datasource, Explore, RED metrics, service graph và liên kết signals.
8. [OpenTelemetry — Traces Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): span context, parent ID, timestamps, attributes, events, links, status, root span và trace completeness.
9. [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): tạo span, parent-child, links, events và status.

Đường dẫn `/latest/` có thể thay đổi khi Grafana/Tempo phát hành phiên bản mới. Tên menu, filter, critical path visualization, TraceQL intrinsics và hỗ trợ storage backend có thể khác theo version. Trước khi áp dụng, kiểm tra **Grafana version, Tempo version, datasource UID, tenant, schema/storage và instrumentation thực tế**.

## Ghi nhớ

**Trace view là một cách dựng lại thao tác phân tán từ các spans đã thu thập.** Trace ID nhóm các spans; Span ID và Parent Span ID tạo cây cha con; links bổ sung quan hệ nhân quả ngoài cây. Trên waterfall, vị trí thanh cho biết thời điểm bắt đầu, chiều dài cho biết duration và indentation cho biết cấu trúc. Các spans có thể chồng lấn hoặc chạy song song, vì vậy không cộng duration của chúng để suy ra latency request. Hãy phân biệt **span duration, trace duration và critical path**; đọc status, attributes, events và links trong Span details; dùng filters/TraceQL để tìm đúng nhánh; rồi đối chiếu logs, metrics và annotations trước khi kết luận. **Một timeline dễ đọc giúp tìm nơi cần điều tra, nhưng bằng chứng về nguyên nhân vẫn phải đến từ dữ liệu và instrumentation được xác minh.**
