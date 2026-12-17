# Cân bằng tiền tính toán, cache và truy vấn trực tiếp

Trong chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**, một pipeline dữ liệu tốt không chỉ tạo kết quả đúng mà còn đưa kết quả tới consumer đủ nhanh, đủ mới và với chi phí hợp lý. Hệ thống kho dữ liệu và lakehouse có thể cho dashboard truy vấn trực tiếp bảng lớn, giữ kết quả trong cache, hoặc chủ động tính trước và lưu thành bảng tổng hợp bằng dbt/Spark. Mỗi cách chuyển chi phí giữa **compute, storage, network, vận hành và độ tươi dữ liệu**.

Ví dụ, một dashboard doanh thu được mở 12.000 lần mỗi ngày. Nếu mỗi lượt quét toàn bộ dữ liệu và tính lại phép tổng hợp, hệ thống có thể tốn nhiều compute. Nhưng nếu chỉ lưu một kết quả vào cache 24 giờ, người dùng có thể đọc số liệu cũ. Còn nếu tạo bảng tổng hợp mỗi 15 phút, chi phí tính trước phát sinh kể cả lúc không ai mở dashboard. Bài toán không phải chọn công nghệ “nhanh nhất”, mà là **chọn cách phục vụ đáp ứng SLO và độ đúng dữ liệu với tổng chi phí thấp nhất có thể kiểm chứng**.

Bài này phân tích sự đánh đổi giữa ba chiến lược **tính toán theo yêu cầu**, **cache kết quả** và **tiền tính toán/materialization**; đưa ra công thức chi phí, ví dụ số cụ thể, sơ đồ kiến trúc, SQL/Python minh họa, quy trình thử nghiệm và checklist vận hành DataOps.

**Sau bài học, người học có thể:**

- Phân biệt các thành phần chi phí cho truy vấn trực tiếp, cache, materialized view và bảng tổng hợp.
- Tính điểm hòa vốn của cache khi biết số truy vấn, hit ratio, tiền refresh và lưu trữ.
- Chọn chiến lược theo độ tươi (freshness), độ trễ, tỷ lệ đọc/ghi, concurrency và độ đa dạng tham số.
- Tối ưu đường truy vấn trực tiếp trên warehouse/lakehouse trước khi thêm tầng cache phức tạp.
- Thiết kế làm mới/invalidation, quality gate, phân quyền và theo dõi chi phí bằng dbt, Spark và DataOps.
- Trình bày quyết định bằng dữ liệu đo, không chỉ dựa trên một giá trị cache hit rate hay bảng giá niêm yết.

## 1. Ba con đường phục vụ cùng một câu hỏi

Giả sử consumer muốn biết **doanh thu theo ngày và khu vực** từ bảng `silver.orders`.

### 1.1. Truy vấn trực tiếp (*direct query / on-demand computation*)

```mermaid
flowchart LR
    U["Dashboard / API"] --> Q["SQL query engine"]
    Q --> S["Silver orders / lakehouse"]
    S --> Q
    Q --> U
```

Mỗi yêu cầu chạy câu SQL dựa trên bảng nguồn hoặc lớp dữ liệu hiện hành. Engine có thể có cache nội bộ, nhưng chiến lược ứng dụng không dựa vào cache cố ý quản lý.

**Phù hợp:** câu hỏi ad hoc, số lượng truy vấn thấp, bộ lọc đa dạng, cần dữ liệu rất mới, bảng đã được tổ chức tốt và engine có khả năng mở rộng.

**Đánh đổi:** chi phí scan/CPU cho nhiều lần tính lại, cold start, biến động latency, contention khi có nhiều consumer. Truy vấn trực tiếp tới một bảng **không tự bảo đảm dữ liệu nguồn mới**; freshness còn phụ thuộc pipeline nạp dữ liệu.

### 1.2. Cache kết quả (*result cache / application cache*)

```mermaid
flowchart LR
    U["Dashboard / API"] --> G{"Cache key hợp lệ?"}
    G -- "Hit" --> C["Result cache"]
    C --> U
    G -- "Miss/expired" --> Q["SQL engine"]
    Q --> S["Lakehouse"]
    S --> Q
    Q --> C
    Q --> U
```

Kết quả đã tính được tái sử dụng cho những yêu cầu có cùng **ngữ nghĩa truy vấn và phạm vi quyền truy cập**. Cache có thể nằm ở ứng dụng, BI, query engine hoặc dịch vụ lưu trữ key–value. Chiến lược quản lý invalidation khác nhau theo công cụ; không mặc định mọi cache warehouse đều điều khiển được bằng TTL.

**Phù hợp:** số lượt truy cập cao, nhiều truy vấn lặp lại với cùng tham số, dữ liệu thay đổi ít hơn tần suất đọc và có SLO chấp nhận một khoảng staleness nhất định.

**Đánh đổi:** cache hit/miss, tiền bộ nhớ/storage, warming, invalidation khó, rủi ro dữ liệu cũ hoặc rò rỉ giữa tenant nếu thiết kế khóa sai.

### 1.3. Tiền tính toán và lưu kết quả (*precompute / materialization*)

```mermaid
flowchart LR
    S["Silver orders"] --> J["dbt / Spark refresh job"]
    J --> M["Gold aggregate / materialized result"]
    U["Dashboard / API"] --> E["Serving query"]
    E --> M
    M --> E
    E --> U
```

Dữ liệu được tổng hợp/biến đổi theo lịch hoặc theo sự kiện, lưu thành bảng gold, materialized view hoặc serving table. Consumer đọc kết quả đã chuẩn bị thay vì quét lại chi tiết.

**Phù hợp:** truy vấn lặp lại cùng cấu trúc, nhiều consumer dùng chung metric, yêu cầu latency thấp và hợp đồng freshness cho phép nhịp refresh xác định.

**Đánh đổi:** trả tiền refresh kể cả lúc không có truy vấn, thêm storage/version, kiểm tra tính đúng đắn incremental và khả năng sai lệch nếu refresh bị trễ, dữ liệu đến muộn hoặc CDC delete không được xử lý.

### 1.4. Không phải chỉ chọn một trong ba

Một kiến trúc thực tế có thể **kết hợp**:

- Dashboard đọc bảng gold được materialize.
- Một tầng cache giữ kết quả dashboard với TTL ngắn.
- Những truy vấn ad hoc hoặc cần dữ liệu mới hơn ngưỡng được định tuyến sang truy vấn trực tiếp.
- Khi dữ liệu quá cũ hoặc quality gate thất bại, hệ thống **không được âm thầm** trả bản cũ như dữ liệu mới; lựa chọn last-known-good phải theo policy phục vụ và kèm nhãn/timestamp.

