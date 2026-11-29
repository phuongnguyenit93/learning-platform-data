# Đo hiệu quả cache và chi phí lưu dữ liệu không được truy cập trong Redis

## 1. Vì sao cần đo cả lợi ích và dữ liệu nằm yên

Redis giúp giảm độ trễ và tải lên cơ sở dữ liệu, nhưng việc một lệnh `GET` trả về nhanh không có nghĩa chiến lược cache đang hiệu quả. Một Redis có 90% cache hit vẫn có thể không đạt mục tiêu p99 nếu các request miss đặc biệt chậm; một cache chiếm vài GiB RAM có thể chủ yếu giữ các key chưa bao giờ được đọc lại; hoặc một cache có hit ratio rất cao chỉ đang lưu những dữ liệu mà nguồn vốn trả về rất nhanh.

Trong chương **Thiết kế bộ nhớ đệm**, bài này giải quyết hai câu hỏi gắn với nhau:

1. **Cache thực sự giúp được gì?** Đã giảm bao nhiêu lượt đọc nguồn, thời gian chờ của người dùng, CPU/IO của database và lỗi ở giờ cao điểm?
2. **Cache đang tiêu tốn những gì?** Bao nhiêu bộ nhớ dành cho dữ liệu còn sống nhưng hiếm hoặc không được truy cập, bao nhiêu dữ liệu vô ích đẩy key nóng ra khỏi Redis, và chi phí hạ tầng phát sinh thế nào?

Khác với dữ liệu nghiệp vụ bền vững, bản cache thường có thể tái tạo từ PostgreSQL, dịch vụ HTTP hoặc phép tính gốc. Vì vậy, **giữ một entry chưa có cơ hội được dùng lại không tự động tạo giá trị**. Tuy nhiên, cũng không nên xóa mọi key ít được truy cập: một key hiếm nhưng chi phí tạo lại rất cao hoặc cần cho kịch bản khẩn cấp có thể đáng giữ.

Sau bài học, người học có thể xây một bộ chỉ số cho Redis cache, ước lượng lợi ích thực, phát hiện *cold keys* bằng dữ liệu quan sát phù hợp, tính dung lượng và thời gian lưu lãng phí, rồi đưa ra quyết định về TTL, nạp trước, eviction và ngân sách bộ nhớ. Các ví dụ áp dụng cho Java service dùng Redis String/Hash/Set/Sorted Set làm cache; Redis Streams được phân biệt rõ vì thường có yêu cầu về luồng công việc và lưu bền khác với cache thông thường.

## 2. Phân biệt bốn loại hiệu quả

Một cách đánh giá đúng cần xem nhiều lớp, bởi mỗi chỉ số chỉ phản ánh một phần kết quả.

| Góc nhìn | Câu hỏi | Chỉ số điển hình |
|---|---|---|
| Hiệu quả tra cứu | Bao nhiêu lookup tìm thấy entry? | Lookup hit ratio, miss ratio, bypass/error |
| Hiệu quả dịch vụ | Người dùng và ứng dụng nhanh hơn không? | p50/p95/p99 end-to-end, tỷ lệ timeout/lỗi |
| Hiệu quả giảm tải | Nguồn dữ liệu được giảm việc bao nhiêu? | Origin QPS, CPU, IO, network, truy vấn bị tránh |
| Hiệu quả bộ nhớ/chi phí | Bao nhiêu RAM tạo ra giá trị? | Hot bytes, cold bytes, byte-hours, eviction, cost per useful hit |

Ví dụ cache A đạt hit ratio 98%, nhưng mỗi hit chỉ tiết kiệm 1 ms và cần 20 GiB RAM. Cache B đạt hit ratio 80%, mỗi hit tránh truy vấn tốn 100 ms và chỉ cần 2 GiB RAM. Không thể nói A tốt hơn chỉ dựa trên hit ratio.

Một entry còn trong Redis nhưng không được đọc lại trong cửa sổ quan sát gọi là **cold entry theo cửa sổ đó**. Cold theo 24 giờ chưa chắc cold theo 30 ngày; một khóa tháng dùng trong báo cáo cuối tháng có thể có lợi dù ít truy cập trong ngày thường. Vì vậy phải chọn cửa sổ đo phù hợp với chu kỳ nghiệp vụ.

### Cache hit không đồng nghĩa “hit hữu ích”

Một lookup được Redis trả giá trị có thể vẫn là kết quả sai hoặc kém giá trị:

- Giá trị đã stale nhưng ứng dụng chấp nhận nhầm.
- Key thiếu dimension tenant, quyền hoặc phiên bản schema, dẫn tới trả sai dữ liệu.
- Deserialize lỗi khiến ứng dụng phải đọc lại nguồn.
- Key có mặt nhưng ứng dụng vẫn phải đọc đầy đủ từ database để quyết định giao dịch.

Do đó nên phân biệt **hit kỹ thuật** với **hit hữu ích**: một hit hữu ích phải trả về kết quả hợp lệ, tuân thủ freshness và thực sự tránh được ít nhất một phần công việc nguồn theo thiết kế. Nên đo cả hai; tránh tự suy rằng mọi `keyspace_hits` là lượt đọc DB tiết kiệm được.

## 3. Thiết lập ranh giới và cửa sổ đo

Trước khi thu thập số liệu, mô tả một **đơn vị đo** ổn định:

- **Luồng nghiệp vụ:** ví dụ `GET /products/{id}` và `GET /rankings?region=...`.
- **Cache family:** ví dụ `product_detail`, `homepage_summary`, `regional_ranking`; không dùng tên key chứa PII trong label metric.
- **Lookup:** mỗi lần ứng dụng tra cứu Redis theo một key; một request có thể tạo nhiều lookup.
- **Đường phục vụ:** `HIT`, `MISS`, `BYPASS`, `CACHE_ERROR`, và khi có tính năng riêng thì `STALE_SERVED`.
- **Cửa sổ:** 5 phút để phát hiện đột biến, 1 giờ cho vận hành, 7 hoặc 28 ngày để quyết định retention/capacity.
- **Mốc traffic:** tải thường, giờ cao điểm, chiến dịch, batch và cold start.

Cùng một endpoint có thể trả ở 20 ms trên hit, 180 ms trên miss và 800 ms khi nguồn quá tải. Báo cáo chỉ “Redis latency trung bình 2 ms” sẽ che mất những vấn đề đó.

Một bảng SLI/SLO mẫu, **con số chỉ minh họa**:

| SLI | Mục tiêu giả định | Nơi đo |
|---|---|---|
| Endpoint latency p99 | ≤ 150 ms trong cửa sổ 7 ngày | API gateway / tracing ứng dụng |
| Tỷ lệ lỗi 5xx + timeout | ≤ 0,2% | Request metrics |
| Lookup hit ratio của `product_detail` | ≥ 90% ở tải ổn định | Instrumentation tại Java |
| Lượt đọc DB cho cùng luồng | Giảm ≥ 70% so với baseline đã chuẩn hóa tải | Database + ứng dụng |
| Freshness violation | 0 với dữ liệu có yêu cầu nghiêm ngặt | Kiểm thử nghiệp vụ / telemetry |
| Bộ nhớ cold theo 7 ngày | ≤ ngân sách do nhóm thống nhất | Phân tích access + memory |
| Tải nguồn khi cache lỗi | Không vượt giới hạn hệ thống nguồn | Load test fallback |

Một SLO dịch vụ có thể đạt dù cache lookup ratio thấp khi database vốn rất nhanh; một mục tiêu hit ratio cao không nên thay thế SLO về trải nghiệm người dùng.

## 4. Tính hit ratio đúng cách

Với một nhóm cache được instrument ở tầng ứng dụng:

```text
lookup_hit_ratio = hits / (hits + misses)
lookup_miss_ratio = misses / (hits + misses)
```

Trong định nghĩa này, `hits` và `misses` là kết quả tra cứu Redis hợp lệ; `BYPASS` và `CACHE_ERROR` được đếm riêng, không âm thầm coi là hit hoặc loại khỏi báo cáo độ tin cậy. Nếu muốn một tỷ lệ theo **mọi cơ hội tra cứu**, có thể dùng `hits / (hits + misses + bypasses + errors)`, nhưng phải gọi rõ tên chỉ số để không so sánh lẫn với lookup hit ratio.

Ví dụ trong 10 phút:

| Kết quả lookup | Số lượt |
|---|---:|
| HIT | 850.000 |
| MISS | 100.000 |
| BYPASS có chủ đích | 30.000 |
| CACHE_ERROR | 20.000 |

Khi đó `lookup_hit_ratio = 850.000 / (850.000 + 100.000) ≈ 89,47%`. Nếu tính cả bypass và error, `effective_hit_share = 850.000 / 1.000.000 = 85%`. Sự khác biệt 4,47 điểm phần trăm cho thấy cần nhìn cả hoạt động lỗi và cơ chế bỏ qua cache.

### Lookup hit ratio khác request-level hit ratio

Một API request tra cứu ba key có thể hai hit và một miss. Theo lookup, tỷ lệ hit là `2/3`; nhưng request vẫn phải đi đường nguồn cho key thứ ba. Nếu SLA dựa trên request thì cần thêm:

```text
full_hit_request_ratio =
  requests_without_any_required_cache_miss /
  eligible_requests
```

Trong hệ thống có multi-key `MGET`, pipeline hoặc nhiều tầng cache (local cache + Redis + database), phải mô tả một lần lookup và một lần cache miss thuộc **tầng nào**. Đừng cộng hit ratio giữa các tầng như cùng một mẫu số.

### Chỉ số từ Redis server

Redis cung cấp các số đếm cộng dồn qua `INFO stats`:

```bash
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO commandstats
```

Trong `INFO stats`, quan sát `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`. `INFO keyspace` báo theo `dbN` số key và thông tin về expire. `INFO commandstats` cho số lần thực hiện và thời gian xử lý các lệnh cụ thể.

Nếu chụp counter ở thời điểm A và B, tính **delta** trong khoảng:

```text
delta_hits = hits_B - hits_A
delta_misses = misses_B - misses_A

redis_server_hit_ratio =
  delta_hits / (delta_hits + delta_misses)
```

Chỉ tính khi các counter cùng phạm vi và không reset. Counter có thể reset sau restart hoặc khi thống kê được đặt lại; nếu xuất hiện delta âm, loại khoảng đo đó hoặc xử lý reset đúng cách. Những counter ở Redis server được chia sẻ bởi nhiều ứng dụng, database logic và key family nên **không cho biết hiệu quả của một endpoint riêng**. Chúng cũng không chứng minh toàn bộ hits đã tránh được query DB.

Trong Redis Cluster, thu thập từng node và cộng **số đếm delta** cùng cửa sổ trước khi lấy tỷ lệ. Không lấy trung bình số học hit ratio giữa các node có lưu lượng rất khác nhau.

## 5. Đo tác động lên độ trễ và tải nguồn

### 5.1. Cần đo end-to-end và phân phối

Một request thường gồm xác thực, logic Java, kết nối Redis, deserialize, database khi miss, serialize response và network. Độ trễ endpoint có thể mô tả:

```text
L_request =
    L_auth + L_app + L_cache_lookup
  + L_origin_when_miss + L_serialize
  + L_network + L_queueing
```

Phép cộng này mô tả các thành phần trong **một request**, không cho phép cộng p99 của từng thành phần để suy ra p99 của tổng. Để đánh giá trải nghiệm, sử dụng histogram hoặc phân phối latency của toàn endpoint, đồng thời phân nhóm theo HIT/MISS/ERROR.

Ví dụ giả định: hit path là 25 ms, miss path là 225 ms, hit ratio là 97%.

```text
Mean latency (mô hình hai đường) =
    0,97 × 25 + 0,03 × 225
  = 31 ms
```

Dù trung bình chỉ 31 ms, 3% request ở 225 ms khiến SLO `p99 ≤ 150 ms` không đạt trong mô hình hai giá trị này. p99 phụ thuộc phân phối thực tế, nên không suy ra được từ mỗi latency trung bình của hai nhóm và tỷ lệ hit.

### 5.2. Tải nguồn còn lại

Với một request chỉ có một lookup và mỗi miss dẫn tới một lần đọc nguồn:

```text
expected_origin_reads_per_second
  ≈ request_rate × (1 - hit_ratio)
```

Nếu 5.000 requests/s với 92% hit thì khoảng 400 lượt đọc nguồn/s. Đây chỉ là ước lượng khi không có refresh, retry, multiple reads, single-flight hay nhiều tầng cache.

Để tính **lợi ích thực**, đo nguồn cùng một workload hoặc traffic cohort:

```text
origin_reads_avoided =
    origin_reads_without_cache_at_comparable_load
  - origin_reads_with_cache_at_comparable_load
```

Với tải không giống nhau, chuẩn hóa bằng `origin_reads / 1.000 eligible_requests`. Nếu có giảm traffic theo mùa hoặc thay đổi query, không gán toàn bộ mức giảm DB QPS cho Redis.

