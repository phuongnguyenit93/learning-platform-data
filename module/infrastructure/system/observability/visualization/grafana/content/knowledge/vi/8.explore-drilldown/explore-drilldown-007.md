# Làm quen các trải nghiệm Drilldown cho metric, log, trace hoặc profile

> **Chương:** Explore và Drilldown  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Khi dashboard báo checkout chậm, người vận hành thường biết **có bất thường** nhưng chưa biết nên truy vấn tên metric nào, log chứa trường gì, trace nào đáng xem, hay đoạn mã nào đang tiêu tốn CPU. Grafana cung cấp một nhóm trải nghiệm **Drilldown** giúp bắt đầu điều tra bằng thao tác chọn dữ liệu, lọc nhãn, chia nhỏ theo thuộc tính và xem kết quả trực quan mà chưa cần viết ngay PromQL, LogQL hoặc TraceQL. Khi cần biểu thức chính xác, người học có thể chuyển sang **Explore**.

Bài này giới thiệu bốn trải nghiệm **Metrics Drilldown**, **Logs Drilldown**, **Traces Drilldown** và **Profiles Drilldown**; những gì mỗi trải nghiệm có thể trả lời, điều kiện để xuất hiện dữ liệu, cách liên kết nhiều tín hiệu trong một tình huống sự cố, và giới hạn cần nhớ trước khi kết luận nguyên nhân.

**Kết quả mong đợi:** Người học tự chọn trải nghiệm phù hợp theo câu hỏi vận hành; lọc và đọc dữ liệu ở từng Drilldown; tiếp tục bằng Explore khi cần query chuyên sâu; phân biệt khả năng điều tra logs/traces/profiles với việc chỉ cài ứng dụng Grafana; ghi lại bằng chứng cùng service, khoảng thời gian, nhãn và trace ID khi chuyển qua các tín hiệu.

## 1. Drilldown khác gì Explore và dashboard?

Ba cách làm việc trong Grafana bổ sung cho nhau:

| Công cụ | Bắt đầu từ đâu? | Phù hợp khi | Đầu ra thường gặp |
|---|---|---|---|
| **Dashboard** | Các panel và query đã được thiết kế trước | Theo dõi liên tục, phát hiện thay đổi theo chỉ số đã thống nhất | Tổng quan sức khỏe hệ thống, link tới nơi điều tra |
| **Drilldown** | Chọn loại tín hiệu, data source, thời gian, nhãn/thuộc tính rồi click để thu hẹp | Chưa biết chính xác metric hay cú pháp query; muốn khám phá và tìm quy luật | Breakdown, xu hướng, tập log, trace list, flame graph... |
| **Explore** | Chọn data source, nhập/chỉnh query và xem kết quả | Cần truy vấn chính xác, điều kiện phức tạp, kiểm chứng giả thuyết | PromQL, LogQL, TraceQL, dữ liệu chi tiết, kết quả có thể đưa vào dashboard |

**Drilldown không phải một loại panel duy nhất.** Nó là một bộ ứng dụng khám phá theo từng loại telemetry. Những tên cũ như *Explore Logs* đã được đổi sang *Logs Drilldown*. Trong các phiên bản hỗ trợ, có thể tìm từ menu **Drilldown → Metrics / Logs / Traces / Profiles**. Tên mục, vị trí nút và tính năng phụ có thể khác theo bản Grafana, plugin và Cloud/self-managed.

Một lộ trình minh họa:

~~~mermaid
flowchart TD
    A["Dashboard: checkout p95 tăng"] --> B{"Cần biết điều gì tiếp?"}
    B -->|"Số liệu nào đổi?"| M["Metrics Drilldown"]
    B -->|"Có sự kiện gì?"| L["Logs Drilldown"]
    B -->|"Request chậm ở bước nào?"| T["Traces Drilldown"]
    B -->|"Hàm nào tốn CPU/heap?"| P["Profiles Drilldown"]
    M --> X["Explore: truy vấn chính xác"]
    L --> X
    T --> X
    P --> X
    X --> R["Bằng chứng + giả thuyết + bước điều tra tiếp"]
~~~

Các nhánh không bắt buộc đi theo một thứ tự cố định. Nếu báo cáo lỗi đã có `trace_id`, mở trace trước thường tiết kiệm thời gian hơn việc tìm metric từ đầu. Nếu chỉ có báo động CPU, nên bắt đầu ở Metrics rồi sang Profiles khi cần biết chi phí ở cấp hàm.

## 2. Bốn loại telemetry và câu hỏi tương ứng

| Tín hiệu | Dữ liệu cơ bản | Backend phù hợp | Trải nghiệm Drilldown | Câu hỏi điển hình |
|---|---|---|---|---|
| **Metrics** | Chuỗi số có timestamp, metric name và labels | Prometheus hoặc nguồn tương thích | **Metrics Drilldown** | “Lưu lượng/lỗi/CPU của service nào đang biến động?” |
| **Logs** | Sự kiện có thời gian, thông điệp, nhãn và các trường | Loki | **Logs Drilldown** | “Trước khi lỗi xuất hiện đã có log timeout nào?” |
| **Traces** | Trace gồm nhiều spans, service/operation, thời gian và thuộc tính | Tempo | **Traces Drilldown** | “Request chậm ở dependency hoặc span nào?” |
| **Profiles** | Mẫu thực thi/tiêu thụ tài nguyên theo hàm, stack và thời gian | Pyroscope | **Profiles Drilldown** | “Đoạn mã nào đang chiếm CPU hoặc cấp phát bộ nhớ?” |