Tuy nhiên, kết hợp nhiều tầng cache không tự động tốt hơn: mỗi tầng phát sinh độ trễ invalidation, chi phí quan sát và câu hỏi “phiên bản số liệu nào đang được phục vụ?”. Thiết kế chỉ nên phức tạp đến mức phục vụ được SLO.

## 2. Đo đúng chi phí: compute không phải khoản duy nhất

### 2.1. Mô hình tổng chi phí vận hành

| Thành phần | Ví dụ trong nền tảng dữ liệu | Vì sao dễ bỏ sót |
| --- | --- | --- |
| Compute truy vấn | CPU/warehouse credits, số byte scan, slot-time, serverless processing | Đơn giá tùy engine và mô hình billing |
| Compute ETL/refresh | Spark executor, dbt run, materialized view refresh, incremental merge | Chạy định kỳ kể cả khi không ai đọc |
| Storage | Bảng chi tiết/tổng hợp, cache memory, snapshot, replicas, object versions | Precompute tạo thêm dữ liệu phải quản lý |
| Network | Data transfer giữa vùng, egress đến consumer, shuffle và remote reads | Cache xa nguồn có thể tăng network cost |
| Concurrency/idle | Warehouse bật để chờ tải, autoscaling, cold start | Chi phí không tỷ lệ trực tiếp số query |
| Quản trị | Catalog, monitoring, quality tests, lineage, incident response | Không phải mọi khoản xuất hiện trong bill của query engine |
| Cập nhật/vô hiệu hóa | CDC processing, cache invalidation, warming sau deploy | Dữ liệu thay đổi thường xuyên có thể xóa lợi ích cache |
| Chi phí sự cố | Sai số liệu, trễ báo cáo, rerun/backfill và ảnh hưởng SLA | Không nên đánh đổi độ đúng lấy tiết kiệm ảo |

**Đơn vị tính phải nhất quán.** Một engine tính theo bytes scanned; một engine khác tính bằng warehouse thời gian chạy; hệ thứ ba tính slot/CPU hoặc reservation. Không cộng “12 TB scan” với “4 CPU-hour” để có một con số tiền nếu chưa quy đổi bằng đơn giá thực, thời gian chạy và chính sách cấp phát.

### 2.2. Phân bổ giá thành cho workload

Ví dụ các metric hữu ích:

- `cost_per_1k_queries`: chi phí trên 1.000 yêu cầu đã phục vụ, phân tách theo loại query.
- `cost_per_successful_batch`: chi phí tính toán một batch đạt quality gate, gồm retry có ý nghĩa.
- `cost_per_fresh_dataset_version`: chi phí cho mỗi phiên bản bảng được publish đạt yêu cầu.
- `cost_per_consumer` hoặc `cost_per_tenant`: chi phí được phân bổ theo người dùng/dịch vụ, theo quy tắc minh bạch.
- `compute_cost_per_tb_processed`: phù hợp với scan/batch khi TB processed được định nghĩa rõ.
- `cache_cost_per_hit`: chi phí vận hành cache trên số hit hữu ích, không chỉ số request.

Một metric “giá mỗi query” có thể gây hiểu sai nếu workload trộn các câu truy vấn vài KB với câu scan hàng TB. Phân nhóm theo template, tham số, dataset, consumer và cửa sổ thời gian.

### 2.3. Những giả định cần ghi khi báo cáo

Nên nêu billing model, vùng/nhà cung cấp, đơn vị tiền, mức discount/commit, giá cache instance, phí idle, retention, mô hình autoscale và lượng request đã đo. Với ví dụ học tập bên dưới, **USD/ngày và đơn giá tự đặt** được sử dụng để luyện tư duy; chúng không phải báo giá của dịch vụ thật.

## 3. Mô hình toán học so sánh ba chiến lược

Ký hiệu trong cùng một khoảng đo (ví dụ một ngày):

| Biến | Định nghĩa |
| --- | --- |
| `N` | Số yêu cầu truy vấn trong kỳ |
| `c_d` | Chi phí trung bình của một direct query được tính vào mô hình |
| `h` | Tỷ lệ cache hit **hữu ích**, trong khoảng 0–1 |
| `c_h` | Chi phí biến đổi phục vụ một cache hit |
| `c_m` | Chi phí xử lý cache miss, gồm truy vấn nguồn và thao tác ghi cache nếu có |
| `F_c` | Chi phí cố định của cache: refresh/invalidation, storage, memory, vận hành trong kỳ |
| `R` | Số lượt refresh materialized data |
| `c_r` | Chi phí tính toán cho mỗi lượt refresh |
| `c_s` | Chi phí truy vấn serving table cho một yêu cầu |
| `F_m` | Chi phí cố định còn lại của bảng materialized: storage và vận hành |

Giả sử số request đã được thống kê cùng phạm vi, ta có:

```text
C_direct = N × c_d

C_cache = N × h × c_h
        + N × (1 - h) × c_m
        + F_c

C_materialized = R × c_r
               + N × c_s
               + F_m
```

Các công thức là **mô hình ra quyết định**, không khẳng định bill thực tuyến tính. Cần thêm chi phí warm-up, failover, scan tối thiểu, idle warehouse, peak capacity, egress, data quality và retry nếu chúng đáng kể. Đặc biệt, `c_m` có thể lớn hơn `c_d` vì miss còn cần populate cache.

### 3.1. Điểm hòa vốn cache so với direct

Với giả định mỗi miss tốn đúng `c_d`, tức `c_m = c_d`, cache rẻ hơn direct khi:

```text
N × h × c_h + N × (1 - h) × c_d + F_c < N × c_d

Suy ra:
N × h × (c_d - c_h) > F_c

h > F_c / [N × (c_d - c_h)]    khi c_d > c_h
```

**Ý nghĩa:** nếu có ít request hoặc chi phí cố định cache lớn, phải đạt hit ratio cao mới hòa vốn. Nếu `c_h >= c_d`, mô hình này không tạo ra lợi thế biến đổi từ cache; đừng áp công thức chia cho số không/âm. Mức `h` cần đạt là **hit ratio thực đo sau TTL, quyền truy cập, thay đổi tham số và invalidation**, không phải giả định “mọi người đều dùng một câu SQL”.

Điểm hòa vốn **chi phí không đồng nghĩa đạt yêu cầu sản phẩm**: cache 99% hit vẫn có thể không phù hợp nếu dữ liệu được phép cũ tối đa 30 giây nhưng TTL/refresh chậm nhiều phút.

### 3.2. Ví dụ đầy đủ với số liệu giả định

