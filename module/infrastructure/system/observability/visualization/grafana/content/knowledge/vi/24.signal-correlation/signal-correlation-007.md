# Phân biệt Flame graph của profile với dòng thời gian trace

## 1. Hai cách nhìn khác nhau về cùng một hệ thống

Trong chương **Liên kết tín hiệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người vận hành thường cần kết hợp metrics từ Prometheus, logs từ Loki, traces từ Tempo và profiles từ Grafana Pyroscope hoặc nguồn profiling tương thích. Những tín hiệu này có thể cùng mô tả một service đang chậm, nhưng chúng trả lời những câu hỏi khác nhau.

**Flame graph của profile** gom các mẫu thực thi theo call stack để cho biết CPU, memory allocation, lock contention hoặc loại tài nguyên được profile đang tập trung ở hàm nào. Chiều rộng một nhánh thể hiện trọng số mẫu của stack tương ứng; trục ngang được sắp xếp để dễ đọc và **không phải trục thời gian**.

**Dòng thời gian trace** (trace waterfall) biểu diễn các spans của một operation phân tán theo thời điểm bắt đầu và thời lượng. Trục ngang thể hiện thời gian; các nhánh thể hiện quan hệ parent-child hoặc cấu trúc operation. Nó giúp xác định request chờ ở đâu, service nào gọi service nào và phần nào nằm trên đường thực thi của request.

Hai hình có thể cùng xuất hiện trong một workflow điều tra, nhưng không thể thay thế nhau. Một profile tổng hợp trong 5 phút có thể chỉ ra hàm chiếm nhiều CPU nhất trong service; trace của một request cụ thể cho biết request đó đã đi qua các spans nào và mất thời gian ở đâu. Nếu không có cơ chế liên kết phù hợp, không thể suy ra profile của toàn service chính là nguyên nhân của một trace đơn lẻ.

**Sau bài học, người học có thể:**

1. Giải thích profile, sample, call stack, flame graph, trace, span và waterfall.
2. Đọc chiều rộng, độ sâu, self time và inclusive time trên flame graph theo đúng profile type.
3. Đọc start time, duration, parent-child, span kind và các nhánh song song trên trace timeline.
4. Chọn đúng công cụ cho câu hỏi về CPU/memory contention hoặc latency của một request.
5. Liên kết metrics, logs, traces và profiles bằng service, environment, time range, exemplars, trace IDs hoặc span profiles khi hệ thống hỗ trợ.
6. Phân biệt bằng chứng tương quan với bằng chứng nguyên nhân; tránh kết luận từ profile population khác với trace đang điều tra.
7. Tạo dashboard/Explore workflow có thể tái hiện và ghi rõ giới hạn dữ liệu.

> **Nguyên tắc đọc hình:** Flame graph trả lời “mẫu thực thi tập trung ở call stack nào?”; trace waterfall trả lời “operation này đã đi qua những span nào và diễn ra trong bao lâu?”.

## 2. Profile, sample và trace: mô hình dữ liệu nền tảng

### 2.1. Profile là dữ liệu lấy mẫu về hoạt động thực thi

Profiler thu thập các mẫu từ tiến trình hoặc runtime trong một khoảng thời gian. Một mẫu có thể ghi nhận call stack tại thời điểm lấy mẫu, kèm trọng số và metadata như service, process, thread, container, version hoặc profile type.

Profile thường được tổng hợp theo nhiều mẫu, thay vì ghi lại mọi function call. Điều này giúp chi phí profiling thấp hơn việc trace mọi thao tác ở mức rất chi tiết, nhưng có nghĩa profile là **ước lượng thống kê**. Một hàm không xuất hiện trong profile không chứng minh hàm đó chưa từng chạy; nó có thể không được lấy mẫu trong khoảng quan sát.

Các loại profile phổ biến:

| Profile type | Câu hỏi chính | Cách hiểu trọng số thường gặp |
| --- | --- | --- |
| CPU | Code nào tiêu thụ CPU? | CPU samples hoặc thời gian CPU được lấy mẫu |
| Wall time | Code/stack nào chiếm thời gian elapsed? | Mẫu theo thời gian thực, tùy profiler |
| Allocations | Code nào tạo nhiều object/bytes? | Số lượng hoặc bytes được cấp phát |
| In-use memory / heap | Code nào giữ nhiều memory? | Object/bytes còn sống tại thời điểm profile |
| Mutex / lock | Stack nào chờ hoặc giữ lock? | Thời gian contention hoặc số mẫu chờ |
| Block | Stack nào bị block khi chờ? | Thời gian/số mẫu block |
| Goroutine/thread | Runtime có bao nhiêu execution contexts và chúng đang ở đâu? | Số lượng stack hoặc trạng thái được profile |

Tên profile type và đơn vị phụ thuộc ngôn ngữ, runtime, profiler, exporter và datasource. Trước khi đọc flame graph, xác minh **profile type và sample unit** đang được chọn.

### 2.2. Sample là một quan sát có trọng số

Một CPU profiler lấy mẫu định kỳ. Nếu một stack xuất hiện trong nhiều mẫu, trọng số tích lũy của stack đó lớn hơn. Ví dụ minh họa:

| Stack | Số CPU samples | Tỷ trọng trên 1.000 samples |
| --- | ---: | ---: |
| checkout.handle → json.decode | 400 | 40% |
| checkout.handle → cache.lookup | 250 | 25% |
| checkout.handle → db.serialize | 150 | 15% |
| checkout.handle → other | 200 | 20% |
| **Tổng** | **1.000** | **100%** |

