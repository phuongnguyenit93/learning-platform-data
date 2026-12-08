# Phân biệt lỗi backend chậm với trình duyệt dựng biểu đồ chậm

Một dashboard Grafana tải chậm không có nghĩa mọi query đều chậm. Người xem có thể phải chờ vì **Prometheus/Loki/Tempo thực thi query lâu**, Grafana backend xử lý hoặc chuyển tiếp phản hồi chậm, mạng truyền dữ liệu lớn, hoặc **trình duyệt mất nhiều thời gian biến kết quả thành biểu đồ**. Những nguyên nhân này có thể xuất hiện cùng lúc, nhưng cách khắc phục khác nhau. Tăng CPU Grafana sẽ không sửa được một PromQL cardinality cao; tối ưu PromQL cũng không làm trình duyệt render nhanh hơn nếu panel đang vẽ hàng nghìn series.

Bài thuộc chương **Hiệu năng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trọng tâm là đo và phân loại độ trễ từ query tới render, tìm nút thắt có bằng chứng, rồi tối ưu đúng lớp.

> **Nguyên tắc:** Đo **query time**, **response size/rows**, **network time** và **browser render time** riêng biệt. Không chọn giải pháp theo cảm giác “Grafana chậm”.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các giai đoạn từ dashboard request tới panel render.
2. Phân biệt độ trễ của datasource/backend, Grafana server, network và frontend browser.
3. Dùng Panel Inspector/Query Inspector để đọc query duration, query count, rows và lỗi.
4. Dùng browser Developer Tools để xem network waterfall, response size, scripting, layout, paint và memory.
5. Xác định ảnh hưởng của số panels, số queries, refresh interval và số người xem đồng thời.
6. Tối ưu PromQL cardinality, aggregation, time range và recording rules.
7. Tối ưu LogQL/TraceQL bằng filter scope, time range, parsing có chọn lọc và giới hạn kết quả.
8. Điều chỉnh **Max data points**, **Min interval**, $__interval và $__rate_interval đúng ngữ nghĩa.
9. Giảm lượng dữ liệu browser phải nhận, transform và vẽ.
10. Phân biệt panel query chậm với dashboard có nhiều panel cùng tải.
11. Đánh giá query caching và freshness trade-off theo edition/datasource hỗ trợ.
12. Dùng variables, repeated panels và dashboard links để điều hướng mà không nhân bản query vô ích.
13. Kiểm thử trước/sau tối ưu với cùng time range, filter, user và tải.
14. Viết kết luận performance dựa trên số đo và tiêu chí nghiệm thu.

## 2. Bản đồ độ trễ: dữ liệu đi qua những đâu?

Khi mở dashboard, trình duyệt tải giao diện và panel definitions, sau đó gửi query requests tới Grafana. Tùy loại datasource và cấu hình plugin, query có thể được Grafana backend proxy tới datasource hoặc được xử lý theo cơ chế plugin tương ứng. Backend nguồn thực thi query, trả kết quả; Grafana chuyển data frames về browser; browser xử lý hiển thị, transformations/field options phù hợp và vẽ visualization.

```mermaid
flowchart LR
    A["Browser: mở dashboard"] --> B["Grafana: dashboard/API"]
    B --> C["Panel query requests"]
    C --> D["Grafana datasource plugin/proxy"]
    D --> E["Prometheus / Loki / Tempo"]
    E --> F["Query execution + response"]
    F --> G["Grafana response/data frames"]
    G --> H["Network transfer"]
    H --> I["Browser: transform / reduce / render"]
    I --> J["Panel hiển thị"]
    J --> K["Người dùng tương tác"]
```

Có thể phân nhóm thời gian:

| Lớp | Thành phần | Dấu hiệu |
|---|---|---|
| **Query/backend** | Query engine Prometheus/Mimir/Loki/Tempo, plugin/backend processing | Query Inspector cho thấy query duration cao |
| **Grafana server** | HTTP/API, datasource proxy, plugin process, queue/concurrency | Request tổng thể chậm dù backend query time thấp |
| **Network** | VPN, proxy, TLS, bandwidth, packet loss, response payload | Waiting/TTFB hoặc content download lâu |
| **Browser frontend** | Parse JSON/data frames, transformations, React/render, canvas/DOM, layout | Query/response nhanh nhưng CPU scripting/render cao |
| **Tổng hợp** | Nhiều panel/queries và nhiều viewers | Một panel nhanh riêng lẻ nhưng dashboard đầy đủ tải chậm |

Đây là **mô hình phân tích**, không phải mọi deployment đều có đúng các ranh giới process như sơ đồ. Một số datasource plugin có thể query trực tiếp từ browser; một số truy vấn đi qua backend. Hãy xác nhận datasource mode và plugin trước khi suy luận.

### 2.1. Ví dụ cùng triệu chứng, khác nguyên nhân

**Trường hợp A — backend chậm**

- Query Inspector báo Prometheus query mất 8 giây.
- Browser nhận response nhanh sau khi query hoàn tất.
- Response chỉ vài trăm KB.
- Browser CPU thấp.

Ưu tiên xem PromQL, cardinality, range, recording rules, query concurrency và sức khỏe Prometheus/Mimir.

**Trường hợp B — browser render chậm**

- Query Inspector báo 400 ms.
- Response chứa 15.000 series và nhiều điểm dữ liệu.
- Browser CPU cao, tab bị giật khi rê chuột/zoom.
- Một panel Table/Time series mất vài giây mới vẽ xong.

Ưu tiên giảm series/rows/points, đơn giản hóa transforms và visualization.

**Trường hợp C — network chậm**

- Backend query hoàn tất trong 500 ms.
- Query Inspector thấy response được tạo nhanh.
- Network waterfall cho thấy transfer/download mất nhiều giây.
- Browser nhận payload lớn qua VPN/proxy.

Ưu tiên giảm payload và kiểm tra đường truyền/proxy; không vội tăng CPU Prometheus.

## 3. Đo trước khi tối ưu

### 3.1. Ghi baseline có thể tái lập

Trước khi sửa dashboard, ghi:
- Grafana version, datasource plugin/version và loại backend.
- Dashboard UID, panel ID, query refID.
- Time range, timezone, variables, panel overrides và refresh interval.
- User/role, browser/version, máy và đường mạng dùng để đo.
- Số panels, queries/panel, số frames/series/rows, response size.
- Thời gian mở dashboard và thời gian tới khi panel chính render xong.
- Kết quả đo ít nhất vài lần trong điều kiện tương đương.

Không so sánh dashboard A dùng Last 15m với dashboard B dùng Last 30d rồi kết luận B chậm do code. Không so sánh Viewer qua VPN với Admin trong cùng LAN mà không ghi điều kiện.

### 3.2. Panel Inspector và Query Inspector

Tùy Grafana version, mở menu panel **Inspect** hoặc **Query inspector**. Các tab có thể gồm:
- **Stats:** thời gian query, số query và số rows/series trả về.
- **Query:** request gửi tới datasource và response.
- **Data:** raw data/data frames sau query và các transformations áp dụng.
- **Error/Notices:** lỗi và cảnh báo.
- **JSON:** panel model và cấu trúc data frames.

Dùng các số đo để hỏi:
1. Có bao nhiêu requests/query được gửi?
2. Query nào chiếm thời gian lớn nhất?
3. Mỗi query trả bao nhiêu rows/series?
4. Response có lớn bất thường không?
5. Query trả nhanh nhưng Data frame/transform/render vẫn chậm không?

Inspector có thể không hiển thị mọi tab cho mọi panel/datasource. Query duration không nhất thiết là tổng thời gian người dùng nhìn thấy panel; nó thường là một phần của chuỗi xử lý.

### 3.3. Browser Developer Tools

