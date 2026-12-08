# Đánh giá query caching theo backend và ấn bản hỗ trợ

## 1. Vì sao phải xác định cache nằm ở đâu?

Một dashboard Grafana theo dõi checkout có 20 panels. Mỗi lần mở, Grafana gửi truy vấn tới Prometheus để tính request rate và p95, tới Loki để tìm log lỗi, và tới Tempo để tra cứu traces. Khi nhiều người trực cùng mở dashboard, backend nhận nhiều truy vấn giống nhau. Nhóm vận hành muốn bật caching để giảm độ trễ và tải nguồn dữ liệu.

Sau khi bật cache, dashboard tải nhanh hơn nhưng có hai rủi ro:

- **Dữ liệu không còn đủ mới:** một panel hiển thị kết quả cũ trong khi sự cố đang diễn ra;
- **Bật sai tầng:** Grafana đã có query cache nhưng Prometheus/Loki/Mimir cũng đã cache; chi phí tăng mà hiệu quả không đáng kể.

Một tình huống khác: nhóm dùng Grafana OSS, tìm trong cấu hình không thấy chức năng query caching ở Grafana, rồi kết luận toàn hệ thống không thể cache. Kết luận đó sai vì **backend như Loki, Mimir và Tempo có thể có cache riêng, độc lập với ấn bản Grafana**.

Bài học thuộc chương **Hiệu năng dashboard** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Dashboard Grafana truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trong bối cảnh này, mục tiêu là **đánh giá query caching theo đúng backend và ấn bản hỗ trợ**, chọn tầng cache có lợi, đo hiệu quả và giữ độ tươi dữ liệu trong giới hạn chấp nhận được.

> **Nguyên tắc:** Trước khi bật cache, hãy xác định **ai thực hiện query, cache ở tầng nào, cache lưu loại kết quả gì, key được phân biệt ra sao, TTL bao lâu, ai dùng chung cache và freshness tối đa cho phép**. Caching là một tối ưu hiệu năng; nó không thay thế việc thiết kế query, kiểm soát quyền hoặc giám sát độ tươi.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt browser/editor caching, Grafana query/resource caching, datasource/backend result cache, query frontend cache và storage cache.
2. Xác định chức năng query caching tích hợp Grafana hiện có ở **Grafana Enterprise/Grafana Cloud**, cùng giới hạn của Grafana OSS.
3. Kiểm tra một datasource/plugin có hỗ trợ Grafana query caching hay không trước khi cấu hình.
4. Giải thích cache key, TTL, cache hit/miss, eviction, negative caching và cache invalidation ở mức vận hành.
5. Đánh giá khi nào caching có lợi với time-series queries, non-time-series queries, logs, traces và resource requests.
6. Phân biệt Grafana query cache với cache riêng của Prometheus-compatible backend, Loki, Mimir, Tempo hoặc dịch vụ tương thích.
7. Thiết kế cache TTL theo tốc độ cập nhật, ingestion delay, dashboard refresh và SLO freshness.
8. Nhận diện dữ liệu cũ, cache stampede, cache fragmentation, high cardinality và cache không chia sẻ giữa replicas.
9. Đo hit ratio, latency, backend load, memory, eviction và chất lượng dữ liệu sau khi bật cache.
10. Lập ma trận lựa chọn cache theo edition, backend, workload và chi phí.

## 2. Query caching không chỉ có một tầng

### 2.1. Các tầng cache phổ biến

| Tầng | Lưu cái gì? | Vị trí | Ví dụ |
|---|---|---|---|
| **Browser/UI cache** | Kết quả hoặc metadata phục vụ giao diện/query editor | Trình duyệt người dùng | Cache metadata trong editor, cache trình duyệt |
| **Grafana query cache** | Data frames từ query datasource | Grafana server/cache backend | Grafana Enterprise/Cloud query caching |
| **Grafana resource cache** | Kết quả HTTP resource request của datasource plugin | Grafana server/cache backend | Metadata/list resource của plugin |
| **Datasource/backend result cache** | Kết quả query hoặc phần kết quả đã tính | Query frontend/backend | Mimir query-frontend, Loki results cache |
| **Backend data cache** | Chunk, index, bloom filter, parquet page hoặc object metadata | Thành phần backend/storage | Loki chunks, Tempo cache roles |
| **Hệ thống lưu trữ/OS cache** | Block/page/file/object đã đọc | Storage node hoặc hệ điều hành | Page cache, object-store gateway |

Một query có thể đi qua nhiều tầng. Nếu Grafana query cache hit, backend có thể không nhận query đó. Nếu Grafana miss nhưng Mimir query-frontend hit, Mimir không cần thực thi toàn bộ query ở queriers. Nếu cả hai miss, backend phải đọc các cấu trúc lưu trữ và có thể tiếp tục dùng chunk/index cache.

### 2.2. Sơ đồ đường đi của query

```mermaid
flowchart LR
    A[Browser / Dashboard]
    B[Grafana Query Engine]
    C[Grafana Query Cache]
    D[Datasource Plugin]
    E[Backend Query Frontend]
    F[Backend Result Cache]
    G[Querier / Query Engine]
    H[Chunk / Index / Storage Cache]
    I[Storage]
    A --> B --> C
    C -->|Hit| A
    C -->|Miss| D --> E --> F
    F -->|Hit| A
    F -->|Miss| G --> H --> I
    I --> H --> G --> F --> E --> D --> B --> A
```

Đây là mô hình khái niệm; không phải mọi datasource đều có đầy đủ các tầng, và thứ tự thực tế phụ thuộc kiến trúc. Browser có thể còn cache riêng cho metadata hoặc plugin resources.

### 2.3. Phân biệt query cache và resource cache

Trong Grafana, **query** là yêu cầu lấy data frames có cấu trúc để visualization hoặc transformation xử lý. **Resource request** là yêu cầu HTTP của plugin để lấy thông tin/tài nguyên, ví dụ danh sách database hoặc metadata.

Resource caching có thể giảm thời gian mở dropdown, tìm labels hoặc metadata mà không trực tiếp cache kết quả time series panel. Vì vậy:

- Panel load chậm chưa chắc do resource metadata;
- Dropdown variable chậm chưa chắc do PromQL range query;
- Bật query cache không nhất thiết cải thiện mọi resource request;
- Cần đo riêng từng loại request.

## 3. Khả năng theo ấn bản Grafana

### 3.1. Ma trận hỗ trợ tổng quan

| Nền tảng/ấn bản | Grafana-side query/resource caching | Cache ở backend |
|---|---|---|
| **Grafana OSS** | Chức năng query/resource caching tích hợp được tài liệu Grafana đánh dấu là **không khả dụng** | Có thể dùng cache của Loki, Mimir, Tempo, Thanos hoặc backend khác |
| **Grafana Enterprise** | **Có**; bật ở cấu hình toàn cục và cấu hình theo datasource | Có thể đồng thời dùng backend cache |
| **Grafana Cloud** | **Có**; khả năng và thao tác cấu hình phụ thuộc môi trường managed | Backend dịch vụ Cloud có các cache riêng |
| **Grafana với plugin datasource** | Phụ thuộc plugin; query caching tích hợp hỗ trợ built-in datasource và backend plugin tương thích | Plugin/backend có thể tự cung cấp caching |

**Phân biệt quan trọng:** Việc Grafana OSS không có Grafana-side query/resource cache không có nghĩa OSS không dùng caching. Loki, Mimir và Tempo là các backend mã nguồn mở có khả năng cấu hình cache riêng. Ngược lại, có Grafana Enterprise/Cloud cũng **không tự động bật query cache cho mọi datasource**.

### 3.2. Query caching tích hợp của Grafana cần điều kiện gì?

Theo tài liệu Grafana hiện hành:

- Query/resource caching có trong **Grafana Enterprise và Grafana Cloud**;
- Có thể bật tính năng ở cấu hình Grafana toàn cục;
- Cache cần được bật riêng cho datasource tương ứng; mặc định datasource queries **không tự được cache**;
- Hỗ trợ built-in data sources và backend datasource plugins mở rộng `DataSourceWithBackend` trong `@grafana/runtime`;
- Nếu không thấy Cache tab ở datasource settings khi feature đã được bật, datasource đó không hỗ trợ tính năng này trong cấu hình hiện tại;
- Logs Insights của CloudWatch datasource là ví dụ ngoại lệ không hỗ trợ query caching do cách request logs.

Các chi tiết menu, tên cấu hình và khả năng plugin có thể thay đổi theo phiên bản/edition. Trước khi thiết kế, kiểm tra **Grafana version, license/Cloud plan, datasource plugin version và trang Cache của datasource thật**.

### 3.3. Cấu hình toàn cục không tự bật cache cho mọi datasource

Grafana Enterprise có phần cấu hình `[caching]`. Bật tính năng toàn cục chỉ cho phép sử dụng cache; datasource vẫn phải được bật riêng. Cấu hình toàn cục còn xác định cache backend, TTL mặc định, giới hạn TTL tối đa, kích thước giá trị và timeout tùy phiên bản.

Các cache backend được Grafana tài liệu hóa gồm:

- **In-memory:** đơn giản, nhưng tăng memory footprint của Grafana và không tự chia sẻ cache giữa nhiều Grafana replicas;
- **Redis:** cache dùng chung phù hợp khi cần external backend;
- **Memcached:** cache dùng chung, thường dùng cho workload query caching.

Trong môi trường production, tài liệu Grafana khuyến nghị Redis hoặc Memcached thay vì cache in-memory để tránh tăng bộ nhớ Grafana và hạn chế cache chỉ nằm trong một process.

### 3.4. Hãy kiểm tra bằng UI/runtime thay vì đoán từ tên edition

Quy trình kiểm tra:

1. Xác nhận Grafana edition/version/Cloud stack.
2. Xác nhận query caching feature được bật toàn cục (nếu self-managed Enterprise).
3. Mở Connections → Data sources (tên menu có thể thay đổi).
4. Chọn datasource cần đánh giá.
5. Kiểm tra có tab/section Cache và trạng thái Enable hay không.
6. Xác nhận plugin có hỗ trợ query caching.
7. Kiểm tra TTL và cache backend được cấu hình.
8. Thực hiện một query lặp trong điều kiện kiểm thử và quan sát hit/miss/latency.