Giả sử dashboard có 12.000 yêu cầu/ngày. Mỗi direct query tốn trung bình **0,012 USD**. Một cache có tỷ lệ hit **85%**; mỗi hit tốn **0,0001 USD**; miss phải chạy cùng direct query; refresh và hoạt động cache tổng cộng **12 USD/ngày**.

| Khoản mục | Phép tính | Chi phí/ngày |
| --- | --- | ---: |
| Truy vấn trực tiếp | `12.000 × 0,012` | **144,00 USD** |
| Cache miss | `12.000 × 15% × 0,012` | 21,60 USD |
| Cache hit | `12.000 × 85% × 0,0001` | 1,02 USD |
| Cache refresh + storage/ops | Giả định | 12,00 USD |
| **Tổng phương án cache** | `21,60 + 1,02 + 12,00` | **34,62 USD** |
| **Tiết kiệm so với direct** | `144,00 − 34,62` | **109,38 USD/ngày** |

Điểm hòa vốn:

```text
h_min = 12 / [12000 × (0.012 − 0.0001)]
      = 12 / 142.8
      ≈ 0.08403 = 8.40%
```

Như vậy, **với đúng các giả định trên**, hit ratio 85% cao hơn nhiều so với 8,40%. Nếu hệ thống chỉ đạt 3% hit do truy vấn có nhiều tham số khác nhau, cache trở nên kém hấp dẫn. Nếu thay đổi TTL khiến h giảm, phải tính lại. Nếu direct query được tối ưu để còn 0,004 USD/lượt, `C_direct` chỉ còn **48 USD/ngày**, và lợi thế của cache giảm; không thể dùng khoản tiết kiệm 109,38 USD/ngày của mô hình cũ để quảng bá tiếp.

**Phương án bảng tổng hợp:** giả định refresh mỗi 15 phút nên `R=96` lần/ngày, mỗi refresh 0,09 USD, storage/ops 2,40 USD/ngày, phục vụ từ bảng nhỏ 0,001 USD/lượt:

```text
C_materialized = 96 × 0.09 + 12000 × 0.001 + 2.40
               = 8.64 + 12.00 + 2.40
               = 23.04 USD/ngày
```

Với những giá tự đặt, materialization rẻ hơn cache (**23,04 so với 34,62 USD/ngày**), nhưng chỉ được chọn nếu **freshness, tính đúng, giới hạn tài nguyên và nhu cầu truy vấn** đều đạt. Một query ad hoc về cột không có trong bảng gold có thể vẫn phải đọc trực tiếp silver.

### 3.3. Chi phí biến đổi theo hành vi và thời gian

Khối lượng query thường không đều. Một dashboard nhiều người mở cùng giờ có thể gây peak concurrency và queueing, dù số yêu cầu/ngày không lớn. Cần so:

- Chi phí trung bình **và** chi phí lúc cao điểm.
- p50/p95/p99 latency, queue wait, cold start, timeout.
- Tỷ lệ cache hit theo **query template**, tenant, giờ cao điểm và version dữ liệu.
- Tần suất nguồn thay đổi và số lần cache invalidated.
- Số lượt refresh **thành công**, refresh thất bại/retry và backlog.
- Chi phí tính thêm để phục vụ truy vấn chưa nằm trong aggregate.

Lập mô hình theo ngày thường, cuối tháng/quý, đợt backfill và chiến dịch tải đột biến; không extrapolate từ một giờ thử nghiệm duy nhất.

## 4. Chọn phương án theo SLO và kiểu truy vấn

Một quyết định hợp lý thường tuân theo thứ tự: **đúng dữ liệu → đúng độ tươi → đủ latency/tính sẵn sàng → tối thiểu hóa chi phí**.

| Đặc trưng | Direct query | Result cache | Bảng materialized |
| --- | --- | --- | --- |
| Đọc ít, truy vấn khác nhau | Thường tốt | Hit thấp, có thể thừa tầng | Không hiệu quả nếu nhiều biến thể |
| Dashboard rất nhiều truy cập cùng tham số | Compute lặp, dễ đắt | Rất phù hợp nếu freshness cho phép | Rất phù hợp khi query có thể tiền tính |
| Dữ liệu cập nhật liên tục và phải nhìn thấy ngay | Phù hợp nếu nguồn/sink đã cập nhật | Invalidation khó, dễ stale | Cần streaming/incremental refresh |
| Logic tổng hợp phức tạp, được dùng chung | Có thể quá tốn | Giảm lặp nhưng kết quả riêng từng key | Tiền tính và chuẩn hóa metric |
| Truy vấn ad hoc trên nhiều cột | Linh hoạt | Cardinality khóa cao | Có thể không đủ dimension |
| Dữ liệu có tenant và row-level policy | Query engine có thể áp chính sách | Cần key/access control chính xác | Bảng phục vụ phải giữ semantics quyền |
| Yêu cầu truy vấn cực thấp về độ trễ | Phụ thuộc engine | Hit rất nhanh, miss vẫn chậm | Serving table nhỏ thường nhanh |
| Dữ liệu ít người dùng vào giờ thấp điểm | Không phải trả cache instance luôn bật | Chi phí cache cố định có thể lãng phí | Refresh lịch cố định cũng lãng phí |

**SLO là ràng buộc cứng của bài toán**, không chỉ một yếu tố cộng điểm. Một giải pháp 23 USD/ngày mà quá cũ so với hợp đồng không thể “thắng” giải pháp 40 USD/ngày đáp ứng yêu cầu.

### 4.1. Phân biệt freshness ở nguồn và freshness của cache

Đặt:

- `L_ingest`: độ trễ đưa sự kiện tới bảng nguồn có thể đọc.
- `T_refresh`: khoảng cách tối đa giữa hai đợt refresh/invalidations, trong điều kiện lịch chạy không lỗi.
- `D_refresh`: thời gian chạy và publish bản refresh.
- `L_serve`: độ trễ phục vụ, thường nhỏ so với chu kỳ refresh nhưng vẫn cần đo.

**Ước lượng trên an toàn ở điều kiện lý tưởng** cho dữ liệu mới nhất trong materialization theo lịch:

```text
data_staleness_upper_bound ≈ L_ingest + T_refresh + D_refresh
```

Ví dụ nguồn trễ tối đa **2 phút**, refresh mỗi **15 phút**, job chạy và publish không quá **1 phút**: dữ liệu có thể chậm khoảng **18 phút** khi mọi điều kiện giữ đúng. Nếu consumer chấp nhận **20 phút** thì có thể phù hợp; nếu bắt buộc **2 phút** thì phương án này không đạt. Lịch refresh bị lỗi, job backlog hoặc dữ liệu sự kiện đến muộn vượt cam kết sẽ làm giới hạn thực tế lớn hơn; không coi công thức đơn giản là SLO bảo đảm.