Mở Developer Tools của trình duyệt trên dashboard test:
- **Network:** xem request waterfall, status, waiting/TTFB, content download, response size và số request.
- **Performance:** record lúc mở dashboard hoặc đổi variable; xem scripting, long tasks, layout và paint.
- **Memory:** quan sát heap/retained objects khi dashboard nhiều series hoặc refresh lâu.
- **Console:** kiểm tra lỗi JavaScript/plugin; không coi mọi warning là nguyên nhân performance.

Nếu không có quyền hoặc không thể dùng Developer Tools trong môi trường production, thực hiện trên staging với cùng dashboard/dữ liệu gần tương đương.

### 3.4. Đo thời gian theo panel

Có thể lập bảng:

| Panel | Query duration | Rows/series | Response size | Browser render | Kết luận ban đầu |
|---|---:|---:|---:|---:|---|
| RPS by service | 0,4 s | 25 | 90 KB | 0,2 s | Bình thường |
| Top routes | 3,8 s | 12.000 | 8 MB | 1,6 s | Query và payload lớn |
| Logs errors | 0,7 s | 200 | 1,1 MB | 0,4 s | Cần kiểm tra payload |
| p95 latency | 0,5 s | 30 | 120 KB | 0,2 s | Bình thường |

Số liệu trên **chỉ là dữ liệu giả lập** để minh họa cách phân loại, không phải benchmark Grafana.

### 3.5. Không nhầm thời gian query với thời gian toàn dashboard

Nếu dashboard có 20 panels tải song song, mỗi query mất 500 ms không có nghĩa dashboard chỉ mất 500 ms. Thời gian nhìn thấy còn phụ thuộc:
- Số lượng request đồng thời và giới hạn concurrency.
- Panel nào chờ panel/variable khác.
- Datasource/plugin rate limits và queue.
- Payload lớn nhất và panel render lâu nhất.
- Browser CPU, memory và mạng.
- Query variables hoặc dashboard links chạy trước panels.

Một panel nhanh trong isolation vẫn có thể góp phần làm dashboard đầy đủ chậm khi tải đồng thời với các panel khác.

## 4. Ma trận nhận diện nút thắt

| Bằng chứng đo được | Lớp nghi ngờ | Việc nên làm trước |
|---|---|---|
| Query Inspector duration cao | Datasource/query/backend | Đơn giản hóa query, scope labels/time, xem backend |
| Query duration thấp, response rất nhiều rows/series | Cardinality/payload | Aggregate, Top-K, Max data points, lọc fields |
| Query nhanh, response nhỏ, browser scripting cao | Frontend rendering/transforms | Giảm panel complexity, transforms, plugin |
| Query nhanh nhưng Network download lâu | Network/payload/proxy | Nén/giảm response, xem VPN/proxy/bandwidth |
| Dashboard đầy đủ chậm, từng panel nhanh | Concurrency/panel count/refresh | Giảm số query, refresh hợp lý, chia dashboard |
| Chỉ lần đầu mở chậm | Cold cache, plugin init, browser cache, backend warm-up | So lần đầu/lần sau và cache behavior |
| Mỗi lần refresh đều chậm | Query/refresh frequency/concurrency | Xem refresh, cache, recording rules |
| Chỉ một datasource chậm | Datasource/plugin/backend riêng | Đo riêng Prometheus/Loki/Tempo |
| Chỉ Viewer chậm | RBAC/proxy/tenant path khác hoặc network | So quyền, request path và datasource access |
| Chỉ time range dài chậm | Lượng dữ liệu/series/step/retention | Tăng interval, scope và pre-aggregate |

**Không có một ngưỡng milliseconds dùng cho mọi hệ thống.** Chọn SLO trải nghiệm dashboard theo tầm quan trọng, workload, số viewers và điều kiện mạng; so sánh baseline cùng điều kiện.

## 5. Độ phức tạp dashboard: panel, query và refresh

### 5.1. Panel count không chỉ là số ô trên màn hình

Mỗi panel có thể phát một hoặc nhiều queries, expressions và transformations. Tổng tải xấp xỉ tăng theo:
- Số panels đang hiển thị.
- Số queries mỗi panel.
- Refresh frequency.
- Số người cùng mở dashboard.
- Số variable queries chạy khi dashboard load hoặc variable thay đổi.
- Số repeated panels được tạo từ variable values.

Ví dụ minh họa: 24 panels, mỗi panel có 2 queries, refresh mỗi 15 giây, 10 người xem đồng thời có thể tạo tải đáng kể lên backend. Không phải mọi query đều chạy tuần tự; concurrency và caching ảnh hưởng tổng tải thực tế.

### 5.2. Chọn refresh interval theo nhu cầu

Không đặt refresh mỗi 1–5 giây chỉ vì dashboard là monitoring. Hỏi:
- Người trực cần phát hiện thay đổi trong bao lâu?
- Datasource ingest/scrape interval thực tế là bao nhiêu?
- Query mất bao lâu và có overlap giữa các lần refresh không?
- Có nhiều người cùng xem không?
- Dashboard có dùng log search hoặc trace queries đắt không?

Nếu metrics scrape mỗi 15 giây, refresh 1 giây thường không tạo ra thông tin mới nhưng vẫn tăng request. Với dashboard incident có yêu cầu gần real-time, chọn khoảng refresh phù hợp năng lực backend và đo tải trước khi áp dụng.

### 5.3. Giảm panels không có giá trị quyết định

- Giữ Overview/RED ở đầu dashboard.
- Đưa chi tiết hiếm dùng sang dashboard drill-down.
- Bỏ panels trùng query/ý nghĩa.
- Dùng dashboard links và variables để lọc theo service/region thay vì tạo hàng chục bản sao.
- Dùng collapsed rows cho nội dung điều tra ít dùng nếu phù hợp; lưu ý panels trong row có thể vẫn được xử lý tùy trạng thái/version/config.
- Xóa dashboard thử nghiệm không còn dùng, tránh dashboard sprawl.

### 5.4. Variable queries cũng tốn tài nguyên

Variable lấy service/namespace/pod từ datasource có thể tạo query bổ sung khi load hoặc khi variable khác thay đổi. Tránh:
- Query values trên label cardinality rất lớn nếu không cần.
- Refresh variable liên tục theo time range khi danh sách ít thay đổi.
- Regex quá rộng hoặc chained variables gây nhiều round-trips.
- Repeated panels nhân bản một query đắt cho mỗi giá trị.

Dùng label có tập giá trị được kiểm soát (team, service, environment), giới hạn option khi có thể và chọn thời điểm refresh variables theo yêu cầu thực.

### 5.5. Số người xem đồng thời

Tải backend không chỉ phụ thuộc một người:
- Một dashboard 10 query refresh 30 giây có thể nhẹ với một Viewer.
- Nhiều đội cùng mở dashboard trên màn hình NOC có thể nhân số query.
- TV wall/large screen có thể để dashboard mở liên tục cả ngày.
- External/shared dashboard hoặc public viewers có thể tăng lượt truy cập ngoài dự đoán.

Với dashboard quan trọng, đo peak concurrent viewers và query rate; đừng chỉ benchmark trên laptop của tác giả.
## 6. Tối ưu query Prometheus: lấy đúng dữ liệu cần vẽ

### 6.1. Giảm cardinality ngay từ query

Prometheus series count tăng theo số tổ hợp label. Một metric có labels service, pod, route, method, status, customer ID có thể tạo hàng triệu series. Panel chỉ cần RPS theo service thì không nên tải hàng nghìn pod/request-level series rồi mới aggregate ở browser.

Query chưa tối ưu:

```promql
rate(http_server_requests_total[5m])
```

Nếu metric có hàng nghìn label combinations, query trả về hàng nghìn series.

Query aggregate theo service:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Kết quả có ít series hơn và đúng mục tiêu “RPS theo service”. Với dashboard Top routes, chỉ giữ dimensions cần phân tích:

```promql
topk(
  10,
  sum by (service, route) (
    rate(http_server_requests_total[$__rate_interval])
  )
)
```