Không cấp quyền Admin hoặc thay đổi cấu hình production chỉ để kiểm tra có tab Cache. Nếu không có quyền, nhờ quản trị viên cung cấp evidence cấu hình đã được phê duyệt.

### 3.5. Browser caching không đồng nghĩa Enterprise query caching

Một số datasource/plugin có tùy chọn browser cache hoặc cache metadata/query editor riêng. Ví dụ Prometheus datasource có các thiết lập liên quan **Cache level** cho editor queries và **Incremental querying (beta)** trong các phiên bản hỗ trợ. Đây là tính năng theo datasource/version và không được gọi chung là Grafana server-side query cache.

Khi đánh giá, ghi rõ:

- Cache nằm trong browser hay Grafana server?
- Có chia sẻ giữa nhiều người dùng không?
- Có áp dụng cho panel queries hay chỉ editor/metadata?
- Có phải tính năng beta và có giới hạn version không?
- Có cache các điểm cũ rồi chỉ tải thêm phần mới hay cache nguyên kết quả?

## 4. Cache key, TTL và cơ hội cache hit

### 4.1. Cache key quyết định query nào dùng lại được kết quả

Tài liệu Grafana mô tả cache key query gồm ba thành phần:

1. **Datasource instance**;
2. **Query**;
3. **Time range**.

Do đó, hai request trông giống nhau nhưng datasource khác, query khác hoặc time range khác có thể không chia sẻ cùng cache entry. Những chi tiết bổ sung có thể phụ thuộc plugin và backend; không tự giả định mọi biến/header/tenant được xử lý giống nhau.

### 4.2. Time-series queries

Đối với time-series query, Grafana sử dụng **panel interval** để làm tròn time range về khoảng cache gần đó, tăng khả năng request lặp dùng chung kết quả. Interval liên quan tới:

\[
\text{Panel interval} \approx
\frac{\text{Dashboard time range}}{\text{Max data points}}
\]

Ví dụ:

- Dashboard range: Last 7 days;
- Max data points: 1000;
- Interval xấp xỉ 7d/1000 ≈ 10 phút.

Trong ví dụ này, Grafana có thể phục vụ cache cho panel tới khoảng 10 phút trước khi cần lấy dữ liệu mới theo cách làm tròn interval. Một panel rộng hoặc Max data points cao có interval nhỏ hơn, do đó có thể lấy dữ liệu mới thường xuyên hơn.

**Hệ quả:** Dashboard range dài và panel ít điểm có thể hit cache tốt hơn, nhưng cũng có thể chấp nhận độ phân giải thấp hơn và dữ liệu không cập nhật ở mức vài giây.

### 4.3. Non-time-series queries

Với truy vấn bảng hoặc SQL không phụ thuộc panel width/time range:

- Interval rounding ít có tác dụng;
- Grafana chỉ dùng lại cache khi query và time range tạo ra cache key giống nhau trong TTL;
- Cache không tự lấy một phần kết quả cũ để ghép vào range mới rộng hơn.

Ví dụ:

| Request | Khả năng reuse |
|---|---|
| Query Q, từ `t0` đến `t1` | Có thể cache |
| Query Q, cùng `t0` đến `t1` trong TTL | Có thể hit |
| Query Q, từ `t0` đến `t2` | Cần query mới cho toàn khoảng |
| Query Q2, cùng time range | Cache key khác nếu query khác |

### 4.4. TTL là giới hạn lưu, không phải bảo đảm độ mới

**TTL (Time To Live)** là thời gian cache entry tồn tại trước khi hết hạn hoặc cần refresh. TTL cần được so với:

- Tốc độ dữ liệu được scrape/ingest;
- Độ trễ ingest và backfill;
- Mức thay đổi của dữ liệu;
- SLO freshness của dashboard;
- Mục đích query: realtime, troubleshooting hay báo cáo;
- Time range và interval của panel.

Một cache TTL 5 phút có thể phù hợp cho dashboard capacity 30 ngày, nhưng không phù hợp với panel đang quyết định phản ứng incident theo giây. TTL ngắn hơn không tự bảo đảm query trả data mới nếu backend còn một cache tầng khác hoặc ingest chậm.

### 4.5. TTL nhiều tầng cần được đánh giá cùng nhau

Giả sử:

- Grafana query cache TTL = 60 giây;
- Mimir results cache TTL = 10 phút;
- Backend ingest delay = 2 phút.

Việc xóa hoặc hết hạn Grafana cache **không tự bảo đảm** Mimir có dữ liệu mới; Mimir có thể trả kết quả đã cache. Ngược lại, backend cache miss nhưng Grafana hit thì Grafana không gửi query xuống backend. Cần xem toàn bộ đường đi và freshness thực tế.

### 4.6. Đừng dùng TTL như một con số cố định cho cả dashboard

Một dashboard có thể chứa:

| Panel | Mức cập nhật | TTL gợi ý để thử nghiệm |
|---|---|---|
| Incident error rate | Rất nhạy thời gian | Ngắn hoặc không cache nếu freshness không đảm bảo |
| Capacity 30 ngày | Xu hướng dài hạn | Có thể dài hơn |
| Deployment history | Dữ liệu ít thay đổi | Có thể cache lâu |
| Variable label values | Thay đổi theo deploy | Theo tốc độ thay đổi labels |
| Logs recent 5 minutes | Dữ liệu đến liên tục | Cần kiểm tra ingestion delay và result cache |
| Trace search | Search theo workload | Đánh giá backend/frontend cache riêng |

Các giá trị thực phải được chọn qua đo lường và policy, không lấy một TTL ví dụ làm mặc định.

## 5. Đánh giá theo backend: Prometheus và Prometheus-compatible

### 5.1. Phân biệt Grafana cache với cache của Prometheus datasource

Grafana documentation ghi nhận một số datasource, trong đó có **Prometheus**, tự cache query; vì vậy Grafana query caching không nhất thiết cải thiện đáng kể truy vấn Prometheus. Resource caching vẫn có thể có ích với các request metadata.

Ngoài ra, các phiên bản Prometheus datasource có thể có:

- **Cache level** cho browser/editor queries;
- **Incremental querying (beta)**: tái sử dụng phần kết quả đã có và chỉ tải thêm dữ liệu mới theo cơ chế của datasource; cấu hình overlap window để bù ingestion delay (tài liệu hiện hành nêu mặc định 10 phút);
- Các tùy chọn recording rules, min step, query timeout và max data points.

Đây là các cơ chế khác nhau. Không gộp tất cả thành “Prometheus backend query cache”.

`Cache level` ở đây là browser caching cho **editor queries**, không phải cache kết quả panel ở Grafana server. `Incremental querying` là tính năng beta riêng của Prometheus datasource: nó giữ kết quả query và chỉ yêu cầu phần dữ liệu mới, có thể dùng overlap window để đọc lại một đoạn nhằm bù dữ liệu đến trễ. Phải kiểm tra phiên bản, trạng thái beta và ảnh hưởng khi ingest chậm trước khi bật.

### 5.2. Đánh giá từng lớp cho Prometheus

| Lớp | Câu hỏi | Hướng kiểm tra |
|---|---|---|
| Grafana query cache | Edition và datasource có hỗ trợ? | Enterprise/Cloud + Cache tab |
| Prometheus datasource/editor | Có browser cache level hay incremental query? | Kiểm tra phiên bản/plugin và beta status |
| Prometheus-compatible backend | Có query frontend/cache không? | Xác định thực là Prometheus, Mimir, Thanos, Cortex hay dịch vụ managed |
| Recording rules | Có thể tính trước biểu thức lặp? | Đo query gốc và series đã pre-aggregate |
| TSDB/storage | Bottleneck nằm ở index/chunks/IO? | Đo query latency và tài nguyên backend |

### 5.3. Recording rules không phải query cache

Recording rule tính trước một biểu thức PromQL và lưu kết quả thành series mới theo lịch đánh giá. Nó khác cache:

- **Cache:** giữ kết quả query để tái sử dụng trong một khoảng thời gian;
- **Recording rule:** tạo một metric đã tính trước, có tên/label và chu kỳ cập nhật;
- Recording rule có thể giảm độ phức tạp của dashboard query lâu dài;
- Nhưng cần quản lý tên series, labels, freshness và version logic.

Ví dụ metric đã được ghi:

```promql
service:http_requests:rate5m
```

Dashboard có thể query series này thay vì tính lại biểu thức phức tạp cho từng viewer, nếu recording rule thực sự được định nghĩa và cập nhật. Không giả định metric tồn tại chỉ vì panel tham chiếu nó.

### 5.4. Mimir query-frontend

Grafana Mimir có **query-frontend** nhận Prometheus-compatible API, có thể:

- Chia query range dài thành nhiều query nhỏ;
- Chia/shard công việc;
- Đưa query vào query-scheduler và queriers;
- Cache kết quả query, thường dựa trên Memcached;
- Trả lại kết quả cache hoặc thực thi các partial queries còn thiếu.

Cache Mimir là **backend cache**, không phụ thuộc Grafana Enterprise. Có thể sử dụng với Grafana OSS nếu kiến trúc Mimir được triển khai và cấu hình đúng.

### 5.5. Step alignment và PromQL conformance

Mimir có tùy chọn căn chỉnh step để cải thiện cacheability của query. Tài liệu Mimir lưu ý việc align step có thể làm tăng hiệu năng nhưng **vi phạm PromQL conformance** trong một số tình huống. Không bật chỉ để hit ratio tăng; cần hiểu tác động tới kết quả và độ chính xác thời gian.

### 5.6. Backfill và kết quả cũ

Khi dữ liệu lịch sử được backfill hoặc block mới được upload, query cache backend có thể chứa kết quả được tính trước khi dữ liệu mới xuất hiện. Mimir có các thiết lập cache freshness/TTL và phương án flush results cache theo trường hợp.

Khi có backfill:

1. Ghi time range và tenant bị ảnh hưởng;
2. Xác định cache result của Mimir có chứa range đó không;
3. Đánh giá TTL/freshness hoặc flush theo quy trình backend;
4. So kết quả trước/sau bằng query đã kiểm chứng;
5. Ghi ảnh hưởng đến dashboard và báo cáo đã xuất.

### 5.7. Thanos/Cortex và dịch vụ tương thích