Với cache TTL 5 phút, trong cấu hình đơn giản chỉ tự hết hạn, dữ liệu phục vụ có thể cũ thêm tối đa xấp xỉ TTL kể từ lúc populate **cộng với độ trễ của nguồn tại thời điểm đó**. Cache dạng sliding expiration, stale-while-revalidate hoặc cache đa tầng có thể cho staleness lớn hơn nhiều nếu không có giới hạn rõ ràng.

### 4.2. Các câu hỏi định lượng trước khi quyết định

1. Consumer cần dữ liệu mới tối đa bao nhiêu phút tính từ **event time hay publish time**?
2. Latency mục tiêu là p95 hay p99? Có yêu cầu tránh cold start không?
3. Mỗi ngày có bao nhiêu **distinct query keys** chứ không chỉ tổng lượt truy vấn?
4. Đầu vào cập nhật bao nhiêu lần/ngày, theo batch hay streaming/CDC?
5. Câu hỏi nghiệp vụ có aggregate/grain ổn định không? Có thể tái sử dụng cùng một bảng gold không?
6. Tính chi phí sau retry, invalidation, network egress và cache storage đã đủ chưa?
7. Kết quả được phân quyền theo tenant, vai trò, row policy hoặc quyền thay đổi theo thời gian không?
8. Khi refresh thất bại hoặc cache miss hàng loạt, có phương án degration an toàn và giới hạn ngân sách không?

## 5. Thiết kế cache đúng ngữ nghĩa, không chỉ TTL

### 5.1. Cache key và vùng bảo mật

Một cache key đúng phải biểu thị **đầy đủ các yếu tố có thể làm kết quả khác nhau**:

```text
cache_key = hash(
  normalized_query_or_endpoint,
  sorted_typed_parameters,
  tenant_and_authorization_scope,
  relevant_dataset_version,
  metric_contract_version,
  timezone_and_units,
  optional_user_specific_policy_context
)
```

Đây là **mô hình thiết kế**, không phải lời khuyên hash ID khách hàng rồi xem như đã ẩn danh. Với dữ liệu có row-level security, cache kết quả tính bằng quyền admin **không được** tái sử dụng cho người dùng chỉ có quyền một khu vực. Nếu chính sách truy cập đổi, dữ liệu bị xóa theo yêu cầu chủ thể hoặc schema đổi, cần invalidation/revocation tương ứng; TTL đơn thuần có thể không đủ.

Các điểm cần kiểm tra:

- **Cross-tenant leakage:** hai tenant không dùng chung kết quả trừ khi được xác nhận dữ liệu công khai giống nhau.
- **Role changes:** user bị thu hồi quyền không thể tiếp tục lấy kết quả cache cũ.
- **SQL parameters:** chuẩn hóa thứ tự parameter, kiểu số, timezone và optional filter; không ghép raw SQL rồi bỏ sót ngữ nghĩa.
- **Data version:** cache key gắn snapshot/commit version hoặc invalidation signal để tránh dùng kết quả của version cũ sau publish.
- **Sensitive data:** hạn chế payload PII trong cache, mã hóa, kiểm soát thời gian lưu và xóa đúng scope.

### 5.2. Cache hit hữu ích và cache miss

Không phải mọi “hit” là thành công. Một hit quá hạn hoặc vượt quyền là **lỗi đúng đắn** chứ không phải cải thiện hiệu năng.

| Metric | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| `cache_hit_rate` | Hits / (hits + misses) theo phạm vi đo | Hệ thống có thể tính cả stale hits |
| `valid_hit_rate` | Hits còn freshness và quyền phù hợp / tổng yêu cầu | Cần quan sát thực/kiểm toán |
| `cache_miss_cost` | Chi phí miss gồm query nguồn và populate | Miss burst có thể làm giá tăng vọt |
| `eviction_rate` | Bản ghi bị loại do dung lượng/policy | Eviction cao làm hit giảm |
| `cache_stale_serves_total` | Số lần trả dữ liệu vượt freshness | Không được âm thầm gộp thành hit tốt |
| `cache_refresh_failed_total` | Lần refresh/invalidation lỗi | Có thể kéo dài staleness |
| `cache_storage_bytes` | Bộ nhớ/dung lượng cache | Dùng để tính chi phí cố định |
| `cache_key_cardinality` | Số khóa phân biệt | Cardinality quá cao gây thrashing |

### 5.3. Bốn phương án cập nhật và vô hiệu hóa

| Cách | Khi dùng | Rủi ro chính |
| --- | --- | --- |
| **TTL / time-based expiry** | Dữ liệu ít thay đổi, cho phép stale tối đa dự báo được | TTL không đồng nghĩa dữ liệu đã mới ở source |
| **Write-through** | Đường ghi đi qua cache và nguồn với logic nhất quán | Cần xử lý transaction/rollback giữa hai nơi |
| **Event/CDC invalidation** | Có sự kiện update/delete đáng tin cậy | Mất event hoặc lag làm dữ liệu cũ được phục vụ |
| **Versioned cache** | Có dataset snapshot/version và publish event | Cần quản lý version, chuyển đổi và dọn key cũ |

Có thể kết hợp versioned cache và TTL làm giới hạn phụ. Khi CDC update/del xảy ra, invalidation phải tính đến những query key chứa bản ghi thay đổi. Nếu không biết key nào phụ thuộc bản ghi, có thể vô hiệu hóa nhóm theo partition/tenant hoặc version dữ liệu thay vì cố xóa từng entry.

**Cache stampede:** nhiều request cùng miss sau khi TTL hết có thể đồng thời quét cùng bảng lớn. Dùng request coalescing/singleflight, timeout, jitter TTL, giới hạn concurrency và warming có ngân sách. Không để job refresh vô hạn chiếm compute chỉ để giữ hit ratio đẹp.

### 5.4. Khi cache không hợp lệ

Các trường hợp cần bỏ qua/thu hồi cache hoặc trả lỗi có kiểm soát:

- Có dữ liệu phải xóa theo chính sách riêng tư/retention nhưng cache cũ còn giữ.
- Kết quả vi phạm contract hoặc data quality gate.
- User/tenant mất quyền, row filter hoặc masking policy thay đổi.
- Bảng nguồn đã publish snapshot mới nhưng cache key không encode version phù hợp.
- SLO không cho phép dữ liệu cũ, dù truy vấn trực tiếp đắt.
- Cache entry chứa kết quả sai về đơn vị tiền, timezone hoặc business definition.

**Stale-while-revalidate** chỉ là lựa chọn phục vụ khi hợp đồng cho phép trả dữ liệu cũ **có giới hạn** và được hiển thị đúng nhãn; không được áp vô điều kiện cho quyết định tài chính/hệ thống tự động.

