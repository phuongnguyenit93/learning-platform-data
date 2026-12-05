# Phân biệt tỷ lệ trúng theo yêu cầu với tỷ lệ trúng theo dung lượng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Định nghĩa và tính **tỷ lệ trúng theo yêu cầu** (*request hit ratio*) và **tỷ lệ trúng theo dung lượng** (*byte hit ratio*), nêu rõ mẫu số, đơn vị, tầng cache và thời gian đo.
- Phân biệt HTTP request, cache lookup theo key, Redis command, bytes của object, bytes truyền mạng, origin bytes và bộ nhớ cache.
- Giải thích vì sao request hit cao có thể đi cùng byte hit rất thấp, và chiều ngược lại.
- Đo giá trị hit/miss thực bằng counters tại Caffeine, Redis, Spring Cache và CDN mà không đánh đồng chúng.
- Xử lý trường hợp **không biết kích thước của miss**, positive/negative hit, stale/invalid hit, compression, range request và HTTP 304.
- Tính chỉ số nhiều tầng với mẫu số điều kiện, kết hợp request/byte hit với DB QPS, p95/p99, CPU, chi phí và tính đúng đắn.
- Triển khai metric, PromQL, dashboard, kiểm thử và checklist đánh giá cache hiệu quả.

## 1. Vì sao chỉ nhìn “hit ratio 90%” có thể sai?

Trong module **DATA_CACHING**, ta dùng cache key, TTL, eviction, invalidation, chống stampede, cache phân tán, Caffeine, Redis và Spring Cache để giảm độ trễ và tải nguồn nhưng phải kiểm soát độ mới và dung lượng.

Một dashboard ghi “cache hit 90%” nhưng không chỉ rõ **90% của cái gì** thì chưa đủ để kết luận:

- 90% **lượt cache lookup** tìm thấy value?
- 90% **HTTP requests** được trả từ CDN mà không tới origin?
- 90% **bytes được phục vụ cho client** đến từ cache?
- 90% **bytes đi qua nguồn** đã được tránh?
- Hay 90% **DB queries** đã được loại bỏ?

Các tỷ lệ này không tương đương. Cache có thể trúng 900 ảnh nhỏ nhưng miss 100 tệp lớn: tỷ lệ trúng theo request đạt 90%, trong khi tỷ lệ theo byte có thể **dưới 1%**. Ngược lại, cache trúng một số ít tệp lớn nhưng miss nhiều icon nhỏ có thể đạt byte hit hơn 99% mà request hit chỉ 10%.

**Nguyên tắc:** mỗi tỷ lệ phải công bố **tử số, mẫu số, đơn vị, population, thời gian đo, cache layer, ý nghĩa của “hit”**.

## 2. Định nghĩa toán học trên một tập lookup thống nhất

Xét `N` lượt đọc **positive value** có kích thước đo được trong cùng một cửa sổ, cùng cache layer, cùng định dạng payload.

Với lượt `i`:

- `H_i = 1` khi cache phục vụ value hợp lệ mà không cần load nguồn cho lookup đó, ngược lại `H_i = 0`.
- `S_i` là số bytes của value/representation **được yêu cầu**, dù lần đọc ấy hit hay miss.
- `N` là số lượt trong population đã định nghĩa. Không nhầm một HTTP request với một lookup khi handler có thể đọc nhiều key.

**Tỷ lệ trúng theo yêu cầu:**

\[
H_{\mathrm{request}} =
\frac{\sum_{i=1}^{N} H_i}{N} =
\frac{\mathrm{hitCount}}{\mathrm{hitCount}+\mathrm{missCount}}.
\]

**Tỷ lệ trúng theo dung lượng:**

\[
H_{\mathrm{byte}} =
\frac{\sum_{i=1}^{N} H_i S_i}{\sum_{i=1}^{N} S_i}
=\frac{\mathrm{hitPayloadBytes}}
{\mathrm{hitPayloadBytes}+\mathrm{missPayloadBytes}}.
\]

Hai công thức dùng **cùng population** mới có thể so sánh trực tiếp. Nếu request hit ratio tính cả lỗi/NOT_FOUND nhưng byte hit ratio chỉ gồm positive resolved values, phải ghi rõ hai population khác nhau; đừng tuyên bố byte hit là cách cân trọng số trực tiếp của số request hit đó.

Khi mẫu số bằng 0, tỷ lệ **không xác định**; không tự vẽ bằng 100%. Bật metric `no_data`/coverage hoặc ẩn giá trị tùy dashboard.

## 3. Cách hiểu tỷ trọng của một request

Với request hit ratio, mỗi lượt có trọng số **một** bất kể payload là 1 KiB hay 10 MiB. Với byte hit ratio, lượt có payload 10 MiB tác động gấp 10.240 lần lượt 1 KiB.

```text
A: key a, value 1 KiB,   HIT
B: key b, value 1 KiB,   HIT
C: key c, value 1 KiB,   HIT
D: key d, value 100 KiB, MISS

Request hit = 3 / 4 = 75%
Byte hit    = 3 / (3 + 100) ≈ 2,91%
```

| Chỉ số | Cho biết gì? | Không tự cho biết gì? |
| --- | --- | --- |
| Request hit ratio | Tỷ lệ lookup tránh được đường miss | Tổng bytes/CPU/chi phí tránh được |
| Byte hit ratio | Tỷ trọng payload bytes được phục vụ từ cache | Số SQL/HTTP requests vẫn tới nguồn |
| DB query reduction | Lượt SQL được bỏ qua thực tế | Bytes của từng truy vấn và độ mới |
| Origin egress bytes | Mức truyền dữ liệu qua origin | CPU làm query, số request và quyền truy cập |
| Valid hit ratio | Lookup đạt TTL/version/tenant/permission policy | Kích thước payload và cost saving |

Một truy vấn trả 300 B có thể tiêu tốn 200 ms CPU; một tệp 2 MiB có thể chỉ là đọc storage rất nhanh. Vì vậy **byte hit không thay thế request hit, latency hoặc CPU**.

## 4. Trường hợp A: request hit cao, byte hit thấp

Giả sử một CDN phục vụ trong 10 phút:

- 900 request thumbnail, mỗi request 1 KiB, tất cả HIT.
- 100 request file lớn, mỗi request 1 MiB = 1.024 KiB, tất cả MISS.

| Nhóm | Lượt | Kích thước mỗi lượt | Hit | Hit bytes | Miss bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thumbnail | 900 | 1 KiB | 900 | 900 KiB | 0 |
| File lớn | 100 | 1.024 KiB | 0 | 0 | 102.400 KiB |
| **Tổng** | **1.000** | — | **900** | **900 KiB** | **102.400 KiB** |

\[
H_{\mathrm{request}} = \frac{900}{1000}=90\%.
\]

\[
H_{\mathrm{byte}} =
\frac{900}{900+102\,400}
=\frac{900}{103\,300}\approx0.871\%.
\]

**Diễn giải:** cache loại bỏ 90% lượt fetch object trong mô hình, nhưng chỉ phục vụ **0,87% bytes** được yêu cầu. Nếu mục tiêu giảm origin egress, phải điều tra vì sao nhóm file lớn miss: kích thước tối đa được cache, TTL, admission, key variants, cache capacity, range handling hoặc policy bypass.

Giả định ở ví dụ: một MISS lấy nguyên payload từ origin, không compression/transformation/range hoặc cache tier khác. Trong hệ thực, **miss payload bytes không mặc nhiên bằng origin network bytes**.