**Metrics** hiệu quả để phát hiện xu hướng nhưng thường không chỉ ra request cụ thể. **Logs** mô tả những sự kiện mà ứng dụng thực sự ghi nhận, nhưng số dòng log không tự bằng số request. **Traces** cho đường đi và thời gian của những request đã được instrument; nếu có sampling, không phải request nào cũng có trace. **Profiles** tập trung vào mức tiêu thụ tài nguyên trong code, không thể thay thế dữ liệu lỗi nghiệp vụ hoặc trace của tất cả request.

### Ảnh chụp tương quan của một sự cố

Giả sử checkout chậm trong khoảng 10:15–10:25:

- Metrics: p95 request duration tăng từ khoảng 200 ms lên 1,2 s.
- Logs: các dòng `payment timeout` tăng trong cùng khoảng, có `trace_id`.
- Traces: một trace cho thấy span gọi `payment` chờ 950 ms.
- Profiles: flame graph có thể cho thấy một hàm xử lý chiếm CPU trong checkout **nếu profiling đang thu thập dữ liệu**.

Đây là các **kết quả giả định để học cách điều tra**. Chúng chưa chứng minh cùng một nguyên nhân: cần khớp khoảng thời gian, service, environment, trace ID và xác minh dependency. Thậm chí Profiles có thể cho thấy checkout **không có** tăng CPU; khi đó giả thuyết chờ mạng hoặc dịch vụ phụ thuộc đáng ưu tiên hơn tối ưu mã CPU.

## 3. Chuẩn bị môi trường và kiểm tra khả dụng

Trước khi vào Drilldown, xác định **phiên bản Grafana**, nơi triển khai (Grafana Cloud hay self-managed), các data source có quyền truy cập và luồng ingest telemetry thực tế.

| Trải nghiệm | Điều kiện dữ liệu cần có | Điều kiện phiên bản/tính năng cần kiểm tra |
|---|---|---|
| **Metrics Drilldown** | Prometheus-compatible data source có metrics và labels; scrape interval cấu hình phù hợp | Tài liệu bản self-managed hiện hành yêu cầu Grafana **11.6.x trở lên** |
| **Logs Drilldown** | Loki data source có log lines và nhãn dịch vụ/namespace thích hợp | Bản mới thường tích hợp sẵn; phiên bản cũ có thể phải cài plugin và menu cũ |
| **Traces Drilldown** | Tempo có traces; **TraceQL metrics được cấu hình** để khám phá RED từ spans | Theo yêu cầu self-managed trong tài liệu hiện hành: **Grafana 13.2.0 trở lên, Tempo 2.6 trở lên**; bản cũ hơn có thể cần plugin hoặc chưa có tính năng |
| **Profiles Drilldown** | Pyroscope data source có profiles thật từ profiler/collector | Theo yêu cầu self-managed trong tài liệu hiện hành: **Grafana 13.2.0 trở lên**; cần kiểm tra plugin/tính năng nếu dùng bản cũ |

**Lưu ý phiên bản:** Các tài liệu Grafana được cập nhật cùng sản phẩm; một số hướng dẫn các bản trước mô tả ứng dụng Drilldown được đóng gói hoặc cài riêng ở những mốc khác. Bảng trên diễn đạt yêu cầu **theo tài liệu hiện hành**, không thay thế kiểm tra tài liệu cho chính phiên bản đang triển khai. Trên Grafana Cloud, nhiều trải nghiệm được tích hợp sẵn nhưng vẫn cần **nguồn dữ liệu đã ingest** và quyền truy cập phù hợp.

### Checklist ban đầu

1. Đăng nhập Grafana và xem có menu **Drilldown** cùng những app nào.
2. Đọc phiên bản đang chạy; đối chiếu tài liệu tương ứng khi một app không có trong menu.
3. Chọn đúng data source: Prometheus-compatible cho Metrics, Loki cho Logs, Tempo cho Traces, Pyroscope cho Profiles.
4. Thử đọc dữ liệu trong **Explore** nếu Drilldown trống: việc “Save & test” thành công chỉ xác nhận kết nối, chưa đảm bảo có telemetry đúng time range.
5. Chọn một **khoảng thời gian có hoạt động đã biết**; không giới hạn mặc định “Last 5 minutes” nếu môi trường thử nghiệm chỉ sinh sự kiện từ hôm trước.
6. Xác nhận nhãn/thuộc tính nhận diện service và environment giữa các nguồn. Trong thực tế, metrics có thể dùng `service`, logs dùng `service_name`, traces dùng `resource.service.name` và profiles dùng `service_name`; chúng cần được **ánh xạ hợp lý**, không mặc định cùng tên trường.

Nếu chưa có Tempo/Pyroscope hoặc thiếu permission, người học vẫn hoàn thành phần Metrics/Logs và **ghi rõ phần dữ liệu còn thiếu**. Không được kết luận “không có trace” hay “không tốn CPU” chỉ vì một app chưa được cài hoặc chưa ingest dữ liệu.

## 4. Metrics Drilldown: khám phá metric bằng nhãn

**Mục tiêu:** Tìm metric có liên quan và xác định nhãn nào giúp khoanh vùng thay đổi, trước khi cần viết biểu thức PromQL chuyên sâu.

### Các bước thao tác