## 6. Tối ưu truy vấn trực tiếp trước khi mua thêm cache

Một cache được đặt phía trước một truy vấn có query plan tồi có thể che triệu chứng mà không khắc phục nguyên nhân. Cache miss, kiểm thử ad hoc và backfill vẫn phải chạy truy vấn đó. Vì vậy, trước khi thêm tầng hạ tầng, hãy xem query profile.

### 6.1. Những phép tối ưu thường có ích

| Thủ thuật | Tác dụng | Điều phải kiểm chứng |
| --- | --- | --- |
| **Partition pruning** | Giảm tập file/partition cần đọc | Bộ lọc có dùng đúng cột partition không? |
| **Column pruning** | Tránh tải cột không cần thiết | Có `SELECT *` hay schema quá rộng không? |
| **Statistics/optimizer** | Giúp engine chọn join/scan plan | Statistics và optimizer version còn phù hợp không? |
| **Clustering/sorting/index** | Giảm data scanned hoặc tăng locality theo truy vấn | Định dạng và engine có hỗ trợ không? Chi phí bảo trì? |
| **File compaction** | Giảm overhead mở nhiều file nhỏ | Có ảnh hưởng update/streaming/time travel không? |
| **Join strategy** | Hạn chế shuffle/scan quá lớn | Dimension đủ nhỏ để broadcast? Có data skew? |
| **Incremental ingestion** | Không xử lý lại toàn bộ bảng nếu chỉ thêm batch mới | Update/delete và late events được xử lý đúng chưa? |
| **Predicate pushdown** | Đẩy filter xuống nguồn/columnar reader | Connector thực có pushdown không? |
| **Autoscaling/warehouse sizing** | Giảm queueing và compute lãng phí | Giá peak, idle, concurrency, warm-up |
| **Query templating** | Cho consumer dùng metric/SQL chuẩn | Không làm lộ dữ liệu qua tham số hoặc dynamic SQL |

Ví dụ hai câu truy vấn SQL có cùng ý đồ nhưng đặc điểm scan khác nhau:

```sql
-- Thường kém hiệu quả: đọc mọi cột, không giới hạn kỳ dữ liệu.
SELECT *
FROM silver.orders;

-- Có thể hiệu quả hơn nếu partition/pruning tương thích:
SELECT
  region_id,
  COUNT(*) AS order_count,
  SUM(amount_vnd) AS revenue_vnd
FROM silver.orders
WHERE business_date >= DATE '2026-12-01'
  AND business_date < DATE '2026-12-16'
  AND status = 'completed'
GROUP BY region_id;
```

Không kết luận câu thứ hai luôn nhanh trên mọi hệ thống. Phải xem `EXPLAIN`/query profile, partition specs, bytes scanned, query plan, shuffle, độ chọn lọc filter và số lượng consumer. Truy vấn tập con này **không** tương đương với `SELECT *` về kết quả; ví dụ chỉ minh họa việc yêu cầu bài toán được giới hạn rõ giúp engine bớt công việc.

### 6.2. Spark và lakehouse

Với Spark, chú ý:

- Quy mô shuffle, broadcast join, data skew, task spill, cluster startup và executor utilization.
- Adaptive Query Execution (AQE) khi phiên bản/cấu hình hỗ trợ; cần đo plan thực tế chứ không giả định tự sửa mọi vấn đề.
- Định dạng cột Parquet/ORC, partitioning hợp lý, số file nhỏ, compaction và chiến lược clustering tương thích format.
- Cache/persist DataFrame chỉ hữu ích khi tái sử dụng trong **cùng môi trường thực thi** đủ lâu; nó không mặc nhiên phục vụ BI từ session Spark khác.
- Với streaming, state store và watermark phục vụ processing correctness; không nên tăng checkpoint interval hoặc bỏ watermark tùy ý chỉ để giảm compute.

Đặc biệt, chia quá nhiều partition nhỏ có thể làm metadata/listing/commit overhead cao, trong khi partition quá thô làm scan rộng. Chọn theo query pattern, data size, cardinality và chi phí bảo trì.

### 6.3. dbt và mô hình phân tích

dbt giúp định nghĩa mô hình chuẩn và kiểm thử, nhưng `materialized='table'`, `incremental` hay `view` có **semantics và chi phí khác nhau** tùy adapter:

- **View:** thường thực hiện logic khi consumer truy vấn, chưa chắc tiết kiệm compute; đôi khi engine có query rewrite/cache riêng.
- **Table:** tạo kết quả đã tính; query đọc nhanh hơn nhưng phát sinh build/refresh và storage.
- **Incremental:** xử lý một phần dữ liệu mới/cập nhật, cần unique key, strategy, late events/CDC deletes và cơ chế backfill.
- **Materialized view của warehouse:** có thể được engine tự refresh/duy trì theo khả năng; phải đo refresh cost, query rewrite và giới hạn hỗ trợ của engine cụ thể.

Không gọi mọi bảng dbt là “cache”; bảng gold có thể là **dữ liệu đã được biến đổi và công bố có hợp đồng**, với chất lượng và lineage riêng.

## 7. Thiết kế tiền tính toán an toàn với dữ liệu nghiệp vụ

Giả sử dashboard cần doanh thu theo ngày và vùng. Một mô hình aggregate có thể là:

```sql
-- SQL minh họa cho grain: một hàng / business_date / region_id.
-- business_date đã được chuẩn hóa múi giờ trước đó.
SELECT
  business_date,
  region_id,
  COUNT(DISTINCT order_id) AS completed_orders,
  SUM(amount_vnd) AS revenue_vnd
FROM silver.orders
WHERE status = 'completed'
GROUP BY business_date, region_id;
```

Để query này đúng, contract cần xác nhận `silver.orders` có một bản ghi cuối cùng cho mỗi đơn theo grain đã chọn, `amount_vnd` là số tiền đúng và các trạng thái được xử lý theo quy tắc nghiệp vụ. `COUNT(DISTINCT order_id)` không tự sửa việc `SUM(amount_vnd)` bị nhân do join hoặc duplicate rows. Trước khi materialize, phải kiểm tra uniqueness, null, refunds/cancellations, timezone và currency.

### 7.1. Sơ đồ refresh có quality gate

```mermaid
flowchart LR
    A["Bronze / Silver"] --> B["Incremental refresh: dbt hoặc Spark"]
    B --> C["Bảng ứng viên chưa publish"]
    C --> D{"Contract + reconciliation"}
    D -- "FAIL" --> E["Giữ phiên bản tốt cuối / cảnh báo"]
    D -- "PASS" --> F["Atomic publish / version pointer"]
    F --> G["Serving aggregate"]
    F --> I["Invalidate/version cache"]
    G --> H["BI / API consumers"]
```