Không chỉ đo QPS. Một truy vấn phức tạp có thể tốn 100 lần CPU so với một truy vấn nhẹ. Do đó nên ghi thêm DB CPU, buffer cache misses, IO, connection pool saturation, latency và error.

### 5.3. Đo hiệu quả có trọng số chi phí

Hit ratio thường đối xử mọi key như nhau, nhưng giá trị của mỗi hit không giống nhau. Có thể xây metric nội bộ như sau:

```text
weighted_avoided_origin_work =
  sum over useful hits (estimated_origin_cost_for_that_key_family)
```

Ví dụ: 100.000 hits trên nhóm A, mỗi lượt tránh một truy vấn 2 ms, tạo khoảng 200.000 ms **thời gian công việc nguồn giả định**; 10.000 hits trên nhóm B, mỗi lượt tránh truy vấn 80 ms, tạo khoảng 800.000 ms. Đây **không phải** thời gian response cộng dồn được người dùng trực tiếp tiết kiệm, vì các request có thể chạy song song và khác load; chỉ nên dùng để định hướng nhóm dữ liệu nào đáng giữ.

Muốn chứng minh lợi ích thật, so sánh nhóm bật/tắt cache ở mức lưu lượng tương đương, cùng điều kiện nguồn, rồi đánh giá latency và tài nguyên.

## 6. “Dữ liệu không được truy cập” nghĩa là gì?

Định nghĩa một **cửa sổ quan sát W** và một tập key **đang hiện diện tại thời điểm chốt**. Các nhóm thường gặp:

| Nhóm | Định nghĩa theo W | Diễn giải |
|---|---|---|
| Hot | Có nhiều lượt đọc hữu ích trong W | Thường mang lại giá trị cao, cần đo miss cost |
| Warm | Có một số lượt đọc trong W | Giá trị tùy chi phí tái tạo và kích thước |
| Cold | Không có lượt đọc được quan sát trong W | Cần điều tra lý do tồn tại |
| Newly created | Vừa tạo, chưa đủ thời gian quan sát W | Không được kết luận vô ích vội |
| Protected/rare | Ít đọc nhưng cần sẵn sàng hoặc dựng lại rất tốn kém | Có thể đáng giữ dù cold |
| Expired/evicted | Không còn hiện diện | Không tính vào bộ nhớ resident hiện tại |

**Cold không đồng nghĩa đã hết TTL.** Key có thể còn sống, dùng RAM và không hề có người đọc; ngược lại, key rất hot có thể bị eviction sớm khi memory pressure. Redis không tự cung cấp bộ đếm truy cập chính xác lịch sử cho từng key bằng một lệnh thông thường.

Để phân tích có căn cứ, cần phân loại theo **cache family và tuổi key**, không chỉ số lượng key. Một nhóm ít entry nhưng mỗi entry 4 MiB có thể gây nhiều lãng phí hơn 100.000 entry nhỏ.

### 6.1. Tỷ lệ cold theo số key và byte

Gọi `K` là tập key resident tại thời điểm đánh giá, `C_W` là những key **không có đọc hữu ích được quan sát trong W**, và `m(k)` là kích thước bộ nhớ ước lượng của key k:

```text
cold_key_ratio(W) =
    count(C_W) / count(K)

cold_byte_ratio(W) =
    sum(m(k) for k in C_W) /
    sum(m(k) for k in K)
```

Hai tỷ lệ có thể khác xa nhau. Cần ghi rõ cách đo access và ước lượng memory, bởi `MEMORY USAGE` cho mẫu cũng không nhất thiết khớp hoàn toàn `used_memory` của instance.

Ví dụ tại thời điểm chốt:

| Phân khúc | Số key | Bộ nhớ đo theo key | Lượt đọc trong 7 ngày |
|---|---:|---:|---:|
| Hot | 8.000 | 35 MiB | Nhiều |
| Warm | 12.000 | 40 MiB | Ít nhưng có |
| Cold | 80.000 | 165 MiB | Không được quan sát |
| **Tổng** | **100.000** | **240 MiB** | |

Khi đó `cold_key_ratio = 80%` và `cold_byte_ratio = 165/240 = 68,75%`. Nếu phần cold chủ yếu được làm nóng trước nhưng không dùng trong 7 ngày, việc giảm nạp trước có thể giải phóng dung lượng. Tuy nhiên trước khi xóa, xác định xem có key phục vụ chiến dịch hay công việc chu kỳ dài hơn bảy ngày.

### 6.2. Đo theo “byte × thời gian”

Một snapshot bộ nhớ cho biết dung lượng tại **một thời điểm**. Chi phí giữ key trong nhiều giờ nên đo **byte-hours/GiB-hours**:

```text
cold_byte_hours(W) =
  integral over W of cold_resident_bytes(t) dt

cold_GiB_hours =
  cold_byte_hours / (1024^3)
```

Ví dụ 165 MiB cold được duy trì ổn định 24 giờ:

```text
165 MiB / 1024 × 24 h ≈ 3,87 GiB-hours
```

Với giá đơn vị giả định 0,04 USD/GiB-hour, giá bộ nhớ quy đổi tuyến tính là khoảng 0,155 USD/ngày **trước replica, overhead và chi phí hạ tầng khác**. Đây chỉ là phép so sánh nội bộ: trong thực tế instance Redis thường được tính giá theo cỡ máy/plan; giảm 165 MiB chưa chắc giảm ngay hóa đơn nếu chưa đổi được loại instance. Vì vậy cần phân biệt **dung lượng có thể thu hồi** và **tiền có thể tiết kiệm**.

Một số lợi ích gián tiếp quan trọng: bớt eviction của key hữu ích, bớt network khi nạp sẵn, bớt CPU serialization, nhỏ hơn thời gian tải dữ liệu khi startup và tăng headroom khi traffic tăng đột ngột.

## 7. Thu thập bằng chứng cold keys với Redis

### 7.1. Những gì Redis đo được

Các lệnh đọc trạng thái thường hữu ích:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli MEMORY STATS