Bảng trên mô tả tỷ trọng mẫu trong profile đã chọn. Nó không trực tiếp cho biết 40% mọi request đều chạy json.decode, cũng không có nghĩa request mất 40% wall-clock latency ở hàm đó.

### 2.3. Trace là dữ liệu về một operation cụ thể

Trace nhóm các spans liên quan đến cùng một distributed operation. Mỗi span thường có:

- Trace ID và span ID.
- Parent span ID hoặc span links.
- Tên operation, service/resource attributes và span kind.
- Start timestamp, end timestamp và duration.
- Status, events và attributes.
- Context được truyền qua HTTP, gRPC, messaging hoặc các ranh giới process.

Một trace có thể mô tả một request, một job hoặc một operation bất đồng bộ. Một request có thể có nhiều spans; số spans không bằng số requests. Trace không nhất thiết ghi nhận mọi function call trong process.

### 2.4. Profile và trace có population khác nhau

Profile có thể tổng hợp samples của toàn process, toàn service hoặc một nhóm label trong time range. Trace thường đại diện cho một operation được instrument và được sampling/ingest thành công.

Ngay cả khi profile và trace cùng service và cùng thời gian:

- Profile có thể chứa hoạt động của hàng nghìn requests; trace chỉ là một request.
- Profile CPU có thể bỏ qua thời gian chờ I/O; trace span duration có thể bao gồm cả thời gian chờ.
- Trace có thể bị sampling; profile cũng có thể lấy mẫu theo chu kỳ riêng.
- Profile type memory allocation không giải thích trực tiếp CPU time của một span.
- Profile và trace có thể dùng clock, labels, sampling policy và retention khác nhau.

Vì vậy, dùng profile để hình thành giả thuyết về code hotspot, rồi dùng trace/logs/metrics để kiểm tra request cụ thể; không tự động xem hai tập dữ liệu là cùng population.

## 3. Đọc Flame graph của profile

### 3.1. Cấu trúc stack và chiều rộng

Flame graph thường biểu diễn call stacks dưới dạng các hình chữ nhật xếp tầng:

- **Trục dọc:** độ sâu của call stack; một frame gọi frame con thường nằm dưới hoặc trên frame cha tùy cách hiển thị.
- **Chiều rộng:** trọng số tích lũy của các samples thuộc stack/frame theo profile type.
- **Một nhánh ngang:** các samples chia sẻ call path hoặc frame tương ứng.
- **Frame cha:** có thể bao gồm trọng số của các frame con (inclusive value).
- **Frame con:** thể hiện phần đóng góp của một nhánh cụ thể.
- **Màu sắc:** thường giúp phân biệt frame/nhánh hoặc dùng palette; trừ khi UI/legend nói rõ, không mặc định màu đỏ là lỗi hay màu nóng là CPU cao.

Flame graph sắp xếp các nhánh theo thuật toán layout để gom call paths, vì thế vị trí trái/phải **không cho biết hàm xảy ra trước/sau**.

### 3.2. Self value và inclusive value

Giả sử profile có stack:

~~~text
checkout.handle          inclusive 100 ms-samples
├── json.decode          inclusive  40 ms-samples
│   └── parser.next      self       25 ms-samples
└── db.serialize         inclusive  30 ms-samples
~~~

- **Inclusive value** của checkout.handle bao gồm trọng số ở các descendants.
- **Self value** của một frame là phần trọng số được quy cho frame đó, không tính các descendants theo semantics của profile/query.
- Tổng inclusive của các frame lồng nhau không được cộng như các phần độc lập vì có thể đếm trùng cùng một sample ở nhiều tầng stack.

Một frame có inclusive value lớn có thể là caller bao trùm nhiều công việc. Muốn tìm nơi tiêu thụ trực tiếp, cần xem self value hoặc drill down tới descendants theo công cụ đang dùng.

### 3.3. Đọc phần trăm và đơn vị

Nếu profile có 1.000 CPU samples và một frame chiếm 400 samples, tỷ trọng là 40% trong profile đã chọn. Nhưng cần xem:

- Profile đang chọn là CPU, wall, alloc hay in-use memory?
- Tổng mẫu có được normalize theo thời gian hoặc process count không?
- So sánh hai time ranges có cùng duration, service scope, labels và profile type không?
- Giá trị là sample count, bytes, nanoseconds hay phần trăm?
- Flame graph đang dùng absolute value hay relative percentage?

Một frame rộng 40% trong profile CPU không có nghĩa CPU toàn máy sử dụng 40%. Nó có nghĩa frame đó chiếm 40% trọng số của profile được chọn theo cách tính hiện tại.

### 3.4. Flame graph có thể thay đổi theo profile type

Cùng call path có thể rộng trong CPU profile nhưng hẹp trong allocation profile. Ví dụ json.decode có thể tiêu thụ CPU, trong khi cache.copy có thể tạo nhiều allocations. Nếu chọn profile type khác, chiều rộng phản ánh loại trọng số khác.

Không đặt title chung “Top functions” mà bỏ profile type. Nên ghi rõ:

- Checkout CPU profile — last 5m.
- Checkout allocated bytes — last 15m.
- Checkout in-use heap — snapshot.
- Checkout mutex contention — last 10m.

### 3.5. Flame graph cho biết gì và không cho biết gì?