1. Vào **Drilldown → Metrics** (hoặc từ menu của một Time series panel, chọn chức năng mở trong Metrics Drilldown nếu phiên bản hỗ trợ).
2. Ở **Data source**, chọn nguồn Prometheus phù hợp. Đặt time range có dữ liệu; bắt đầu với khoảng xảy ra sự cố.
3. Trong bộ lọc, chọn **Add label** hoặc tính năng tương đương để lọc theo `service="checkout"`, `environment="staging"` hoặc nhãn thực có trong dữ liệu. Có thể tìm metric theo từ khóa như `http`, `request`, `cpu`.
4. Mở một metric có ý nghĩa, xem biểu đồ và tab **Breakdown** để phân tách theo giá trị nhãn, chẳng hạn `instance`, `route`, `status`. So sánh đường/giá trị để tìm nhóm khác thường.
5. Khi có sẵn, xem **Related metrics**, **Related logs** và kết quả query để lần sang tín hiệu khác hoặc hiểu dữ liệu gốc.
6. Nếu cần một phép tính chính xác như error ratio hay p95, mở biểu đồ trong **Explore**, xem query được dựng rồi sửa PromQL và xác minh kết quả.

Ví dụ cần so sánh **lưu lượng** của checkout với payment, từ bộ lọc theo service có thể chọn metric counter HTTP rồi quan sát breakdown. Khi chuyển sang Explore, nếu metric thực sự là counter `http_requests_total`:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"checkout|payment"}[$__rate_interval])
)
~~~

Đây là query ví dụ phụ thuộc metric/nhãn thật; `$__rate_interval` là biến Grafana cho truy vấn rate với Prometheus, không phải hàm được Prometheus hỗ trợ khi gửi nguyên văn vào giao diện Prometheus.

### Cần nhìn đúng tín hiệu

| Quan sát | Cách diễn giải an toàn |
|---|---|
| Metric counter thô tăng liên tục | Có thể là hoạt động bình thường của counter; xem `rate()` trước khi kết luận tải tăng |
| Biểu đồ lỗi 5xx tăng | Kiểm tra có tăng tương ứng với traffic và số request không; errors/s khác error ratio |
| Metric biến mất sau khi lọc | Có thể sai nhãn, hết dữ liệu trong time range, giới hạn số series hoặc quyền |
| Breakdown cho nhiều instance | Tập trung instance/route nghi vấn; tránh trộn tất cả bằng tổng khi cần tìm nhóm lỗi |
| Related logs không xuất hiện | Chưa chắc không có logs; cần cấu hình/tương quan nhãn và Loki data source |

Metrics Drilldown giúp tìm metric mà không viết query ban đầu, nhưng không quyết định chính xác mọi chỉ số nghiệp vụ. Nếu định nghĩa SLO cần denominator, điều kiện lọc, loại histogram hoặc nhãn cụ thể, hãy **kiểm chứng bằng PromQL trong Explore** trước khi lưu dashboard/alert.

## 5. Logs Drilldown: đi từ volume đến dòng sự kiện

**Mục tiêu:** Tìm log bất thường dựa trên **số lượng dòng theo thời gian**, các nhãn, trường trích xuất và **patterns** rồi mở sự kiện có bằng chứng.

### Các bước thao tác

1. Vào **Drilldown → Logs**, chọn một **Loki data source** có dữ liệu.
2. Quan sát tổng quan lượng log theo thời gian và các service. Nếu thấy spike quanh 10:20, dùng time picker hoặc chọn một vùng thời gian để thu hẹp.
3. Chọn **Show logs** ở service `checkout` (nếu môi trường dùng nhãn nhận diện khác, lọc theo nhãn tương ứng).
4. Trong tab **Logs**, lọc chuỗi như `timeout`, `connection refused` hoặc cấp độ `error` khi dữ liệu hỗ trợ; đọc một vài log lines quanh thời điểm bất thường.
5. Mở **Log details** để xem thông điệp gốc, labels, fields và structured metadata. Tìm `trace_id`, `request_id`, `deployment_version` hoặc thuộc tính có ích.
6. Trong tab **Labels** và **Fields**, chọn một nhãn/trường để xem phân phối và áp dụng bộ lọc. Trong tab **Patterns**, xem những mẫu thông điệp lặp lại để giảm nhiễu.
7. Khi cần điều kiện đặc biệt, chọn **Explore** từ menu panel (khi có) để tiếp tục với LogQL tương ứng.

Ví dụ tương đương trong Explore nếu Loki có nhãn `service`:

~~~logql
{service="checkout",env="staging"} |= "timeout"
~~~

Nếu log là JSON có trường `level`:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

Tên nhãn và cú pháp lọc phải khớp dữ liệu thực tế. Lọc text `|= "timeout"` phân biệt chữ hoa/chữ thường; dùng field sau `| json` chỉ khi nội dung đúng định dạng. **Dòng log chứa “error” không mặc nhiên là một HTTP request lỗi**, vì một request có thể sinh nhiều log hoặc không sinh log.

### Logs, Table, JSON và Patterns

| Góc xem | Dùng khi | Điều cần tránh |
|---|---|---|
| **Logs** | Đọc theo thời gian, tìm thông điệp cụ thể | Kết luận số request bằng số dòng được hiển thị |
| **Table** | So sánh các cột như service, status, duration và trace ID | Nhầm trường đã parse với label indexed, hoặc cho rằng mọi phiên bản hỗ trợ giống nhau |
| **JSON** | Xem cấu trúc của log JSON và metadata | Giả định log thô luôn là JSON hợp lệ |
| **Labels / Fields** | Phát hiện giá trị đang chiếm volume hoặc khác thường | Biến mọi field có cardinality cao thành nhãn Loki |
| **Patterns** | Tìm nhóm thông điệp lặp, nhận diện mẫu lỗi | Bỏ qua sự kiện hiếm nhưng nghiêm trọng chỉ vì nhóm ít volume |