# Chỉ đọc metadata của một key đại diện (trên sandbox/cụm được phép):
redis-cli TYPE 'cache:catalog:v2:item:123'
redis-cli TTL 'cache:catalog:v2:item:123'
redis-cli MEMORY USAGE 'cache:catalog:v2:item:123'
```

Một số trường trong `INFO memory`:

- `used_memory`: bộ nhớ Redis cấp phát cho dữ liệu và chi phí liên quan mà Redis theo dõi.
- `used_memory_dataset` và `used_memory_overhead` (nếu phiên bản cung cấp): phân rã ước lượng theo cách Redis tính.
- `used_memory_rss`: lượng RAM resident của tiến trình ở góc nhìn hệ điều hành, có thể khác `used_memory`.
- `maxmemory`: giới hạn cấu hình Redis dùng trong quyết định eviction, không nhất thiết là tổng RAM máy.
- `mem_fragmentation_ratio`, các chỉ số allocator (nếu có): giúp xem áp lực bộ nhớ, nhưng **không được đồng nhất mọi khác biệt RSS với cold keys**.

`MEMORY USAGE key` trả ước lượng số byte dùng cho một key và giá trị của nó, gồm overhead liên quan. Với dữ liệu lồng nhau, Redis có thể dùng lấy mẫu; cú pháp `MEMORY USAGE key SAMPLES 0` yêu cầu kiểm tra toàn bộ phần tử và có thể tốn tài nguyên. Khi đo production cần giới hạn khối lượng và ưu tiên môi trường thử nghiệm hoặc key mẫu.

### 7.2. LRU idle và LFU frequency là tín hiệu xấp xỉ

Trong cấu hình dùng chính sách LRU hoặc các policy không dùng metadata LFU, Redis có thể cung cấp:

```bash
redis-cli OBJECT IDLETIME 'cache:catalog:v2:item:123'
```

`OBJECT IDLETIME` biểu thị số giây gần đúng kể từ lần đối tượng được truy cập gần nhất, **không phải** sổ lịch sử truy cập từng key. Giá trị phụ thuộc cách Redis duy trì metadata và chính sách eviction; không dùng để kết luận một key “chưa bao giờ được đọc” nếu chỉ có một mẫu chụp. Key có thể được tạo/ghi lại, vừa đổi tuổi và chưa đủ ngày theo dõi.

Khi eviction policy thuộc họ **LFU** (`allkeys-lfu` hoặc `volatile-lfu`), Redis có thể cung cấp:

```bash
redis-cli OBJECT FREQ 'cache:catalog:v2:item:123'
```

`OBJECT FREQ` là một **bộ đếm tần suất xấp xỉ và có cơ chế suy giảm**, không phải tổng lượt đọc chính xác trong 7 ngày. `OBJECT IDLETIME` không khả dụng theo cùng cách khi Redis dùng metadata LFU, và `OBJECT FREQ` không khả dụng nếu không bật chính sách LFU tương ứng.

Có thể khảo sát hot keys qua `redis-cli --hotkeys` khi policy LFU phù hợp, hoặc `redis-cli --bigkeys` để kiểm tra các key có cấu trúc lớn. Các tiện ích này quét keyspace và có chi phí; cần giới hạn thời điểm và tác động trên production. Chúng không tự cung cấp kết luận đáng tin về “không được truy cập trong cả tháng”.

### 7.3. SCAN + MEMORY USAGE là phép lấy mẫu, không phải kiểm kê miễn phí

Nếu cần phân tích key family, một chương trình khảo sát có thể lặp `SCAN` và hỏi `MEMORY USAGE` trên key được chọn. Ví dụ chạy **chỉ trên môi trường kiểm thử hoặc trong cửa sổ được phê duyệt**, với nhóm key không chứa thông tin nhạy cảm:

```bash
redis-cli --scan --pattern 'cache:catalog:v2:*' |
  head -n 20
```

Lưu ý:

1. `SCAN` được chia thành nhiều bước và có thể trả trùng phần tử; key mới/xóa trong lúc quét làm kết quả thay đổi. `COUNT` là gợi ý lượng công việc, không phải giới hạn chính xác số key mỗi lần gọi.
2. `KEYS cache:*` có thể gây chặn Redis khi tập dữ liệu lớn; không dùng để kiểm kê production.
3. Mỗi `MEMORY USAGE` thêm lệnh và chi phí; dùng sampling, giới hạn rate và lọc theo nhóm trước khi lấy thống kê.
4. Redis Cluster cần khảo sát các **primary shard** liên quan; quét một node không đại diện toàn cụm.
5. Chỉ số kích thước key không phản ánh toàn bộ overhead chung của Redis, và chỉ số idle/frequency không thay thế lịch sử access có nguồn gốc đáng tin.

**Nguồn bằng chứng tốt nhất về “không được đọc trong W” thường nằm ở instrumentation của ứng dụng hoặc tập log aggregate đã ẩn danh hóa**, nơi biết key được tạo lúc nào, lần đọc hữu ích cuối cùng, số lần dùng lại và nhóm nghiệp vụ. Không gửi raw user ID, token hoặc tên key nhạy cảm vào hệ thống metrics có label cardinality cao.

## 8. Thiết kế telemetry đủ để tính chi phí vô ích

### 8.1. Mức 1: đo theo cache family

Trong Java service, khi lookup cache, increment counter với các tag ít biến động:

```text
cache_lookup_total{family="product_detail", outcome="HIT"}
cache_lookup_total{family="product_detail", outcome="MISS"}
cache_lookup_total{family="product_detail", outcome="ERROR"}