## 5. Trường hợp B: request hit thấp, byte hit cao

Đảo lại:

- 100 request tệp 1 MiB: HIT.
- 900 request icon 1 KiB: MISS.

| Nhóm | Lượt | Kích thước mỗi lượt | Hit | Hit bytes | Miss bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| File lớn | 100 | 1.024 KiB | 100 | 102.400 KiB | 0 |
| Icon nhỏ | 900 | 1 KiB | 0 | 0 | 900 KiB |
| **Tổng** | **1.000** | — | **100** | **102.400 KiB** | **900 KiB** |

\[
H_{\mathrm{request}} = 100/1000=10\%.
\]

\[
H_{\mathrm{byte}}=
\frac{102\,400}{102\,400+900}
\approx99.129\%.
\]

**Diễn giải:** cache phục vụ gần 99,13% payload bytes, nhưng **900 lượt miss** vẫn có thể gây 900 HTTP origin requests, query parses, connections, authentication hoặc DB operations. Byte hit cao có ích cho bandwidth/egress; request hit thấp có thể vẫn gây áp lực CPU/origin p99.

| Trường hợp | Request hit | Byte hit | Mục tiêu cần soi |
| --- | ---: | ---: | --- |
| A: thumbnail HIT, file lớn MISS | 90% | 0,87% | Egress, CDN object-size/TTL |
| B: file lớn HIT, icon nhỏ MISS | 10% | 99,13% | Số request, CPU, connection pool |

Không thể chọn một tình huống là “tốt hơn” khi chưa biết SLO, giá egress, query cost và business requirements.

## 6. Tỷ lệ tổng không phải trung bình các tỷ lệ con

Nếu cache A có 2 hit / 2 request và cache B có 0 hit / 998 request:

\[
\frac{100\%+0\%}{2}=50\%
\]

là trung bình hai **cache**, không phải tổng hit ratio. Tỷ lệ chung là:

\[
H_{\mathrm{all}} =
\frac{2+0}{2+998}=0.2\%.
\]

Với bytes cũng vậy, phải cộng **hit bytes** và **total bytes** trước khi chia, không lấy trung bình tỷ lệ của nhiều Redis nodes, POPs hoặc giờ.

Nếu chia population thành các nhóm `j` với số request `n_j`, hit rate `h_j`:

\[
H_{\mathrm{request}}=
\frac{\sum_j n_j h_j}{\sum_j n_j}.
\]

Nhưng để tính byte hit **không đủ** khi chỉ biết size trung bình chung mỗi nhóm; nếu hit và miss có size phân bố khác nhau, cần:

\[
B_{j,\mathrm{hit}} =
n_{j,\mathrm{hit}}\,\overline{S}_{j,\mathrm{hit}},\quad
B_{j,\mathrm{miss}} =
n_{j,\mathrm{miss}}\,\overline{S}_{j,\mathrm{miss}}.
\]

Rồi cộng bytes từng nhóm. Việc lấy `requestHitRatio × averageObjectSize` chỉ đúng trong những điều kiện phân bố đặc biệt, không phải công thức tổng quát.

## 7. API request khác cache lookup và batch key lookup

```mermaid
flowchart TD
    A[HTTP GET /homepage] --> S[Spring controller]
    S --> C[Load featured products]
    S --> P[Load promotions]
    S --> L[Load locale strings]
    C --> CH[Caffeine HIT]
    P --> PM[Redis MISS, DB fallback]
    L --> LH[Caffeine HIT]
    CH --> R[Compose response]
    PM --> R
    LH --> R
```

Một HTTP request có **3 cache lookups** và 2 hits, nên lookup hit ratio = 2/3. Nhưng request duy nhất vẫn **đến database** qua promotions, nên không được nói 2/3 HTTP requests đã được phục vụ hoàn toàn từ cache.

Tương tự, một `MGET` có thể tra 100 keys trong một Redis command. Dashboard có thể đếm **một command**, **100 key lookups**, hoặc **một API request**. Phải định nghĩa riêng:

- `api_requests_total` — số request phía client.
- `cache_lookup_total` — lượt tra key sau scope checks.
- `cache_items_requested_total` — số items trong batch.
- `redis_commands_total` — số commands được gửi.
- `origin_requests_total` / `db_queries_total` — tải thực vào nguồn.

Đừng đặt tên tất cả những metric đó là “requests”.

## 8. Byte phải được định nghĩa theo tầng

Một object có thể có nhiều kích thước:

| Đơn vị | Mô tả | Dùng khi |
| --- | --- | --- |
| Logical payload bytes | Size representation/value theo codec quy định | So sánh cache hit/miss của object |
| Serialized value bytes | Bytes JSON/Protobuf/codec lưu và truyền qua Redis | Redis transfer/capacity |
| Compressed HTTP body | Size body gzip/br/identity thật | CDN egress, client bandwidth |
| HTTP wire bytes | Body + headers/overhead nếu đo được | Network utilization |
| Origin body bytes | Bytes do origin thực sự gửi sau miss/revalidation | Origin egress |
| Database result bytes | Data đi qua JDBC/protocol | DB network cost |
| JVM object weight | Heap/reference overhead hoặc `Weigher` estimate | Caffeine capacity/GC |

Một `ProductView` có thể chiếm 5 KiB trong heap, serialize thành 1 KiB JSON, gzip còn 380 B. **Không được dùng 5 KiB ở mẫu số nhưng 380 B ở tử số**.

Với Redis, hãy thống nhất đo byte theo **serialized value bytes trước khi gửi lệnh Redis** (hoặc một đại lượng rõ ràng khác). Với CDN, dùng semantics **client body bytes served from cache / all client body bytes served** theo provider và ghi rõ compression/range. Khi quan tâm hóa đơn origin, đo **origin egress thực tế** riêng.

## 9. Kích thước của miss không biết ngay khi GET trả nil

```text
GET catalog:42
  HIT: value serialized 6 KiB
       hitBytes += 6 KiB
  MISS: size lúc GET = UNKNOWN
       source loader trả 24 KiB
       missBytes += 24 KiB sau khi load/encode thành công
```

Một lỗi nghiêm trọng là ghi `missBytes += 0` khi cache miss rồi lấy `hitBytes/(hitBytes+0)`. Tỷ lệ thu được sẽ **ảo gần 100%**.

Ba cách đo có căn cứ:

1. **Đo sau khi loader thành công:** encode/size value theo một codec thống nhất, cộng vào `missPayloadBytes` cho lượt đã giải quyết. Nên dùng size từ pipeline serialize hiện có, tránh encode thêm chỉ để đo trong hot path.
2. **Đo bên HTTP response:** ở edge/CDN, biết body bytes đã thực sự được gửi từ cache/origin nếu provider xuất metric; cần tách compressed, partial và transformed data.
3. **Lấy mẫu có trọng số:** nếu full measurement quá đắt, có thể ước lượng theo sampling với xác suất được ghi rõ; không trình bày estimate thành số đo đầy đủ.

Khi loader timeout, trả lỗi hoặc value không được tạo, size **vẫn unknown**. Cần metric riêng `unresolved_miss_total`, `unknown_size_total` và `byte_coverage_ratio` thay vì tự gán size 0/average tùy tiện.

## 10. Một key tìm thấy chưa phải valid hit

```text
Redis GET stock:sku42 => value có thật
sourceVersion = 20
hardExpiresAt = 10:00
request now = 10:01, requiredVersion = 21

=> PHYSICAL HIT, nhưng INVALID FOR USE.
```