**Nguyên tắc publish:** compute bảng mới trước, kiểm chứng nó, sau đó chuyển sang phiên bản phục vụ theo thao tác an toàn mà engine hỗ trợ. Không ghi đè bảng đang được BI truy vấn giữa chừng nếu không có transaction/snapshot semantics rõ. Khi quality gate thất bại, policy cần định nghĩa giữ last-known-good bao lâu và khi nào phải trả cảnh báo “stale” thay vì số liệu tưởng như đang mới.

### 7.2. Incremental refresh và dữ liệu đến muộn

Nếu chỉ xử lý ngày hiện tại, sự kiện ngày hôm qua đến muộn hoặc một CDC delete về đơn cũ sẽ không được phản ánh. Thiết kế các yếu tố:

1. **Watermark/offset:** xác định phần nguồn mới và trạng thái tiến độ.
2. **Lookback window:** tính lại cửa sổ đủ để bắt late events theo SLA nguồn; đừng đặt 3 ngày tùy ý nếu độ trễ thực tế lớn hơn.
3. **Idempotent merge:** dùng business key và version/sequence khi cần, không chỉ append.
4. **CDC update/delete:** thay đổi doanh thu ngày cũ hoặc xóa bản ghi phải làm mới đúng group bị ảnh hưởng.
5. **Refresh failure/retry:** có run ID, commit marker, dry-run và chặn publish sai.
6. **Snapshot freshness:** lưu `computed_at`, `source_watermark` và `data_version` tách biệt.
7. **Reconciliation:** đối soát số đơn, tổng tiền theo group, duplicate key và contract sau mỗi lượt quan trọng.
8. **Backfill:** khi đổi business logic/SQL, có kế hoạch rebuild đầy đủ hoặc incremental migration có kiểm chứng.

Nếu nguồn có update vào nhiều partition quá khứ, chi phí incremental có thể gần bằng full refresh; lúc này materialization không còn hiệu quả như ước lượng ban đầu.

### 7.3. Kết hợp cache với bản materialized

Khi bảng gold publish version `v103`, tầng cache có thể dùng version này trong key. Lượt refresh tới version `v104` khiến request mới sử dụng key khác, còn entry cũ được dọn theo TTL/invalidation. Cách này giảm nguy cơ cache vẫn đọc bản cũ nhưng cần quản lý storage và sự kiện invalidation đầy đủ.

Khi báo cáo tài chính yêu cầu audit, mỗi kết quả nên truy vết được tới: metric definition version, input snapshot/partition, dbt/Spark run ID, thời gian publish, phiên bản bảng, và consumer refresh time. Giá rẻ mà không biết đã dùng phiên bản nào sẽ tạo chi phí điều tra lớn khi số liệu sai.

## 8. Đánh giá bằng thử nghiệm có đối chứng

Không quyết định dựa vào một lần `EXPLAIN` hoặc dự báo chi phí trên giấy. Xây một thực nghiệm nhỏ đủ đại diện.

### 8.1. Thiết kế thí nghiệm

- **Chọn workload:** 3–5 query template hoặc nhóm consumer tạo phần lớn tiền compute, kèm mẫu ad hoc.
- **Lấy baseline:** số request, tham số, concurrency, latency p50/p95/p99, bytes scanned, compute time và bill thực.
- **Cố định input:** cùng snapshot/partition, metric definition, timezone, filter và quyền; tránh so hai bản trên dữ liệu khác nhau.
- **Tạo ba biến thể:** direct tối ưu, cache có TTL/invalidation, precompute có lịch refresh và quality gate.
- **Chạy đủ chu kỳ:** giờ cao điểm, giờ vắng, ngày kết sổ, late events và kịch bản một refresh thất bại.
- **So kết quả:** row-level/aggregate có cùng grain, freshness source–serving, quyền và data contract.
- **Đo chi phí:** compute query, refresh, storage, idle, network, retry, vận hành; phân bổ cùng cửa sổ.
- **Ra quyết định:** loại phương án không đạt correctness/SLO trước khi xếp hạng TCO.

Một *comparison contract* ghi rõ `experiment_id`, version artifact, input snapshot, workload mix, query count, tỷ lệ tham số trùng, giới hạn latency/freshness, giá đã giả định hoặc bill thực và người duyệt. Không trộn kết quả từ các thời điểm khác nhau rồi xem là A/B test đáng tin.

### 8.2. A/B canary và shadow

Có thể cho cache hoặc aggregate chạy ở **shadow mode** để đo cost và đối chiếu mà chưa phục vụ dữ liệu cho user. Với canary thật, chuyển một nhóm consumer/tenant/partition nhỏ sau khi xác minh quyền truy cập và kết quả, rồi quan sát latency, freshness, error rate và bill. Khi shadow đọc production, phải dùng quyền chỉ đọc và sink cô lập; không tạo side effect hay chiếm quá nhiều tài nguyên của workload chính.

**Khi rollback:** tắt route tới cache/aggregate và quay về direct query hoặc last-known-good phù hợp; nhưng không mặc định direct query chịu được toàn bộ peak traffic. Cần capacity guard, rate limit, timeout/circuit breaker và thông báo degrade nếu không đáp ứng được SLO.

### 8.3. Minh họa Python cho so sánh chi phí

Đoạn code minh họa thuật toán tính toán với các đơn vị **USD/ngày**:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class DailyCosts:
    requests: int
    direct_per_query: float
    cache_hit_ratio: float
    cache_hit_per_query: float
    cache_fixed: float
    refreshes: int
    materialized_refresh: float
    materialized_query: float
    materialized_fixed: float

def evaluate(c: DailyCosts) -> dict[str, float]:
    if c.requests < 0 or not 0 <= c.cache_hit_ratio <= 1:
        raise ValueError("Invalid workload volume or hit ratio")
    if min(
        c.direct_per_query, c.cache_hit_per_query, c.cache_fixed,
        c.materialized_refresh, c.materialized_query, c.materialized_fixed
    ) < 0 or c.refreshes < 0:
        raise ValueError("Cost inputs must be nonnegative")

    direct = c.requests * c.direct_per_query
    cache = (
        c.requests * c.cache_hit_ratio * c.cache_hit_per_query
        + c.requests * (1 - c.cache_hit_ratio) * c.direct_per_query
        + c.cache_fixed
    )
    materialized = (
        c.refreshes * c.materialized_refresh
        + c.requests * c.materialized_query
        + c.materialized_fixed
    )
    return {
        "direct_usd": round(direct, 2),
        "cache_usd": round(cache, 2),
        "materialized_usd": round(materialized, 2),
    }