cache_write_total{family="product_detail"}
cache_invalidation_total{family="product_detail", reason="source_update"}
cache_entry_bytes{family="product_detail"}                 # histogram
api_request_duration_seconds{route="/products/{id}", cache="HIT"} # histogram
```

Ví dụ tên metric là gợi ý thiết kế, không phải lệnh mặc định Redis sinh ra. Cần cấu hình Prometheus/Micrometer hoặc nền tảng quan sát tương ứng. Tag như `family`, `route`, `outcome` có cardinality giới hạn. **Không gắn `key`, `email`, `user_id` hoặc `product_id` vào nhãn metric.**

Với Micrometer trong Java có thể ghi nhận một thao tác ở điểm tra cứu:

```java
// Ví dụ rút gọn về cách ghi nhận, giả sử registry là MeterRegistry.
void recordLookup(MeterRegistry registry,
                  String family,
                  String outcome,
                  long durationNanos) {
    registry.counter("cache.lookup.total",
                     "family", family,
                     "outcome", outcome).increment();

    Timer.builder("cache.lookup.duration")
         .tag("family", family)
         .tag("outcome", outcome)
         .publishPercentileHistogram()
         .register(registry)
         .record(durationNanos, TimeUnit.NANOSECONDS);
}
```

Đo thời gian endpoint end-to-end riêng trong filter/interceptor để giữ mọi đường hit, miss, bypass và error. `cache.lookup.duration` chỉ đo thao tác lookup; nó không chứa đầy đủ thời gian fallback sang database. Khi lỗi Redis xảy ra, tăng counter `ERROR` và theo dõi đường nguồn mà ứng dụng chuyển sang.

### 8.2. Mức 2: đo lifecycle của entry theo mẫu

Để định lượng cold keys, cần thêm thông tin **entry sống bao lâu và có lượt đọc hữu ích nào không**. Có thể dùng *sampling* hoặc log sự kiện bất đồng bộ:

| Trường | Mục đích |
|---|---|
| `family` | Phân nhóm, tránh tạo nhãn theo từng ID |
| `entry_sample_id` | Định danh đã hash/pseudonymize cho phân tích offline nếu được phép |
| `created_at` / `last_refresh_at` | Tính tuổi và refresh |
| `last_useful_hit_at` | Phân loại cold theo W |
| `useful_hit_count` | Xác định entry sinh lợi |
| `size_bytes_estimate` | Tính cold bytes |
| `ttl_at_write` | Xem TTL có quá dài không |
| `invalidation_reason` | Phân biệt xóa theo dữ liệu mới, TTL, eviction |

Không nên thêm một Redis key riêng để ghi lịch sử access cho **mọi** key cache: cách làm đó có thể nhân đôi RAM và số lệnh, gây tác dụng ngược. Có thể lấy mẫu 1% hoặc tỉ lệ khác, tính trọng số khi tổng hợp và ghi rõ sai số. Nếu có tập key rất lớn nhưng phân phối size lệch, lấy mẫu theo kích thước/family, tránh suy tổng từ mẫu nhỏ không đại diện.

**Cảnh báo suy luận:** một entry chưa ghi nhận hit có thể là do telemetry bị rơi sự kiện, một service khác truy cập Redis ngoài instrumentation hoặc mới được tạo vài phút trước. Điều kiện “không được truy cập” chỉ vững khi đã bao phủ các client có liên quan trong toàn bộ W.

## 9. Tính lợi ích ròng của cache bằng mô hình minh bạch

Có thể biểu diễn giá trị của một nhóm cache dưới dạng giả định định lượng:

```text
Net benefit ≈
    source_work_saved
  + end_user_latency_value
  - Redis_infrastructure_cost
  - cache_population_and_refresh_cost
  - extra_operational_cost
  - incorrect_or_stale_data_risk_cost
```

Không cần ép mọi thành phần thành tiền khi chưa có dữ liệu. Nên tách kết quả tài nguyên (ms/CPU, QPS, GiB-hours) khỏi lợi ích kinh doanh, trình bày assumptions rõ ràng.

### 9.1. Hiệu quả bộ nhớ theo hit hữu ích

Một phép so sánh giữa các key family:

```text
useful_hits_per_GiB_hour =
    number_of_useful_hits_in_window /
    occupied_GiB_hours_in_window
```

Mẫu số nên dùng **occupied GiB-hours thực đo**, không lấy `maxmemory × số giờ` nếu bộ nhớ chưa dùng hết. Đây không phải metric tốt duy nhất: nhóm có lượt hit ít nhưng mỗi hit ngăn công việc nguồn đắt cần đo thêm **avoided origin CPU per GiB-hour** hoặc **avoided source cost per GiB-hour**.

Ví dụ:

| Family | Useful hits/ngày | Occupied GiB-hours/ngày | Useful hits/GiB-hour |
|---|---:|---:|---:|
| A: danh mục công khai | 900.000 | 6 | 150.000 |
| B: báo cáo phức tạp | 40.000 | 2 | 20.000 |
| C: kết quả tìm kiếm ít lặp | 10.000 | 20 | 500 |

C có vẻ thấp nhất. Nhưng cần kiểm tra latency/cost của truy vấn nguồn C và mức độ cần giữ báo cáo B trước khi loại bỏ. Nếu mỗi miss của C rất đắt, phép đo theo số hit đơn thuần có thể đánh giá thấp hiệu quả.

### 9.2. Chi phí “giữ mà không ai dùng”

Giả định một family có 100.000 key, tổng `MEMORY USAGE` đo/ước lượng là 240 MiB; trong 7 ngày, 80.000 key chưa có hit hữu ích và chiếm 165 MiB.

Nếu giữ nguyên 165 MiB đó trong 30 ngày:

```text
monthly_cold_GiB_hours
    = (165 MiB / 1024) × (30 × 24 h)
    ≈ 116,0 GiB-hours