**Có thể cho biết:**

- Call paths nào chiếm nhiều trọng số profile.
- Frame nào có self/inclusive value cao.
- Nhánh nào tăng tỷ trọng giữa hai profiles tương đương.
- Hotspots theo service, process, version hoặc profile labels.

**Không tự cho biết:**

- Một request cụ thể mất bao nhiêu milliseconds ở frame đó.
- Thứ tự thực thi theo thời gian giữa hai nhánh.
- Hàm có gây lỗi nghiệp vụ hay không.
- Một span cụ thể có gọi frame đó hay không nếu không có trace/profile correlation.
- Tất cả traffic có cùng call stack như samples được chọn.

## 4. Đọc dòng thời gian trace (waterfall)

### 4.1. Trục thời gian và duration của span

Trace waterfall xếp spans theo quan hệ và thời gian:

- **Trục ngang:** timestamp hoặc thời gian tương đối kể từ đầu trace.
- **Chiều rộng span:** duration từ start đến end.
- **Vị trí span:** thời điểm bắt đầu.
- **Nesting:** thường biểu diễn parent-child.
- **Các nhánh song song:** nhiều spans có thể chạy đồng thời.
- **Khoảng trống:** thời gian không có span hiển thị; có thể là chờ, code không được instrument, sampling/drop hoặc thiếu dữ liệu.

Khác flame graph, waterfall là biểu diễn thời gian. Nếu span inventory.reserve kéo dài 80 ms, đây là elapsed duration của operation được instrument; nó không nhất thiết là 80 ms CPU time. Span có thể dành phần lớn thời gian chờ network, lock, queue hoặc database.

### 4.2. Parent duration không bằng tổng child durations

Ví dụ:

~~~text
API GET /checkout                 240 ms
├── auth.validate                  12 ms
├── inventory.reserve CLIENT       80 ms
│   └── inventory SERVER           65 ms
└── orders.insert CLIENT            90 ms
    └── PostgreSQL operation        72 ms
~~~

Parent span 240 ms bao trùm các child spans và cả khoảng thời gian không được instrument. Nếu inventory và orders chạy song song, không cộng 80 + 90 + 12 để suy ra toàn bộ duration; phần overlap khiến tổng child durations lớn hơn hoặc nhỏ hơn wall-clock interval theo cách khác nhau. Nếu chúng chạy tuần tự, critical path khác. Cần đọc timestamp và nesting thực tế.

### 4.3. Span kind và ranh giới service

Một RPC có thể tạo client span ở caller và server span ở callee. Hai spans này mô tả hai phía của cùng một lời gọi, có thể liên hệ parent-child và cùng trace ID nếu context propagation đúng. Chúng không phải cùng một span ID.

Database, messaging và internal spans có kind/attributes khác nhau. Một service có thể chỉ instrument server span nhưng không có client span, hoặc ngược lại. Thiếu một span không đủ chứng minh operation không xảy ra.

### 4.4. Waterfall cho biết gì và không cho biết gì?

**Có thể cho biết:**

- Request/operation cụ thể đã đi qua những spans được ghi nhận.
- Span nào bắt đầu/kết thúc lúc nào và duration bao nhiêu.
- Các lời gọi lồng nhau, nhánh song song, lỗi và attributes.
- Khoảng nào có latency lớn trên trace được chọn.

**Không tự cho biết:**

- Hàm nội bộ nào tiêu thụ CPU trong một span.
- Tất cả requests trong service đều có hành trình giống trace này.
- Khoảng trống chắc chắn là thời gian CPU idle.
- Một span dài chắc chắn do code bên trong span chậm; nó có thể đang chờ downstream.
- Trace đã đầy đủ nếu parent/child spans hoặc events bị sampling/drop.

## 5. So sánh trực tiếp Flame graph và trace waterfall

| Tiêu chí | Flame graph của profile | Trace waterfall |
| --- | --- | --- |
| Đơn vị dữ liệu | Samples và call stacks | Traces và spans |
| Phạm vi thường gặp | Process/service hoặc nhóm profile labels trong time range | Một request/job/operation hoặc tập traces được tìm |
| Trục ngang | Layout call stack, không biểu diễn thời gian | Thời gian bắt đầu và duration |
| Chiều dọc | Độ sâu stack frames | Quan hệ/nesting giữa spans |
| Độ rộng | Trọng số samples theo profile type | Duration của span |
| Thời gian chờ I/O | Chỉ hiện nếu profiler/profile type ghi nhận phù hợp | Thường nằm trong span elapsed duration |
| CPU hotspot | Rất phù hợp khi dùng CPU profile | Không trực tiếp chỉ ra function tiêu thụ CPU |
| Latency của một request | Không đủ nếu không có correlation | Rất phù hợp |
| Tính đại diện | Thống kê trên profile population | Một trace có thể là mẫu đã sampling |
| Câu hỏi điển hình | Hàm nào chiếm CPU/alloc/lock contention? | Request chậm ở service/span nào? |
| Rủi ro diễn giải | Nhầm chiều rộng với thời gian hoặc CPU toàn máy | Nhầm span duration với CPU time hoặc trace là toàn bộ traffic |

### 5.1. Một ví dụ về hai kết quả có thể cùng đúng

Giả sử profile CPU 5 phút cho thấy json.decode chiếm 35% CPU samples của checkout. Trong cùng khoảng, một trace checkout mất 1,8 giây và span database chiếm 1,2 giây.