Entry có thể bị từ chối vì quá TTL/hard business deadline, sai tenant, permission, locale/currency, version floor, invalidation event hoặc dữ liệu không deserialize được.

\[
H_{\mathrm{physical}}=
\frac{\mathrm{keysFound}}{\mathrm{eligibleLookups}},
\qquad
H_{\mathrm{valid}}=
\frac{\mathrm{entriesServedWithinPolicy}}{\mathrm{eligibleLookups}}.
\]

Nếu nghiệp vụ cho phép soft-stale, phải ghi riêng loại phục vụ:

- `fresh_hit` — value chưa quá soft freshness.
- `soft_stale_served` — được trả cũ trong lúc refresh theo contract.
- `stale_if_error_served` — trả bản cũ khi lỗi nguồn nhưng chưa qua hard deadline.
- `invalid_entry_rejected` — key tồn tại nhưng không được dùng.
- `miss_loaded` — load thành công từ nguồn.

Chỉ **valid hit** mới là lượt tránh nguồn mà vẫn tuân thủ correctness. Một snapshot tồn kho cũ không được tính là “hit thành công của checkout” chỉ vì Caffeine báo trúng key.

## 11. Negative caching, empty value và lỗi không giải quyết được

`NOT_FOUND` hoặc empty result có thể được cache để tránh gọi nguồn lặp. Một **negative hit** có thể tránh query nhưng không có positive payload bytes tương đương.

Nếu tính negative hits vào request hit ratio rồi gán size=0, byte ratio thường không tăng; hai chỉ số lúc đó dựa trên population khác nhau. Cần ghi rõ:

| Metric | Population |
| --- | --- |
| `all_lookup_hit_ratio` | Mọi lookup đã định nghĩa, kể cả negative theo policy |
| `positive_request_hit_ratio` | Chỉ lượt positive object trả thành công |
| `negative_cache_hit_ratio` | NOT_FOUND/empty được phục vụ hợp lệ |
| `positive_byte_hit_ratio` | Positive resolved values có size đo được ở hit và miss |
| `error/unresolved_lookup_ratio` | Lookup không có kết quả đáng tin |

Không đổi một `404` có thẩm quyền thành cached positive hit; không coi source timeout là một negative value đã được xác nhận.

## 12. Partial hit, Range và response 304

Một client chỉ yêu cầu 1 MiB từ file 100 MiB:

```http
GET /video.bin HTTP/1.1
Range: bytes=1048576-2097151
```

Nếu một hệ thống chunk caching phục vụ 0,75 MiB từ cache, 0,25 MiB từ origin, byte hit theo **actual requested bytes served** là:

\[
H_{\mathrm{byte,range}}=
\frac{0.75}{0.75+0.25}=75\%.
\]

Nhưng request có thể được phân loại `PARTIAL_HIT`, không phải full HIT/MISS. Không phải mọi CDN hỗ trợ trộn chunk như ví dụ; phải theo semantics metric của chính provider. Không tính toàn bộ file 100 MiB vào denominator cho request chỉ đòi 1 MiB.

Với conditional GET:

```http
GET /catalog/42 HTTP/1.1
If-None-Match: W/"catalog-v18"

HTTP/1.1 304 Not Modified
ETag: W/"catalog-v18"
```

Response **304 không mang body JSON mới**, nhưng origin có thể vẫn cần CPU/Redis/DB để kiểm tra validator. Trình duyệt dùng stored body nếu có. Phải tách `fresh_hit`, `revalidated_304`, `origin_200_body` và bytes actual-on-wire. Không tự cộng kích thước stored body vào bytes on-wire của 304 khi định nghĩa metric đang đo **bytes truyền đi**.

Browser fresh hit có thể không tạo HTTP network request nào; origin logs và CDN logs không quan sát được những browser-only hits.


## 13. Tính request hit ở nhiều tầng: luôn giữ mẫu số điều kiện

Một hệ thống đọc thông thường có:

```mermaid
flowchart LR
    A[API request] --> L1{Caffeine L1}
    L1 -->|valid hit| R[Trả dữ liệu]
    L1 -->|miss| L2{Redis L2}
    L2 -->|valid hit| R
    L2 -->|miss| DB[(Database)]
    DB --> R
```

Định nghĩa:

- `R`: số application read requests; ví dụ **một key per request**, không tính refresh nền.
- `h_1`: hit ratio Caffeine **trên toàn bộ application reads**.
- `h_2`: hit ratio Redis **trên những lượt Caffeine miss**.

Khi đó:

\[
R_{\mathrm{L2}} = R(1-h_1),\qquad
R_{\mathrm{DB}} = R(1-h_1)(1-h_2).
\]

Tỷ lệ request được phục vụ bởi **ít nhất một tầng cache**:

\[
H_{\mathrm{L1+L2,request}}
=h_1+(1-h_1)h_2
=1-(1-h_1)(1-h_2).
\]

Với `R=10.000/s`, `h_1=60%`, `h_2=75%`:

| Nơi | Lượt/s | Giải thích |
| --- | ---: | --- |
| L1 valid hit | 6.000 | Phục vụ tại JVM |
| L1 miss, tới L2 | 4.000 | Redis chỉ thấy population này |
| L2 valid hit | 3.000 | 75% của 4.000 |
| L2 miss, tới DB | 1.000 | 25% của 4.000 |
| Trả từ cache bất kỳ | **9.000** | 6.000 + 3.000 = 90% API requests |

**Không cộng 60% + 75% = 135%.** 75% là tỷ lệ **có điều kiện** trên những lượt đã miss L1, không phải 75% của toàn bộ 10.000.

### Thêm browser/CDN thì sao?

Nếu có browser và CDN trước Spring, hai tầng ấy có thể loại bỏ HTTP requests trước khi có application lookup. Cần chuỗi mẫu số:

```text
Client requests
  - Browser hit => không có network request
  - CDN hit => không có Spring HTTP request
  - Caffeine hit => Spring có HTTP request nhưng không gọi Redis
  - Redis hit => không gọi DB
  - DB miss path => query nguồn
```

**Không lấy Redis hit ratio chia cho client requests nếu không có dữ liệu browser/CDN thật.** Tỷ lệ ở tầng sau chỉ được đo trên lưu lượng **đã đi qua tầng trước**. Mỗi tầng có thể còn background refresh, retries hoặc multiple lookups khiến mô hình một-key/request không chính xác.

## 14. Byte hit trong hệ nhiều tầng có thể khác hẳn request hit

Giữ đúng 10.000 requests/giây ở ví dụ trước, nhưng phân bố kích thước như sau:

- 6.000 L1 hits, mỗi value **1 KiB**.
- 3.000 L2 hits, mỗi value **2 KiB**.
- 1.000 DB misses, mỗi value **34 KiB**.

| Kết quả | Request count | Payload bytes (KiB) | Tầng phục vụ |
| --- | ---: | ---: | --- |
| L1 hit | 6.000 | 6.000 | Caffeine |
| L2 hit | 3.000 | 6.000 | Redis |
| L1+L2 miss | 1.000 | 34.000 | Database |
| **Tổng** | **10.000** | **46.000** | — |

Tỷ lệ request được cache phục vụ = `(6.000+3.000)/10.000 = 90%`.

Tỷ lệ byte được cache phục vụ trên **population application read này**:

\[
H_{\mathrm{byte,all}}
=\frac{6000+6000}{46000}
\approx26.09\%.
\]

Ở riêng L1:

\[
H_{\mathrm{byte,L1}}
=\frac{6000}{46000}\approx13.04\%.
\]

Ở riêng L2, population đã miss L1 có `6.000+34.000=40.000` KiB:

\[
H_{\mathrm{byte,L2\mid L1miss}}
=\frac{6000}{40000}=15\%.
\]

Đây là **payload-weighted cache hit ratio**, không đồng nghĩa phần trăm bytes đi qua Redis TCP hoặc phần trăm DB bandwidth giảm; việc nạp từ Redis vẫn tạo traffic nội bộ, và byte serialization/codec có thể khác.

### Điểm cần ghi nhớ

- Tính **tổng theo byte** bằng lượng bytes từ từng tier trên **cùng lượt đọc và cùng codec**.
- Một L1 hit không nên được cộng lại thành L2 hit.
- Redis L2 byte hit trên các L1 misses có mẫu số khác L1 byte hit.
- Nếu một request phải ghép nhiều values ở nhiều tầng, không nên phân loại toàn bộ request là “cache hit” mà chưa nêu rõ quy tắc.
- Phải tách background warm-up/refresh traffic ra khỏi read request metric.

## 15. Cache request ratio cao không tự có nghĩa DB QPS giảm tương ứng

Ví dụ một API trả từ cache 90% requests nhưng mỗi miss tạo ra **10 SQL queries** (N+1):

```text
10.000 API reads/s
  9.000 valid cache hits/s
  1.000 cache misses/s
      mỗi miss = 10 SQL queries
=> 10.000 SQL queries/s vào DB
```

Nơi khác, 4.000 cache misses/s nhưng mỗi miss chạy 1 cheap indexed lookup có thể rẻ hơn đáng kể.

Để đánh giá lợi ích:
 
- Đếm `origin_queries_total` **thực sự** trước/sau.
- Đo DB CPU, I/O, plan/execute time, p95/p99, lock/wait và connection pool.
- Phân loại miss do TTL, capacity eviction, key collision, invalidation, replica lag, sourceVersion mismatch, warm-up, retry hay bypass.
- Phân biệt **load coalescing** với số miss: 1.000 cache misses có thể chỉ tạo 100 DB fetches nếu single-flight hiệu quả.
- Một SWR background refresh có thể tạo DB QPS ngay cả khi tất cả user requests đều hit.
 
Một hit count vật lý không phản ánh việc đã tránh được bao nhiêu thao tác nguồn nếu request vẫn query các quan hệ lazy hoặc phải xác minh version bằng SQL.

## 16. Caffeine: stats sẵn có chủ yếu theo lookup, không phải byte

Caffeine hỗ trợ thống kê qua `recordStats()`:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .recordStats()
    .build();

ProductSnapshot value = cache.getIfPresent("catalog:42");