**No logs** có thể do time range sai, nguồn không ingest, nhãn service khác tên, thiếu quyền hoặc luồng log đứt; phải xác minh trước khi tuyên bố ứng dụng không phát sinh lỗi.

## 6. Traces Drilldown: từ RED đến span và trace cụ thể

**Mục tiêu:** Tìm **Rate, Errors, Duration (RED)** từ dữ liệu traces trong Tempo, xác định service/operation/attribute có vấn đề, rồi mở trace để đọc thứ tự và thời gian các spans.

Traces Drilldown cần **Tempo và TraceQL metrics khả dụng** theo điều kiện phiên bản. Thêm Tempo data source hoặc mở được một trace trong Explore **chưa đủ** bảo đảm trải nghiệm RED của Traces Drilldown hoạt động.

### Các bước thao tác

1. Vào **Drilldown → Traces**, chọn Tempo data source đã được cấu hình.
2. Chọn tín hiệu ban đầu **Root spans** (chỉ xem span gốc đại diện request) hoặc **All spans** (xem tất cả các spans); có thể chọn nhóm Server, Consumer, Database calls theo công cụ hiện có.
3. Chọn **Rate**, **Errors** hoặc **Duration**:
   - **Rate:** tần suất span trong phạm vi đang chọn, ví dụ spans/second.
   - **Errors:** các spans có trạng thái lỗi theo dữ liệu instrumentation.
   - **Duration:** phân phối độ dài span, biểu đồ heatmap và percentiles khi được hỗ trợ.
4. Sử dụng **Breakdown** theo `resource.service.name`, tên operation, status hoặc thuộc tính khác. Lọc **Include/Exclude** để thu hẹp service/operation nghi vấn.
5. Tận dụng các tab phù hợp: với Rate có thể có **Service structure**; với Errors có **Root cause errors**, **Exceptions** và **Errored traces**; với Duration có **Root cause latency** và **Slow traces**.
6. Mở một trace trong danh sách và xem **waterfall/span tree**: parent–child, duration, thời điểm bắt đầu, lỗi và resource attributes.
7. Nếu đã có `trace_id` từ log, dùng tra cứu trace ID trong công cụ thích hợp thay vì tìm kiếm ngẫu nhiên các trace chậm.

### Root spans và All spans không cùng mẫu số

Nếu chỉ xem root spans, Rate có thể đại diện lưu lượng yêu cầu ở mức phù hợp với phạm vi được instrument. Khi chuyển sang All spans, mỗi request thường chứa nhiều spans; **số spans/second không bằng số HTTP requests/second**. Nếu dữ liệu traces có sampling, thống kê cũng chịu ảnh hưởng của chiến lược lấy mẫu và cách hỗ trợ metrics trong Tempo. Phải đọc **tên metric, loại spans, bộ lọc, khoảng thời gian và mức hỗ trợ RED** trước khi so sánh với Prometheus.

Ví dụ truy vấn TraceQL trong Explore (chỉ để minh họa khi cần query cụ thể):

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

Thuộc tính `resource.service.name` và trạng thái `error` cần có trong dữ liệu traces tương ứng. Với ứng dụng không gán đúng span status, search "error" có thể thiếu kết quả dù logs ghi lỗi. Traces Drilldown cung cấp bộ lọc trực quan; **Explore/TraceQL** vẫn cần khi điều kiện tương quan, cấu trúc trace hoặc biểu thức vượt quá những gì giao diện cho phép.

### Cách đọc một trace chậm

Giả sử một trace có root span checkout 1.200 ms, span gọi payment 950 ms và span kiểm tra tồn kho 50 ms. Điều này là **bằng chứng một request** dành nhiều thời gian ở payment; chưa chắc payment CPU quá tải, bởi 950 ms có thể bao gồm chờ network/queue/remote response. Để kết luận, cần đối chiếu logs, metrics của payment và profiles nếu có.

## 7. Profiles Drilldown: tìm chi phí ở cấp hàm

**Mục tiêu:** Khi đã biết một service tốn tài nguyên hoặc phản hồi chậm, truy ra **hàm và call stack** tiêu thụ CPU, cấp phát bộ nhớ hoặc loại tài nguyên khác được profiler hỗ trợ.

Profiles Drilldown đọc **profiling data từ Pyroscope**. Không thể suy ra flame graph chỉ từ Prometheus CPU gauge hay Tempo trace. Ứng dụng/agent phải thu thập profiling với loại profile phù hợp (CPU, allocations, memory, mutex/block contention... tùy ngôn ngữ/runtime).

### Các bước thao tác

1. Vào **Drilldown → Profiles**, chọn Pyroscope data source và time range có profiles.
2. Xem **service overview** hoặc các loại profiles được thu thập, lọc theo `service_name`/labels thực tế.
3. Chọn profile type đúng câu hỏi: **CPU** để tìm thời gian CPU theo sample, **allocation/memory** để tìm đường cấp phát/giữ bộ nhớ, hoặc kiểu profile khác khi dữ liệu hỗ trợ.
4. Kiểm tra **trends/spikes** theo thời gian và labels như service, namespace, instance/region.
5. Mở **Flame graph** để thấy hàm/call stack tiêu thụ phần tài nguyên lớn. Khi có tính năng, dùng **Diff flame graph** so sánh một khoảng bình thường với khoảng sự cố.
6. Chọn hàm/stack nổi bật, đối chiếu với code hoặc context. Nếu có span profiles/trace liên kết, mở trace phù hợp để xác nhận request và service liên quan.