sample = DailyCosts(
    requests=12000, direct_per_query=0.012,
    cache_hit_ratio=0.85, cache_hit_per_query=0.0001,
    cache_fixed=12.0,
    refreshes=96, materialized_refresh=0.09,
    materialized_query=0.001, materialized_fixed=2.40,
)
assert evaluate(sample) == {
    "direct_usd": 144.00,
    "cache_usd": 34.62,
    "materialized_usd": 23.04,
}
```

Đoạn code cố ý giản lược `c_m = c_d`; production có thể phải tính riêng phí populate, egress, reserved capacity, storage, retries và workload theo nhiều phân khúc. Tính tiền thực thường nên dùng decimal và quy tắc rounding của hóa đơn thay vì float; ở đây float đủ để diễn giải mô hình giáo dục. **Giá thấp nhất trong output không tự chọn được phương án** nếu freshness/latency/security không đạt.

## 9. Theo dõi hiệu năng và chi phí liên tục bằng DataOps

Một lần tối ưu hôm nay có thể mất tác dụng khi số tenant, query cardinality, schema, thời gian refresh hoặc mức dữ liệu tăng. Do đó cần quan sát cả **hiệu năng, chất lượng và hóa đơn**.

| Nhóm | Metric | Câu hỏi |
| --- | --- | --- |
| Serving | `query_requests_total` theo template/consumer | Ai gây tải? Có mùa vụ không? |
| Serving | `query_latency_p95_ms`, `query_latency_p99_ms` | Consumer có đạt SLO không? |
| Query engine | `bytes_scanned_total`, `compute_seconds`, queue time | Tốn ở scan, CPU hay chờ? |
| Cache | `valid_hit_rate`, `cache_miss_burst` | Hit thật hay stale/unauthorized? |
| Cache | `cache_storage_bytes`, `cache_refresh_cost_usd` | Có lợi sau chi phí cố định? |
| Materialization | `refresh_duration_seconds`, `refresh_cost_usd` | Chi phí precompute theo kỳ |
| Data quality | `contract_test_failures`, `reconciliation_diff_rows` | Cách tối ưu có làm sai dữ liệu? |
| Freshness | `source_lag_seconds`, `serving_data_age_seconds` | Có đáp ứng độ mới đã cam kết? |
| Operational | `retry_count`, `refresh_backlog`, `publish_failures` | Lỗi làm chi phí và staleness tăng bao nhiêu? |
| FinOps | `total_workload_cost_usd`, `cost_per_1k_valid_responses` | Hiệu quả đầu ra có cải thiện? |

**Nhãn metric phải có chọn lọc.** Không gắn raw `user_id` hoặc query SQL chứa PII làm nhãn độ đa dạng cao; dùng consumer group, query template, environment, dataset và các nhóm đã được duyệt. Mọi đồ thị chi phí cần làm rõ **billing period** và chi phí phân bổ hay ước tính.

### 9.1. Alert hữu ích

- Tổng tiền compute vượt ngân sách/ngưỡng baseline theo workload.
- Cache hit ratio giảm cùng lúc query load và miss cost tăng.
- Cửa sổ materialization hết hạn nhưng refresh vẫn chưa thành công.
- Bản aggregate được publish dù data quality gate không đạt.
- Bảng nguồn tăng kích thước khiến bytes scanned/query tăng bất thường.
- Concurrent miss gây quá tải warehouse; latency p95 vượt SLO.
- Storage cache/snapshot tăng nhanh mà không có TTL/retention.

Không chỉ alert theo “USD/ngày tăng”: lượng truy vấn tăng gấp đôi có thể làm tổng chi phí tăng nhưng **giá trên mỗi yêu cầu hợp lệ giảm**. Ngược lại, tổng tiền giảm nhờ cache trả dữ liệu stale là giảm chất lượng chứ không phải tối ưu tốt.

### 9.2. Quy trình tối ưu lặp

```mermaid
flowchart LR
    A["Đo workload + SLO + bill"] --> B["Tìm query/cost hotspot"]
    B --> C["Tối ưu SQL / storage layout"]
    C --> D["Tính direct/cache/materialization"]
    D --> E["Shadow benchmark + data tests"]
    E --> F{"SLO, quality, cost đạt?"}
    F -- "Không" --> B
    F -- "Có" --> G["Canary và promote"]
    G --> H["Monitor chi phí + staleness"]
    H --> A