CacheStats stats = cache.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double rate = stats.hitRate();
```

**Lưu ý:** Caffeine `stats.hitRate()` là thống kê hit/miss theo cache lookups mà implementation ghi nhận, **không phải byte hit ratio**. `CacheStats` có thể cung cấp load success/failure, eviction và load time nhưng không tự cung cấp số bytes của mỗi value được hit/miss theo semantic đã định nghĩa ở bài.

Nếu dùng `Weigher`:

```java
Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(100L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .recordStats()
    .build();
```

Đây là **weight cho eviction/capacity**, không tự trở thành `bytesServedFromCache` metric. Một value 5 KiB bị request 1.000 lần đóng góp **5.000 KiB bytes served** trong byte hit ratio, dù chỉ chiếm 5 KiB capacity. Ngược lại, một value nằm trong cache nhưng không bao giờ được đọc có weight nhưng **0 bytes served**.

### Một giới hạn về stats

Khi đọc `getAll`/bulk operations hoặc dùng async/refresh, đơn vị hit/miss/loads và sự kiện được stats ghi lại có thể khác việc đếm HTTP requests. Chọn một lớp metric làm nguồn định nghĩa chuẩn và test các API thật; không gộp kết quả từ nhiều tầng/cache instances rồi chia tùy tiện.

## 17. Redis INFO hits/misses không phải byte hit ratio ứng dụng

Redis có các counters tích lũy như:

```redis
INFO stats
```

Trong kết quả có thể thấy:

```text
keyspace_hits:<counter>
keyspace_misses:<counter>
```

Đó là thống kê Redis key lookup theo semantics của server, không đo trực tiếp:

- Payload bytes phục vụ trên mỗi GET/MGET.
- Lượt cache read hợp lệ theo TTL/version/tenant/permission **ở Spring**.
- Tỷ lệ requests phía browser/CDN hoặc HTTP API.
- Số SQL queries được tránh, hay số bytes origin không gửi.
- Tỷ lệ hit chỉ riêng service Catalog nếu Redis cluster còn phục vụ nhiều namespaces.

Một key có thể hiện hữu trong Redis nhưng bị Spring từ chối do sourceVersion quá cũ; Redis đã tính key hit nhưng **application valid hit = 0** cho lượt đó.

### Đo theo khoảng thời gian thay vì số tích lũy

Nếu `keyspace_hits` và `keyspace_misses` là counter tăng dần:

\[
H_{\mathrm{Redis,interval}} =
\frac{\Delta\mathrm{keyspace\_hits}}
{\Delta\mathrm{keyspace\_hits}+\Delta\mathrm{keyspace\_misses}}.
\]

Dùng delta/rate, xử lý restart/reset và mẫu số 0; không so hai giá trị tổng tích lũy ở các node rồi suy “cache hôm nay khỏe” khi workload đã thay đổi. Với Redis Cluster, có thể cần tổng counters trên các nodes phụ trách keyspace và tránh tính trùng cùng một hoạt động ở client.

### MEMORY USAGE không phải byte hit

`MEMORY USAGE key` có thể cho biết ước lượng memory footprint **của một key đang tồn tại** theo Redis encoding, không cho biết tổng bytes đã được đọc từ cache trong cửa sổ và không cung cấp size của key đang miss. Không chạy `MEMORY USAGE` cho mọi request production chỉ để dựng byte hit; thêm round-trip/CPU và có thể gây tải.

## 18. Spring Cache: tránh bị lừa bởi proxy, validation và @Cacheable

Một service đơn giản:

```java
@Cacheable(
    cacheNames = "catalogViews",
    key = "#tenantId + ':' + #productId"
)
public ProductView getView(String tenantId, long productId) {
    return repository.findView(tenantId, productId);
}
```

Khi cache hit, Spring advice có thể trả value mà **không gọi body method**. Vì vậy:

- Nếu đặt counter chỉ **trong method body**, bạn sẽ **không thấy cache hits**.
- Nếu đặt size meter trong repository loader, bạn chỉ đo **misses loaded**, không thấy hit bytes.
- Nếu một code path gọi method qua `this.getView()` (self-invocation trong proxy mode thông thường), advice có thể **không áp dụng**, làm số liệu lệch so với kỳ vọng.
- RedisCacheManager có thể là cache ở tầng L2; nếu Caffeine L1 đã hit, Redis stats không nhìn thấy lookup đó.
- Application authorization không được chỉ đặt trong cached method body rồi bị hit bỏ qua; valid hit metric cũng phải phản ánh đúng permission policy.

### Đặt phép đo ở ranh giới quyết định

Thiết kế một cache observation decorator/read coordinator hoặc instrumentation wrapper áp quanh **từng lookup** sau khi đã resolve key/tenant, có kiểm tra validity và ghi outcome thật. Nếu cần đo hit/miss qua Spring Cache abstraction, có thể trang bị instrumented Cache wrapper phù hợp với `CacheManager` và nhận size từ pipeline thực; không chỉ bọc repository function.

Để giữ correctness, hãy tách **lệnh nghiệp vụ tại source** khỏi cache read path: read hit ratio cao không chứng minh các bất biến thanh toán/tồn kho đã được kiểm tra.

## 19. Micrometer: ghi hai loại counter độc lập

Đây là ví dụ Java cho những **positive resolved lookups** có size biết được. Call site quyết định outcome `hit` hoặc `miss` sau khi value hợp lệ/được load từ source và xác minh scope:

```java
import io.micrometer.core.instrument.MeterRegistry;

public final class CacheReadMetrics {
    private final MeterRegistry registry;

    public CacheReadMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordPositive(
            String namespace,
            String tier,
            boolean cacheHit,
            long serializedBytes) {
        if (serializedBytes < 0) {
            throw new IllegalArgumentException("size unknown");
        }
        String outcome = cacheHit ? "hit" : "miss";

        registry.counter(
            "cache_positive_lookups",
            "namespace", namespace,
            "tier", tier,
            "outcome", outcome
        ).increment();

        registry.counter(
            "cache_positive_payload_bytes",
            "namespace", namespace,
            "tier", tier,
            "outcome", outcome
        ).increment(serializedBytes);
    }
}
```

**Ý nghĩa của code:**

1. Outcome `hit` chỉ được ghi khi value thỏa TTL/version/scope/security; `miss` khi value positive được source giải quyết.
2. Size lấy theo **cùng codec** ở hit và miss. Không làm đầy bộ đếm bytes miss trước khi có kết quả thực.
3. Counter theo cache tier: L1 miss và L2 miss là **hai sự kiện khác nhau**; không lấy các counters này cộng thành một global ratio mà không xử lý population.
4. Đây là lớp metrics, **không phải một cache implementation đầy đủ**. Source timeout, negative hit, stale serve, stale refill, corrupt value và unknown size cần metric khác.
5. Không dùng `namespace` hoặc `tier` có cardinality vô hạn. Chọn enum/tập hữu hạn do ứng dụng kiểm soát; không chuyển raw key/userId vào tag.

### Cẩn trọng với double serialization

Nếu value đã serialize ra byte[] để đưa vào Redis, có thể lấy `encoded.length` ngay tại boundary. Nếu chỉ có Java object ở Caffeine, **không nhất thiết nên serialize lại mọi hit** để đo size: việc encode mỗi request có thể phá lợi ích cache. Có thể lưu `measuredPayloadBytes` cùng immutable cache value, hoặc instrument codec dùng chung. Chú thích rõ nếu chỉ là estimate/cached size.

Một metric là “payload size” chứ **không phải** “heap memory usage”, vì object overhead/allocator không giống serialized bytes.

## 20. Counters cần nhất quán và đủ coverage

Đề nghị ít nhất:

| Counter hoặc gauge | Mục đích | Tập giá trị |
| --- | --- | --- |
| `cache_positive_lookups_total{outcome}` | Hit/miss đã giải quyết được positive value | Counter integer |
| `cache_positive_payload_bytes_total{outcome}` | Bytes của cùng những lượt trên | Counter bytes |
| `cache_lookup_unknown_size_total` | Không biết size, không tính vào byte population | Counter |
| `cache_lookup_unresolved_total{reason}` | Error/timeout, chưa có payload xác minh | Counter |
| `cache_negative_hit_total` | Negative caching riêng | Counter |
| `cache_invalid_entry_rejected_total{reason}` | Physical hit nhưng không valid | Counter |
| `cache_stale_served_total{policy}` | SWR/SIE hợp lệ nhưng không fresh | Counter |
| `cache_refresh_source_requests_total` | Background refresh load | Counter |
| `cache_read_latency_seconds` | Thời gian lookup/cache/coordinator | Histogram/timer |
| `cache_value_size_bytes` | Phân bố kích thước positive values | Histogram/distribution summary có sampling |
| `cache_evictions_total{cause}` | Capacity/expiry/explicit invalidation | Counter |
| `source_sql_queries_total` | Tải DB thật | Counter |

Metric names ở đây là **quy ước đề xuất**; hệ xuất Prometheus từ Micrometer có thể tự thêm hậu tố `_total` và biến đổi tên theo registry/version. Khi triển khai, kiểm tra **tên series thực tế** và tránh định nghĩa hai series trùng nhau bằng các library conventions khác nhau.

Tách rõ **sampled value size histogram** khỏi **cumulative payload bytes**. Histogram đo phân bố, counter đo tổng lưu lượng và phù hợp để tính ratio theo thời gian.

## 21. PromQL: đừng lấy trung bình tỷ lệ đã chia

Giả sử Prometheus export đúng hai counters `cache_positive_lookups_total` và `cache_positive_payload_bytes_total` có labels `outcome` = `hit|miss` cùng population.

Tỷ lệ request hit trong cửa sổ 5 phút:

```promql
sum(rate(cache_positive_lookups_total{outcome="hit"}[5m]))
/
sum(rate(cache_positive_lookups_total{outcome=~"hit|miss"}[5m]))
```

Tỷ lệ byte hit cùng cửa sổ:

```promql
sum(rate(cache_positive_payload_bytes_total{outcome="hit"}[5m]))
/
sum(rate(cache_positive_payload_bytes_total{outcome=~"hit|miss"}[5m]))
```

**Cảnh báo cách dùng:** cần thêm filter thống nhất `namespace`/`tier`/`environment` vào **cả tử và mẫu** nếu muốn tỷ lệ của một cache/tầng cụ thể. Không cộng L1 và L2 vào cùng công thức khi mẫu số bị đếm trùng bởi request đi qua nhiều tầng.

### Ratio cho từng tier

```promql
sum by (tier) (
  rate(cache_positive_lookups_total{outcome="hit"}[5m])
)
/
sum by (tier) (
  rate(cache_positive_lookups_total{outcome=~"hit|miss"}[5m])
)
```

Đây là ratio của **traffic đi đến mỗi tier**. Không phải tỷ lệ toàn bộ client requests. Khi một tier không có request trong khoảng đo, denominator = 0 thì ratio **không xác định**; dashboard nên hiển thị “no data” thay vì báo 100% hoặc coi 0% là thất bại.

### Tránh các công thức sai

```text
SAI: avg(instant_hit_ratio{instance=...})
     nếu các instance có lưu lượng rất khác nhau.

SAI: bytes_cache_hit / requests_cache_total
     vì đơn vị numerator là byte, denominator là requests.

SAI: request_hit_ratio * avg_value_bytes
     rồi coi kết quả là tổng hit bytes khi hit/miss size khác nhau.

SAI: L1_hit_ratio + L2_hit_ratio
     khi L2 ratio có mẫu số chỉ gồm L1 misses.
```

### Counter resets, histogram và cửa sổ

`rate()` xử lý counter resets theo semantics của Prometheus, nhưng query/counters phải đủ mẫu và labels ổn định; rollout/restart có thể khiến cửa sổ ngắn nhiễu. Theo dõi cả QPS thực và số samples. Với lưu lượng thấp, có thể dùng cửa sổ dài hơn nhưng sẽ trễ phát hiện; so sánh `5m` và `1h` theo SLO.

## 22. Dashboard cần đặt hai tỷ lệ cạnh nhau, không thay nhau

Một dashboard cache tốt nên bắt đầu bằng cùng một hàng:

| Panel | Đơn vị | Mẫu số |
| --- | --- | --- |
| **Valid positive request hit** | % | Positive resolved lookups |
| **Positive byte hit** | % | Positive resolved payload bytes |
| **Eligible lookup QPS** | lookups/s | Trong namespace/tier đã chọn |
| **Hit/miss bytes per second** | bytes/s | Cùng codec và population |
| **Unknown-size coverage** | % | Positive/resolved attempts có/không có size |
| **Origin requests/SQL QPS** | requests/s hoặc queries/s | Đếm tại nguồn |
| **Origin egress** | bytes/s | Đếm trên origin network |
| **API p95/p99** | ms | End-to-end user requests |
| **Stale/invalid rejected** | count/s | Theo business/TTL/version/permission |
| **Capacity, evictions, memory/GC** | items, bytes, pause ms | Tầng vật lý |

### Drill-down hữu ích

- Theo **cache tier**: browser/CDN/Caffeine/Redis/DB.
- Theo **endpoint class**: detail/list/search/static/download.
- Theo **payload size bucket**: nhỏ/vừa/lớn có ranh giới cố định.
- Theo **outcome**: fresh hit, valid stale, miss, invalid reject, negative, error.
- Theo **tenant class/region** nếu volume đủ lớn và labels không chứa PII.
- Theo **reason**: capacity eviction, TTL, invalidation, version mismatch, authorization, timeout.

Một “request hit giảm” có thể xảy ra vì traffic chuyển từ thumbnail sang file lớn; cần phân biệt **workload mix shift** với cache regression. Byte hit giảm lại có thể do policy loại file lớn hoặc compression thay đổi, ngay cả khi request ratio ổn định.


## 23. Thay đổi traffic mix có thể làm ratio dịch chuyển dù cache không hỏng

Giả sử mỗi nhóm endpoint giữ nguyên hiệu suất:

| Nhóm | Hit ratio nội bộ | Trước deploy | Sau deploy |
| --- | ---: | ---: | ---: |
| Product detail (hot) | 95% | 9.000 req | 2.000 req |
| Product search (dynamic) | 20% | 1.000 req | 8.000 req |

Trước deploy:

\[
H_{\mathrm{before}}
=\frac{9000\times0.95+1000\times0.20}{10000}
=87.5\%.
\]

Sau deploy:

\[
H_{\mathrm{after}}
=\frac{2000\times0.95+8000\times0.20}{10000}
=35\%.
\]

Mỗi endpoint **không hề thay đổi hit ratio riêng**, nhưng tỷ lệ chung giảm mạnh vì traffic mix khác. Không vội kết luận bản deploy làm cache hỏng nếu lượng request chuyển sang search có nhiều key không lặp.

Với byte hit, ảnh hưởng tương tự nhưng chịu thêm **payload size distribution**. Một lần thêm video 50 MiB có thể kéo phần trăm byte hit xuống, dù mọi request JSON nhỏ vẫn hit như cũ.

### Đọc dashboard theo thứ tự

1. So sánh tổng request QPS, bytes/s, size distribution và endpoint classes.
2. Tách hit/miss theo namespace, tier, size bucket và time window.
3. Kiểm tra cache evictions/TTL/invalidation có tăng hay không.
4. Xác nhận instrumentation có đổi definition sau deploy.
5. Sau đó mới tìm lỗi admission, key cardinality, replication, Redis availability hoặc source behavior.

Nếu đổi cách đếm request (từ per-command sang per-key) trong một deploy, **không so tiếp metric cũ và mới như cùng chuỗi thời gian**. Cần đánh dấu thay đổi semantics hoặc tạo metric version mới.

## 24. Admission/eviction: tối ưu hit theo request và theo byte có thể xung đột

Cache có dung lượng hạn chế phải chọn giữ value nào. Các mục tiêu khác nhau có thể ưu tiên các key khác nhau:

- **Request hit** ưu tiên những key được truy cập nhiều lần bất kể payload size.
- **Byte hit** có thể ưu tiên các key có số bytes tái sử dụng lớn, nếu muốn giảm egress.
- **CPU saving** ưu tiên những phép tính/SQL query đắt, kể cả output rất nhỏ.
- **p99 SLO** ưu tiên đường đọc ở tail latency, có thể không trùng key lớn hay key phổ biến nhất.
- **Business correctness** yêu cầu loại bỏ entry không hợp lệ dù làm hit ratio giảm.

Ví dụ cache có ngân sách chỉ chứa một trong hai key:

```text
Key A: 1000 requests/day × 1 KiB × SQL cost 10 ms.
Key B:   10 requests/day × 5 MiB × SQL cost 1 ms.

Nếu giữ A:
  nhiều request hits; tiết kiệm khoảng 10 giây SQL work/day
  (giả sử mọi lookup đều thay bằng hit).

Nếu giữ B:
  nhiều payload bytes được phục vụ từ cache;
  ít request hits và ít SQL time saved.
```

Hai lựa chọn không được quyết định chỉ bằng một tỷ lệ. Còn phải xét entry size, cost of refilling, TTL, churn, skew, cache RAM/network và biến động traffic.

### Các chính sách admission

- `maximumSize` theo số entry phù hợp khi value sizes tương đối đồng đều.
- `maximumWeight`/weigher phù hợp khi value sizes lệch nhau, nhưng weight nên đo đúng mục tiêu capacity, **không phải bytes served**.
- Cache **hot key** có reuse cao; tránh one-hit-wonder search queries.
- TTL/hard deadline phải do freshness/contract quyết định, **không tăng chỉ để làm đẹp hit ratio**.
- Với objects cực lớn, có thể cần chunk/streaming strategy thay vì nhét một value nguyên khối vào heap.

Tối ưu byte hit quá mức có thể khiến JVM giữ nhiều object lớn, gây GC và giảm request hit cho hàng triệu value nhỏ. Ngược lại, tối ưu request hit quá mức có thể để file lớn miss liên tục và tăng origin egress.

## 25. Dùng một cost model thay vì chạy theo phần trăm

Một mô hình đánh giá lợi ích của một lượt hit hợp lệ:

\[
\mathrm{Benefit}_{i}
=\mathrm{AvoidedOriginCost}_{i}
-\mathrm{IncrementalCacheCost}_{i}.
\]

Với cùng một value, `AvoidedOriginCost` có thể gồm:

- DB query CPU/time tránh được.
- Bytes DB/origin egress tránh được.
- Thời gian kết nối, serialize, map DTO và network transit tránh được.
- Số connection/threads được giải phóng.
- Rủi ro overload giảm khi traffic burst.

`IncrementalCacheCost` có thể gồm:

- Caffeine heap/GC, Redis RAM/replicas, network và serialization.
- Cache refresh, consistency events, invalidation và reconciliation.
- Vận hành, backup/security, failover, monitoring.
- Sai lệch dữ liệu/staleness risk phải được quản trị theo hợp đồng.

**Không mặc định request hit 90% nghĩa DB bill giảm 90%.** Một DB cluster có phần lớn chi phí cố định và không thể scale down ngay; một hit ở tầng L1 có thể tránh Redis GET nhưng không tác động trực tiếp đến một SQL query nếu request vốn không cần SQL.

### Ví dụ chi phí giả định

Giả sử cache giúp tránh **2 triệu** query tương đương/ngày; chi phí marginal nguồn có thể tránh đo được là **0,00003 USD/query**. Cache tăng thêm 45 USD/ngày:

\[
\mathrm{GrossSaving}
=2{,}000{,}000\times0.00003=\$60/\mathrm{day}.
\]

\[
\mathrm{NetSaving}
=\$60-\$45=\$15/\mathrm{day}.
\]

Các số chỉ là **giả định minh họa**, không phải báo giá dịch vụ hay lời khuyên đầu tư. Nếu vẫn phải giữ DB instance như trước, `0.00003 USD/query` cần được chứng minh là **marginal avoidable cost**; không dùng tổng hóa đơn DB chia số query một cách máy móc.

## 26. Kiểm thử số liệu bằng bảng sự kiện có thể kiểm lại

Một integration test nên tạo bộ sự kiện với size và outcome đã biết:

| Thứ tự | Key | Size | L1 | L2 | Origin |
| --- | --- | ---: | --- | --- | --- |
| 1 | A | 1 KiB | HIT | Không gọi | Không gọi |
| 2 | B | 2 KiB | MISS | HIT | Không gọi |
| 3 | C | 8 KiB | MISS | MISS | Load thành công |
| 4 | A | 1 KiB | HIT | Không gọi | Không gọi |
| 5 | D | 16 KiB | MISS | MISS | Load thành công |

Trên population 5 positive resolved lookups:

\[
H_{\mathrm{L1,request}} = 2/5=40\%.
\]

\[
H_{\mathrm{L1,byte}}
=\frac{1+1}{1+2+8+1+16}
=\frac{2}{28}\approx7.14\%.
\]

Trong 3 lượt L1 miss, L2 trúng key B đúng một lần:

\[
H_{\mathrm{L2,request\mid missL1}} = 1/3.
\]

\[
H_{\mathrm{L2,byte\mid missL1}}
=\frac{2}{2+8+16}=\frac{2}{26}\approx7.69\%.
\]

Toàn bộ các tầng cache phục vụ 3 requests và `1+2+1=4 KiB`:

\[
H_{\mathrm{all,request}}=3/5=60\%,
\qquad
H_{\mathrm{all,byte}}=\frac{4}{28}\approx14.29\%.
\]

**Điều cần assert:** L2 counters chỉ có 3 requests (không phải 5); bytes L2 chỉ có 26 KiB trong denominator. DB load đúng **2** lần, tổng positive origin payload cho lượt miss bằng **24 KiB** theo giả định.

### Test reset counters sau restart

Khởi động lại cache/Redis node giữa hai lần đo. Đảm bảo aggregation theo time window/rate xử lý resets đúng, không tạo “-100% byte hit” hoặc spike không hợp lệ. Nếu metric tags đổi khi node failover, dashboard phải tiếp tục nhóm đúng cluster/service mà không đếm trùng.

## 27. Ma trận kiểm thử quan sát hệ thống

| Kịch bản | Lỗi dễ mắc | Kết quả kiểm thử cần có |
| --- | --- | --- |
| Positive L1 hit | Chỉ đo Redis GET | Đếm L1 lookup/bytes đúng, L2 không bị tính |
| Positive L2 hit | Lấy size trong L1 loader không nhất quán | Đo size value sau Redis decode/codec thống nhất |
| Positive miss | Miss bytes mặc định 0 | Ghi size sau source load thành công |
| Source timeout | Gán miss size không biết thành 0 | Tăng unresolved/unknown counters, không làm lệch byte ratio |
| Negative hit | Trộn NOT_FOUND vào bytes positive | Tách negative-hit population |
| Invalid version | Redis physical hit nhưng data bị reject | Đếm `invalid_entry_rejected`, không coi valid hit |
| Soft stale có phép | Trộn SWR với fresh | Ghi riêng stale policy và sourceLoadedAt |
| Hard stale | Còn value nhưng quá deadline | Không tính valid hit, từ chối |
| Wrong tenant/role | Cache key thiếu scope | Authorization không bị bypass; không tính thành valid hit |
| Caffeine Caffeine stats | Gán `stats.hitRate` thành byte ratio | Có instrumented size counters riêng |
| MGET 100 keys | Một operation bị đếm thành 100 HTTP requests | Quy tắc per-operation/per-key rõ |
| HTTP 206 | Tính cả full object dù chỉ Range | Theo requested/served bytes thật |
| HTTP 304 | Đếm body bytes 304 bằng full stored object | Body-on-wire bằng 0; revalidation đếm riêng |
| gzip/br | Hit size compressed, miss size uncompressed | Dùng chung representation/encoding |
| L1 restart | L1 cold, L2 warm | Mẫu số theo tier đúng, origin QPS không tính nhầm |
| Redis failure | L2 miss/bypass ồ ạt | Bulkhead/timeout và metrics load source thật |
| Cache stampede | 1000 miss chỉ 1 loader | Miss count khác source call count |
| Background refresh | Bị trộn vào user hit ratio | Refresh counters riêng |
| Write invalidation | Key hit vật lý nhưng sourceVersion cũ | Chỉ valid hit đủ version |
| Multiple instances | Avg(instance hit ratio) sai | Sum counters trước chia |
| Workload mix shift | Gọi là cache regression | Drill-down endpoint/size buckets |
| Metrics rollout | Thay định nghĩa counter | Version/annotation dashboard; test comparator |
| High-cardinality labels | Raw cache key thành metric tag | Không lộ dữ liệu và không làm nổ TSDB |

### Cách test HTTP/CDN

Không đủ để chỉ dùng `curl -I` rồi đo body size: HEAD không có body như GET. Dùng provider logs/metrics hoặc load-test instrumentation có ghi **actual response body bytes** theo đúng status/encoding/range. Với browser-only hits, đo qua RUM/client-side instrumentation nếu thực sự cần và được người dùng/thiết kế cho phép; không suy chúng từ origin logs.

## 28. Cảnh báo: không báo động chỉ theo hit ratio

Nếu request hit giảm 90% xuống 60%, nguyên nhân có thể là traffic mới, rolling deploy, cache warm-up, invalidation thường xuyên hoặc Redis outage. Một alert chỉ nhìn tỷ lệ có thể gây nhiễu.

Đề xuất điều kiện cảnh báo **kết hợp**:

- `valid request hit` giảm liên tục trong một cửa sổ đủ samples.
- `byte hit` giảm **và** origin egress tăng vượt ngân sách.
- `DB QPS/CPU/connection wait` tăng đồng thời với L1/L2 misses.
- `cache eviction/memory pressure` tăng cùng miss của key nóng.
- `cache invalid/stale rejected` tăng theo commit/invalidation lag.
- `unknown-size coverage` giảm: byte hit ratio có thể đang sai vì instrumentation.
- `stale-if-error served` tăng dù HTTP 200 vẫn cao, nguồn có thể đang lỗi.
- `p99 API latency` vượt SLO và business requests bị ảnh hưởng.

### Cảnh báo theo cost/SLO thay vì phần trăm chung

Ví dụ:

```text
ALERT:
    CDN byte hit ratio < threshold in 15m
AND origin egress bytes/s > budget
AND measurement coverage >= required threshold

SEPARATE ALERT:
    Catalog API valid request hit falls
AND DB query p99 or QPS exceeds SLO
```

Ngưỡng phải đến từ baseline và error budget của hệ thống; không có một **80% hit** cố định áp dụng mọi cache. Khi traffic quá ít, chỉ số ratio dễ dao động mạnh; dùng ngưỡng min traffic và kiểm tra size coverage.

## 29. Bài tập thực hành: chọn chỉ số cho Caffeine–Redis–CDN

Một hệ thống catalog gồm **6 Spring Boot instances**, mỗi instance Caffeine L1, Redis L2 dùng chung, PostgreSQL nguồn chuẩn và CDN cho ảnh sản phẩm. Trong 5 phút:

- App nhận **10.000 positive reads**; mỗi request lấy đúng một value.
- 6.000 L1 hits, mỗi payload 1 KiB.
- 3.000 L2 hits, mỗi payload 2 KiB.
- 1.000 DB misses, mỗi payload 34 KiB.
- Redis có thể còn nhận requests từ services khác và background warm-up.
- CDN ảnh nhận 900 thumbnail requests (1 KiB HIT) và 100 video requests (1 MiB MISS).
- Một vài tài nguyên khác trả `404` và `304`, không được lẫn vào population positive resolved.
- Một số entries trong Redis còn vật lý nhưng bị từ chối do `sourceVersion` dưới `minimumVersion`.

**Yêu cầu:**

1. Định nghĩa **request hit ratio** và **byte hit ratio**, nêu công thức và đơn vị.
2. Tính request hit toàn app, byte hit toàn app trong population đã cho.
3. Tính request hit L1, request hit L2 **có điều kiện trên L1 misses**.
4. Tính byte hit L1 và L2 đúng mẫu số của từng tầng.
5. Tính DB queries giả định nếu mỗi app miss chạy một SQL, chưa có refresh/retry.
6. Tính request hit và byte hit cho CDN thumbnail/video.
7. Giải thích vì sao request hit 90% của CDN không có nghĩa origin egress chỉ còn 10%.
8. Nếu 1.000 DB misses đều có size chưa biết lúc cache lookup, instrumentation phải làm gì để tránh ratio sai?
9. Nếu DB timeout trên 100 misses, payload không được giải quyết, nên hiển thị coverage và error thế nào?
10. Phân biệt cached `NOT_FOUND` với positive hit và lý do không gán 404 bằng 1 KiB tùy ý.
11. Nếu CDN chỉ phục vụ 1 MiB của file 100 MiB qua Range, denominator là bao nhiêu?
12. Nếu HTTP 304 không có body nhưng đã gọi origin, nên đo những thành phần nào?
13. Redis `keyspace_hits` tăng nhưng app valid hit giảm: có thể vì nguyên nhân gì?
14. Thiết kế hai counters và PromQL tính request/byte hit cho Catalog Redis tier.
15. Vì sao average hit ratio của 6 Spring instances có thể không bằng global hit ratio?
16. Thiết kế dashboard liên hệ request/byte hit với DB CPU, egress, origin QPS, p99 và invalid-version rejects.
17. Nếu cache nhận nhiều search keys chưa từng lặp, policy admission/TTL/weight cần đo và điều chỉnh thế nào?
18. Khi thêm một loại file lớn mới, cách nào phân biệt mix shift với cache regression?

### Đáp án đối chiếu các phép tính chính

| Câu | Kết quả |
| --- | --- |
| L1 request hit | `6.000 / 10.000 = 60%` |
| Redis L2 request hit trên L1 miss | `3.000 / 4.000 = 75%` |
| App request hit toàn hệ | `9.000 / 10.000 = 90%` |
| App byte hit tổng | `12.000 / 46.000 ≈ 26,09%` |
| L1 byte hit | `6.000 / 46.000 ≈ 13,04%` |
| L2 byte hit trên L1 miss | `6.000 / 40.000 = 15%` |
| DB misses | `1.000 SQL requests` nếu đúng 1 query/miss |
| CDN request hit | `900 / 1.000 = 90%` |
| CDN byte hit | `900 / 103.300 ≈ 0,871%` |

Các công thức giả định cùng codec, tất cả positive values có size đo được, không có partial/range/compression khác nhau trên population được so sánh. Ngoài thực tế còn có retries, refresh, multi-key reads và cache bypass.

## 30. Checklist thiết kế và vận hành metric

- [ ] Đã đặt tên riêng cho HTTP requests, cache lookups, Redis commands, DB queries.
- [ ] Biết mẫu số của request hit và byte hit; không tự chia bytes cho request count.
- [ ] Byte size có định nghĩa thống nhất (serialized value, HTTP body, origin egress).
- [ ] Cả hit và miss có kích thước đo được hoặc ghi coverage/unknown-size rõ.
- [ ] Negative hit, unresolved timeout và errors không bị trộn vô tình vào population positive bytes.
- [ ] Không coi physical key hit là valid hit nếu TTL/version/tenant/permission không đạt.
- [ ] Phân biệt fresh, SWR, SIE, invalid/stale rejection và miss.
- [ ] L1/L2/CDN ratios có mẫu số điều kiện; không cộng các hit ratios tầng.
- [ ] Có cảnh báo khi instrumentation thay semantics qua deploy hoặc SDK version.
- [ ] Aggregation dùng sum(hit counts)/sum(total counts), không avg(percentage) tùy tiện.
- [ ] Time window đủ requests, theo dõi counter reset/restart và denominator 0.
- [ ] Caffeine `CacheStats.hitRate` không bị gọi là byte hit; weight capacity không phải bytes served.
- [ ] Redis `keyspace_hits/misses` không bị gọi là request hit của một HTTP API/tenant.
- [ ] Size của miss được ghi sau khi nguồn trả value hoặc đánh dấu unknown.
- [ ] Histogram value sizes và counters byte lưu lượng không bị nhầm.
- [ ] HTTP 206 range, compression và 304 được đo theo semantics/bytes thật.
- [ ] Không coi CDN response cache hit là DB L2 hit; không suy browser hits từ server logs.
- [ ] Background refresh, retries và hot-key single-flight được đo riêng.
- [ ] Có size buckets/endpoint classes để nhìn workload mix shift.
- [ ] Cache key/PII/token không xuất hiện trong metric labels và raw logs không được kiểm soát.
- [ ] Có origin QPS, source CPU/I/O, network egress, p95/p99 và cost metrics cạnh hit ratios.
- [ ] Có kiểm thử fixture size/outcome đã biết, source failure, wrong-version, multi-instance.
- [ ] Admission/eviction/TTL được quyết định theo reuse, cost, capacity và correctness, không chỉ % hit.
- [ ] Dashboard công bố traffic population, time window, byte unit/codec và dữ liệu chưa đo.
- [ ] Alert dựa trên SLO/chi phí, measurement coverage và baseline thật thay vì ngưỡng chung.

## Kết luận

**Tỷ lệ trúng theo yêu cầu đo số lượt được cache phục vụ, còn tỷ lệ trúng theo dung lượng đo tỷ trọng bytes được phục vụ từ cache.** Hai tỷ lệ có thể khác nhau hàng chục hoặc hàng trăm lần vì một request có thể mang payload rất nhỏ hoặc rất lớn. Trong DATA_CACHING dùng Caffeine, Redis, Spring Cache hoặc CDN, phải cố định **mẫu số, tầng cache, đơn vị byte, population và định nghĩa valid hit**; đặc biệt không gán size=0 cho miss chưa biết hoặc cộng các tỷ lệ có điều kiện. Để biết cache thực sự hiệu quả, hãy đặt request hit và byte hit cạnh **origin QPS, CPU/I/O, egress, p95/p99, chi phí, version/TTL correctness và measurement coverage**. Chỉ khi đó dashboard mới mô tả được lợi ích vận hành thay vì một phần trăm đẹp nhưng gây hiểu lầm.