```

Nếu có một replica giữ cùng dữ liệu với kích thước tương đương, phần cold được nhân lên ở **dung lượng lưu trữ dữ liệu giữa các bản sao**; bộ nhớ thực tế mỗi node còn có overhead riêng. Điều này cho thấy vì sao chọn đúng đối tượng cache ảnh hưởng cả chi phí replica, HA và khả năng scale.

Nhưng **không quy đổi thẳng 116 GiB-hours thành một hóa đơn chắc chắn** nếu nhà cung cấp tính tiền theo bậc instance. Để xác nhận tiết kiệm chi phí, phải chứng minh việc giảm memory cho phép giảm tier/node, giảm replica capacity hoặc tránh scale-out mà vẫn đạt SLO và vùng an toàn bộ nhớ.

### 9.3. Lưu ý chi phí cơ hội

Cold keys có thể làm cache eviction key nóng, dẫn đến nhiều miss hơn. Ví dụ trong hai cấu hình cùng giới hạn 512 MiB:

- Phương án A nạp trước 400 MiB, phần lớn chưa được đọc; key nóng mới đến cạnh tranh không gian, `evicted_keys` tăng và p99 xấu.
- Phương án B chỉ nạp trước 100 MiB thực sự có nhu cầu; còn chỗ cho key hot xuất hiện theo traffic, miss rate và áp lực evict giảm.

Tuy nhiên đây là **giả thuyết cần thử nghiệm**, vì eviction policy, TTL, phân bố key và loại workload quyết định kết quả. Không được nhìn `evicted_keys` tăng rồi kết luận ngay “mọi eviction đều xấu”: với cache chịu áp lực có chủ đích, eviction hợp lý là một phần của thiết kế.

## 10. Các tín hiệu memory, TTL và eviction phải xem cùng nhau

| Nhóm tín hiệu | Lệnh / nguồn | Cách hiểu phù hợp |
|---|---|---|
| Dung lượng cấp phát | `INFO memory`, `MEMORY STATS` | Xu hướng dùng RAM và overhead |
| Giới hạn lưu trữ | `maxmemory`, `maxmemory-policy` | Khả năng chịu thêm entry và chiến lược eviction |
| Số key và TTL | `INFO keyspace`, `TTL`, `PTTL` | Tỷ lệ key có expire, độ dài sống |
| Eviction | `evicted_keys` delta | Mức áp lực bộ nhớ và hiệu quả policy |
| Expiration | `expired_keys` delta | Số key bị xóa vì hết hạn, không phải số key “vô ích” |
| Hit/miss | `keyspace_hits`, `keyspace_misses` delta | Hiệu quả cache toàn Redis |
| Tài nguyên nguồn | DB QPS, CPU, pool, IO | Giá trị thực của giảm tải |
| Tail latency | Histogram API p95/p99 | Hậu quả với người dùng |

### Những điều dễ nhầm

- `expired_keys` tăng có thể chỉ là TTL hoạt động đúng. Key hết hạn **sau khi đã phục vụ nhiều lượt hit** vẫn có giá trị.
- `evicted_keys` tăng khi Redis cần giải phóng memory theo policy; chỉ coi là vấn đề khi đẩy miss cost, latency hoặc availability ra ngoài ngân sách.
- `DBSIZE` đếm key trong database hiện tại; nó không phản ánh dung lượng thực hoặc số lượng key ở các node khác trong Cluster.
- `used_memory_rss / used_memory` cao có thể liên quan fragmentation, overhead hoặc điều kiện hệ điều hành; không nên quy hết cho dữ liệu cold.
- `maxmemory=0` thường mang nghĩa không đặt giới hạn eviction theo cấu hình, không có nghĩa bộ nhớ máy là vô hạn.
- `TTL=-1` là key còn tồn tại nhưng không có thời hạn hết hạn; `TTL=-2` là key không tồn tại. Key không có TTL không tự động vô ích, nhưng cần chủ động kiểm soát khả năng tồn tại không giới hạn.

### LRU và LFU giải quyết gì, không giải quyết gì?

Các policy `allkeys-lru`, `allkeys-lfu` có thể giúp Redis ưu tiên giữ key được sử dụng gần đây hoặc thường xuyên khi cần eviction. Chúng dựa trên cơ chế **xấp xỉ** của Redis, không đảm bảo xác định chính xác mọi key không được đọc trong W.

Nếu dữ liệu không có TTL và `maxmemory` chưa bị chạm, các cold keys vẫn có thể sống rất lâu dù đã bật LRU/LFU. Policy eviction không thay thế việc chọn dữ liệu nên cache và TTL/freshness thích hợp.

Với dữ liệu cache có thể loại bỏ, `allkeys-lfu` có thể phù hợp workload có tập key hot ổn định, còn `allkeys-lru` có thể phù hợp locality theo thời gian; nên kiểm tra thử nghiệm thực tế. Không dùng policy eviction tự do cho key Redis đang giữ **trạng thái quan trọng không thể tái tạo**, ví dụ một số loại session hoặc sự kiện nghiệp vụ.

## 11. Quy trình đo trong sản xuất theo từng bước

### Bước 1 — Xác định baseline và nhóm nghiệp vụ

Chọn 1–3 cache family tiêu tốn nhiều RAM hoặc gắn với endpoint chậm. Ghi baseline trước khi thay đổi TTL hoặc policy: p50/p95/p99, request rate, DB QPS/CPU, cache hit/miss/error, memory, eviction và thời gian phục vụ dữ liệu stale.

Nên dùng ít nhất một chu kỳ có tải cao điểm và các biến động nghiệp vụ quan trọng. Với dữ liệu có chu kỳ theo tuần/tháng, chọn W dài hơn tương ứng hoặc ghi kết luận chỉ áp dụng cho cửa sổ ngắn.

### Bước 2 — Phân loại cache theo giá trị và rủi ro

Mỗi family trả lời: có thể tái tạo từ đâu, chi phí miss bao nhiêu, độ mới tối đa chấp nhận được, có phụ thuộc user/tenant/role không, key tồn tại bao lâu và khi nào bị invalidation? Loại bỏ phương án làm dữ liệu sai hoặc rò quyền trước khi tối ưu RAM.

### Bước 3 — Thu thập access và dung lượng theo mẫu

Đo hit/miss ở Java, số lượng entry và kích thước `MEMORY USAGE` theo family. Với sample ổn định, lưu last useful access, tuổi entry, size; phân biệt key mới với key cold đủ W. Kiểm tra mẫu có đại diện cho các key lớn và traffic burst không.

Không chạy lệnh quét toàn bộ hàng chục triệu key vô hạn trên production. Phân bổ khảo sát theo thời điểm, rate limit và ưu tiên đọc dữ liệu tổng hợp từ ứng dụng.

### Bước 4 — Đánh giá “bỏ” một phần cache sẽ mất gì

Nếu một family 70% cold bytes, không xóa ngay trên production. Chọn một thử nghiệm: bỏ prewarm cho một nhóm, giảm TTL ở key ít dùng hoặc đặt giới hạn nhập cache dựa trên tần suất/chi phí nguồn. Ước lượng các miss mới có thể xuất hiện, so với RAM dự kiến tiết kiệm.

### Bước 5 — Thử nghiệm có đối chứng

Dùng feature flag/cohort hoặc replay workload trong điều kiện kiểm soát. So sánh cùng giờ và loại traffic. Đo cả:

- Warm steady-state, cold start, giờ cao điểm.
- Truy cập hot key khi nhiều request đồng thời (cache stampede).
- Redis timeout/đứt kết nối: database có chịu được fallback không?
- Tác động lên tỷ lệ lỗi và p99, không chỉ RAM và trung bình.
- Freshness, kết quả nghiệp vụ và phân quyền có giữ nguyên không.

Một lần traffic giảm tự nhiên có thể khiến RAM và DB QPS cùng giảm; không được quy ngay cho thay đổi cache.

### Bước 6 — Quyết định và tiếp tục quan sát

Chỉ rollout khi đạt SLO, memory headroom an toàn và không tăng vi phạm dữ liệu. Đặt giới hạn thử nghiệm bằng chỉ số cụ thể; nếu không đạt, rollback feature flag hoặc điều chỉnh lại TTL/admission policy. Ghi cả thời điểm thay đổi, Redis version, eviction policy và kết quả theo cache family để review sau này.

```mermaid
flowchart TD
    A["Xác định cache family và SLO"] --> B["Đo hit/miss + latency + origin + RAM"]
    B --> C["Xác định cold keys theo cửa sổ W"]
    C --> D{"Cold bytes lớn nhưng miss cost thấp?"}
    D -->|Không| E["Giữ hoặc tối ưu có kiểm chứng"]
    D -->|Có| F["Thử TTL / admission / prewarm mới"]
    F --> G["Đối chứng theo traffic tương đương"]
    G --> H{"SLO, freshness và source capacity đạt?"}
    H -->|Không| I["Rollback / điều chỉnh"]
    I --> B
    H -->|Có| J["Triển khai dần, tiếp tục giám sát"]