### Cách đọc flame graph

| Thành phần | Ý nghĩa thực tế |
|---|---|
| **Mỗi khối** | Một frame/hàm trong call stack được tổng hợp |
| **Chiều rộng** | Tỷ lệ mẫu/tài nguyên quy về hàm/stack trong profile đang chọn |
| **Quan hệ xếp tầng** | Quan hệ hàm gọi và hàm được gọi theo stack |
| **Flame graph so sánh** | Chênh lệch về tỷ trọng được chuẩn hóa giữa hai profile được chọn |

**Đừng diễn giải thứ tự ngang như timeline của request.** Flame graph không phải biểu đồ thời gian thực thi từng request và không phải trace waterfall. Trong flame graph CPU, một khối rộng có thể do tiêu thụ CPU cao qua nhiều samples; trong profile allocation, cùng hình dạng nhưng đơn vị và ý nghĩa khác. **Đọc profile type và unit trước khi kết luận.**

### Ví dụ tình huống

Metrics cho thấy checkout CPU tăng bất thường trong 20 phút, Logs không có lỗi đáng kể, Traces cho thấy một phần xử lý trong checkout kéo dài. Mở Profiles Drilldown chọn CPU profile của checkout, so sánh khoảng trước/sau khi triển khai bản mới, tìm hàm serialize hoặc parse nổi bật hơn ở **Diff flame graph**. Đó là cơ sở để **đặt giả thuyết tối ưu code và xác nhận bằng phép đo khác**.

Trường hợp traces chậm nhưng CPU profile không tăng cũng rất có ý nghĩa: dịch vụ có thể chờ I/O hoặc downstream. **Không ép profile thành lời giải cho mọi sự cố độ trễ.**

## 8. Chuyển qua nhiều tín hiệu mà không mất ngữ cảnh

Drilldown là cách nhanh để bắt đầu; việc liên kết một sự cố từ metric sang log, trace và profile vẫn phụ thuộc dữ liệu đã được instrument và cơ chế correlations được cấu hình.

~~~mermaid
flowchart LR
    M["Metric: p95 spike"] -->|"cùng service + time range"| L["Logs: timeout + trace_id"]
    L -->|"trace_id có thật"| T["Tempo: trace waterfall"]
    T -->|"span profile được liên kết"| P["Pyroscope: CPU / memory flame graph"]
    T -->|"trace attributes"| M
~~~

### Những khóa cần khớp

| Khóa | Ở Metrics | Ở Logs | Ở Traces | Ở Profiles |
|---|---|---|---|---|
| **Service** | Label như `service` | Label `service_name` hoặc `app` | Resource attribute `service.name` | Label `service_name` hoặc cấu hình thực |
| **Environment** | `env`/`environment` | Label/metadata | Resource attribute `deployment.environment.name` hoặc tương đương | Label environment nếu được thu thập |
| **Thời gian** | Timestamp chuỗi time series | Timestamp sự kiện | Start time/duration của span | Khoảng thời gian profiles |
| **Correlation ID** | Có thể có exemplar chứa trace ID | `trace_id` hoặc tên field tương đương | Trace ID | Span/profile ID nếu tích hợp phù hợp |

Tên cụ thể do telemetry pipeline quyết định. **Không tự nối các dịch vụ có tên gần giống nhau** hoặc tự giả định rằng mở Drilldown sẽ tự động chuyển time range/filters sang mọi app. Khi chuyển màn hình, hãy kiểm tra lại time range, timezone, data source, service và correlation ID.

### Các kiểu liên kết thường gặp

1. **Metrics → Logs:** tìm logs của service và khoảng thời gian p95 tăng. Metrics Drilldown có thể đưa ra Related logs nếu cấu hình hỗ trợ; nếu không, mở Logs Drilldown hoặc Explore/Loki và đặt bộ lọc tương ứng.
2. **Logs → Traces:** có field `trace_id` trong log và cấu hình data link/derived field/correlations tới Tempo thì có thể mở trace đó. Thiếu field hoặc Tempo retention đã hết sẽ không mở được.
3. **Traces → Profiles:** cần span profiles hoặc trace-to-profiles integration, cùng dữ liệu Pyroscope/Tempo phù hợp; chỉ có trace ID chưa đủ để suy ra profile của span.
4. **Profiles → Traces:** nếu có span profiles và span heatmap hỗ trợ, có thể xem flame graph của span hoặc mở trace tương ứng.
5. **Drilldown → Explore:** dùng lựa chọn **Explore** trong panel/menu khi app cung cấp, xem query được chuyển sang để thêm điều kiện hoặc đưa query phù hợp vào dashboard.

Ví dụ LogQL sau minh họa truy vấn chính xác khi Logs Drilldown đã tìm được service và cụm lỗi:

~~~logql
{service="checkout",env="staging"} |= "payment timeout"
~~~

Ví dụ PromQL dưới đây hỏi tỷ lệ lỗi, sử dụng metrics thay vì đếm log line:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[$__rate_interval]))
/
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
~~~

Chỉ dùng khi các metric/label tồn tại thực tế; tỷ lệ trả về **0–1**, phải đặt unit Percent (0.0–1.0) trong Grafana. Các truy vấn này phục vụ kiểm chứng trong **Explore**; hoạt động khám phá ban đầu ở Drilldown không đòi người học nhập chúng.