```

Luôn ghi owner, experiment ID, baseline, dự báo tiết kiệm, chi phí thực sau rollout và date review. Tránh tối ưu một pipeline bằng cách chuyển compute sang warehouse khác mà không ghi nhận chi phí chung của toàn nền tảng.

## 10. Những sai lầm thường gặp

| Nhận định sai | Cách nhìn đúng |
| --- | --- |
| “Query nào cũng cache vì cache luôn rẻ” | Cache có fixed cost, miss, invalidation và quyền truy cập; hit thấp dễ lỗ |
| “Hit ratio 90% là thành công” | Kiểm tra valid hit, p95 miss, freshness, data quality và tổng chi phí |
| “Cứ refresh mỗi 15 phút nghĩa là dữ liệu mới tối đa 15 phút” | Cộng ingestion lag, scheduling delay, job duration, queue và lỗi refresh |
| “Materialized view không tốn compute truy vấn” | Còn cost refresh, serving query, storage, maintenance, network |
| “Truy vấn trực tiếp đồng nghĩa realtime” | Dữ liệu upstream có thể đã cũ; engine không tự nạp sự kiện |
| “Tối ưu SQL bằng cache rồi không cần EXPLAIN” | Miss và ad hoc vẫn trả giá query plan xấu |
| “Bảng gold đã tổng hợp thì không thể sai” | Duplicates, CDC delete, late events, định nghĩa metric vẫn gây sai |
| “Cache theo SQL text là đủ để bảo mật” | Cần tenant/role/policy scope, version và revocation đúng |
| “Giảm một nửa scan bytes thì hóa đơn giảm một nửa” | Billing model, minimum charge, idle/warehouse credits và network có thể khác |
| “Rollback về direct query lúc nào cũng an toàn” | Direct query có thể không gánh peak load; cần capacity và rate limit |
| “Chỉ cần tối ưu chi phí của Spark” | Warehouse query, object storage, metadata, BI cache và egress cũng cần tính |

## 11. Bài tập thực hành: lựa chọn cách phục vụ dashboard

Một nhóm phát triển dashboard tổng hợp doanh thu trên lakehouse. Có ba phương án: **A. direct query**, **B. cache kết quả**, **C. bảng gold được refresh bằng Spark/dbt**.

Các giả định cho **một ngày**:

| Tham số | Giá trị |
| --- | ---: |
| Tổng request dashboard | 12.000 |
| Chi phí mỗi direct query | 0,012 USD |
| Cache hit ratio kỳ vọng | 85% |
| Chi phí mỗi cache hit | 0,0001 USD |
| Chi phí cache miss | Bằng direct query |
| Refresh, storage và vận hành cache | 12 USD/ngày |
| Refresh bảng gold | 96 lần/ngày |
| Compute mỗi refresh bảng gold | 0,09 USD |
| Chi phí serving mỗi request từ gold | 0,001 USD |
| Storage/ops bảng gold | 2,40 USD/ngày |
| Upstream ingestion lag tối đa trong điều kiện thử | 2 phút |
| Job refresh gold + publish tối đa | 1 phút |
| SLO freshness của Dashboard Finance | Không quá 20 phút |
| SLO freshness của API realtime độc lập | Không quá 2 phút |

**Yêu cầu:**

1. Tính tổng chi phí của ba phương án trong kỳ và số USD/ngày có thể tiết kiệm so với direct.
2. Tính hit ratio tối thiểu để cache rẻ hơn direct theo mô hình `c_m = c_d`. Nếu hit thực chỉ là **5%** thì phương án cache còn rẻ hơn không? Ghi phép tính.
3. Với lịch gold refresh mỗi **15 phút**, ước tính upper bound freshness khi ingestion lag 2 phút và refresh duration 1 phút. Phương án gold có đạt SLO dashboard 20 phút không? Có đạt SLO API realtime 2 phút không?
4. Nếu direct được tối ưu còn **0,004 USD/query**, so sánh lại chi phí direct với phương án cache **khi mọi giả định cache khác giữ nguyên**, nhưng miss dùng chi phí mới. Có nên quyết định chỉ bằng tiền?
5. Kể tên ít nhất năm loại metric/bằng chứng cần đo trước khi rollout, gồm cả chất lượng dữ liệu, consumer, security và p95 latency.
6. Nếu warehouse không sẵn sàng trong 10 phút đúng giờ refresh, hệ thống được phép phục vụ bản cũ ra sao và làm thế nào để không đánh lừa người dùng về freshness?
7. Khi phát hiện một yêu cầu xóa dữ liệu khách hàng hoặc thu hồi quyền truy cập, cần xử lý kết quả cache và bảng materialized như thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Phương án A: `12.000 × 0,012 = 144,00 USD/ngày`. Phương án B: `1.800 × 0,012 + 10.200 × 0,0001 + 12 = 34,62 USD/ngày`. Phương án C: `96 × 0,09 + 12.000 × 0,001 + 2,40 = 23,04 USD/ngày`. Tiết kiệm tương ứng B: **109,38** và C: **120,96 USD/ngày** theo dữ kiện tự đặt.
- `h_min = 12 / (12.000 × (0,012 − 0,0001)) ≈ 8,40%`. Nếu `h=5%`: miss `11.400 × 0,012 = 136,80`; hit `600 × 0,0001 = 0,06`; fixed 12; tổng **148,86 USD/ngày**, đắt hơn direct 144.
- Ước lượng upper bound khi mọi giả định hoạt động đúng: `2 + 15 + 1 = 18 phút`. Gold **có thể đáp ứng** Dashboard Finance 20 phút, nhưng **không** đáp ứng API 2 phút; cần đo thực tế và cộng buffer khi có scheduling/backlog/failure.
- Direct sau tối ưu: `12.000 × 0,004 = 48,00 USD/ngày`. Cache 85% hit, miss giá mới: `1.800 × 0,004 + 10.200 × 0,0001 + 12 = 20,22 USD/ngày`. Không suy ra B luôn thắng vì còn SLO, dữ liệu stale, peak miss, quyền truy cập và phí chưa đưa vào mô hình.
- Đo `valid_hit_rate`, source/serving freshness, p95/p99 latency hit và miss, bytes scanned, refresh cost, quality contract/aggregate diff, quyền theo tenant, resource contention, retry và bill theo workload.
- Có thể dùng last-known-good với nhãn **stale** và timestamp nếu consumer policy cho phép, có ngưỡng staleness tối đa, thông báo và fallback đã kiểm thử; nếu quá hạn với báo cáo cần đúng thời điểm thì chặn hoặc báo không khả dụng thay vì im lặng.
- Vô hiệu hóa/thu hồi các cache keys liên quan, hạn chế phục vụ entry trước policy, cập nhật hoặc purge bảng materialized theo scope và retention, đối soát downstream; không chờ TTL tự hết nếu nghĩa vụ xóa/thu hồi yêu cầu xử lý sớm hơn.

</details>

## 12. Checklist ra quyết định và triển khai

- [ ] Đã có số liệu workload thật: query volume, distinct keys, peak concurrency và bản đồ consumer.
- [ ] SLO được định nghĩa cho data correctness, freshness, p95/p99 latency và tính sẵn sàng.
- [ ] Query trực tiếp đã được xem xét partition pruning, column pruning, plan, skew, storage layout.
- [ ] Có mô hình TCO nhất quán: compute direct, cache hit/miss, refresh, storage, network, idle, retry và ops.
- [ ] Hit ratio được đo theo **valid hits**, không gộp stale hoặc unauthorized thành thành công.
- [ ] TTL/invalidation, snapshot version, data contract và quyền tenant được tích hợp vào cache.
- [ ] Materialization xử lý late events, CDC update/delete, idempotency và đúng grain nghiệp vụ.
- [ ] Có quality gates trước khi publish phiên bản dữ liệu mới; rollback dùng last-known-good có giới hạn.
- [ ] Mọi phép so sánh dùng cùng snapshot/metric definition/timezone và workload đại diện.
- [ ] Có benchmark đủ giờ cao điểm, failure test, data-quality test và security test.
- [ ] Có kế hoạch phục vụ khi cache miss đồng loạt, refresh lỗi và direct fallback quá tải.
- [ ] Có nhãn `computed_at`, `source_watermark`, `data_version` cho dữ liệu materialized và cache.
- [ ] Metrics, chi phí phân bổ và cảnh báo được theo dõi định kỳ sau rollout.
- [ ] Quyết định chọn phương án được lưu với giả định, phạm vi, người duyệt và thời điểm đánh giá lại.

**Ghi nhớ:** điểm cân bằng tốt nhất không nhất thiết là cách có ít compute nhất. Đó là phương án bảo đảm **dữ liệu đúng, đủ mới, trả lời đủ nhanh, an toàn theo quyền truy cập và có tổng chi phí phù hợp** trên workload thực. Direct query cho tính linh hoạt, cache giảm tính toán lặp và precompute giảm chi phí phục vụ truy vấn ổn định; DataOps giúp đo, kiểm chứng và điều chỉnh sự phối hợp này khi dữ liệu và hành vi consumer thay đổi.