Không suy rằng mọi backend Prometheus-compatible có cùng cache implementation. Thanos, Cortex, managed Prometheus hoặc proxy/gateway có thể có query frontend, result cache, partial-response behavior và cache invalidation khác nhau. Hãy xác định **backend cụ thể và phiên bản** trước khi chọn cách cấu hình Grafana-side caching.

## 6. Đánh giá theo backend: Loki

### 6.1. Loki có nhiều cache phục vụ các mục đích khác nhau

Loki hỗ trợ cache cho:

- **Query results:** lưu kết quả query để tái sử dụng;
- **Chunks:** lưu các chunk đã đọc để giảm truy cập storage;
- **Index/metadata lookups:** tùy định dạng index và cấu hình;
- Các loại query/resource khác như labels, series, volume, index stats theo phiên bản/cấu hình.

Vì Loki có query/result cache riêng, Grafana query caching có thể không tạo thêm nhiều lợi ích cho LogQL query. Đánh giá kết quả cache ở Loki trước, đồng thời xem Grafana resource cache nếu có metadata calls lặp.

### 6.2. Result cache và chunk cache khác nhau

| Cache | Lưu gì? | Được dùng ở đâu? | Mục tiêu |
|---|---|---|---|
| **Results cache** | Kết quả query/log/metric | Query frontend | Tránh thực thi lại query tương tự |
| **Chunks cache** | Chunk data theo chunk reference | Querier | Tránh đọc lại từ object storage |
| **Index/lookup cache** | Kết quả lookup metadata/index tùy index format | Read path | Giảm công việc tìm kiếm |
| **Embedded cache** | Entry trong memory process | Instance đơn lẻ | Đơn giản cho single-binary/small deployment |
| **External cache** | Entry chia sẻ qua Memcached/Redis | Nhiều replicas | Dùng chung cache giữa các component |

### 6.3. Cache backend của Loki

Tài liệu Loki hiện hành mô tả các lựa chọn:

- **Memcached:** phù hợp deployment nhiều replicas vì cache được chia sẻ giữa instances;
- **Redis:** được hỗ trợ như một backend thay thế;
- **Embedded/in-process:** lưu trong bộ nhớ tiến trình, hữu ích cho single-binary hoặc triển khai nhỏ nhưng không chia sẻ giữa replicas.

Trong Helm chart Loki, Memcached có thể được triển khai và bật cho chunks/results cache theo cấu hình chart. Không suy cấu hình chart hiện tại từ một snippet cũ; kiểm tra chart version và generated config.

Tài liệu Loki hiện hành mô tả Memcached được đưa vào Helm chart và bật mặc định cho `chunksCache` và `resultsCache`. Nếu không cấu hình Memcached hoặc Redis cho hai loại cache này, Loki có thể tự dùng embedded cache trong process. Cơ chế fallback đó **không tự áp dụng** cho index queries cache hoặc write dedupe cache; các cache này cần cấu hình riêng.

### 6.4. Negative caching

Loki results cache có hỗ trợ **negative caching** cho log queries, tức kết quả rỗng cũng có thể được cache. Điều này có ích khi truy vấn lặp cùng một khoảng không có logs, nhưng cần xem xét:

- Log mới có thể đến trễ sau lần query rỗng;
- TTL và ingestion delay phải phù hợp;
- Dashboard incident có thể cần nhìn dữ liệu mới ngay;
- Khi cần xác minh, dùng query mới/cửa sổ phù hợp và kiểm tra cache policy.

### 6.5. Query types có cache riêng

Loki có các cache cấu hình riêng theo query type, chẳng hạn:

| Query type | Ý nghĩa |
|---|---|
| Metric/log range queries | Kết quả query logs/metrics |
| Index-stats | Thống kê index |
| Volume | Thông tin volume |
| Instant metric | Truy vấn metric tức thời |
| Series | Danh sách series |
| Label | Tên/giá trị labels |

Tên cờ/cấu trúc YAML có thể đổi theo phiên bản Loki. Cần kiểm tra configuration reference của đúng bản đang chạy.

### 6.6. TSDB index và cache cũ

Loki docs lưu ý index lookup cache kiểu cũ gắn với BoltDB index; khi chuyển sang TSDB index, cache in-memory lookup kiểu đó có thể không còn phù hợp/không còn cần như trước. Vì vậy không copy nguyên cấu hình cache của cluster cũ sang cluster đã đổi index format.

### 6.7. Đo hiệu quả Loki

Theo dõi riêng:

- Query frontend latency và request rate;
- Results cache hit/miss và kích thước;
- Chunk cache hit/miss, eviction và memory;
- Storage/object-store request volume;
- Thời gian tìm logs và số lượng bytes đọc;
- Ingestion delay và negative-cache freshness;
- Lỗi Memcached/Redis, connection limits và saturation.

Một results cache hit ratio cao nhưng chunks cache miss lớn vẫn có thể tạo tải backend đáng kể cho những query khác.

## 7. Đánh giá theo backend: Tempo

### 7.1. Cache của Tempo tập trung vào dữ liệu tra cứu trace

Tempo hỗ trợ external cache để cải thiện query performance. Tài liệu hiện hành nêu **Memcached** và **Redis (experimental)**. Các cache roles bao gồm:

| Role | Dữ liệu được cache | Tác dụng |
|---|---|---|
| `bloom` | Bloom filters dùng tìm trace ID | Thu hẹp block cần đọc |
| `trace-id-index` | Chỉ mục trace ID | Định vị trace trong blocks |
| `parquet-footer` | Metadata footer của Parquet | Hỗ trợ search và trace-by-ID |
| `parquet-column-idx` | Column index sections | Giảm đọc dữ liệu không cần |
| `parquet-offset-idx` | Offset index sections | Tìm vị trí dữ liệu |
| `parquet-page` | Parquet data pages | Cache phần lớn parquet reads |
| `frontend-search` | Kết quả job search của query frontend | Giảm công việc search lặp |

Các roles này **không đồng nhất với một cache kết quả TraceQL toàn phần ở Grafana**. Chúng giúp Tempo tái sử dụng các cấu trúc và phần dữ liệu phục vụ search/trace retrieval.

### 7.2. Chia cache theo vai trò và working set

Có thể gán nhiều roles cho một cache instance hoặc tách các roles có dung lượng lớn, ví dụ `parquet-page`, sang pool riêng. Kích thước cần dựa vào:

- Working set bloom filters/index;
- Kích thước item theo từng role;
- Hit ratio/eviction;
- Số queriers và mức concurrency;
- Network latency tới cache backend;
- Memory budget và connection limits.

Không tăng query concurrency trước khi xử lý cache pool đang thiếu dung lượng hoặc từ chối kết nối.

### 7.2.1. Connection limit của Memcached

Khi số Tempo instances tăng, số client connections tới Memcached cũng tăng. Tài liệu Tempo nêu Memcached mặc định có connection limit 1024; khi vượt ngưỡng, kết nối mới có thể bị từ chối trong khi kết nối đang mở vẫn hoạt động. Kiểm tra:

- `tempo_memcache_request_duration_seconds_count` theo `status_code`;
- `memcached_current_connections` nếu có memcached exporter;
- Logs Memcached về connection/file descriptor limit;
- Số clients, `max_idle_conns` và cấu hình connection pool của từng component.

Ví dụ theo dõi lỗi request tới Memcached:

```promql
sum by (status_code) (
  rate(tempo_memcache_request_duration_seconds_count[5m])
)
```

Không tăng concurrency trước khi xác nhận cache service đủ connections và capacity.

### 7.3. Chỉ số quan sát cache Tempo

Tempo cung cấp các metric theo role/outcome:

- `tempodb_cache_requests_total{role,outcome}`: số cache lookups;
- `tempodb_cache_request_bytes_total{role,outcome}`: bytes trả về khi hit hoặc bytes cần đọc từ backend khi miss;
- `tempodb_cache_store_size_bytes`: histogram kích thước item được lưu theo role; các bucket có hậu tố `_bucket`.

Hit ratio theo số request:

```promql
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page"
  }[5m])
)
```

Đây là **tỷ lệ hit theo request** của role `parquet-page`, không phải hit ratio của toàn bộ Tempo. Nên xem thêm byte hit/miss vì một số ít misses rất lớn có thể chiếm phần lớn chi phí đọc.

Để xem kích thước item P95 theo role:

```promql
histogram_quantile(
  0.95,
  sum by (role, le) (
    rate(tempodb_cache_store_size_bytes_bucket[5m])
  )
)
```

Kích thước item giúp điều chỉnh Memcached slab classes hoặc quyết định tách role có item lớn sang cache pool riêng. Nếu cache không lưu được item thường xuyên vì giới hạn kích thước, tăng concurrency sẽ không giải quyết gốc vấn đề.

### 7.4. Redis experimental

Tài liệu Tempo hiện hành ghi Redis là lựa chọn **experimental** trong cache backend. Không đưa Redis vào production chỉ vì Grafana query cache cũng hỗ trợ Redis. Hai tính năng có owner, compatibility, configuration và support status khác nhau. Xác nhận trạng thái hỗ trợ ở phiên bản Tempo mục tiêu trước khi triển khai.

## 8. So sánh các backend và tầng cache

### 8.1. Ma trận lựa chọn

| Backend | Cache chính có thể xem xét | Cần chú ý | Grafana edition phụ thuộc? |
|---|---|---|---|
| **Prometheus** | Datasource/editor-specific caching, incremental querying (beta) và recording rules tùy phiên bản | Kiểm tra cache layer hiện có; Grafana docs lưu ý Prometheus đã cache query | Datasource option phụ thuộc version; Grafana query cache tích hợp cần Enterprise/Cloud |
| **Mimir** | Query-frontend results cache, thường dùng Memcached | Step alignment, partial results, backfill/freshness | Không; backend cache độc lập |
| **Loki** | Results cache, chunks cache, index/metadata cache | Negative cache, index format, multi-replica cache sharing | Không; backend cache độc lập |
| **Tempo** | Bloom/index/Parquet/frontend-search caches | Cache role, working set, item size, Redis experimental | Không; backend cache độc lập |
| **Thanos/Cortex/managed Prometheus-compatible** | Tùy query frontend và deployment | Không suy từ API compatibility | Tùy backend; Grafana query cache vẫn cần Enterprise/Cloud |
| **Datasource plugin khác** | Grafana query/resource cache nếu tương thích, hoặc cache riêng của plugin/backend | Kiểm tra Cache tab và plugin contract | Grafana query cache cần Enterprise/Cloud |