## 9. Khi nào chuyển từ Drilldown sang Explore hoặc dashboard?

| Tình huống | Tiếp tục ở Drilldown | Chuyển sang Explore | Lưu dashboard |
|---|---|---|---|
| Chưa biết metric phù hợp | Tìm theo tên, nhãn, breakdown | Khi cần PromQL chính xác | Khi đã chốt chỉ số và ý nghĩa |
| Muốn xem log ở một thời điểm | Dùng volume, labels, fields, patterns | Khi cần parsing, regex, phép tổng hợp LogQL cụ thể | Nếu có dạng truy vấn có ích để theo dõi lâu dài |
| Muốn xem trace chậm | Dùng RED, filters và danh sách trace | Khi cần TraceQL phức tạp, tìm theo ID hay cấu trúc span | Khi muốn theo dõi RED hoặc hỗ trợ drill-through |
| Muốn tối ưu CPU/memory | Xem profile type, flame graph và diff | Khi cần truy vấn profiling chính xác theo tính năng nguồn | Khi có time series profiling cần giám sát thường xuyên |
| Muốn chia sẻ một phát hiện | Copy URL hoặc bookmark/search nếu app hỗ trợ | Lưu truy vấn có thể tái sử dụng | Tạo panel dashboard có query được kiểm chứng |

Drilldown giúp **khám phá**; dashboard giúp **theo dõi một khái niệm đã định nghĩa và kiểm nghiệm**. Đừng chuyển mọi biểu đồ được tạo tự động thành panel cố định: cần xác nhận tên metric, đơn vị, độ phân giải, labels, tính đại diện và chi phí truy vấn.

Tùy app, nút **Add to Dashboard**, **Create alert**, bookmarks hoặc saved queries có thể xuất hiện, giới hạn bởi quyền và phiên bản. Khi chia sẻ một URL, kiểm tra nó có chứa identifiers hoặc điều kiện lọc nhạy cảm; một URL chia sẻ **không tự cấp quyền** cho người không có quyền truy vấn data source.

## 10. Tình huống thực hành xuyên tín hiệu: checkout bị chậm

**Bối cảnh giả định:** 10:15–10:30 ngày thực hành, dịch vụ `checkout` có p95 tăng, số lỗi đôi lúc tăng, một số request đi qua `payment`. Hệ lab có Grafana, Prometheus, Loki và Tempo; Pyroscope là phần mở rộng tùy điều kiện dữ liệu. Mục tiêu là đi từ cảnh báo tới **bằng chứng**, chưa ép kết luận trước khi xem dữ liệu.

### Chặng 1 — Metrics Drilldown: xác định vùng bất thường

1. Chọn Prometheus data source và đúng khoảng thời gian có sự kiện.
2. Tìm metric HTTP duration, requests hoặc CPU phù hợp với instrumentation thật.
3. Lọc theo service và environment; dùng Breakdown theo route, instance hoặc status.
4. Ghi lại **tên metric, đơn vị, nhãn và khoảng tăng**, tránh suy luận p95 từ một counter thô.
5. Nếu cần, mở Explore và viết PromQL để tính p95/error ratio thật.

**Sản phẩm:** một nhận định có thể kiểm chứng, ví dụ “p95 của checkout tăng trong 10:18–10:24, tập trung ở route /pay” khi dữ liệu thực sự xác nhận điều đó.

### Chặng 2 — Logs Drilldown: tìm sự kiện và correlation ID

1. Mở Logs Drilldown/Loki, giữ khoảng thời gian sự cố và nhãn service tương ứng.
2. Dùng volume/patterns để xác định nhóm log khác thường; lọc `timeout` hoặc `error` đúng cấu trúc.
3. Mở từng log line có ý nghĩa, lấy timestamp, thông điệp, version, `trace_id` nếu có.
4. Tránh kết luận số log lỗi bằng tỷ lệ HTTP 5xx; nếu cần, đối chiếu với metrics từ Prometheus.

**Sản phẩm:** một số dòng log cụ thể kèm mốc thời gian, service, nội dung lỗi và trace ID nếu có.

### Chặng 3 — Traces Drilldown: tìm span chậm

1. Mở Traces Drilldown/Tempo nếu RED từ traces khả dụng. Chọn Duration, xem breakdown theo service/operation.
2. Chuyển Root spans/All spans có chủ đích; lọc checkout/payment và khoảng thời gian tương ứng.
3. Mở Slow traces hoặc danh sách trace phù hợp, đọc waterfall và các spans.
4. Nếu có trace ID từ log, tra theo ID để xem **đúng request đó**.
5. Ghi rõ bước nào chiếm nhiều thời gian, span status và giới hạn sampling/retention.

**Sản phẩm:** một trace có thể mở lại (ID hoặc link hợp lệ) và nhận định dựa trên spans thực.

### Chặng 4 — Profiles Drilldown: kiểm tra giả thuyết CPU/code

1. Nếu Pyroscope có CPU profile trong khoảng sự cố, chọn checkout và CPU profile type.
2. Xem xu hướng; so sánh khoảng bình thường với khoảng chậm bằng flame graph/diff.
3. Ghi lại hàm/call stack nổi bật và **đơn vị**; không coi CPU samples là thời lượng một request.
4. Nếu ứng dụng không có profiles hoặc dấu hiệu cho thấy chờ network, ghi rõ **không đủ bằng chứng để khẳng định bottleneck trong mã**.