Hai quan sát không mâu thuẫn:

- Profile cho biết json.decode là hotspot CPU trên population đã profile.
- Trace cho biết request cụ thể này chủ yếu chờ database theo elapsed time.
- Việc tối ưu json.decode có thể giảm CPU tổng thể nhưng không chắc làm request này nhanh hơn 1,2 giây.
- Cần profile/trace tương quan đúng operation mới kiểm tra được request đó có dành CPU đáng kể trong json.decode hay không.

### 5.2. Không quy đổi phần trăm flame graph thành milliseconds span

Không lấy frame chiếm 30% CPU profile rồi nhân với span duration 500 ms để kết luận frame dùng 150 ms CPU. Hai giá trị có thể khác population, loại thời gian, sample weighting, process scope và cửa sổ. Phép quy đổi chỉ hợp lệ nếu dữ liệu và phương pháp đo được thiết kế để tương quan định lượng; không mặc định dashboard có điều đó.

## 6. Chọn hình theo câu hỏi điều tra

| Câu hỏi vận hành | Tín hiệu ưu tiên | Lý do |
| --- | --- | --- |
| CPU service tăng sau deploy; hàm nào nóng? | CPU profile + Flame graph | Xem call stack có trọng số CPU cao |
| Memory allocation tăng nhanh; code nào tạo object? | Allocation profile | Xem stack tạo allocations |
| Heap đang giữ nhiều memory ở đâu? | In-use heap profile | Phân biệt allocation rate với retained memory |
| Request cụ thể p95/p99 chậm qua service nào? | Trace waterfall | Thấy spans và elapsed duration |
| Request bị timeout ở downstream nào? | Trace + logs | Xác định span lỗi và log liên quan |
| Nhiều requests chậm nhưng chưa rõ code hotspot? | Metrics → profile → trace | Đi từ triệu chứng tổng thể tới code và request |
| Lock contention tăng? | Mutex/block profile + trace | Profile tìm stack chờ; trace cho thấy request bị ảnh hưởng |
| Queue backlog tăng? | Metrics + trace messaging + logs | Metrics đo backlog, trace theo dõi operation, logs cho biết lỗi |
| Có một frame rộng nhưng latency không giảm? | Profile comparison + trace | Hotspot CPU có thể không nằm trên critical path |
| Flame graph không có frame của service? | Kiểm tra profile scope/labels/retention | Có thể chọn sai process, profile type hoặc time range |

**Quy tắc chọn:** cần biết *code tiêu thụ tài nguyên* thì mở profile; cần biết *request tiêu tốn thời gian ở đâu* thì mở trace. Khi chưa biết nguyên nhân, bắt đầu từ metrics để chọn service và time range.

## 7. Liên kết metrics, profiles, traces và logs

### 7.1. Metrics tìm thời điểm và phạm vi bất thường

Metrics thường là tín hiệu đầu tiên phát hiện vấn đề ở quy mô service/cluster:

- Request rate và error ratio cho biết throughput/lỗi.
- Histogram quantile cho biết phân bố latency.
- CPU utilization, CPU seconds/second và throttling cho biết tài nguyên.
- Memory, allocation rate, garbage collection và queue depth cho biết áp lực runtime.
- Collector/exporter metrics giúp xác định telemetry pipeline có đang drop dữ liệu hay không.

Ví dụ PromQL CPU time rate theo service:

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total[$__rate_interval])
)
~~~

Đây là CPU seconds/second được tổng hợp theo service nếu metric và labels phù hợp. Giá trị có thể vượt 1 khi cộng nhiều cores/processes; không mặc định là phần trăm CPU toàn host.

Ví dụ p95 từ classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

Cần xác minh tên metric, labels, histogram type và unit trong hệ thống thực tế.

### 7.2. Metrics → profile

Khi metrics cho thấy CPU hoặc allocation tăng:

1. Chọn đúng service, environment, deployment/version và time range.
2. Mở Profiles/Explore profiles hoặc Grafana Pyroscope datasource theo UI đang triển khai.
3. Chọn profile type phù hợp: CPU, alloc, in-use heap, mutex hoặc block.
4. Áp dụng selector theo service/environment/version; kiểm tra labels thực tế.
5. Đọc Flame graph, self/inclusive values và sample units.
6. Nếu có differential profile, so hai khoảng tương đương trước/sau deploy hoặc trước/sau thay đổi.
7. Ghi rõ profile population và khoảng thời gian đã chọn.

Không so một profile 5 phút của một pod với profile 1 giờ của toàn cluster rồi kết luận tỷ trọng frame thay đổi do code. Scope, traffic mix, replica count và sample unit phải tương đương.

### 7.3. Metrics → trace bằng exemplars

Exemplar có thể gắn một metric observation với trace ID. Khi Prometheus instrumentation/exporter và Grafana datasource hỗ trợ exemplars, người vận hành có thể từ một điểm metric bất thường mở trace liên quan.

Quy trình:

1. Kiểm tra metric có exemplars được ghi và lưu không.
2. Xác minh exemplar chứa trace ID hợp lệ.
3. Kiểm tra Prometheus datasource và Tempo datasource đã được cấu hình liên kết.
4. Chọn exemplar trong panel/Explore để mở trace.
5. Xác minh trace ID, service, environment và timestamp trước khi phân tích waterfall.

Không phải mọi sample metric đều có exemplar. Exemplars có thể bị giới hạn, lấy mẫu hoặc không tồn tại do instrumentation/configuration. Không có exemplar không có nghĩa không có trace.