### 8.2. Không phải cứ có nhiều tầng là tốt hơn

Nhiều tầng cache có thể:

- Giảm query load khi request lặp;
- Nhưng tăng độ trễ dữ liệu khi mỗi tầng có TTL riêng;
- Làm khó chẩn đoán vì phải xác định tầng trả kết quả cũ;
- Tăng chi phí vận hành Redis/Memcached và observability;
- Tạo cache fragmentation nếu key thay đổi theo range/step/variables;
- Gây eviction hoặc cache stampede khi cache miss đồng loạt.

Chọn **ít tầng phù hợp với bottleneck đã đo**, thay vì bật tất cả cache cùng lúc.

## 9. Khi nào Grafana-side caching có lợi?

### 9.1. Workload có tính lặp

Grafana query cache có thể hữu ích khi:

- Dashboard phổ biến được nhiều người mở;
- Nhiều người chạy query giống nhau trên cùng datasource;
- Query time-series có range/interval gần nhau;
- Backend chậm hoặc bị giới hạn API/rate;
- Data source plugin hỗ trợ cache;
- Dữ liệu không cần cập nhật ở mỗi lần refresh.

### 9.2. Workload ít có cơ hội hit

Ít có lợi khi:

- Mỗi người truy vấn một query khác nhau;
- Variables tạo cardinality rất lớn;
- Time range/step liên tục thay đổi;
- Query non-time-series với range khác nhau;
- Backend đã có cache hiệu quả;
- Query trả dữ liệu nhỏ và chạy rất nhanh;
- TTL ngắn hơn thời gian giữa các lần query;
- Query cần freshness gần realtime.

### 9.3. Tác động của panel width và Max data points

Panel width ảnh hưởng Max data points, từ đó ảnh hưởng interval và khả năng cache hit của time-series query. Hai người dùng mở cùng dashboard nhưng viewport/panel widths khác nhau có thể có interval khác nhau. Do đó không giả định cùng query string luôn tạo hit.

Nếu tăng Max data points:

- Có thể yêu cầu dữ liệu mới thường xuyên hơn;
- Có thể tăng số điểm và response size;
- Có thể tăng tải backend;
- Có thể giảm cache reuse tùy workload.

Chọn theo độ phân giải cần thiết, không tăng vô hạn để ép cache luôn fresh.

### 9.4. Refresh interval và TTL không giống nhau

| Thiết lập | Điều khiển |
|---|---|
| Dashboard refresh | Khi Grafana chạy query lại |
| Query cache TTL | Kết quả có thể được giữ bao lâu |
| Panel interval | Độ phân giải/thời điểm làm tròn time range |
| Scrape interval | Prometheus lấy mẫu cách bao lâu |
| Ingestion delay | Dữ liệu mới đến backend trễ bao lâu |
| Backend cache TTL | Kết quả/chunk/index ở backend còn cache bao lâu |

Refresh mỗi 5 giây **không bảo đảm** data source được gọi lại mỗi 5 giây nếu cache vẫn có hiệu lực. Ngược lại, cache hết TTL nhưng refresh chưa đến thì panel chưa chắc chạy query mới ngay.

## 10. Chọn TTL theo freshness budget

### 10.1. Xác định freshness budget trước

Freshness budget là mức dữ liệu cũ tối đa có thể chấp nhận cho một quyết định. Ví dụ:

| Loại panel | Mục đích | Freshness budget minh họa |
|---|---|---|
| Error rate trong incident | Phát hiện sự cố đang diễn ra | Vài giây đến vài chục giây tùy hệ thống |
| p95 trong ca trực | Theo dõi xu hướng latency | Theo SLO/ingestion delay thực |
| Capacity 30 ngày | Lập kế hoạch tài nguyên | Có thể vài phút |
| Release/deployment history | Hiển thị sự kiện đã ghi | Có thể dài hơn nếu nguồn cập nhật chậm |
| Báo cáo tháng | Phân tích xu hướng | Dựa trên chu kỳ cập nhật dữ liệu |

Các mốc trên là ví dụ để thảo luận, không phải SLA chung.

### 10.2. TTL phải nằm trong ngân sách độ cũ

Một cách lập kế hoạch đơn giản:

\[
\text{Độ cũ quan sát tối đa}
\approx
\text{Ingestion delay}
+
\text{Tổng thời gian cache có thể giữ kết quả cũ}
+
\text{Độ trễ refresh/render}
\]

Đây là **ước lượng bảo thủ**, không phải công thức chính xác cho mọi backend. Một số cache có partial results, time-range rounding, stale-while-revalidate hoặc dữ liệu đến theo block; cần đo thực tế.

Nếu freshness budget là 60 giây nhưng ingestion delay đã thường xuyên 40 giây, tổng TTL của các tầng chỉ còn rất ít dư địa. Không đặt TTL 60 giây ở cả Grafana lẫn backend rồi kết luận “fresh trong một phút”.

### 10.3. Ví dụ chọn cache cho ba panel

Giả sử dashboard Checkout:

1. Error rate 5 phút dùng trong incident: ưu tiên freshness, không bật Grafana cache nếu nó làm vượt budget; xem backend cache và query range.
2. Capacity 30 ngày: có thể dùng cache dài hơn nếu query lặp nhiều và số liệu không thay đổi quá nhanh.
3. Release list: nếu datasource là API metadata, resource caching hoặc TTL riêng có thể có lợi.

Mỗi panel có thể cần TTL khác nhau. Đừng ép một datasource TTL dài cho cả dashboard nếu panel cùng datasource có freshness khác nhau; dùng panel-level override nếu feature/plugin hỗ trợ.

## 11. Cache hit ratio và cách đo hiệu quả

### 11.1. Công thức cơ bản

\[
\text{Hit ratio} =
\frac{\text{Cache hits}}
{\text{Cache hits}+\text{Cache misses}}
\]

\[
\text{Miss ratio}=1-\text{Hit ratio}
\]

Ví dụ 800 hits và 200 misses trong cùng cửa sổ:

\[
\text{Hit ratio}=\frac{800}{800+200}=80\%
\]

Không gộp hit/miss của các cache roles hoặc các backend khác nhau nếu mục tiêu đo không tương đồng.

### 11.2. Hit ratio cao chưa chắc là hiệu năng tốt

Một cache có hit ratio 95% nhưng chỉ cache những query nhỏ, trong khi 5% misses là query cực lớn chiếm 90% CPU, vẫn có thể là bottleneck. Cần đo thêm:

- Hit/miss theo **request count**;
- Hit/miss theo **bytes**;
- Latency p50/p95/p99;
- Query duration ở backend;
- Backend request rate và CPU/memory;
- Cache memory usage/evictions;
- Cache connection errors/timeouts;
- Data freshness và số lần trả kết quả cũ.

### 11.3. Trước/sau phải cùng workload

Để đánh giá cache:

1. Chọn tập dashboards/queries đại diện;
2. Đo cold-cache lần đầu;
3. Đo warm-cache các lần lặp;
4. Giữ nguyên time range, variables, datasource và user load;
5. Đo response time và backend load;
6. Kiểm tra freshness;
7. Thử query range khác để đo cache fragmentation;
8. Tính chi phí cache backend và vận hành.

Không so một buổi ít người xem với giờ cao điểm rồi kết luận cache giúp tăng hiệu năng.

### 11.4. Tỷ lệ hit theo bytes

Với backend cache có metrics bytes:

\[
\text{Byte hit ratio} =
\frac{\text{Bytes served from cache}}
{\text{Bytes served from cache}+\text{Bytes fetched on miss}}
\]

Một query có nhiều request hits nhỏ có thể không giảm nhiều storage IO. Với Tempo, nên xem cả `tempodb_cache_request_bytes_total` bên cạnh `tempodb_cache_requests_total` theo role.

### 11.5. Đo cache latency riêng

Cache backend quá chậm hoặc bão hòa có thể làm request chậm hơn so với query trực tiếp. Theo dõi:

- Thời gian đọc cache;
- Thời gian ghi cache;
- Timeout và retry;
- Kết nối active/connection limit;
- Eviction rate;
- Network RTT;
- Cache backend CPU/memory/disk.

Nếu cache read latency gần bằng hoặc cao hơn query backend, cần xem lại kiến trúc hoặc kích thước/loại cache.

## 12. Cache stampede, fragmentation và eviction

### 12.1. Cache stampede

Cache stampede xảy ra khi một key hết hạn hoặc bị xóa, nhiều requests đồng thời cùng truy vấn backend. Điều này có thể làm backend tăng tải đột ngột đúng lúc cache miss.

Biện pháp có thể cân nhắc tùy backend:

- Request coalescing/single-flight nếu được hỗ trợ;
- TTL jitter hoặc phân tán thời điểm hết hạn;
- Pre-warming có kiểm soát cho query phổ biến;
- Giới hạn concurrency/rate;
- Scale backend query frontend/queriers;
- Tránh clear cache toàn hệ thống trong giờ cao điểm.

### 12.2. Cache fragmentation

Cache fragmentation xảy ra khi những query gần giống nhau không dùng chung key vì khác:

- Datasource instance/UID;
- Query text hoặc label selector;
- Time range;
- Step/interval;
- Variables;
- Các tham số datasource/plugin.

Ví dụ cùng một dashboard nhưng mỗi người chọn service khác nhau sẽ tạo nhiều query keys. Điều đó có thể cần thiết để phân tách dữ liệu; không được xóa label filter chỉ để tăng hit ratio nếu làm sai phạm vi dữ liệu.

### 12.3. Eviction và working set

Cache có dung lượng hữu hạn. Khi working set lớn:

- Entry cũ/ít dùng bị đẩy ra;
- Hit ratio giảm;
- Miss tăng;
- Cache write/read contention tăng;
- Một vài roles lớn có thể chiếm phần lớn memory.

Đối với Tempo, nếu bloom/index working set vượt dung lượng cache, eviction tăng và hit ratio giảm. Với Loki, chunk cache thường cần tăng theo nhu cầu volume; results cache có kích thước nhỏ hơn nhưng có thể tiếp tục hữu ích.