```

## 12. Ví dụ đánh giá A/B: RAM giảm nhưng p99 có đạt?

Một Java API dùng Redis để cache kết quả tra cứu danh mục. Hai nhóm có traffic tương đương, cùng phiên bản ứng dụng và giới hạn tài nguyên:

| Chỉ số | Baseline A: prewarm toàn danh mục | Thử nghiệm B: prewarm top key và TTL ngắn hơn |
|---|---:|---:|
| Eligible requests/s | 2.000 | 2.000 |
| Lookup hit ratio | 96% | 93% |
| API latency p95 | 55 ms | 58 ms |
| API latency p99 | 170 ms | 125 ms |
| Origin reads/s | 210 | 245 |
| DB CPU | 55% | 58% |
| Redis used_memory | 900 MiB | 450 MiB |
| Ước lượng cold bytes theo 7 ngày | 580 MiB | 140 MiB |
| 5xx/timeout | 0,1% | 0,1% |

Giả sử mục tiêu là **p99 ≤ 150 ms**, tỷ lệ lỗi ≤ 0,2%, DB CPU dưới 70% và mức stale không quá 5 phút. B có hit ratio thấp hơn nhưng p99 tốt hơn và RAM nhỏ hơn; có thể do giảm áp lực memory/eviction hoặc thay đổi đặc tính request, cần đối chiếu tracing trước khi khẳng định nguyên nhân. B **đạt các mục tiêu nêu trong bảng** nếu freshness cũng PASS và kết quả được lặp lại đủ thời gian.

Các số liệu trên minh họa một **tình huống giả định**, không phải benchmark Redis. Nhóm B tăng origin reads/s từ 210 lên 245; phải bảo đảm khi Redis lỗi hoặc tăng tải đột biến, DB còn khả năng phục vụ. Nếu DB CPU vượt 95% khi cache rỗng, chưa thể coi thử nghiệm an toàn dù p99 bình thường tốt.

Điểm cần đánh giá là **lợi ích ròng so với SLO và capacity**, không phải luôn tối đa hóa hit ratio hoặc luôn tối thiểu hóa RAM.

## 13. Khuyến nghị kỹ thuật khi cold bytes cao

### 13.1. TTL có bằng chứng

Giảm TTL khi dữ liệu đã không được đọc lại trong khoảng sống trước đó, nhất là nhóm có chi phí miss thấp. Nhưng nếu dữ liệu vừa được lưu để chờ truy cập chu kỳ sau, TTL ngắn có thể làm giảm hit hữu ích. Cần đo cả *time-to-first-hit* và *inter-arrival time* trong cửa sổ đúng nghiệp vụ.

### 13.2. Cache admission

Không phải mọi miss đều cần ghi ngược vào Redis. Với key chỉ được truy cập một lần (one-hit wonder), ghi cache có thể tốn memory và network mà không đem lại lần hit nào. Có thể thử quy tắc admission: chỉ cache nhóm dữ liệu đáng giá, key được truy cập lại, hoặc những key có cost-to-recompute cao.

Lưu ý: cần theo dõi tần suất truy cập mà **không tạo cấu trúc theo dõi lớn hơn lợi ích cache**. Một số chiến lược dùng bộ lọc xác suất hoặc thống kê theo nhóm/tập mẫu, nhưng cần đo false positive và overhead.

### 13.3. Nạp trước (prewarming) có chọn lọc

Nạp trước tất cả dữ liệu chỉ hợp lý khi xác suất dùng lại hoặc chi phí miss xứng đáng. Nên ưu tiên top-K key theo tần suất/miss cost, giới hạn tốc độ nạp, tránh prewarm dữ liệu thay đổi liên tục và đo lượng key không được đọc sau khi nạp.

### 13.4. Gộp đối tượng và tối ưu encoding hợp lý

Với các entry rất nhỏ, overhead mỗi key có thể đáng kể. Redis Hash có thể lưu nhiều field của một thực thể dưới một key, hoặc có thể gộp các thực thể nhỏ theo bucket có giới hạn. Tuy nhiên gộp quá nhiều gây read amplification, khó TTL riêng, cập nhật lớn và hotspot. Chọn encoding qua `MEMORY USAGE`, latency và pattern truy cập thực, không tối ưu chỉ theo bytes/key.

### 13.5. Đặt giới hạn và theo dõi eviction

Với cache có thể mất, dùng `maxmemory` và policy thích hợp sau khi kiểm thử. Cấu hình `allkeys-lfu` hoặc `allkeys-lru` có thể giúp hạn chế giữ cold keys khi memory pressure, nhưng không xử lý bài toán nạp dữ liệu vô ích khi còn nhiều RAM. Đồng thời cần cảnh báo khi `used_memory` tăng, evicted keys tăng bất thường và hit ratio/p99 xấu đi.

### 13.6. Cache stampede, negative caching và fallback

Nếu xóa nhiều cold keys, một phần có thể được đọc đồng loạt sau đó, tạo miss burst. Single-flight/request coalescing, TTL jitter, giới hạn concurrent fallback, negative caching với TTL nhỏ và circuit breaker có thể giúp giữ source capacity. Kiểm tra điều kiện nghiệp vụ và quyền trước khi cache kết quả “không tìm thấy”.

## 14. Một biểu mẫu review hiệu quả cache

Có thể dùng một bản ghi duy nhất cho mỗi family:

| Trường | Nội dung phải báo cáo |
|---|---|
| Cache family | Tên ngắn, không chứa PII |
| Nguồn có thẩm quyền | Database/service/recompute |
| Tính chất cache | Có thể tái tạo, yêu cầu độ mới |
| Cửa sổ | Thời điểm UTC từ–đến, mức tải và cohort |
| Hit/miss | Lookup hit, full-hit request, bypass và error |
| Giá trị giảm tải | Origin QPS/CPU/IO trước–sau đã chuẩn hóa |
| Latency | API p50/p95/p99 và lỗi/timeout |
| Memory | `used_memory`, `maxmemory`, size theo family |
| Cold set | Định nghĩa W, cold keys, cold bytes, tỷ lệ mẫu, sai số |
| Chi phí | GiB-hours, replica count, chi phí có thể thực giảm |
| Tính đúng đắn | Số vi phạm freshness/tenant/schema |
| Thử nghiệm | Control/treatment, thời gian, thay đổi duy nhất |
| Quyết định | Giữ, giảm TTL, đổi admission, bỏ prewarm, bỏ cache |
| Rollback | Feature flag và ngưỡng tự động tắt thử nghiệm |

Quyết định nên gắn với tiêu chí định lượng, ví dụ: “Giảm ≥ 25% memory nhóm dữ liệu, p99 không xấu hơn ngưỡng SLO, DB CPU vẫn dưới 70%, không có freshness violation, và đủ headroom khi cache lỗi”. Đây là ví dụ ngưỡng đánh giá, không phải chuẩn áp cho mọi hệ thống.

## 15. Bài tập thực hành

### Bài tập 1 — Tính hiệu quả lookup và tải nguồn

Trong một giờ, ứng dụng ghi 1.400.000 HIT, 400.000 MISS, 100.000 BYPASS và 100.000 CACHE_ERROR. Mỗi request có một lookup khi đủ điều kiện và một miss bình thường dẫn đến một đọc nguồn.

Hãy tính:

1. Lookup hit ratio trên HIT + MISS.
2. Tỷ lệ HIT trên toàn bộ 2.000.000 lần ứng dụng thử đường cache/bypass.
3. Lượt đọc nguồn **tối thiểu do MISS** trong giờ, nếu mỗi miss đều đọc một lần.
4. Vì sao không thể kết luận ngay 1.400.000 DB reads đã được tiết kiệm?

Kết quả đối chiếu: `1.400.000 / 1.800.000 ≈ 77,78%`; tỷ lệ HIT trên toàn bộ = `70%`; số nguồn đọc do MISS = `400.000`. Con số DB reads tiết kiệm phải xác minh bằng baseline/source telemetry vì HIT, bypass và error không ánh xạ 1:1 sang query nguồn.

### Bài tập 2 — Đo cold bytes

Một tập cache có 120.000 keys với tổng `MEMORY USAGE` ước lượng 360 MiB. Các key có ít nhất một hit hữu ích trong 14 ngày chiếm 105 MiB; 255 MiB còn lại không được quan sát có hit.

Hãy tính cold_byte_ratio và số GiB-hours của 255 MiB nếu lượng này tồn tại đều trong 14 ngày. Nêu ba giới hạn của kết luận “70,83% bộ nhớ bị lãng phí”.

Gợi ý: `255/360 ≈ 70,83%`, còn `255/1024 × 14 × 24 ≈ 83,67 GiB-hours`. Kết luận có thể sai nếu có client chưa instrument, có dữ liệu hiếm nhưng cần thiết hoặc cửa sổ 14 ngày chưa bao hết chu kỳ nghiệp vụ.

### Bài tập 3 — Tối ưu với ràng buộc SLO

Một Redis cache đang giữ 700 MiB, 60% dung lượng thuộc key không dùng trong 7 ngày. Khi giảm prewarm, RAM còn 300 MiB nhưng hit ratio giảm từ 98% xuống 90%. API p99 tăng từ 130 lên 210 ms, SLO yêu cầu p99 ≤ 160 ms; DB CPU tăng từ 45% lên 85%.

Quyết định nên giữ cấu hình mới hay rollback? Đề xuất hai bước thử tiếp để giảm cold bytes **mà vẫn** đạt latency và source capacity. Chỉ ra những metric và cửa sổ đo cần theo dõi.

### Bài tập 4 — Lập dashboard Redis + Java

Thiết kế dashboard có ít nhất bốn nhóm biểu đồ: request latency, hit/miss theo family, nguồn dữ liệu và memory/eviction. Viết định nghĩa từng chỉ số, đơn vị, cửa sổ quan sát và cách xử lý restart counter. Cho biết trường hợp nào bắt buộc phải phân tích theo tenant *mà không sử dụng tenant ID làm nhãn metric có cardinality vô hạn*.

## 16. Câu hỏi tự kiểm tra

1. Vì sao hit ratio 95% có thể không đạt SLO p99?
2. Vì sao không thể dùng `INFO stats` để biết hit ratio riêng của một Java endpoint?
3. Đâu là khác biệt giữa **cold_key_ratio** và **cold_byte_ratio**?
4. Một key không được đọc trong 24 giờ có chắc vô ích không? Cần thêm bằng chứng nào?
5. Vì sao `OBJECT FREQ` không thay thế số lần đọc chính xác trong một tuần?
6. Vì sao `used_memory` không bằng tổng mọi `MEMORY USAGE key` một cách tuyệt đối?
7. Làm thế nào để so sánh nguồn DB trước/sau khi lưu lượng người dùng thay đổi?
8. Khi nào giảm TTL lại gây tăng chi phí thay vì tiết kiệm?
9. Cold bytes giảm 200 MiB có chắc giảm tiền hóa đơn Redis không?
10. Tại sao cần thử nghiệm fallback khi một lượng key lớn đồng loạt bị miss?
11. Vì sao metrics không nên dùng raw Redis key hoặc user ID làm label?
12. Khi Redis Streams giữ sự kiện bắt buộc xử lý, vì sao không áp tiêu chí xóa cold cache một cách máy móc?

## Tài liệu tham khảo

- Redis documentation, *INFO*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *MEMORY USAGE*: https://redis.io/docs/latest/commands/memory-usage/
- Redis documentation, *MEMORY STATS*: https://redis.io/docs/latest/commands/memory-stats/
- Redis documentation, *OBJECT IDLETIME*: https://redis.io/docs/latest/commands/object-idletime/
- Redis documentation, *OBJECT FREQ*: https://redis.io/docs/latest/commands/object-freq/
- Redis documentation, *SCAN*: https://redis.io/docs/latest/commands/scan/
- Redis documentation, *Key eviction*: https://redis.io/docs/latest/develop/reference/eviction/
- Redis documentation, *Redis latency diagnostics*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/

> **Kết quả cần nhớ:** Cache hiệu quả khi các hit hợp lệ giúp người dùng nhanh hơn hoặc giảm công việc nguồn với chi phí RAM, độ mới và vận hành chấp nhận được. Muốn đánh giá dữ liệu không được truy cập, cần đo theo **family, thời gian quan sát, kích thước byte và chi phí tái tạo**; không dùng một snapshot idle, một con số hit ratio hay phần trăm RAM để quyết định xóa dữ liệu.