### 7.4. Trace → profile khi hệ thống hỗ trợ span profiles

Một số phiên bản/tích hợp Grafana có thể cung cấp liên kết từ trace/span sang profile thông qua Tempo và Pyroscope hoặc cơ chế span profiles/trace-to-profiles. Khả năng này phụ thuộc version, datasource configuration, profile labels và correlation fields.

Khi được hỗ trợ:

- Chọn trace hoặc span cần điều tra.
- Dùng link/profile action được tích hợp trong trace view.
- Xác nhận profile cùng service/process, thời gian và profile type.
- Kiểm tra profile có thực sự gắn trace/span context hoặc chỉ là profile aggregate gần cùng thời điểm.
- Đọc Flame graph để tìm stack tiêu thụ tài nguyên liên quan.

Nếu profiles chỉ được lưu theo service và time range, không có trace/span correlation, link theo thời gian chỉ giúp mở profile gần thời điểm đó. Nó **không chứng minh** profile chỉ chứa hoạt động của trace đang chọn.

### 7.5. Logs ↔ traces bằng trace ID

Loki logs có thể chứa trace ID nếu ứng dụng ghi trace context vào structured logs. Grafana có thể cấu hình derived fields/data links để mở trace từ log line. Ngược lại, trace span details có thể chứa log links nếu datasource mapping được thiết lập.

Ví dụ LogQL lọc timeout của checkout:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

Nếu log có field trace_id, kiểm tra parser/derived field để link tới Tempo. Không tự động join logs và traces chỉ theo timestamp; nhiều requests có thể cùng phát log trong một millisecond.

### 7.6. Ma trận correlation

| Từ | Sang | Khóa liên kết tốt | Giới hạn |
| --- | --- | --- | --- |
| Metric | Trace | Exemplar trace ID | Không phải metric point nào cũng có exemplar |
| Log | Trace | trace_id/span_id trong structured log | Log có thể thiếu context hoặc bị sampling |
| Trace | Profile | trace/span-aware profile link hoặc labels | Chỉ time/service match không chứng minh cùng request |
| Profile | Trace | trace ID/span ID nếu profile giữ correlation metadata | Profile aggregate thường không có ID của từng request |
| Metric | Profile | Service, environment, version, time range, profile type | Correlation theo khoảng thời gian chỉ là phạm vi gần đúng |
| Trace | Log | trace_id/span_id, derived fields | Cần logs giữ cùng context và quyền truy cập |

### 7.7. Chuẩn hóa metadata trước khi liên kết

Các datasource nên dùng quy ước nhất quán cho:

- Service name.
- Environment/cluster/namespace.
- Deployment version hoặc build ID.
- Region/zone khi cần.
- Trace ID/span ID trong logs/exemplars/profiles nếu hỗ trợ.
- Timestamp/timezone và retention.
- Tenant/datasource permissions.

Không giả định service, service_name, service.name là cùng một field. Kiểm tra resource attributes, Prometheus labels, Loki stream labels và Pyroscope labels thực tế. Mapping sai khiến link mở nhầm service hoặc trả về profile rỗng.

## 8. Quy trình đọc Flame graph và trace trong Grafana

### 8.1. Đọc profile trong Profiles/Explore profiles

Tên tab/UI thay đổi theo Grafana version và plugin. Với Grafana Pyroscope hoặc datasource profiling tương thích, workflow thường gồm:

1. Chọn datasource profiling.
2. Chọn profile type, ví dụ CPU.
3. Chọn application/service label và các filters cần thiết.
4. Chọn time range phù hợp với metrics/incident.
5. Chọn view Flame graph.
6. Đọc frame rộng, self/inclusive values và stack descendants.
7. Drill down vào frame nghi vấn; kiểm tra function/module/file/line nếu symbolization có sẵn.
8. So sánh với profile của khoảng baseline nếu có.
9. Lưu query, labels, profile type và time range để tái hiện.

Nếu flame graph chỉ hiển thị địa chỉ hoặc tên symbol không rõ, kiểm tra symbolization/debug symbols, build ID và artifact tương ứng. Không kết luận frame không có tên là một hàm ứng dụng cụ thể.

### 8.2. Đọc trace trong Explore

1. Mở Explore, chọn Tempo datasource.
2. Tìm theo trace ID hoặc TraceQL/service/time range.
3. Mở trace và xác định root span.
4. Đọc waterfall theo start/end/duration.
5. Chọn span dài hoặc ERROR để xem attributes/events/links.
6. So client span với server span ở downstream.
7. Mở logs bằng trace ID nếu có derived fields.
8. Mở profile liên quan qua span profile/trace-to-profiles nếu integration hỗ trợ.
9. Ghi nhận phần thiếu, sampling và thời điểm query.

### 8.3. Một dashboard tổng hợp nên chia panel theo câu hỏi

| Khu vực dashboard | Panel gợi ý | Mục tiêu |
| --- | --- | --- |
| Service health | Request rate, error ratio, p95/p99 | Xác định thời điểm và phạm vi incident |
| Resource | CPU, memory, throttling, queue | Xác định loại tài nguyên chịu áp lực |
| Code hotspots | Profile flame graph hoặc profile drilldown link | Tìm stack có trọng số cao |
| Request path | Trace waterfall hoặc exemplar links | Xác định spans/critical path |
| Evidence | Loki logs theo service/trace ID | Đọc lỗi cụ thể và ngữ cảnh |
| Correlation | Exemplars, trace-to-profile, derived fields | Chuyển giữa các tín hiệu |