Hàm `topk` giảm số series trả về ở kết quả cuối, nhưng backend vẫn phải tính phần biểu thức đầu vào. Nếu query đầu vào quá đắt, cần pre-aggregate/recording rule hoặc thiết kế metric contract phù hợp.

### 6.2. Filter sớm và tránh matcher quá rộng

- Dùng label selector theo environment/service/cluster ngay trong query.
- Hạn chế regex không cần thiết, đặc biệt matcher có thể match hầu hết series.
- Không query toàn bộ namespace/pod khi panel chỉ cần một service.
- Tránh lấy raw URL/request ID làm metric label.
- Không group by các labels high-cardinality nếu không có câu hỏi vận hành cụ thể.
- Dùng dashboard variables để giới hạn scope, nhưng kiểm tra All value không mở rộng sang toàn bộ dữ liệu ngoài ý muốn.

### 6.3. Aggregate đúng ngữ nghĩa

Tối ưu không có nghĩa gộp hết series thành một đường. Chọn group labels theo câu hỏi:
- Overview: theo service/environment.
- Drill-down: theo route/status.
- Điều tra instance: theo pod/node khi thực sự cần.

Ví dụ p95 từ classic histogram cần aggregate bucket rates trước khi tính quantile:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
```

Không tính p95 riêng từng pod rồi lấy average để đại diện p95 service. Query phải giữ label `le` trong aggregation; nếu bỏ `le`, histogram quantile sai.

### 6.4. Dùng recording rules cho query lặp và đắt

Nếu nhiều dashboards liên tục tính cùng một biểu thức:
- Định nghĩa Prometheus recording rule có tên và labels rõ.
- Precompute RPS/error ratio/latency buckets phù hợp.
- Dashboard query recording metric thay vì lặp lại phép tính nặng.
- Quản lý rule cùng version, review và test.
- Cân nhắc recording interval, freshness và cardinality.

Recording rules chuyển chi phí tính toán sang chu kỳ đánh giá trước. Chúng không miễn phí: cần storage cho series mới, rule evaluation capacity và thiết kế labels đúng.

### 6.5. Giới hạn time range và resolution

Một query 30 ngày cần nhiều dữ liệu hơn query 15 phút. Overview không phải lúc nào cũng cần độ phân giải từng scrape:
- Chọn time range theo câu hỏi vận hành.
- Dùng interval/min step lớn hơn cho trend nhiều ngày/tuần.
- Dùng panel drill-down ngắn hơn khi cần xem spike.
- Không dùng cùng một query resolution cho mọi khoảng thời gian nếu workload rất khác.
- Với dữ liệu downsampled, ghi rõ panel đang xem độ phân giải nào.

### 6.6. Không lạm dụng subqueries và joins

Subqueries, regex label matching, nhiều binary joins hoặc nhiều vector matching có thể tăng chi phí. Trước khi dùng:
1. Chạy biểu thức từng phần trong Explore.
2. Đo query duration và series count.
3. Xem có thể tính trước bằng recording rules không.
4. Giữ join keys cần thiết và tránh join trên label high-cardinality.
5. Kiểm tra kết quả không đổi semantics sau khi tối ưu.

## 7. Query options: Max data points, Min interval và biến interval

Grafana có thể tự điều chỉnh độ phân giải truy vấn dựa trên time range và kích thước panel. Đây là một trong những nút tối ưu quan trọng nhất cho time series.

### 7.1. Max data points

**Max data points** giới hạn số điểm dữ liệu cho mỗi series nếu datasource hỗ trợ. Mặc định thường dựa trên chiều rộng panel (pixel width), bởi biểu đồ không thể hiển thị hữu ích hàng chục nghìn điểm trên một vùng chỉ vài trăm pixel.

Tác dụng:
- Giảm số samples gửi về browser.
- Giảm payload và công sức render.
- Làm đường biểu diễn mượt/ít nhiễu hơn khi range dài.

Trade-off:
- Giảm resolution, có thể bỏ qua spike ngắn.
- Có thể làm giá trị reducer/Stat hoặc transformations khác khi điểm dữ liệu được downsample.
- Panel view toàn màn hình có thể có width khác grid view, dẫn đến resolution khác nếu để mặc định.

Nếu phép tính cần kết quả ổn định giữa panel grid và view mode, cân nhắc cố định Max data points hoặc Min interval sau khi thử.

### 7.2. Min interval / Min step

**Min interval** đặt giới hạn dưới cho khoảng thời gian giữa các điểm query, thường liên quan scrape interval và độ phân giải mong muốn. Ví dụ Prometheus scrape mỗi 15 giây, query step nhỏ hơn 15 giây thường không tạo thêm samples hữu ích.

Có thể đặt Min interval lớn hơn scrape interval cho dashboard trend dài hạn, ví dụ 1m hoặc 5m, nhưng cần xác nhận spike ngắn không bị mất. Với Prometheus, Min interval liên quan đến Min step được gửi cho query range.

### 7.3. Phân biệt $__interval và $__rate_interval

- **`$__interval`**: khoảng thời gian Grafana tính toán từ time range, Max data points/panel width; phù hợp cho grouping/aggregation theo độ phân giải hiển thị.
- **`$__rate_interval`**: khoảng range phù hợp hơn cho Prometheus `rate()`/`increase()` và có tính đến scrape interval/min step theo cơ chế Grafana.

Ví dụ query rate:

```promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
```

Ví dụ group theo resolution của chart:

```promql
sum by (service) (
  increase(http_requests_total[$__interval])
)
```

Đây là hai semantics khác nhau. Không thay mọi range selector bằng `$__interval` chỉ để giảm query cost; rate window quá ngắn có thể thiếu samples, còn quá dài làm mượt biến động.

### 7.4. Cố định resolution khi reducer cần nhất quán

Nếu Stat panel tính Last/Mean/Max từ series có số điểm thay đổi theo panel width, kết quả có thể khác khi resize. Cách xử lý:
- Đặt Max data points cố định.
- Đặt Min interval phù hợp.
- Chọn reducer rõ ràng (Last not null, Mean, Max...) theo mục đích.
- Kiểm tra cả grid view, full panel và dashboard time range.
- Giải thích trong panel description nếu số liệu là aggregate/downsampled.

### 7.5. Đừng giảm resolution mù quáng

Dashboard điều tra spike latency 2 giây cần đủ samples để thấy spike. Dashboard executive xem xu hướng 30 ngày có thể dùng 5–15 phút. Cấu hình resolution theo **câu hỏi của panel**, không theo một con số mặc định toàn dashboard.

## 8. Tối ưu Logs và Traces

### 8.1. Loki / LogQL

Log queries có thể trả nhiều dòng văn bản rất lớn. Tối ưu:
- Giới hạn time range theo incident.
- Chọn labels có cardinality được kiểm soát trước pipeline filters.
- Dùng stream selector cụ thể theo service/namespace/environment.
- Áp dụng line filters sớm khi phù hợp.
- Chỉ parse JSON/regex khi cần field đó.
- Dùng line_format/label_format để trình bày khi có lợi, không parse toàn bộ fields nếu không dùng.
- Dùng limit/query options phù hợp để tránh trả hàng chục nghìn lines cho một panel.
- Với trend error rate, cân nhắc metric từ instrumentation hoặc LogQL metric query có scope, thay vì render raw log lines.

Ví dụ phạm vi rộng:

```logql
{namespace=~".+"}
| json
```

Ví dụ cụ thể hơn:

```logql
{namespace="production", service_name="checkout"}
|= "timeout"
| json
| level="ERROR"
```

Ví dụ chỉ lấy phần cần thiết, giả sử log có field trace_id:

```logql
{service_name="checkout"}
| json
| level="ERROR"
| line_format "{{.trace_id}} {{.message}}"
```

Cần xác minh labels/JSON schema của pipeline thực tế. Không giả định mọi Loki dataset dùng service_name, level hoặc trace_id giống nhau.

### 8.2. Tempo / TraceQL

Trace queries thường tốn kém nếu tìm trên phạm vi rộng và không có điều kiện chọn lọc:
- Giới hạn time range theo request/incident.
- Bắt đầu bằng resource service name/namespace đã biết.
- Thêm điều kiện duration/status từng bước.
- Dùng search theo trace ID khi đã có ID cụ thể.
- Tránh mở quá nhiều spans/attributes cùng lúc.
- Kiểm tra sampling và retention; query trống không nhất thiết là query chậm.

Ví dụ tìm service:

```traceql
{ resource.service.name = "checkout" }
```

Ví dụ tìm spans lỗi và duration cao (cần kiểm tra cú pháp/attributes theo phiên bản và instrumentation):

```traceql
{ resource.service.name = "checkout" && span:status = error }
```

Đừng tạo dashboard panel liên tục truy vấn toàn bộ traces của nhiều service để vẽ một bảng khổng lồ. Dùng metrics/service graph cho overview; dùng Tempo drill-down khi người trực cần trace cụ thể.

### 8.3. Giảm payload log/trace

- Bỏ các cột/fields không phục vụ câu hỏi.
- Dùng Table/Logs panel có giới hạn số kết quả.
- Chỉ render trace details khi người dùng mở panel/detail.
- Tránh query lặp lại cùng trace/log stream ở nhiều panels.
- Không dùng dashboard auto-refresh quá ngắn cho raw logs/traces nếu không cần tailing.
- Giữ link sang Explore để người dùng mở rộng có chủ đích.

## 9. Transformations và chi phí phía Grafana/browser

Transformations hữu ích khi ghép query frames, đổi tên field, lọc rows hoặc tính toán. Nhưng transformation chain dài có thể tăng chi phí xử lý và làm dashboard khó hiểu.

### 9.1. Đặt phép tính ở đúng tầng

Ưu tiên:
1. **Datasource query** nếu backend có thể lọc/aggregate hiệu quả.
2. **Recording rules/materialized views** nếu phép tính lặp và đắt.
3. **Grafana transformations** khi cần ghép dữ liệu giữa queries hoặc định dạng presentation.
4. **Browser-only work** chỉ cho phép xử lý nhỏ và dữ liệu đã giới hạn.

Ví dụ, nếu panel chỉ cần tổng requests theo service, dùng PromQL `sum by(service)(rate(...))` thay vì tải mọi pod series rồi dùng Group by/Reduce transformation trong browser.

### 9.2. Transformations thường làm gì?

| Transformation | Công dụng | Rủi ro hiệu năng |
|---|---|---|
| Filter data by values | Loại rows | Nếu query trả quá nhiều rows trước khi lọc, payload vẫn lớn |
| Group by | Tổng hợp/group frames | Nhiều keys/rows làm xử lý tốn hơn |
| Join by field | Ghép nhiều data frames | Join keys thiếu duy nhất có thể làm dữ liệu phình |
| Merge | Gộp frames | Schema/series lớn làm tăng memory |
| Reduce | Tính Last/Mean/Max | Có thể tính trên lượng points lớn |
| Organize fields | Đổi tên/ẩn/reorder fields | Nhẹ hơn nhưng không giảm query payload nếu chạy sau fetch |
| Add field from calculation | Tạo field mới | Nhiều rows/fields làm tăng chi phí |

Tên và vị trí transformation có thể thay đổi theo Grafana version. Kiểm tra data frame đầu vào và đầu ra.

### 9.3. Join có thể làm dữ liệu phình

Nếu hai frames cùng có nhiều rows cho một key, join có thể tạo nhiều kết hợp. Trước khi join:
- Chọn key duy nhất hoặc aggregate trước.
- Chỉ giữ fields cần thiết.
- Đảm bảo hai queries có cùng time grain.
- Kiểm tra số rows trước/sau join trong Inspect Data.
- Nếu có thể, thực hiện join/aggregation trong datasource hoặc upstream.

### 9.4. Một panel không nên làm mọi thứ

Một panel Table vừa query logs, vừa join metrics, vừa transform traces, vừa tính SLO có thể khó tối ưu và khó hiểu. Tách thành panels theo câu hỏi:
- Traffic/Errors/Latency overview.
- Logs drill-down.
- Trace details.
- SLO/error budget.

Liên kết giữa panels giúp điều tra theo bước mà không buộc mọi datasource query chạy mỗi lần mở dashboard.
## 10. Tối ưu browser rendering

### 10.1. Số series ảnh hưởng trực tiếp trải nghiệm

Mỗi time series cần được quản lý, định dạng, vẽ và cập nhật khi hover/zoom. Một biểu đồ có hàng nghìn series có thể:
- Tốn CPU để tạo geometry và legend.
- Tăng memory giữ data frames và point arrays.
- Làm tooltip/legend chậm khi tương tác.
- Tạo nhiều DOM nodes nếu dùng visualization dựa trên DOM/table.
- Làm trình duyệt phản hồi kém dù query hoàn tất nhanh.

Cách xử lý:
- Aggregate ở datasource trước khi gửi dữ liệu.
- Chỉ hiển thị Top-N hoặc service/route đã chọn.
- Chuyển bảng chi tiết sang dashboard drill-down.
- Ẩn fields/series không phục vụ quyết định.
- Dùng visualization phù hợp loại dữ liệu; không vẽ raw log lines thành hàng nghìn series.

### 10.2. Bảng có thể nặng hơn biểu đồ

Table panel với hàng chục nghìn rows và nhiều columns cần tạo/cập nhật cell, sort/filter và render. Không nên query toàn bộ log/trace history rồi kỳ vọng Table tự lọc nhanh.

- Giới hạn rows ở datasource/query options khi có thể.
- Chỉ chọn columns cần thiết.
- Phân trang hoặc drill-down theo service/time range.
- Tránh nhiều cột chứa JSON/stack trace rất dài.
- Dùng summary/count panel trước, raw records sau.

### 10.3. Transformations và data frames trong browser

Khi browser nhận data frames lớn, nhiều transformations có thể làm tăng CPU/memory. Một transformation filter phía Grafana không làm backend gửi ít dữ liệu hơn nếu nó chỉ chạy sau khi query hoàn tất. Nếu có thể filter/aggregate ở Prometheus, Loki, Tempo hoặc database, hãy làm trước khi trả dữ liệu.

Để xác định:
1. Dùng Query Inspector xem rows/series trước.
2. Mở Inspect Data xem kết quả transformation.
3. So sánh panel với/không có một transform trên dashboard test.
4. Record Performance profile trong browser.
5. Nếu query response đã lớn, ưu tiên sửa query/payload trước khi tinh chỉnh CSS/layout.

### 10.4. Plugin và visualization tùy chỉnh

Một custom panel plugin có thể có chi phí render riêng:
- Đo panel chuẩn với cùng data frame để làm đối chứng.
- Kiểm tra plugin version và compatibility.
- Xem browser console và Performance profile.
- Thử giảm points/fields để xem render time có giảm tương ứng không.
- Tránh tải thêm thư viện/asset nặng cho một visualization đơn giản.

Không kết luận “Grafana core chậm” nếu chỉ một plugin panel cụ thể gặp vấn đề.

### 10.5. Kích thước và số panels hiển thị

Nhiều panels với chart phức tạp làm browser phải bố trí/render nhiều visualization cùng lúc. Có thể:
- Giữ panels quan trọng nhất ở đầu.
- Dùng rows để tổ chức.
- Chuyển nội dung chi tiết sang dashboard khác.
- Bỏ panel lặp.
- Dùng Stat/Bar chart khi câu hỏi chỉ cần số tổng hợp.
- Giảm số series/points trước khi cân nhắc thay visualization.

Không dùng ảnh chụp hoặc tắt tương tác làm giải pháp chung nếu người trực cần zoom, hover và drill-down.

## 11. Grafana server, datasource và network

### 11.1. Query time không phải lúc nào cũng bằng datasource execution time

Query Inspector cho biết request/response và stats ở mức Grafana/plugin có thể quan sát. Nhưng thời gian thực tế có thể gồm:
- Thời gian chờ Grafana/plugin queue.
- Proxy/authentication/tenant routing.
- Backend query engine.
- Serialization/response processing.
- Network giữa Grafana và datasource.
- Network giữa Grafana và browser.

Nếu query stats cao, xác định backend nào chịu thời gian. Nếu query stats thấp nhưng request tổng thể lâu, xem server/proxy/network.

### 11.2. Phân biệt TTFB và download

Trong Network waterfall:
- **Waiting/TTFB** lâu: server hoặc upstream mất thời gian trước byte đầu tiên.
- **Content download** lâu: response lớn hoặc đường truyền chậm.
- **Queue/Stalled** lâu: browser/network connection scheduling hoặc giới hạn kết nối.
- Nhiều requests nhỏ: số panel/query và concurrency có thể gây overhead.

Các chỉ số trong DevTools có thể thay đổi theo browser/version. Đo nhiều lần và so cùng điều kiện.

### 11.3. Kiểm tra Grafana server

Khi nhiều dashboards đều chậm:
- Kiểm tra CPU, memory, garbage collection và restart của Grafana.
- Xem HTTP request latency/error và datasource proxy errors nếu telemetry server có.
- Kiểm tra plugin processes, queue/concurrency và limits.
- Xem logs Grafana quanh thời điểm query.
- Kiểm tra database Grafana nếu dashboard metadata/config loads chậm.
- Xem reverse proxy, ingress, TLS termination và network path.
- So sánh với một dashboard nhẹ hoặc datasource test.

Không tăng instance size trước khi xác định CPU/memory hoặc concurrency thực sự là bottleneck.

### 11.4. Kiểm tra datasource/backend riêng

**Prometheus/Mimir**
- Query duration, samples scanned, series count, queue/limits.
- High-cardinality selectors, long ranges và subqueries.
- Recording rules và query frontend/cache nếu hệ thống hỗ trợ.

**Loki**
- Stream selector, volume scanned, line filters và parser.
- Query range, chunk/index/cache hit, limits và tenant fairness.
- Raw log lines/stack traces trả về nhiều bytes.

**Tempo**
- Time range, TraceQL scope, search limits và block/index availability.
- Ingest/query backend latency, sampling và retention.
- Trace details/attributes quá lớn.

Từng backend có metrics và query execution model khác nhau. Dùng tài liệu và telemetry của đúng phiên bản backend thay vì so trực tiếp một chỉ số duration không cùng semantics.

## 12. Query caching: giảm tải có điều kiện

Grafana có hỗ trợ query caching trong một số edition/datasource setups; tính khả dụng và cấu hình phụ thuộc Grafana Enterprise/Cloud, plugin và backend. Theo tài liệu hiện hành, tính năng caching datasource tích hợp nêu ở Grafana Docs là dành cho **Grafana Enterprise và Grafana Cloud**; không giả định mọi Grafana OSS instance có cùng Cache tab.

### 12.1. Cache hoạt động theo ý tưởng nào?

Một kết quả query có thể được lưu tạm để request tương tự dùng lại thay vì gọi backend mỗi lần. Cache key có thể dựa trên datasource, query và time range. TTL xác định thời gian dữ liệu cached có thể được dùng.

Lợi ích:
- Dashboard phổ biến tải nhanh hơn.
- Giảm query volume tới datasource.
- Giảm nguy cơ rate limit/cost với nguồn tính phí.
- Hữu ích khi nhiều người xem cùng dashboard/time window.

### 12.2. Trade-off freshness

Cache TTL quá dài có thể khiến panel không phản ánh dữ liệu mới nhất. TTL quá ngắn làm cache hit thấp và backend vẫn nhận nhiều query.

Chọn TTL theo:
- Tần suất cập nhật dữ liệu.
- Mức freshness cần thiết của panel.
- Time range/interval và cách query sử dụng range.
- Tần suất dashboard refresh.
- Số người xem đồng thời.
- Yêu cầu incident response/SLO.

Không bật cache dài cho panel dùng phát hiện lỗi real-time nếu người trực cần dữ liệu từng phút.

### 12.3. Time series và non-time-series khác nhau

Với time series, Grafana tính interval dựa trên time range/Max data points và có thể làm tròn range để tăng cơ hội cache hit. Với table/SQL queries không phụ thuộc panel width hoặc interval, cache hit phụ thuộc query/time range giống nhau và TTL; một range mở rộng có thể yêu cầu truy vấn lại toàn bộ khoảng.

### 12.4. Cache không sửa query tệ

Một query cardinality quá cao vẫn tốn thời gian khi cache miss, và cache không làm đúng một metric contract sai. Trước khi bật:
1. Đo query duration và rows.
2. Tối ưu selector/aggregation.
3. Xác định panel freshness.
4. Bật caching nếu edition/datasource hỗ trợ.
5. Đặt TTL theo loại panel.
6. Theo dõi hit ratio, datasource load và dữ liệu stale.
7. Có cách invalidate/disable khi cần điều tra.

Cache in-memory có thể tăng memory footprint của Grafana; trong production, backend cache phù hợp (ví dụ Redis/Memcached) cần được cân nhắc theo tài liệu và topology.
## 13. Các nguyên tắc tối ưu theo thứ tự

Thứ tự thực tế thường hiệu quả:

1. **Đo và phân loại** backend/query, server, network hay browser.
2. **Giảm scope** time range, labels, rows, fields và series.
3. **Aggregate sớm** ở datasource hoặc recording rules.
4. **Giới hạn resolution** bằng Max data points/Min interval theo câu hỏi.
5. **Giảm query count** bằng cách bỏ panels/variables/queries trùng.
6. **Điều chỉnh refresh** theo tần suất dữ liệu và nhu cầu trực.
7. **Đơn giản hóa transformations** và browser rendering.
8. **Kiểm tra network/proxy/server capacity** khi bằng chứng chỉ ra.
9. **Dùng caching** nếu edition/datasource hỗ trợ và TTL phù hợp.
10. **Benchmark lại** với cùng workload và người xem.

Không nhảy thẳng đến caching/scale-up nếu một PromQL selector trả hàng trăm nghìn series.

## 14. Performance testing và so sánh trước/sau

### 14.1. Thiết lập phép thử công bằng

Giữ cố định:
- Dashboard version/UID.
- Datasource/backend version.
- Time range và variables.
- User/permissions.
- Browser/máy/viewport.
- Network path.
- Số người xem và refresh interval.
- Cache state (cold hoặc warm).

Chạy vài lần và ghi median/p95 nếu có đủ samples. Không lấy một lần mở dashboard duy nhất làm benchmark.

### 14.2. Đo hai lớp song song

**Lớp query/backend**
- Query duration theo panel.
- Số query requests.
- Rows/series/samples.
- Response size.
- Backend CPU/memory/queue nếu có.

**Lớp browser**
- Time to first panel và time to all critical panels.
- Network TTFB/download.
- CPU scripting/layout/paint.
- Memory trước/sau nhiều lần refresh.
- Interaction delay khi hover, zoom, change variable.

### 14.3. Bảng kết quả ví dụ

| Chỉ số | Trước | Sau | Thay đổi |
|---|---:|---:|---:|
| Dashboard tới panel quan trọng | 9,2 s | 3,8 s | -59% |
| Query p95 | 4,1 s | 1,2 s | -71% |
| Tổng series trả về | 18.000 | 450 | -97,5% |
| Response payload | 24 MB | 1,8 MB | -92,5% |
| Browser scripting/render | 3,4 s | 1,1 s | -68% |

Các con số là **ví dụ giả lập**, không phải cam kết hiệu năng của Grafana. Phần trăm thay đổi cần tính từ số đo thực và giữ cùng điều kiện.

### 14.4. Không chỉ đo tốc độ

Sau tối ưu phải kiểm tra:
- RPS/error/latency có giữ đúng semantics không?
- Spike ngắn có bị downsample mất không?
- Top-K có che một service critical không?
- Log filters có bỏ mất dòng cần điều tra không?
- Trace sampling/retention có làm kết luận sai không?
- Dashboard vẫn usable với Viewer và variables?
- Cache có làm panel stale quá mức không?

Tối ưu nhanh nhưng sai số liệu là một regression vận hành.


## 15. Quy trình điều tra dashboard chậm theo từng bước

### Bước 1 — Xác định phạm vi

Ghi dashboard UID, panel ID, datasource, time range tuyệt đối, variables, user role, browser và network. Hỏi:
- Chậm toàn dashboard hay một panel?
- Chậm mọi lần hay chỉ lần đầu?
- Chậm với mọi user hay chỉ Viewer/remote user?
- Chậm sau khi đổi time range/variable nào?
- Có thay đổi gần đây ở Grafana, plugin, datasource hoặc metric volume không?

### Bước 2 — Đo trải nghiệm tổng thể

Mở dashboard trong điều kiện tái lập:
- Ghi thời gian tới panel quan trọng đầu tiên.
- Ghi thời gian tới khi tất cả panels quan trọng sẵn sàng.
- Phân biệt panel đang loading với panel đã có lỗi.
- Ghi refresh interval và số người đang xem.

Không dùng cảm giác “trông chậm” làm số đo. Nếu có thể, quay lại Network/Performance recording để đối chiếu.

### Bước 3 — Chọn panel đại diện và mở Inspector

Chọn panel chậm nhất:
1. Mở Query Inspector/Panel Inspector.
2. Xem Stats, Query, Data, Error/Notices.
3. Ghi duration, query count, rows/series và response size nếu có.
4. Xác định query A/B/C nào chiếm thời gian.
5. Lặp với panel nhẹ để có đối chứng.

Nếu Stats không hiện response size, lấy kích thước trong Network/response headers hoặc export data ở môi trường test.

### Bước 4 — Chạy query trong Explore

- Chạy selector tối giản trên cùng datasource/time range.
- Thêm label filters từng bước.
- So thời gian khi bỏ aggregation/transform.
- Xem series count và dữ liệu thô.
- Nếu query trong Explore vẫn chậm, ưu tiên backend/query.
- Nếu Explore nhanh nhưng panel chậm, kiểm tra transformations, panel options và rendering.

Explore và dashboard có thể dùng context/variables khác nhau; phải giữ query và time range tương đương.

### Bước 5 — Đo Network và browser

Network:
- Request nào mất thời gian?
- Response có lớn không?
- TTFB hay content download chiếm phần lớn?
- Có nhiều request lặp hoặc lỗi retry không?

Performance:
- Browser CPU cao ở scripting hay rendering?
- Có long tasks khi panel xuất hiện?
- Memory tăng sau mỗi refresh?
- Một plugin/custom visualization có gây spike không?

### Bước 6 — Kiểm tra toàn dashboard

Nếu từng panel đều nhanh:
- Tính tổng query count/refresh.
- Kiểm tra variable queries và repeated panels.
- Xem datasource concurrency/queue.
- Kiểm tra dashboard đang refresh liên tục.
- So số người xem đồng thời.
- Tạm ẩn/disable một nhóm panels trên bản copy để xác định tải cộng dồn.

### Bước 7 — Thử một thay đổi nhỏ và đo lại

Chỉ thay một nhóm yếu tố mỗi lần:
- Giảm series/aggregation.
- Giảm Max data points hoặc tăng Min interval.
- Giảm refresh.
- Đơn giản hóa transformations.
- Giảm panels/query count.
- Bật cache nếu đủ điều kiện.

Chạy lại cùng benchmark, so query time, payload và browser time. Nếu một chỉ số tốt lên nhưng số liệu vận hành sai, rollback.

### Bước 8 — Ghi kết luận và owner

Kết luận nên ghi:
- **Bằng chứng:** query duration/rows/response/browser profile.
- **Nút thắt:** backend, Grafana, network hay frontend.
- **Thay đổi:** query/interval/transform/panel/cache.
- **Tác động:** trước/sau và semantics đã kiểm tra.
- **Owner:** datasource/platform/dashboard owner.
- **Caveats:** chưa test, cache freshness, spike resolution.

## 16. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/giải pháp |
|---|---|---|
| Một panel load rất lâu | Query nặng hoặc backend chậm | Query Inspector, Explore, labels/time range |
| Query duration cao, rows thấp | Backend scan/aggregation tốn kém | Query engine metrics, recording rules |
| Query duration thấp, rows cực lớn | Cardinality/payload | Aggregate, Top-K, giới hạn fields/points |
| Panel có 10.000 series, browser giật | Rendering/legend/tooltip | Giảm series trước khi trả về |
| Table 50.000 rows chậm | Query trả quá nhiều rows/cells | Limit, scope, pagination/drill-down |
| Query nhanh nhưng dashboard chậm | Nhiều panels/queries/concurrency | Giảm refresh/query count, đo dashboard tổng |
| Network TTFB cao | Grafana/proxy/upstream chậm | Server logs/metrics, datasource path |
| Network download cao | Payload lớn/băng thông | Giảm rows/series/fields, kiểm tra compression/path |
| Browser scripting cao | Transformations/JS/plugin | Rút gọn frames/transform, profile plugin |
| Browser layout/paint cao | Visualization phức tạp/nhiều DOM | Giảm panel complexity/rows, thử visualization chuẩn |
| Chỉ lần đầu mở chậm | Cache miss, plugin init, browser assets | So cold/warm load, kiểm tra cache |
| Mọi dashboard đều chậm | Grafana server, network hoặc shared datasource | Đo một dashboard nhẹ và health từng lớp |
| Chỉ Prometheus panels chậm | PromQL/cardinality/Mimir/Prometheus | Scope labels, aggregate, recording rules |
| Chỉ Loki panels chậm | Log volume/parser/selector | Giới hạn range, labels, filter trước parse |
| Chỉ Tempo panels chậm | Search range/TraceQL/backend | Giới hạn service/time/attributes |
| Sau tăng refresh, backend CPU tăng | Query frequency cao | Tăng refresh interval, giảm viewers/panels |
| Resize panel làm Stat thay đổi | Max data points/interval thay đổi | Fixed Max points/Min interval, kiểm tra reducer |
| Grid view khác full view | Panel width và query resolution khác | Cố định resolution khi cần |
| Multi-value variable chậm | Regex rộng, nhiều label values | Giới hạn variable scope/refresh |
| Repeated panels tạo tải lớn | Một query cho mỗi variable value | Giảm options hoặc drill-down |
| Join transformation làm tab treo | Frame/rows lớn, keys không duy nhất | Aggregate trước, chọn join key duy nhất |
| Cache làm số liệu trễ | TTL quá dài | Giảm TTL/tắt cache cho panel realtime |
| Cache không giúp query | Key/time range khác hoặc query tốn khi miss | Đo cache hit và tối ưu query gốc |
| Dashboard refresh chồng lấn | Query chưa xong trước lần refresh tiếp | Tăng interval, kiểm tra concurrency/timeout |
| Plugin panel chỉ chậm ở một browser | Plugin/browser compatibility | So browser, console và plugin version |
| Panel không có data sau tối ưu | Query filter/step quá hẹp hoặc datasource mapping | So query gốc, time range và resolution |

### 16.1. Những dấu hiệu dễ chẩn đoán sai

- Query Inspector duration thấp không chứng minh browser đã render xong.
- Browser CPU cao không chứng minh datasource query nhẹ nếu response rất lớn.
- Tăng Max data points có thể làm biểu đồ đẹp hơn nhưng tăng tải query/payload.
- Giảm Min interval có thể làm mất spike và giảm resolution.
- Cache hit không chứng minh dữ liệu đủ mới.
- Dashboard load nhanh không chứng minh metric semantics đúng.

## 17. Case study: dashboard Checkout chậm sau khi thêm Top Routes

Giả sử đội trực báo dashboard Checkout mất 12 giây mới dùng được sau khi thêm bảng Top Routes và tăng refresh. Đây là dữ liệu giả lập để minh họa.

### 17.1. Baseline

| Panel | Query duration | Rows/series | Browser render |
|---|---:|---:|---:|
| RPS by service | 0,5 s | 20 | 0,2 s |
| Error ratio | 0,6 s | 20 | 0,2 s |
| p95 latency | 0,8 s | 20 | 0,3 s |
| Top Routes | 6,2 s | 18.500 | 2,7 s |
| Logs errors | 1,1 s | 1.800 | 1,0 s |

Dashboard refresh mỗi 5 giây, 8 người xem trong giờ incident. Query Top Routes lấy toàn bộ series theo raw URL, còn Logs panel trả message/stack trace dài.

### 17.2. Điều tra

1. Query Inspector xác nhận Top Routes có duration cao và 18.500 series/rows.
2. Network cho thấy response của panel Top Routes lớn.
3. Browser Performance cho thấy render/interaction tăng mạnh sau khi panel nhận data.
4. Query dùng raw path có ID động, làm cardinality lớn.
5. Logs panel trả nhiều lines không cần thiết cho overview.
6. Refresh 5 giây thấp hơn nhu cầu thực và tạo query load lặp lại.

### 17.3. Thay đổi

- Instrumentation chuẩn hóa route template thay raw URL.
- PromQL aggregate theo service/route và chỉ trả Top 10.
- Dashboard overview dùng summary panels; raw route/logs ở drill-down.
- Logs panel giới hạn time range và chỉ giữ fields cần thiết.
- Refresh đổi từ 5 giây lên 30 giây theo nhu cầu và scrape/ingest interval.
- Min interval/Max data points được chọn theo resolution cần xem.
- Recording rule được cân nhắc cho biểu thức Top Routes dùng lặp ở nhiều dashboard.

### 17.4. Kết quả đo sau thay đổi

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Dashboard tới panel quan trọng | 12,0 s | 4,1 s |
| Query Top Routes | 6,2 s | 0,9 s |
| Rows/series Top Routes | 18.500 | 10 |
| Browser render Top Routes | 2,7 s | 0,3 s |
| Refresh interval | 5 s | 30 s |

Các con số sau tối ưu là **giả lập**. Trong hệ thống thật cần đo lại cùng user, time range, cache state và tải đồng thời.

### 17.5. Kiểm tra không regression

- Top 10 routes vẫn phản ánh route template, không mất nhóm quan trọng.
- Error ratio/latency giữ đúng service/environment scope.
- Drill-down mở được raw logs khi cần.
- Refresh 30 giây đáp ứng mục tiêu phát hiện sự cố.
- Viewer vẫn dùng được dashboard.
- Không có datasource/cache permissions mới bị cấp quá rộng.

**Kết luận:** Dashboard chậm do cả query cardinality/payload, browser rendering và refresh frequency. Chỉ tăng CPU Grafana sẽ không xử lý được nguyên nhân chính.
## 18. Bài thực hành: đo và tối ưu dashboard chậm

### 18.1. Điều kiện lab

Cần Grafana sandbox, một datasource metrics (Prometheus hoặc TestData), dashboard có ít nhất 3 panels và quyền mở Inspect/Explore. Browser Developer Tools được khuyến nghị. Loki/Tempo là tùy chọn. Không cố tình gây tải production hoặc đổi refresh của dashboard dùng trong incident đang diễn ra.

Nếu thiếu backend metrics hoặc quyền DevTools, đánh dấu phần tương ứng **NOT TESTED**.

### 18.2. Phần A — Lập baseline

1. Chọn dashboard test, ghi UID, Grafana version và datasource.
2. Chọn Last 1h và variables cố định.
3. Ghi panel count, query count và refresh interval.
4. Mở dashboard 3 lần trong điều kiện tương đương.
5. Ghi thời gian tới panel quan trọng và toàn dashboard.
6. Mở Inspector của từng panel, ghi duration/rows/series.
7. Mở Network, ghi request count, TTFB và response size.
8. Record Performance để quan sát scripting/render.

### 18.3. Phần B — Tạo tình huống backend query chậm

1. Chọn metric test có nhiều series hoặc dataset được phép.
2. Chạy query rộng không có label filter.
3. So với query có selector service/environment.
4. Aggregate series trước khi trả về.
5. Đo duration và rows sau mỗi thay đổi.
6. Nếu có Prometheus rules, thử recording rule trong sandbox.
7. Ghi rõ query nào đúng semantics hơn, không chỉ nhanh hơn.

### 18.4. Phần C — Tạo tình huống browser render chậm

1. Dùng panel test hiển thị nhiều series/rows.
2. Giữ query duration gần như tương đương nếu có thể.
3. Quan sát browser CPU/memory/render.
4. Giảm series/fields/points.
5. So Time series với Table hoặc Stat phù hợp câu hỏi.
6. Ghi thay đổi render time và tương tác.

### 18.5. Phần D — Thử Query options

1. Ghi Max data points và Min interval hiện tại.
2. Thử fixed Max data points.
3. Thử Min interval bằng scrape interval hoặc lớn hơn.
4. So $__interval và $__rate_interval trong query Prometheus.
5. Kiểm tra spike ngắn có bị mất hay không.
6. So grid view với full panel.
7. Ghi resolution, duration và semantics.

### 18.6. Phần E — Thử transformations

1. Dùng query trả frame có nhiều rows.
2. Thêm Filter/Group by/Join/Reduce trên dashboard test.
3. Mở Inspect Data và so rows trước/sau.
4. Thử aggregate ở datasource thay vì browser transform.
5. Ghi CPU/render và response size.
6. Giữ transformations chỉ khi cần cho presentation/correlation.

### 18.7. Phần F — Thử refresh và caching

1. Ghi số queries trong một chu kỳ refresh.
2. Thử refresh 5s và 30s trên sandbox, theo dõi query rate.
3. Nếu edition/datasource hỗ trợ, bật cache trong môi trường test.
4. Chọn TTL ngắn trước, đo cache hit/miss và freshness.
5. Tắt cache và so backend load.
6. Ghi rõ tính năng cache có được hỗ trợ ở Grafana edition hiện dùng hay không.
7. Không đưa cache TTL dài vào production khi chưa xác minh freshness requirement.

### 18.8. Phần G — Viết kết luận

Kết luận theo mẫu:
- Baseline và điều kiện đo.
- Nút thắt đã xác minh.
- Bằng chứng từ Inspector/Network/Performance.
- Thay đổi thực hiện.
- Query duration/rows/payload/browser render trước và sau.
- Kiểm tra metric semantics, resolution, Viewer và freshness.
- Các phần NOT TESTED.
- Đề xuất tiếp theo và owner.

## 19. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Mô tả được query → backend → network → browser render |
| **AC-02** | Phân biệt datasource latency, Grafana server, network và frontend |
| **AC-03** | Có baseline cùng time range, variables, user và browser |
| **AC-04** | Dùng Panel/Query Inspector đọc duration và rows |
| **AC-05** | Dùng Network waterfall xem TTFB/download/response size |
| **AC-06** | Dùng Performance profile phân biệt scripting/layout/paint |
| **AC-07** | Phân tích panel count, query count và refresh frequency |
| **AC-08** | Giải thích tác động viewers đồng thời |
| **AC-09** | Dùng PromQL selectors và aggregation giảm series |
| **AC-10** | Hiểu Top-K giảm output nhưng không luôn giảm toàn bộ chi phí tính đầu vào |
| **AC-11** | Dùng recording rules cho biểu thức lặp khi phù hợp |
| **AC-12** | Chọn Max data points theo resolution cần thiết |
| **AC-13** | Chọn Min interval theo scrape interval/workload |
| **AC-14** | Phân biệt $__interval và $__rate_interval |
| **AC-15** | Không giảm resolution làm mất spike quan trọng |
| **AC-16** | Tối ưu LogQL bằng scope/filters/time range |
| **AC-17** | Tối ưu TraceQL bằng service/time/attributes |
| **AC-18** | Nhận diện transformation chain và join có thể làm payload/CPU tăng |
| **AC-19** | Biết filter ở browser không giảm response đã tải |
| **AC-20** | Hiểu caching phụ thuộc Grafana edition/datasource và TTL |
| **AC-21** | Cân nhắc freshness trade-off khi bật cache |
| **AC-22** | Tối ưu browser render bằng cách giảm series/rows/fields |
| **AC-23** | Có before/after measurements với điều kiện tương đương |
| **AC-24** | Kiểm tra dashboard không sai metric semantics sau tối ưu |
| **AC-25** | Lab có ghi evidence và đánh dấu NOT TESTED đúng chỗ |

## 20. Checklist trước khi phát hành dashboard

### Đo lường

- [ ] Dashboard/panel UID, time range, variables và refresh được ghi.
- [ ] Query duration/rows/series được kiểm tra.
- [ ] Response size và Network waterfall được kiểm tra.
- [ ] Browser CPU/render/memory được kiểm tra khi cần.
- [ ] So sánh panel riêng với dashboard đầy đủ.
- [ ] Đo peak viewers hoặc workload tương đương.

### Query và dữ liệu

- [ ] PromQL giới hạn labels theo câu hỏi.
- [ ] Aggregation diễn ra trước khi trả quá nhiều series.
- [ ] Không dùng raw IDs/URLs làm labels không cần thiết.
- [ ] Histogram percentile aggregate đúng bucket/labels.
- [ ] Recording rules được cân nhắc cho query lặp.
- [ ] LogQL giới hạn time range, streams và parsing.
- [ ] TraceQL scope theo service/time range.
- [ ] Query không làm sai semantics khi tối ưu.

### Grafana và browser

- [ ] Max data points/Min interval phù hợp resolution.
- [ ] $__interval và $__rate_interval dùng đúng mục đích.
- [ ] Transformations ngắn gọn, không lọc/join dư thừa.
- [ ] Panels và queries trùng lặp được loại bỏ.
- [ ] Refresh interval phù hợp ingest và mục tiêu trực.
- [ ] Variables không truy vấn cardinality quá lớn.
- [ ] Table/Logs/Traces không trả payload quá lớn.
- [ ] Custom plugins đã được kiểm tra nếu có.

### Vận hành

- [ ] Cache chỉ bật nếu edition/datasource hỗ trợ.
- [ ] TTL phù hợp freshness requirement.
- [ ] Dashboard vẫn dùng được với Viewer.
- [ ] Links/Explore/drill-down còn hoạt động.
- [ ] Kết quả trước/sau được ghi lại.
- [ ] Các bước chưa thử được ghi NOT TESTED.

## 21. Câu hỏi tự kiểm tra

1. Một dashboard chậm có thể chậm ở những lớp nào?
2. Query duration khác time-to-render ra sao?
3. Query Inspector Stats giúp phân loại nguyên nhân thế nào?
4. Browser Network waterfall cho biết điều gì?
5. Khi nào TTFB cao gợi ý server/upstream chậm?
6. Khi nào content download cao gợi ý payload/network?
7. Vì sao query nhanh nhưng browser vẫn giật?
8. Nhiều panels có thể tạo query concurrency thế nào?
9. Vì sao refresh 1 giây không luôn tạo dữ liệu mới?
10. Variable queries ảnh hưởng dashboard load thế nào?
11. Vì sao repeated panels có thể làm query count tăng?
12. High-cardinality labels gây hại gì?
13. Khi nào dùng sum by service trước khi trả series?
14. Vì sao topk(10, ...) không bảo đảm backend chỉ xử lý 10 series?
15. Recording rules giảm query cost bằng cách nào?
16. Vì sao histogram percentile phải aggregate buckets đúng cách?
17. Max data points ảnh hưởng payload và resolution ra sao?
18. Min interval khác Max data points thế nào?
19. $__interval và $__rate_interval dùng cho những việc gì?
20. Vì sao giảm resolution có thể làm mất spike?
21. Khi nào Prometheus panel nên dùng drill-down?
22. LogQL stream selector và line filter nên chọn thế nào?
23. Vì sao parse JSON/regex trên toàn bộ log volume có thể tốn kém?
24. TraceQL cần giới hạn những dimensions nào?
25. Vì sao Filter transformation trong Grafana không giảm payload đã fetch?
26. Join nhiều-to-nhiều có thể làm rows phình ra sao?
27. Khi nào nên tính toán ở datasource thay vì browser?
28. Query caching thường giúp loại tải nào?
29. Vì sao cache TTL dài có thể gây stale data?
30. Query cache tích hợp trong Grafana có phải luôn có ở OSS không?
31. Vì sao lần mở đầu có thể chậm hơn lần sau?
32. Khi nào một custom panel plugin là nghi phạm?
33. Làm thế nào phân biệt một panel chậm với toàn dashboard chậm?
34. Một benchmark công bằng cần giữ cố định điều kiện nào?
35. Sau tối ưu, cần kiểm tra metric semantics và freshness ra sao?
36. Vì sao dashboard nhanh hơn nhưng bỏ spike quan trọng vẫn là regression?
37. Khi nào cần tăng Grafana server capacity?
38. Khi nào cần tối ưu Prometheus/Mimir/Loki/Tempo?
39. Bằng chứng nào cho thấy browser render là nút thắt?
40. Viết kết luận performance cần có những dữ liệu gì?

## Ghi nhớ

**Đo trước, tối ưu đúng lớp.** Query Inspector cho biết query duration và lượng dữ liệu; Network waterfall cho biết request/transfer; browser Performance cho biết scripting, layout và render. Chỉ khi đặt các số đo cạnh nhau mới biết dashboard đang bị backend, Grafana, network hay frontend giới hạn.

**Giảm lượng dữ liệu trước khi render** thường là đòn bẩy quan trọng: filter labels, aggregate, Top-K, recording rules, time range, Max data points và Min interval. Với Loki/Tempo, giới hạn streams, fields, time range và kết quả chi tiết. Transformations dùng cho presentation/correlation; không nên dùng browser làm nơi xử lý hàng trăm nghìn rows đã tải.

**Refresh, panels và viewers nhân tải.** Đặt refresh theo ingest interval và nhu cầu trực, bỏ panels trùng, quản lý variables và repeated panels. Query caching có thể giúp trong Grafana edition/datasource hỗ trợ, nhưng TTL phải cân bằng freshness và tải backend.

Sau mỗi tối ưu, xác nhận dashboard vẫn đúng metric semantics, không làm mất spike, không trộn environment, giữ quyền Viewer và links điều tra. **Dashboard nhanh nhưng sai dữ liệu không phải dashboard được tối ưu.**

## Tài liệu tham khảo

- [Grafana Docs — Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/): Dashboard chậm, số series, time range, refresh và network.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): Query options, Max data points, Min interval, transformations và Query inspector.
- [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Tối ưu query, giảm points và group by.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Stats, query request/response, rows và errors.
- [Grafana Docs — Explore inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/): Query Stats, requests, response và trace IDs.
- [Grafana Docs — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): Quản lý dashboard, tránh sprawl và tổ chức điều hướng.
- [Grafana Docs — Data source management and query caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Cache backend, TTL và giới hạn edition.
- [Grafana Docs — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): High-cardinality metrics, selectors, recording rules và query options.
- [Grafana Labs — Dashboard query performance tips](https://grafana.com/blog/grafana-dashboards-tips-for-optimizing-query-performance/): Tối ưu PromQL, cardinality và query cost.
- [Grafana Docs — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Min step, interval variables và Prometheus query behavior.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile và recording-rule expressions.
- [Prometheus Docs — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): Precompute biểu thức và lưu kết quả thành time series.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): Stream selectors, line filters, parsers và metric queries.
- [Grafana Tempo Docs — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): Truy vấn trace theo resource/span attributes.