**Sản phẩm:** bằng chứng profile hoặc thông tin chính xác về phần instrumentation/profiles còn thiếu.

### Chặng 5 — Tổng hợp kết luận có giới hạn

Viết báo cáo ngắn theo bảng:

| Câu hỏi | Bằng chứng quan sát | Giả thuyết có thể kiểm tra |
|---|---|---|
| **Khi nào?** | Time range p95 thay đổi trong Metrics | Liên quan một lần deploy hoặc tăng tải |
| **Ở đâu?** | Nhãn service/operation trong breakdown và spans | Một route hoặc downstream cụ thể |
| **Có sự kiện gì?** | Log timeout/error và trace ID | Thời gian chờ payment tăng |
| **Thời gian tiêu tốn ở đâu?** | Span tree và duration | Chờ I/O, queue hoặc xử lý CPU |
| **Đoạn mã nào?** | CPU/memory profile nếu có | Hàm hoặc call path cần tối ưu |
| **Cần làm gì tiếp?** | Đối chiếu metrics dependency, logs, profiling, deploy timeline | Kiểm chứng nguyên nhân trước khi chỉnh production |

**Nguyên tắc:** Hai tín hiệu có spike cùng lúc chỉ chứng minh **tương quan thời gian**, không đủ để kết luận quan hệ nhân quả. Hãy tìm request/trace cụ thể, so sánh baseline và xác minh lại sau thay đổi.

## 11. Những lỗi hay gặp khi mới dùng Drilldown

| Biểu hiện | Nguyên nhân cần xem | Cách kiểm chứng |
|---|---|---|
| Không thấy menu **Drilldown** hoặc thiếu app | Grafana/plugin chưa hỗ trợ, bản self-managed khác điều kiện hiện hành, thiếu quyền | Kiểm tra phiên bản, app/plugin, tài liệu cho đúng release và quyền |
| Metrics Drilldown không thấy metric nhưng Explore có | Search/filter chưa khớp, chọn sai Prometheus, giới hạn series của data source | Bỏ bộ lọc, kiểm tra time range, Series limit và metric name trong Explore |
| Logs Drilldown không hiện service | Loki không có dữ liệu, nhãn service khác tên hoặc time range sai | Query Loki trong Explore, xác nhận labels/fields thật, chọn nhãn nhận diện phù hợp |
| Logs có volume nhưng không có Fields | Log không phải JSON/logfmt, parser không bật hoặc không có structured metadata | Mở log details, kiểm tra parser và định dạng thực |
| Traces Drilldown không có RED | Tempo chưa bật TraceQL metrics, không đủ phiên bản hoặc không có trace | Kiểm tra Tempo/TraceQL metrics, data source và thử trace ID trong Explore |
| Có trace trong Explore nhưng không có mọi request | Sampling và retention hoặc khác phạm vi filter | Kiểm tra sampling, time range, trace ID và span attributes |
| Profiles Drilldown trống | Chưa instrument profiling, Pyroscope không có series, sai profile type | Kiểm tra ingest profile, profile type, service label và retention |
| Mở link log → trace lỗi | Thiếu `trace_id`, derived field/link, Tempo không có trace hoặc hết hạn lưu | Đối chiếu ID và TTL, data link, quyền truy vấn Tempo |
| Chuyển app thì service không khớp | Metrics/logs/traces/profiles đặt tên hoặc nhãn khác nhau | Ghi mapping nhãn và kiểm tra time range/namespace |
| Flame graph trông “nặng” ở một hàm | Hiểu nhầm dạng profile/đơn vị hoặc so sánh khác tải | Đọc profile type, units, baseline và tổng khối lượng |
| Drilldown tìm dữ liệu nhưng dashboard hiện No data | Dashboard có query, time range, variable hoặc data source khác | Mở query trong Explore, đối chiếu labels, biến và quyền |

Khi không chắc tín hiệu có tồn tại, **Explore với query tối thiểu** là điểm kiểm chứng. Ví dụ với Prometheus dùng `up` để kiểm tra scrape target (không đồng nghĩa ứng dụng khỏe), với Loki dùng một selector nhãn đã biết có logs, với Tempo tìm một trace ID đã được collector gửi tới. Đối với profiles, kiểm tra Pyroscope và dữ liệu của profile type thay vì suy đoán từ CPU metric.

## 12. Thực hành tổng hợp và tiêu chí hoàn thành

### Bài thực hành A — Khám phá không viết query trước

1. Trong **Metrics Drilldown**, chọn một metric có dữ liệu, lọc theo ít nhất một nhãn và xem Breakdown. Ghi rõ 3 tên metric/label thực tế mà hệ thống có.
2. Trong **Logs Drilldown**, lọc một service, một khoảng thời gian, mở một log line, đọc ít nhất 2 fields và một pattern nếu có.
3. Trong **Traces Drilldown**, nếu đủ điều kiện, chọn Duration hoặc Errors rồi lọc theo service, mở một trace và giải thích các spans của nó. Nếu thiếu RED, ghi lại phiên bản Tempo/thiết lập còn thiếu.
4. Trong **Profiles Drilldown**, nếu đủ điều kiện, chọn một profile type, mở Flame graph và xác định một call stack. Nếu không có Pyroscope, mô tả dữ liệu cần ingest để thực hành.
5. Chọn ít nhất một kết quả và dùng nút **Explore** (nếu hỗ trợ) để đối chiếu query dữ liệu thật.