Không ép một dashboard panel chứa cả flame graph và waterfall như thể chúng là hai lớp của cùng một biểu đồ. Có thể đặt cạnh nhau hoặc tạo data links/drilldowns với time range và labels được truyền nhất quán.

## 9. So sánh profile theo thời gian và tránh kết luận sai

### 9.1. Differential flame graph

Differential profile so sánh hai tập profile, thường để phát hiện frame/stack tăng hoặc giảm trọng số giữa baseline và candidate. Màu/chiều tăng giảm phụ thuộc UI; đọc legend và đơn vị, không mặc định màu có cùng ý nghĩa ở mọi plugin.

Một phép so sánh có giá trị cần:

- Cùng profile type và sample unit.
- Cùng service/process scope hoặc có normalization hợp lý.
- Time windows tương đương về duration và traffic pattern.
- Cùng labels/filters, trừ chiều đang được kiểm tra.
- Cùng điều kiện instrumentation và symbolization.
- Có xét deployment version, replica count và traffic volume.

Nếu profile candidate có gấp đôi traffic, tổng samples có thể tăng dù chi phí trên mỗi request không đổi. Khi cần so sánh hiệu suất, cân nhắc normalized value/per-request hoặc cùng traffic mix nếu hệ thống hỗ trợ.

### 9.2. Trace comparison

Hai traces có thể được so sánh theo cùng route, service version, status, payload class hoặc điều kiện nghiệp vụ. Cần nhớ mỗi trace là một operation cụ thể và có thể đã bị sampling. Một trace nhanh và một trace chậm không đủ kết luận bản deploy gây regression; cần thêm metrics và tập traces đại diện hơn.

### 9.3. Ba lớp bằng chứng

- **Metric:** vấn đề có xảy ra ở quy mô service và trong khoảng nào?
- **Profile:** trong population đã profile, stack nào tiêu thụ loại tài nguyên đang xét?
- **Trace:** operation cụ thể nào chậm/lỗi và thời gian nằm ở spans nào?

Một giả thuyết tốt nối được cả ba nhưng vẫn ghi rõ giới hạn. Ví dụ: “CPU rate checkout tăng sau deploy; CPU profile cùng service/version cho thấy json.decode tăng tỷ trọng; một số traces chậm có span checkout.handle dài. Cần xác minh profile được liên kết với các traces đó hoặc có sample đủ đại diện trước khi kết luận json.decode gây latency.”

## 10. Điều tra incident bằng cả profile và trace

### 10.1. Bối cảnh: checkout chậm sau deploy

Giả sử dashboard cho thấy request rate gần như không đổi, p95 latency tăng từ 250 ms lên 900 ms, CPU time rate của checkout tăng, một số traces có root span dài và database span chiếm nhiều elapsed time. CPU profile của phiên bản mới lại cho thấy json.decode có tỷ trọng samples cao hơn baseline.

Các dữ kiện này có thể cùng đúng nhưng chưa đủ để kết luận json.decode gây ra toàn bộ latency regression. Hãy tách ba giả thuyết:

1. **CPU-bound:** code mới tiêu thụ CPU nhiều hơn, khiến request phải chờ CPU.
2. **I/O-bound:** request chờ database/network; CPU hotspot có thể là vấn đề song song nhưng không nằm trên critical path của trace.
3. **Mixed:** CPU demand làm queueing tăng, đồng thời downstream cũng chậm; cả hai góp phần vào latency.

### 10.2. Quy trình điều tra

1. **Xác định phạm vi bằng metrics.** Chọn service, environment, deployment/version và time range. So request rate, error ratio, p95/p99, CPU, throttling, memory và queue depth.
2. **Chọn profile đúng loại.** Nếu CPU tăng, mở CPU profile; nếu memory tăng, mở allocation hoặc in-use heap. Không dùng allocation flame graph để giải thích CPU spike.
3. **So sánh baseline và candidate.** Giữ cùng duration, service scope, profile type, labels và traffic mix càng gần càng tốt. Ghi nhận replica count và version.
4. **Đọc flame graph.** Xác định frame có inclusive và self values cao. Drill down để biết trọng số thực sự nằm ở descendants hay ở frame đó.
5. **Chọn traces phù hợp.** Dùng exemplar, trace ID từ logs hoặc TraceQL để tìm requests chậm thuộc đúng service/version/time range.
6. **Đọc waterfall.** Xác định span dài, critical path, lời gọi tuần tự/song song, status và downstream dependencies.
7. **Mở profile liên quan nếu có correlation.** Nếu chỉ có profile theo service/time range, ghi rõ đây là profile population gần thời điểm trace, chưa chứng minh là call stack của request đó.
8. **Đối chiếu logs.** Dùng trace ID/request ID để tìm timeout, retry, exception và thông tin deploy.
9. **Kiểm tra giả thuyết bằng thay đổi có kiểm soát.** So sánh profile/metrics/traces trước và sau một thay đổi nhỏ, giữ điều kiện tải tương đương.
10. **Ghi kết luận theo mức bằng chứng.** Phân biệt điều quan sát được, điều suy luận và điều chưa thể xác minh.

### 10.3. Ví dụ kết luận có giới hạn rõ