### 12.4. Embedded cache trong nhiều replicas

Cache embedded/in-process ở Loki chỉ nằm trong memory từng process. Với nhiều querier replicas:

- Replica A có thể hit;
- Replica B có thể miss cùng query;
- Cache entries không tự chia sẻ;
- Mỗi process dùng memory riêng.

Đối với multi-replica production, cân nhắc external shared cache như Memcached/Redis theo backend support. Không đánh giá hit ratio của một pod riêng rồi suy ra toàn cluster.

### 12.5. Cache clear là một hành động có phạm vi

Clear cache có thể tác động tới nhiều datasource hoặc cache roles nếu dùng chung Memcached/Redis instance. Trước khi clear:

1. Xác định cache backend và instance;
2. Xác định những datasource/tenants/services dùng chung;
3. Ước lượng tải khi mọi query trở thành miss;
4. Thực hiện trong cửa sổ phù hợp nếu phạm vi rộng;
5. Theo dõi backend sau clear;
6. Ghi lý do và kết quả.

Không dùng nút Clear cache như bước troubleshooting đầu tiên khi chưa biết cache đang phục vụ những workload nào.

**Lưu ý riêng với Grafana query caching:** thao tác Clear cache ở datasource có thể ảnh hưởng tới **tất cả datasource đã bật caching**; nếu dùng Memcached, Grafana có thể xóa toàn bộ dữ liệu trong Memcached instance đó. Vì vậy không coi thao tác này là clear riêng một panel hay một datasource. Xác định cache backend được dùng chung và blast radius trước khi thực hiện.

## 13. Cache và tính đúng đắn dữ liệu

### 13.1. Kết quả cache không phải lúc nào cũng tương đương hiện tại

Một cache entry có thể đúng tại thời điểm tính nhưng không còn đúng sau:

- Backfill metrics;
- Log ingest trễ;
- Trace block mới được compaction/upload;
- Label mapping hoặc recording rules thay đổi;
- Datasource chuyển tenant/backend;
- Dashboard query được cập nhật;
- SLO threshold thay đổi.

### 13.2. No data và negative caching

Nếu query trả rỗng rồi kết quả rỗng được cache:

- Dữ liệu đến sau có thể chưa hiển thị ngay;
- Người dùng có thể tưởng service không tạo logs/metrics;
- Khi điều tra incident, cần biết cache negative có bật không và TTL bao lâu.

Thiết kế panel cần tách **0 đo được**, **No data**, **stale**, **query error**. Không map kết quả rỗng thành 0 hoặc Healthy chỉ để dashboard trông ổn định.

### 13.3. Cache và quyền truy cập

Cache không phải một ranh giới bảo mật. Khi nhiều người dùng, tenant hoặc datasource identities dùng chung cache:

- Xác minh cache key/authorization scope của sản phẩm;
- Kiểm tra tenant headers/identity được xử lý đúng;
- Thử user A có quyền và user B không có quyền bằng test data;
- Không đưa credentials vào query key hoặc URL theo cách không an toàn;
- Không dựa vào cache để cách ly dữ liệu.

Nếu có nguy cơ kết quả của một tenant bị trả cho tenant khác, phải dừng triển khai cache và xử lý ở lớp authorization/backend. Không chấp nhận chỉ vì “cache hit làm query nhanh hơn”.

### 13.4. Dashboard refresh không bảo đảm cache bypass

Auto-refresh chỉ gửi lại yêu cầu theo lịch. Cache có thể trả kết quả cũ nếu TTL hoặc backend cache policy cho phép. Đối với incident panel, cần:

- Freshness label/timestamp;
- TTL phù hợp;
- Cơ chế bypass/skip cache khi có hỗ trợ và được phép;
- Query xác minh trực tiếp để đối chiếu khi cần;
- Alerting độc lập với dashboard cache.

Grafana query caching hỗ trợ header `X-Cache-Skip: true` trong một số luồng request theo tài liệu hiện hành; việc dùng phải phù hợp datasource/proxy/API, không tự thêm header vào mọi request hoặc giả định backend cache cũng bị bỏ qua.

## 14. Cấu hình và vận hành Grafana query cache

### 14.1. Quy trình enable có kiểm soát

Với Grafana Enterprise hoặc Grafana Cloud, kiểm tra theo quy trình phù hợp instance:

1. Xác nhận feature query/resource caching có trong edition/stack.
2. Kiểm tra cấu hình cache toàn cục và backend được chọn.
3. Xác nhận Redis/Memcached đã hoạt động, có auth/network/limits đúng.
4. Chọn datasource hỗ trợ query caching.
5. Bật cache riêng cho datasource đó.
6. Chọn TTL mặc định phù hợp.
7. Nếu cần, đặt TTL override ở panel có freshness khác.
8. Đo cold/warm query và freshness.
9. Ghi kết quả, owner và cách tắt/clear cache.

### 14.2. Ví dụ cấu hình toàn cục ở mức khái niệm

Phần cấu hình Grafana Enterprise có khu vực `[caching]` với các tùy chọn như `enabled`, `backend`, `ttl`, `max_ttl`, `max_value_mb` và các timeout. Giá trị cụ thể phụ thuộc phiên bản và cấu hình triển khai; **không sao chép một mẫu cấu hình cũ vào production** khi chưa kiểm tra config reference của bản đang chạy.

Trong tài liệu Enterprise hiện hành, một số mặc định được mô tả như sau (cần xác nhận lại với phiên bản đích):

| Tùy chọn | Mặc định được tài liệu hóa | Ý nghĩa |
|---|---|---|
| `enabled` | `true` | Cho phép cấu hình query caching toàn instance |
| `backend` | `memory` | Nơi lưu cache |
| `ttl` | `1m` | TTL mặc định nếu datasource không ghi đè |
| `max_ttl` | `0s` | Không đặt giới hạn tối đa bằng tùy chọn này |
| `max_value_mb` | `1` | Giới hạn kích thước một cache value |
| `connection_timeout` | `5s` | Thời gian chờ kết nối cache backend |
| `read_timeout` | `0s` | Không đặt timeout đọc cache |
| `write_timeout` | `0s` | Không đặt timeout ghi cache |
| `caching.memory.max_size_mb` | `25` | Giới hạn cache in-memory mặc định |
| `caching.memory.gc_interval` | `1m` | Chu kỳ dọn entry cũ khỏi in-memory cache |
| `caching.encryption.enabled` | `false` | Mặc định chưa mã hóa query values trong cache |

Các mặc định này **không có nghĩa datasource queries được cache ngay**. Tài liệu Grafana nêu rõ cần bật cache ở từng datasource; `enabled=true` chỉ cho phép người quản trị cấu hình. `max_ttl=0s` tắt giới hạn TTL tối đa; Grafana không khuyến nghị tắt giới hạn này trong production. Read/write timeout bằng `0s` cũng là không đặt timeout và không được khuyến nghị cho production. Cần kiểm tra đúng reference của version triển khai.

Các nguyên tắc:

- Bật global feature không tự bật mọi datasource;
- TTL toàn cục là mặc định khi datasource không ghi đè;
- Max TTL có thể giới hạn TTL cấu hình lớn hơn;
- Giới hạn kích thước entry có thể khiến kết quả lớn không được cache;
- Timeout cache backend ảnh hưởng query path;
- Cache in-memory tăng memory footprint Grafana;
- Redis/Memcached cần capacity/monitoring riêng.

### 14.2.1. Mã hóa giá trị cache và secret

Grafana Enterprise có phần cấu hình `[caching.encryption]` để mã hóa query values trong cache. Tài liệu hiện hành đặt `enabled=false` mặc định. Nếu bật:

- Chọn và quản lý encryption key theo chính sách secrets của tổ chức;
- Không ghi key vào Git hoặc dashboard JSON;
- Nếu key không được cấu hình cố định, Grafana có thể tự sinh key khi khởi động và cache sẽ bị xóa khi restart;
- Nếu muốn dữ liệu cache mã hóa tiếp tục đọc được sau restart, cần bảo đảm key ổn định và được bảo vệ;
- Kiểm thử restore/rotation theo phiên bản và quy trình key management đang dùng.

Mã hóa cache không thay thế quyền datasource, tenant isolation hoặc bảo mật kết nối tới Redis/Memcached.

### 14.3. Bật cache theo datasource

Tài liệu hiện hành hướng dẫn:

1. Mở Connections → Data sources;
2. Chọn datasource;
3. Mở Cache tab;
4. Enable;
5. Cấu hình TTL cho query/resources nếu cần.

Nếu Cache tab không có, datasource có thể không hỗ trợ hoặc feature chưa bật. Không sửa datasource plugin nội bộ hay ép thêm một field không được tài liệu hóa.

### 14.4. TTL override ở panel

Một panel có thể có tốc độ thay đổi khác những panel khác dùng cùng datasource. Nếu Grafana version/datasource hỗ trợ, có thể đặt TTL riêng trong panel Query options. TTL override tính theo đơn vị được UI/API yêu cầu (ví dụ milliseconds ở một số giao diện), phải kiểm tra chính xác trước khi nhập.

Không áp dụng TTL dài cho mọi panel chỉ để tăng cache hit ratio. Với dashboard chứa incident SLI, panel capacity và metadata, TTL cần phản ánh từng câu hỏi.

### 14.5. Tắt cache và bỏ qua cache khi debug

Khi nghi ngờ cache trả dữ liệu cũ:

- So sánh request thường với request skip cache nếu feature hỗ trợ;
- Kiểm tra datasource/backend cache độc lập;
- Thử query cùng time range trên backend theo quy trình được phép;
- Ghi cache layer nào đã bypass;
- Không kết luận cache Grafana bị lỗi khi backend vẫn trả kết quả cũ.

Việc disable cache theo datasource hoặc toàn instance phải được phê duyệt, vì có thể tăng đột ngột tải backend. Clear cache cũng có thể tác động nhiều datasource nếu dùng chung cache backend.

## 15. Quan sát cache và xây dashboard hiệu năng

### 15.1. Bộ chỉ số cần theo dõi

Một dashboard giám sát cache nên phân biệt theo **tầng, datasource, backend, cache role và môi trường**:

| Chỉ số | Câu hỏi vận hành |
|---|---|
| Query cache hits/misses | Cache có tái sử dụng được query không? |
| Hit ratio theo requests | Bao nhiêu lần lookup được đáp ứng từ cache? |
| Hit ratio theo bytes | Bao nhiêu dữ liệu đọc từ backend được tránh? |
| Cache read/write latency | Cache backend có trở thành bottleneck? |
| Cache entry size | Có item vượt giới hạn lưu? |
| Cache memory/used capacity | Working set có vừa dung lượng? |
| Eviction/expiration | Entry bị đẩy ra trước khi có cơ hội tái sử dụng? |
| Connection errors/timeouts | Grafana/backend có kết nối ổn định? |
| Query frontend latency | Lợi ích có tới người dùng cuối không? |
| Backend query rate/CPU/IO | Cache có giảm tải thật không? |
| Data freshness | Có trả dữ liệu cũ quá budget không? |
| Cache bypass count | Có nhiều query phải bỏ cache để debug/realtime? |

### 15.2. Không gộp các cache role thành một con số

Tempo có cache roles khác nhau như `bloom`, `trace-id-index` và `parquet-page`. Loki có results cache và chunks cache. Mimir có results cache ở query-frontend. Một hit ratio tổng hợp có thể che giấu:

- Results cache hit cao nhưng chunk cache miss cao;
- Bloom cache hit cao nhưng Parquet page cache thiếu dung lượng;
- Grafana cache hit cao nhưng một datasource khác vẫn chậm;
- Một tenant/workload có hit ratio thấp hơn đáng kể.

Dashboard cần cho phép lọc theo role/backend và so **request count, bytes, latency**.

### 15.3. Ví dụ đo cache hit ratio Tempo

Tỷ lệ hit theo request cho role `parquet-page`:

```promql
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_requests_total{
    role="parquet-page"
  }[5m])
)
```

Có thể đặt title “Tempo parquet-page cache hit ratio” và Unit Percent (0–1) hoặc Percent (0–100) theo cách hiển thị. Query trên trả ratio từ 0 đến 1; nếu nhân 100 thì phải chọn Unit tương ứng.

Đối chiếu bytes:

```promql
sum(
  rate(tempodb_cache_request_bytes_total{
    role="parquet-page",
    outcome="hit"
  }[5m])
)
/
sum(
  rate(tempodb_cache_request_bytes_total{
    role="parquet-page"
  }[5m])
)
```

Metric này giúp biết hit ratio theo dung lượng, không chỉ số lần lookup. Xác minh labels/metrics có tồn tại trong phiên bản Tempo đang dùng.

### 15.4. Bảng theo dõi Grafana query cache

Tùy edition/version, có thể thu thập số liệu từ cache backend, Grafana internal metrics/logs hoặc công cụ observability được hỗ trợ. Không tự giả định mọi Grafana version phát ra cùng metric names cho query cache. Thiết kế dashboard dựa trên **metric thực tế có sẵn**:

- Số request cache hit/miss;
- Thời gian đọc/ghi cache;
- Kích thước cache;
- Lỗi kết nối Redis/Memcached;
- Query duration và datasource request rate;
- Freshness của panel.

Nếu chưa có metrics trực tiếp, dùng benchmark có kiểm soát và log/telemetry từ cache backend; ghi rõ giới hạn quan sát.

### 15.5. Ví dụ tính tác động latency

Giả sử một query:

- Cold/backend query: 1.2 giây;
- Cache hit response: 80 ms;
- Hit ratio đo được: 70%.

Ước lượng latency trung bình theo mô hình đơn giản:

\[
0.7 \times 0.08 + 0.3 \times 1.2 = 0.416\text{ giây}
\]

Tức khoảng **416 ms**. Đây chỉ là ví dụ toán học; thực tế còn có latency cache read/write, queueing, retries, tail latency và khác biệt query sizes. Không dùng trung bình này thay p95/p99 hoặc đo trực tiếp end-to-end.

### 15.6. Chứng minh backend load giảm

Một cache chỉ có ích nếu giảm một bottleneck có ý nghĩa. So sánh cùng workload:

| Trước cache | Sau cache cần quan sát |
|---|---|
| Backend query rate | Có giảm không? |
| CPU/memory/IO backend | Có giảm và ổn định không? |
| Query duration p95/p99 | Người dùng có thấy nhanh hơn không? |
| Cache backend load | Có trở thành bottleneck mới? |
| Data freshness | Có vượt budget không? |
| Error/rate limit | Có giảm không? |
| Tổng chi phí | Có đáng với cache capacity/vận hành? |

## 16. Sizing cache backend và khả năng chia sẻ

### 16.1. Ước lượng working set

Khi chọn Redis/Memcached:

1. Đo số lượng cache keys duy nhất trong cửa sổ đại diện;
2. Đo phân phối item sizes, không chỉ trung bình;
3. Xác định TTL và tốc độ entry mới;
4. Xác định hit frequency và số replicas/clients;
5. Dành headroom cho burst và eviction;
6. Đo memory fragmentation/overhead theo cache engine;
7. Kiểm tra network throughput và connection limits;
8. Thử khi một cache node mất kết nối.

Không sizing bằng cách nhân số panels với một hằng số tùy ý. Một panel có thể tạo nhiều queries, và mỗi query có thể có response size rất khác nhau.

### 16.2. Memcached hay Redis?

| Tiêu chí | Memcached | Redis |
|---|---|---|
| Mô hình phổ biến | Cache key/value đơn giản, in-memory, phân phối qua nhiều nodes | Cache/data structures, nhiều kiểu vận hành hơn |
| Backend hỗ trợ | Grafana query cache, Loki, Mimir/Tempo theo cấu hình | Grafana query cache, Loki; Tempo hỗ trợ experimental theo docs hiện hành |
| Chia sẻ giữa replicas | Có khi clients cùng dùng cluster/service | Có theo deployment/topology |
| Persistence | Không phải mục tiêu mặc định của Memcached | Có khả năng persistence, nhưng không nên mặc định cache là dữ liệu bền |
| Vận hành | Cần sizing memory/eviction/connections | Cần sizing memory, persistence/replication/failover tùy setup |
| Lựa chọn | Phù hợp cache đơn giản và workload được hỗ trợ | Phù hợp khi backend/stack đã chuẩn hóa Redis |

Chọn theo support matrix của **từng sản phẩm**. Redis được Grafana query cache hỗ trợ không có nghĩa Redis là backend được hỗ trợ ổn định cho mọi role của Tempo ở mọi version.

### 16.3. Cache topology nhiều replicas

Với nhiều Grafana replicas, in-memory cache của từng Grafana process không chia sẻ entry với process khác. Một người refresh dashboard có thể được load balancer đưa tới replica khác và cache miss. External cache dùng chung có thể tăng hit ratio, nhưng cũng tạo một dependency quan trọng.

Với Loki/Tempo, cache topology được cấu hình trong backend và clients; không suy rằng cache của Grafana được tự động chia sẻ với backend. Giám sát kết nối, HA, failover và capacity của từng pool.

### 16.4. Tách cache pool theo workload

Có thể tách:

- Grafana query/resource cache;
- Loki results cache;
- Loki chunks cache;
- Tempo high-volume Parquet page cache;
- Tempo bloom/index cache.

Tách pool giúp tránh một loại workload chiếm hết memory của loại khác, nhưng tăng số dịch vụ cần quản trị. Chỉ tách khi metrics cho thấy contention, item sizes hoặc eviction khác nhau đáng kể.

### 16.5. Chi phí và lợi ích

Tính cả:

- Hạ tầng cache và storage;
- Network traffic giữa Grafana/backend/cache;
- CPU/memory cho cache clients;
- Chi phí vận hành, backup/HA/monitoring;
- Giảm API calls hoặc backend compute;
- Cải thiện p95/p99 load time;
- Chi phí freshness/staleness nếu TTL dài.

Một cache hit ratio cao nhưng không giảm query duration hoặc backend load đáng kể có thể không đáng duy trì.

## 17. Invalidation, backfill và cache warming

### 17.1. Cache invalidation là một phần thiết kế

Hãy trả lời:

- Khi dữ liệu mới đến, cache entry nào hết hạn?
- Khi query definition đổi, cache key có đổi không?
- Khi labels/schema đổi, kết quả cũ có còn được dùng?
- Khi backfill lịch sử, cache có được flush/expire?
- Khi tenant/datasource chuyển, cache entries cũ có thể còn tồn tại?
- Khi panel bị xóa, cache entry có tự được xóa hay chờ TTL?

Không có một quy tắc invalidation chung cho Grafana, Mimir, Loki và Tempo. Đọc behavior của từng backend/version.

### 17.2. Khi backfill dữ liệu Prometheus-compatible

Backfill có thể làm kết quả của một query lịch sử thay đổi sau khi cache đã lưu. Quy trình:

1. Xác định time ranges và tenants được backfill;
2. Xác định query frontend/cache layer có thể giữ kết quả cũ;
3. Tham khảo cơ chế flush hoặc TTL theo backend;
4. Chạy query so sánh trên dữ liệu đã cập nhật;
5. Ghi thời điểm dữ liệu trở nên nhất quán;
6. Thông báo dashboards/reports có thể đã hiển thị kết quả cũ.

Với Mimir, tài liệu có các tùy chọn results cache freshness/TTL và hướng xử lý flush cache khi block upload/backfill làm kết quả đã cache không còn đúng. Tham số cụ thể phải lấy từ version Mimir đang chạy.

### 17.3. Khi log mới đến sau negative cache

Nếu Loki đã cache kết quả rỗng:

- Một truy vấn giống hệt có thể trả rỗng đến khi entry hết hạn;
- Log mới ingest vào sau đó chưa chắc xuất hiện ngay;
- Khi cần điều tra, kiểm tra negative cache TTL, ingestion delay và query context;
- Dùng test query/skip path được backend hỗ trợ nếu có.

### 17.4. Cache warming

Cache warming là chủ động chạy query phổ biến trước thời điểm có nhiều người truy cập, nhằm làm nóng working set. Ví dụ trước khi bắt đầu ca trực, hệ thống có thể chạy các query overview có time range ổn định.

Chỉ warming khi:

- Query phổ biến và đã xác định;
- Backend đủ capacity để chịu burst warming;
- Cache key/range/variables giống request thực;
- Warming không truy vấn dữ liệu ngoài phạm vi;
- Có giới hạn concurrency và lịch chạy;
- Không làm chậm query realtime.

Không warming hàng nghìn query có cardinality cao nếu không có bằng chứng chúng sẽ được sử dụng.

### 17.5. Clear cache theo phạm vi nhỏ nhất

Nếu chỉ một datasource có dữ liệu cũ, ưu tiên clear/disable cache đúng datasource nếu feature hỗ trợ. Nếu cache backend dùng chung nhiều datasource/tenants, xác định ảnh hưởng trước khi flush toàn bộ. Sau khi clear, backend có thể nhận một đợt cache miss đồng thời.

## 18. Các tình huống không nên cache hoặc cần TTL rất ngắn

### 18.1. Realtime/incident-critical

Panel dùng để xác nhận sự cố đang diễn ra có thể cần dữ liệu mới hơn khả năng cache hiện tại. Nếu không thể bảo đảm freshness:

- Tắt query cache cho panel/datasource nếu hỗ trợ;
- Dùng query/bypass cache theo cách được backend hỗ trợ;
- Hiển thị timestamp/sample age;
- Giữ alerting độc lập;
- Tránh hiển thị trạng thái Healthy khi dữ liệu stale/No data.

### 18.2. Dữ liệu cá nhân hóa hoặc theo tenant

Nếu kết quả phụ thuộc identity, tenant, headers hoặc authorization context, phải kiểm tra cache key và backend isolation. Nếu không xác nhận được, không chia sẻ cache entries giữa các ngữ cảnh. Caching không được phép làm lộ dữ liệu chéo tenant.

### 18.3. Truy vấn thay đổi liên tục

Các dashboard ad hoc, query Explore có biến đổi liên tục, high-cardinality selectors và time range luôn khác nhau có thể tạo hit ratio thấp. Tập trung tối ưu query/labels, time range, recording rules hoặc backend query frontend trước khi thêm cache.

### 18.4. Query quá lớn hoặc response quá lớn

Nếu một query trả response vượt max cache value, cache có thể bỏ qua entry. Không tăng cache size vô điều kiện; xem lại:

- Có thể lọc sớm hơn không?
- Có thể giảm Max data points không?
- Có thể dùng Top N thay vì mọi series?
- Có thể aggregate bằng recording rules?
- Có thể chia query range?
- Có thể dùng bảng/tổng hợp thay raw logs?

### 18.5. Dữ liệu cần tính lại sau mỗi thay đổi

Nếu một query tham chiếu dynamic permissions, metadata thay đổi liên tục hoặc external API có semantics khó dự đoán, TTL dài có thể tạo kết quả sai. Chỉ bật cache khi hiểu cacheability và freshness contract của plugin/backend.

## 19. Case study: chọn cache cho dashboard SRE Checkout

### 19.1. Bối cảnh giả định

Một dashboard Checkout có:

| Panel | Datasource | Mục đích |
|---|---|---|
| HTTP 5xx ratio | Prometheus-compatible Mimir | Phát hiện lỗi |
| p95 latency | Mimir | Theo dõi trải nghiệm |
| Request rate | Mimir | Diễn giải traffic |
| Timeout log count | Loki | Theo dõi log trend |
| Recent error logs | Loki | Điều tra incident |
| Trace search | Tempo | Drilldown theo trace |
| Release list | API datasource | Metadata ít thay đổi |

Dashboard được mở bởi 25 người trong ca trực, có refresh 30 giây. Tổ chức đang dùng Grafana OSS; backend là Mimir, Loki, Tempo tự quản lý.

### 19.2. Phân tích lựa chọn

1. **Grafana OSS:** không có Grafana-side query/resource cache tích hợp theo support matrix hiện hành; không cố thêm cấu hình Enterprise vào OSS.
2. **Mimir:** kiểm tra query-frontend results cache và Memcached; đánh giá range splitting, cache hit, step alignment và freshness.
3. **Loki:** kiểm tra results/chunks cache, negative cache, Memcached/Redis và index format.
4. **Tempo:** kiểm tra Bloom/index/Parquet caches, cache roles, Memcached và Redis experimental status.
5. **Release list:** nếu sau này dùng Grafana Enterprise/Cloud và plugin hỗ trợ, có thể đánh giá resource caching/TTL.

### 19.3. Những quyết định không được suy đoán

- Không kết luận “Grafana OSS không cache được” cho toàn hệ thống.
- Không bật Redis cho Tempo chỉ vì Grafana query cache cũng hỗ trợ Redis.
- Không dùng TTL 5 phút cho panel 5xx nếu freshness budget chỉ 30 giây.
- Không bật cache negative lâu cho recent error logs trong incident.
- Không giả định Grafana refresh 30 giây buộc Mimir/Loki/Tempo trả data mới.
- Không coi cache hit ratio là mục tiêu duy nhất; phải đo backend load và độ tươi.

### 19.4. Kết quả thiết kế gợi ý

| Tầng | Hành động |
|---|---|
| Grafana OSS | Giữ cấu hình mặc định; tối ưu panel/query/recording rules |
| Mimir | Đo và tune query-frontend result cache theo workload |
| Loki | Tune results/chunks cache; negative cache TTL theo ingestion delay |
| Tempo | Đo hit ratio theo cache role, sizing pool theo working set |
| Dashboard | Freshness panel, No data riêng, TTL/refresh phù hợp |
| Vận hành | Runbook khi cache stale, eviction, connection errors hoặc backfill |

Nếu sau này chuyển Grafana sang Enterprise/Cloud, thực hiện một benchmark mới trước khi bật Grafana-side query caching để biết nó có thêm lợi ích trên những backend vốn đã cache hay không.

## 20. Ma trận troubleshooting

| Triệu chứng | Tầng có thể liên quan | Kiểm tra trước |
|---|---|---|
| Dashboard refresh nhưng số liệu không đổi | Grafana/backend cache, ingest delay | Sample age, TTL từng tầng |
| Query vẫn chậm dù Grafana cache bật | Datasource không hỗ trợ, cache miss, backend cache | Cache tab, plugin, key/range |
| Hit ratio thấp | Query/range/variable thay đổi, working set lớn | Cache key dimensions, eviction |
| Grafana memory tăng | In-memory query cache | Backend cache config và memory |
| Mimir query chậm | Query frontend, scheduler, queriers, results cache | Cache hit, queue, split/shard, storage |
| Loki log mới chưa xuất hiện | Negative results cache, ingestion delay | Negative TTL, query frontend, ingest |
| Loki storage IO cao | Chunk cache miss/working set | Chunk cache sizing, TSDB index |
| Tempo trace search chậm | Bloom/index/page cache | Role-level hit ratio, evictions |
| Tempo Memcached errors | Connection limit/pool saturation | Connections, max clients, timeouts |
| Cache clear làm backend quá tải | Cache stampede | Clear scope, concurrency, prewarm |
| User/tenant thấy dữ liệu sai | Cache key/auth boundary | Tenant headers, identity, isolation |
| Backfill không cập nhật dashboard | Backend result cache | TTL/flush theo backend |
| Một panel tươi, panel khác stale | TTL/interval khác nhau | Datasource/panel override |
| Grafana Cache tab không có | Edition/global flag/plugin support | Edition, version, plugin contract |
| CloudWatch Logs Insights không hit | Query type không hỗ trợ | Datasource feature matrix |

## 21. Checklist đánh giá query caching

### 21.1. Xác định nền tảng và support

- [ ] Grafana edition/version/Cloud stack đã được xác nhận.
- [ ] Phân biệt Grafana OSS với Enterprise/Cloud.
- [ ] Datasource/plugin có hỗ trợ Grafana query/resource caching không?
- [ ] Cache tab/setting thực tế đã được kiểm tra.
- [ ] Backend cache hiện có đã được kiểm kê.
- [ ] Các trạng thái beta/experimental được ghi rõ.

### 21.2. Workload và cacheability

- [ ] Có workload lặp đủ lớn để cache có lợi.
- [ ] Query key dimensions, datasource, query, time range đã được xem xét.
- [ ] Time-series và non-time-series được đánh giá riêng.
- [ ] Variables, range, step và Max data points có ảnh hưởng hit ratio.
- [ ] Query backend đã có cache hay recording rules chưa?
- [ ] Đã đo cold/warm behavior bằng workload tương đương.

### 21.3. Freshness và correctness

- [ ] Freshness budget cho từng panel được xác định.
- [ ] TTL các tầng không cộng dồn vượt budget.
- [ ] Ingestion delay/backfill/negative cache được tính đến.
- [ ] No data, zero, stale và query error được phân biệt.
- [ ] Không có cross-tenant/user cache leakage.
- [ ] Cache bypass/debug path được hiểu và thử an toàn.

### 21.4. Vận hành và capacity

- [ ] Cache backend có sizing/HA/connection limits phù hợp.
- [ ] Memory/eviction/hit/miss/latency được quan sát.
- [ ] Cache clear có đánh giá blast radius.
- [ ] Cache stampede và warming có phương án.
- [ ] Grafana/backend query load được so trước/sau.
- [ ] Chi phí vận hành cache được tính.
- [ ] Runbook xử lý stale data, backfill và cache outage có owner.

## 22. Bài thực hành: đánh giá cache theo edition và backend

### 22.1. Bối cảnh

Một nhóm vận hành hai môi trường:

- **Lab A:** Grafana OSS + Prometheus + Loki + Tempo;
- **Lab B:** Grafana Enterprise/Cloud + Mimir + Loki + Tempo;
- Cả hai có dashboard Checkout với error rate, p95, logs và trace search;
- Dashboard overview được 20 người mở thường xuyên, refresh 30 giây;
- Panel incident cần freshness tối đa 30 giây (giả định bài tập);
- Panel capacity 30 ngày có thể chấp nhận dữ liệu cũ vài phút.

Mục tiêu: lập ma trận support, đo workload, đề xuất cache layer/TTL, chứng minh freshness và so sánh hiệu quả.

### Phần A — Kiểm kê support