### Bài thực hành B — Lần theo một sự cố

Chọn một đợt p95/CPU tăng có trong lab và ghi bằng chứng qua các tín hiệu. Nếu không có incident thật, dùng dữ liệu demo mà bạn **biết rõ là dữ liệu giả lập**; không tự viết kết luận về hệ production. Kiểm tra:

- Thời gian và timezone của từng nguồn.
- Service/environment được ánh xạ đúng dù tên trường khác nhau.
- Một metric và đơn vị của nó; một log line cụ thể; một trace nếu có; một profile nếu có.
- Điều gì là **quan sát**, điều gì chỉ là **giả thuyết** và cần thêm bằng chứng nào.
- Một đường chuyển sang Explore hoặc một liên kết signal-to-signal thực sự mở được.

### Rubric

| Tiêu chí | Đạt khi |
|---|---|
| Hiểu các trải nghiệm | Chọn đúng Metrics/Logs/Traces/Profiles theo câu hỏi |
| Chuẩn bị dữ liệu | Chỉ ra backend và điều kiện triển khai của từng app |
| Drilldown bằng bộ lọc | Thu hẹp service/time/labels mà chưa cần tự viết query |
| Đọc đúng giá trị | Phân biệt rate metric, số dòng log, span rate và profile samples |
| Điều tra nhiều tín hiệu | Kiểm tra time range, nhãn, trace ID và liên kết thực tế |
| Dùng Explore đúng lúc | Viết/đọc query khi cần điều kiện và phép tính chính xác |
| Trình bày kết luận | Nêu bằng chứng, mức chắc chắn, giới hạn sampling/retention |
| Chia sẻ an toàn | Chỉ chia sẻ link/dữ liệu trong phạm vi người nhận có quyền |

### Câu hỏi tự đánh giá

1. Một dashboard hiển thị CPU tăng nhưng chưa biết tên metric. Vì sao nên bắt đầu bằng Metrics Drilldown?
2. Logs Drilldown cho thấy 300 dòng chứa “timeout”. Có thể khẳng định có 300 HTTP request timeout không? Vì sao?
3. Root spans và All spans tạo ra các tỷ lệ Rate giống nhau không? Điều gì thay đổi?
4. Vì sao xem được trace trong Explore chưa bảo đảm Traces Drilldown hiển thị được RED?
5. Flame graph CPU của checkout có một hàm rộng. Điều gì cần kiểm tra trước khi kết luận đó là nguyên nhân latency?
6. Khi nào nên chuyển từ Drilldown sang Explore? Hãy nêu ví dụ PromQL hoặc LogQL.
7. Metrics có `service`, logs có `service_name`, traces có `resource.service.name`. Cần làm gì để liên kết?
8. Khi Logs Drilldown không có dữ liệu, vì sao phải kiểm tra quyền, nhãn, time range và ingest trước?
9. Một trace ID không tìm được trong Tempo có chứng minh log ghi sai không? Những giới hạn nào có thể gây ra?
10. Tại sao hai spike xảy ra cùng phút chưa đủ chứng minh quan hệ nhân quả?

## 13. Ghi nhớ để tiếp tục học Grafana

- **Bắt đầu bằng câu hỏi.** Metrics cho biết hệ thống đổi như thế nào; Logs cho biết sự kiện đã ghi; Traces cho biết đường đi một yêu cầu; Profiles cho biết chi phí tài nguyên theo code.
- **Drilldown giúp khám phá nhanh.** Chọn nguồn, time range, service, nhãn và từng biểu đồ để thu hẹp mà không cần nhớ ngay cú pháp truy vấn.
- **Explore giúp xác minh chính xác.** Khi cần aggregation, regex, phép so sánh, TraceQL hay query để lưu vào panel, mở dữ liệu tương ứng trong Explore.
- **Dữ liệu và quyền quyết định khả dụng.** Một menu có sẵn không bảo đảm source đã ingest; một menu thiếu có thể do phiên bản, plugin hoặc quyền.
- **Liên kết phải có khóa chung.** Chuẩn hóa tên dịch vụ, môi trường, timestamp và trace/profile correlations nếu muốn đi xuyên tín hiệu.
- **Kết luận dựa trên bằng chứng.** Chú ý sampling, retention, dữ liệu thiếu và khác biệt giữa rate của spans, requests, log lines và CPU samples.

Một người vận hành sử dụng Grafana tốt không cần luôn bắt đầu bằng query phức tạp. Họ có thể xuất phát từ Metrics/Logs/Traces/Profiles Drilldown để tìm dấu hiệu, chuyển sang Explore để kiểm chứng, rồi đưa **những truy vấn và liên kết đã được kiểm tra** vào dashboard phục vụ vận hành lâu dài.

### Tài liệu tham khảo chính thức

- [Grafana Docs — Drilldown](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/).
- [Grafana Docs — Metrics Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/metrics/get-started/).
- [Grafana Docs — Metrics Drilldown: Drill down your metrics](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/metrics/drill-down-metrics/).
- [Grafana Docs — Logs Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/get-started/).
- [Grafana Docs — Logs Drilldown: Labels and fields](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/labels-and-fields/).
- [Grafana Docs — Traces Drilldown: Access or install](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/traces/access/).
- [Grafana Docs — Traces Drilldown: Analyze tracing data](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/traces/investigate/analyze-tracing-data/).
- [Grafana Docs — Profiles Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/get-started/).
- [Grafana Docs — Profiles Drilldown: Choose a view](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/choose-a-view/).