**Bằng chứng:** CPU rate checkout tăng 25% sau deploy; CPU profile cùng service/version cho thấy self samples của json.decode tăng từ 8% lên 22%; p95 tăng; trace samples có database client span dài hơn baseline.

**Giả thuyết:** json.decode làm tăng CPU demand của checkout, trong khi database latency cũng góp phần kéo dài một số requests.

**Chưa chứng minh:** json.decode là nguyên nhân trực tiếp của database span dài; profile aggregate không tự gắn CPU samples vào từng trace. Cần span-profile correlation hoặc phép thử có kiểm soát để chứng minh tác động lên từng request.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách đọc đúng |
| --- | --- | --- |
| Flame graph rộng 40% nghĩa là hàm chạy 40% thời gian của request | Width là sample weight theo profile type, không phải span timeline | Kiểm tra profile type, sample unit và population |
| Trục ngang flame graph là thời gian | Flame graph sắp xếp call stacks theo layout | Chỉ trace waterfall biểu diễn thời gian trên trục ngang |
| Frame rộng nhất luôn là nơi cần tối ưu | Có thể là parent có inclusive value lớn; self value thấp | Drill down và xem self/inclusive |
| CPU profile giải thích toàn bộ wall-clock latency | CPU profile có thể không ghi thời gian chờ I/O | Đọc trace span duration và profile type phù hợp |
| Span dài nghĩa là function bên trong dùng CPU lâu | Duration bao gồm chờ và elapsed time | Dùng profile CPU để tìm CPU hotspots |
| Parent span duration bằng tổng child durations | Child có thể overlap và parent còn khoảng không instrument | Đọc start/end và concurrency |
| Trace waterfall đầy đủ mọi function calls | Trace chỉ chứa spans được instrument và lưu thành công | Dùng profile cho stack-level details |
| Một trace đại diện cho mọi request | Trace có thể đã sampling và request mix khác nhau | Dùng metrics và tập traces đủ đại diện |
| Profile cùng service/time range chắc chắn là profile của trace đang mở | Profile có thể aggregate nhiều requests/processes | Chỉ coi là tương quan theo phạm vi nếu không có trace-aware link |
| Không có exemplar nghĩa là không có trace | Exemplar không gắn vào mọi metric sample | Tra trace ID từ logs hoặc search theo điều kiện khác |
| Flame graph không có symbol nghĩa là code không chạy | Symbolization/debug symbols có thể thiếu | Kiểm tra build ID và symbol files |
| Profile CPU thấp nghĩa là service khỏe | Có thể bị I/O-bound, throttled, queueing hoặc thiếu samples | Đối chiếu latency, saturation, throughput và traces |

## 12. Bài thực hành A — đọc Flame graph theo sample weight

### 12.1. Profile giả định

Một CPU profile của checkout có 1.000 samples. Flame graph được diễn giải theo inclusive/self sample counts:

| Frame | Inclusive samples | Self samples |
| --- | ---: | ---: |
| checkout.handle | 1.000 | 200 |
| json.decode | 300 | 100 |
| parser.next | 200 | 200 |
| cache.lookup | 200 | 200 |
| db.serialize | 100 | 100 |
| other | 200 | 200 |
| **Tổng self samples ở các leaf/root** | — | **1.000** |

Các nhánh con có tổng inclusive 800 samples; root có 200 self samples, tổng population là 1.000 samples. Không cộng tất cả inclusive values vì sẽ đếm lặp mẫu qua các frame cha/con.

### 12.2. Nhiệm vụ

1. Frame nào có inclusive value lớn nhất?
2. json.decode có bao nhiêu self samples và bao nhiêu inclusive samples?
3. Nếu json.decode tăng từ 300 lên 450 inclusive samples trong profile candidate có cùng 1.000 samples, tỷ trọng thay đổi ra sao?
4. Có thể kết luận 45% thời gian của mỗi request nằm trong json.decode không?
5. Nếu đổi profile type sang allocation, có thể dùng lại cùng cách diễn giải CPU samples không?
6. Vì sao cần so cùng service scope, time range và traffic mix?

### 12.3. Đáp án gợi ý

- checkout.handle là root với 1.000 inclusive samples; nó bao gồm các nhánh.
- json.decode có 100 self samples và 300 inclusive samples; parser.next là descendant với 200 samples.
- Candidate có 450/1.000 = 45% inclusive weight cho nhánh json.decode theo giả định profile.
- Không thể kết luận 45% mỗi request hoặc 45% wall-clock duration. Profile là population sample, không phải timeline từng request.
- Allocation profile có sample unit khác; cần đọc bytes/objects thay vì CPU sample percentage.
- Khác scope/traffic mix/replica count có thể làm tổng samples và tỷ trọng thay đổi dù code không đổi.

**Tiêu chí đạt:** giải thích được inclusive/self, không cộng trùng frame lồng nhau và không xem width là milliseconds.

## 13. Bài thực hành B — đọc trace waterfall và liên kết profile

### 13.1. Trace giả định

Một request checkout có timeline sau:

~~~text
API GET /checkout SERVER          0 ms --------------------------- 500 ms
  auth.validate                  0 ms -- 15 ms
  pricing CLIENT                20 ms ------ 90 ms
  inventory CLIENT             100 ms ------------ 220 ms
    inventory SERVER           105 ms ---------- 205 ms
  orders CLIENT                240 ms ---------------- 430 ms
    PostgreSQL operation       260 ms -------------- 410 ms
~~~