1. Ghi Grafana edition/version của từng lab.
2. Liệt kê datasource plugins và backend versions.
3. Kiểm tra Grafana-side Cache tab (nếu có) cho từng datasource.
4. Ghi backend caches đang bật: Mimir query frontend, Loki results/chunks, Tempo roles.
5. Xác định browser/editor cache hoặc incremental querying (beta) có tồn tại không.
6. Ghi rõ tính năng nào không hỗ trợ hoặc chưa thử được.

### Phần B — Phân loại workload

7. Phân biệt query time-series, logs, trace search và resource metadata.
8. Ghi query key dimensions và biến thể service/environment/time range.
9. Đo số request lặp, cache hits/misses, latency và response size.
10. Đánh giá query nào có cardinality/unique keys quá cao.
11. Xác định recording rules có thể thay query lặp nào.
12. Tính freshness budget của error rate, p95, logs và capacity.

### Phần C — Thiết kế cache

13. Với Lab A, đề xuất tối ưu backend caches dù Grafana là OSS.
14. Với Lab B, chọn datasource nào có thể bật Grafana query cache.
15. Chọn cache backend memory/Redis/Memcached có lý do.
16. Đặt TTL theo freshness budget, ingestion delay và refresh interval.
17. Quyết định có nên cache recent logs/negative results không.
18. Thiết kế cache roles riêng cho Tempo và Loki.
19. Ghi rõ rủi ro step alignment hoặc beta features.

### Phần D — Đo trước/sau

20. Chọn workload có cùng query/time range/variables.
21. Đo cold cache và warm cache.
22. Tính hit ratio theo request và nếu có thì theo bytes.
23. So p50/p95 latency, backend QPS/CPU/IO.
24. Đo sample age và xác minh panel incident không vượt 30 giây.
25. Thử một query time range khác để đánh giá cache fragmentation.
26. Thử cache backend unavailable hoặc miss burst trên lab.
27. Ghi tác động đến memory/evictions và chi phí.

### Phần E — Kiểm tra dữ liệu cũ và bảo mật

28. Mô phỏng dữ liệu ingest trễ/negative cache trong lab.
29. Mô phỏng backfill hoặc cập nhật block lịch sử nếu backend hỗ trợ.
30. Kiểm tra query result sau TTL/flush.
31. Thử hai test tenants có dữ liệu marker khác nhau.
32. Xác nhận cache không trả kết quả chéo tenant.
33. Kiểm tra panel No data/zero/stale/error.
34. Ghi các tính năng không có cách kiểm chứng trong lab.

### Phần F — Báo cáo quyết định

35. Lập bảng support Grafana edition × datasource × backend.
36. Nêu cache layer được chọn và lý do.
37. Đề xuất TTL cho từng loại panel.
38. So sánh lợi ích hiệu năng và chi phí cache.
39. Nêu điều kiện không nên bật cache.
40. Viết runbook khi cache stale, cache outage hoặc cần clear cache.

### 22.2. Sản phẩm bàn giao

- Ma trận support edition/plugin/backend;
- Bảng workload và cacheability;
- Thiết kế cache topology/TTL;
- Kết quả benchmark cold/warm;
- Dashboard quan sát hit/miss/freshness/eviction;
- Biên bản kiểm tra tenant isolation;
- Quyết định Go/No-Go và runbook.

### 22.3. Rubric đánh giá

| Năng lực | Điểm tối đa | Tiêu chí |
|---|---:|---|
| Hiểu edition và support matrix | 20 | Không gán Grafana Enterprise feature cho OSS |
| Phân biệt các tầng cache | 15 | Query/resource/backend/storage rõ |
| Phân tích workload và cache key | 15 | Hiểu time range, interval, variables |
| Thiết kế TTL/freshness | 15 | Không vượt budget |
| Backend-specific knowledge | 15 | Mimir/Loki/Tempo đúng vai trò cache |
| Benchmark và observability | 10 | Hits/bytes/latency/load |
| Security/runbook | 10 | Tenant isolation và xử lý cache outage |
| **Tổng** | **100** | Gợi ý đạt 80 và không có lỗi critical freshness/security |

## 23. Câu hỏi tự kiểm tra

1. Vì sao query caching không chỉ có một tầng?
2. Grafana query cache và Grafana resource cache khác nhau thế nào?
3. Grafana-side query/resource caching hiện được hỗ trợ ở những ấn bản nào?
4. Grafana OSS có thể dùng cache của Loki/Mimir/Tempo không?
5. Vì sao bật global query caching không tự cache mọi datasource?
6. Datasource plugin cần đặc điểm gì để tương thích Grafana query caching?
7. Cache key Grafana query hiện được mô tả bởi những thành phần nào?
8. Vì sao time-series query có thể hit cache dù relative time range dịch theo mỗi refresh?
9. Vì sao non-time-series query thường cần cùng query và time range để reuse?
10. TTL và dashboard refresh interval khác nhau thế nào?
11. Vì sao nhiều TTL ở nhiều tầng có thể làm dữ liệu cũ hơn dự kiến?
12. Recording rules khác query cache ở đâu?
13. Mimir query-frontend cache kết quả query như thế nào?
14. Step alignment có rủi ro gì với PromQL conformance?
15. Vì sao backfill có thể làm cache result cũ không còn đúng?
16. Loki results cache và chunks cache khác nhau thế nào?
17. Negative caching có thể làm log mới chưa xuất hiện vì lý do gì?
18. Vì sao embedded Loki cache không chia sẻ giữa nhiều replicas?
19. Tempo cache roles `bloom` và `parquet-page` phục vụ gì?
20. Vì sao Redis experimental của Tempo không đồng nghĩa Redis được support cho mọi cache role?
21. Hit ratio theo requests và theo bytes khác nhau thế nào?
22. Vì sao hit ratio 95% vẫn có thể không giảm backend CPU đáng kể?
23. Cache stampede là gì?
24. Cache fragmentation xảy ra khi nào?
25. Vì sao cache clear có thể gây tải đột biến?
26. Cache có thể trở thành ranh giới bảo mật không?
27. Vì sao cần test tenant isolation với cache?
28. Khi nào nên tránh cache panel incident-critical?
29. Vì sao query cache không cải thiện đáng kể nếu backend đã cache tốt?
30. Những bằng chứng nào chứng minh cache thật sự cải thiện trải nghiệm mà không làm sai freshness?

**Gợi ý đáp án:** (1) browser/Grafana/backend/storage; (2) data frames vs resource HTTP metadata; (3) Enterprise và Cloud; (4) có, backend cache độc lập; (5) datasource phải hỗ trợ và bật riêng; (6) built-in hoặc backend plugin theo DataSourceWithBackend; (7) datasource instance, query, time range; (8) time-range rounding theo panel interval; (9) key phải giống; (10) refresh gửi query, TTL giữ kết quả; (11) cache tầng sau vẫn trả dữ liệu cũ; (12) tính trước series theo lịch vs giữ kết quả query; (13) cache result, chia range/shard và thực thi partial queries; (14) có thể vi phạm PromQL conformance; (15) dữ liệu mới thay đổi kết quả lịch sử; (16) kết quả query vs chunk storage data; (17) kết quả rỗng còn trong TTL; (18) mỗi process có memory riêng; (19) Bloom/index lookup và Parquet page; (20) support khác nhau theo sản phẩm/version; (21) số lần hit vs dung lượng dữ liệu hit; (22) misses lớn có thể chiếm chi phí; (23) nhiều request cùng miss một key; (24) keys khác nhau vì query/range/variable; (25) mọi query phải chạy lại; (26) không; (27) tránh data leakage; (28) freshness budget rất ngắn; (29) trùng tầng cache; (30) benchmark cùng workload, latency/load/hit/bytes/freshness và security.

## 24. Ghi nhớ

**Đánh giá query caching theo backend và ấn bản hỗ trợ** bắt đầu bằng việc phân biệt cache trong browser, Grafana, datasource, query frontend và storage. Grafana query/resource caching tích hợp hiện có trong **Grafana Enterprise và Grafana Cloud**; Grafana OSS vẫn có thể hưởng lợi từ cache độc lập của Loki, Mimir, Tempo hoặc backend tương thích. Ngay cả trên Enterprise/Cloud, datasource phải hỗ trợ và được bật cache riêng; không mặc định mọi query đều được cache.

Prometheus/Mimir, Loki và Tempo có các cơ chế khác nhau: Mimir query-frontend cache results; Loki có results/chunks/index-related caches; Tempo cache Bloom filters, trace-ID index, Parquet pages và search jobs. Chọn cache theo **workload, cache key, TTL, freshness budget, hit ratio, bytes, latency, backend load và chi phí**. Không bật nhiều tầng chỉ để tăng hit ratio; cache có thể tạo dữ liệu stale, negative-cache delay, stampede, eviction hoặc vấn đề cách ly tenant. Cuối cùng, chỉ giữ cache khi benchmark cùng workload chứng minh **dashboard nhanh hơn, backend nhẹ hơn và dữ liệu vẫn đủ mới, đúng phạm vi**.

## 25. Tài liệu tham khảo chính thức

Các trang sau là tài liệu sản phẩm để đối chiếu chi tiết theo phiên bản đang triển khai. Tên menu, tính năng beta/experimental, plugin support và cấu hình cache có thể thay đổi:

Tại thời điểm biên soạn (08-12-2026), trang Data source management đang hiển thị Grafana documentation **v13.3 (latest)** và ghi ngày rà soát 22-09-2026. Những ghi chú “hiện hành” trong bài phản ánh tài liệu này; khi dùng một Grafana version cũ hơn, cần chuyển sang đúng trang tài liệu version đó.

1. [Grafana – Data source management: query/resource caching, support và TTL](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
2. [Grafana – Configure Grafana Enterprise: global caching configuration](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/enterprise-configuration/)
3. [Grafana – Prometheus data source configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
4. [Grafana – Troubleshoot Prometheus data source performance](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
5. [Grafana Mimir – Query frontend and results cache](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/)
6. [Grafana Loki – Configure caches to speed up queries](https://grafana.com/docs/loki/latest/operations/caching/)
7. [Grafana Tempo – Improve performance with caching](https://grafana.com/docs/tempo/latest/operations/caching/)

Khi triển khai thực tế, ưu tiên tài liệu của **đúng version/edition** và cấu hình runtime đã được kiểm chứng thay vì sao chép mặc định từ trang latest.