Cùng khoảng thời gian, CPU profile của service checkout cho thấy json.decode chiếm 35% CPU samples. Profile được aggregate theo service và không có trace_id/span_id labels.

### 13.2. Nhiệm vụ

1. Xác định span nào có duration dài nhất trong trace.
2. Ước lượng khoảng thời gian root span không được các child spans liệt kê bao phủ.
3. Các client/server spans có phải cùng một span không?
4. Có thể kết luận 35% CPU samples thuộc request trên không?
5. Có thể kết luận database span dài là do json.decode không?
6. Nêu cách tìm thêm bằng chứng từ logs, metrics và profiles.
7. Nếu Grafana cung cấp span profiles, cần xác minh điều gì trước khi tin rằng Flame graph liên quan trực tiếp đến span?

### 13.3. Đáp án gợi ý

- Root span dài 500 ms; trong các child spans liệt kê, orders CLIENT kéo dài 190 ms, database operation 150 ms, inventory CLIENT 120 ms.
- Các khoảng trống của root có thể gồm 15–20 ms, 90–100 ms, 220–240 ms, 430–500 ms và những khoảng khác không được instrumentation ghi nhận. Đây không tự động là CPU idle.
- Client span và server span là hai spans riêng ở hai phía RPC; chúng có thể cùng trace ID nhưng khác span ID.
- Không thể gán 35% CPU samples cho request vì profile aggregate không có trace/span correlation.
- Không thể kết luận json.decode gây database latency từ hai hình riêng biệt.
- Dùng exemplar/trace ID, logs theo request ID, metrics database latency, profile đúng service/version và span-profile link nếu được cấu hình.
- Xác minh profile type, service/process, time range, trace/span identity, sampling và cách integration tạo liên kết. Nếu chỉ khớp service/time, kết luận phải là correlation theo khoảng thời gian.

**Tiêu chí đạt:** phân biệt elapsed duration với CPU samples, không suy ra causal relationship chỉ từ hai hình cùng thời gian và biết yêu cầu metadata để liên kết chính xác.

## 14. Checklist trước khi chia sẻ dashboard hoặc kết luận incident

- [ ] Title/description ghi rõ đang hiển thị profile flame graph hay trace waterfall.
- [ ] Profile type và sample unit được ghi rõ: CPU, wall, alloc, in-use heap, mutex, block...
- [ ] Flame graph được đọc theo stack depth và sample weight; trục ngang không bị hiểu là thời gian.
- [ ] Đã xem self và inclusive values; không cộng lặp frame cha/con.
- [ ] Trace waterfall được đọc theo start/end/duration và parent-child; khoảng trống không tự coi là idle.
- [ ] Span duration không bị nhầm với CPU time.
- [ ] Profile và trace cùng service, environment, version, time range và scope phù hợp.
- [ ] Differential profiles dùng profile type, labels, window và traffic mix tương đương.
- [ ] Không lấy tỷ trọng frame để quy đổi trực tiếp thành milliseconds của span.
- [ ] Exemplars có trace ID và liên kết đúng Tempo datasource nếu được dùng.
- [ ] Logs có trace/request IDs và derived fields/data links hoạt động nếu được dùng.
- [ ] Trace-to-profile/span profiles chỉ được tin khi correlation fields/identity được xác minh.
- [ ] Nếu chỉ khớp service/time range, dashboard ghi rõ đó là correlation theo phạm vi, không phải liên kết request cụ thể.
- [ ] Sampling/retention/late arrival và profile coverage được ghi nhận.
- [ ] Symbolization/build ID phù hợp với binary đã chạy.
- [ ] Quyền datasource/tenant và labels không làm lộ dữ liệu ngoài phạm vi.
- [ ] Kết luận tách rõ quan sát, giả thuyết, nguyên nhân đã xác minh và điều chưa biết.
- [ ] Query, filters, profile type, time range và version có thể tái hiện.

**Kết luận:** Flame graph của profile cho biết call stacks nào chiếm trọng số của loại tài nguyên đang profile; trace waterfall cho biết các spans của một operation diễn ra theo thời gian và duration ra sao. Hãy bắt đầu từ metrics để chọn service/time range, dùng profile để tìm code hotspot, dùng trace để hiểu request path, rồi liên kết logs/exemplars/span profiles khi có khóa tương quan thực sự. **Không biến sample weight thành elapsed time, không biến span duration thành CPU time và không biến tương quan theo service/time thành quan hệ nhân quả.**

## 15. Tài liệu tham khảo chính thức

- Grafana — Profiles and profiling: https://grafana.com/docs/grafana/latest/explore/profiles/
- Grafana Pyroscope — Documentation: https://grafana.com/docs/pyroscope/latest/
- Grafana Pyroscope — Profile types and flame graphs: https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/
- Grafana — Flame graph visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/flame-graph/
- Grafana Tempo — Traces and TraceQL: https://grafana.com/docs/tempo/latest/
- Grafana — Configure Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Exemplars: https://grafana.com/docs/grafana/latest/fundamentals/exemplars/
- OpenTelemetry — Traces concepts: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/

Tên menu, profile types, profile-to-trace integration và cách cấu hình data links thay đổi theo Grafana, Pyroscope, Tempo và plugin versions. Khi triển khai, kiểm tra tài liệu đúng phiên bản và xác minh profile type, labels, trace IDs, datasource UIDs cùng quyền truy cập. Không tuyên bố đã liên kết profile với một span nếu hệ thống chỉ lọc theo service và time range.


