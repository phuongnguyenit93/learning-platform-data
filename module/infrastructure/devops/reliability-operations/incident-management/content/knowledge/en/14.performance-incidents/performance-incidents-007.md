# Đánh giá cache miss, cache stampede và điểm nóng

Trong một đợt mở bán, một trang sản phẩm nổi bật nhận **12.000 yêu cầu/giây**. Trước giờ cao điểm, tầng cache đáp ứng khoảng **99,5%** lượt tra cứu. Nhưng khi nhiều bản ghi phổ biến cùng hết hạn, tỷ lệ hit giảm còn **75%**: số lượt miss tương ứng tăng từ khoảng **60 lên 3.000/giây** nếu mỗi request thực hiện đúng một lookup tại tầng được đo. Database và dịch vụ xây dựng nội dung sản phẩm vốn chỉ chịu được vài trăm lần đọc đắt tiền mỗi giây bắt đầu timeout. Người dùng thấy trang tải chậm, thao tác mua hàng lỗi; đội trực lại thấy CPU của frontend vẫn bình thường.

Một mặt khác, một khóa cache phục vụ 70% lưu lượng có thể làm **một shard Redis bị nóng ngay cả khi hit ratio toàn hệ thống rất cao**. Và khi cùng một khóa bị miss, hàng nghìn request đồng thời tự đi tới origin để tái tạo cùng một giá trị, xảy ra **cache stampede**: cache được thiết kế nhằm giảm tải bỗng trở thành bộ khuếch đại tải.

Ba hiện tượng **cache miss, cache stampede và điểm nóng (hot key/hot partition)** thường xuất hiện cùng nhau nhưng không đồng nghĩa. Muốn khắc phục, đội vận hành phải tìm **tầng cache nào, loại miss nào, khóa/nhóm dữ liệu nào, đường fallback nào, tác động người dùng gì và mức an toàn dữ liệu ra sao**.

Bài học thuộc chương **Sự cố hiệu năng** của module **DEVOPS_INCIDENT_MANAGEMENT**, nhằm xây dựng năng lực quản lý sự cố từ phát hiện, phân loại ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận phục hồi đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và game day.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Phân biệt **hit, miss, expiration, eviction, bypass, revalidation, stale hit**, stampede và hot key theo từng tầng.
2. Ước lượng **miss traffic, origin amplification, concurrent fetches và hậu quả đối với DB/vendor** với giả định đo rõ ràng.
3. Khoanh vùng nguyên nhân từ **TTL đồng bộ, invalidate hàng loạt, cache cold, memory pressure, thay đổi key, traffic mix hoặc một khóa nóng**.
4. Đánh giá biện pháp **request coalescing/single-flight, TTL jitter, background refresh, stale-while-revalidate, negative caching, admission và capacity guard**.
5. Chỉ tuyên bố phục hồi sau khi kiểm chứng **user journey, độ mới/đúng của dữ liệu, origin saturation và nguy cơ stampede tái phát**, không chỉ cache hit ratio.

## 1. Cache nằm ở đâu trong hành trình người dùng?

Một request có thể đi qua **nhiều lớp cache** trước khi tới dữ liệu gốc. Ví dụ:

~~~mermaid
flowchart LR
    U["Người dùng / client"] --> C["Browser / CDN edge"]
    C --> G["Gateway / reverse proxy cache"]
    G --> L["Application L1 cache"]
    L --> R["Shared L2 cache: Redis/Memcached"]
    R --> O["Origin service / database"]
    O --> E["Dependency hoặc storage"]
    E --> O
    O --> R
    R --> L
    L --> G
    G --> C
~~~

Đường mũi tên là **mô hình đơn giản**; hệ thống thật có thể không đi qua tất cả các tầng hoặc đi qua những dependency khác. Một **CDN HIT** giúp request không tới ứng dụng. Một **L1 HIT** tiết kiệm lần gọi Redis. Một **Redis HIT** vẫn tiêu thụ network/CPU Redis nhưng có thể tránh truy vấn DB.

| Tầng | Ví dụ dữ liệu thường cache | Tài nguyên được bảo vệ | Điểm cần quan sát |
|---|---|---|---|
| **Browser/client** | Static assets, dữ liệu offline được phép. | Mạng, edge, thời gian tải lại. | Client timing, freshness, version, cache policy. |
| **CDN/edge** | Ảnh, CSS, JS, nội dung công khai, API response cho phép cache. | App/gateway và egress. | Edge HIT/MISS, origin fetch, POP, TTL, revalidation, 4xx/5xx. |
| **Gateway/reverse proxy** | Public reads hoặc response cache theo chính sách. | App servers. | Cache status, key/vary, stale serving, upstream timing. |
| **Application L1** | Hot reference data, configuration đã kiểm soát, đối tượng đọc lặp. | Cache L2, network, serialization. | Per-instance HIT/MISS, memory, eviction, reload. |
| **Shared L2** | Product catalog/lookup đã có TTL và invalidation đúng. | Database và service tạo dữ liệu. | Redis hits/misses, per-node ops, evictions, memory, network. |
| **Query/result/materialized cache** | Result set/aggregate đọc nhiều. | DB CPU, IO, query planning. | Query cache coverage, invalidations, locks, refresh age. |

**Một hit ratio toàn cục không đủ để giải thích tác động.** CDN có thể hit 98% còn app L1 chỉ hit 40%, nhưng điều đó chỉ áp dụng cho **2% requests đã qua CDN**. Ngược lại, Redis hit 99% nhưng 1% misses đủ làm DB quá tải nếu lưu lượng cực lớn hoặc mỗi miss cần truy vấn nặng.

### Không đồng nhất cache với source of truth

Cache thường lưu dữ liệu **dẫn xuất**, có thể thiếu hoặc cũ so với nguồn chính. Trong một số hệ thống, cấu trúc “cache” còn chứa trạng thái thiết yếu hoặc được dùng như store chính; khi đó **rủi ro mất dữ liệu và chính sách phục hồi khác hẳn**. Bài học tập trung vào cache đọc/đệm và nhấn mạnh phải xác minh **semantics thực tế** trước khi xóa, flush hoặc đổi TTL.

## 2. Hit, miss, bypass, stale và revalidation không giống nhau

| Trạng thái | Điều đã xảy ra | Có cần origin không? | Rủi ro hiểu sai |
|---|---|---|---|
| **Fresh HIT** | Có giá trị còn hợp lệ theo freshness policy, đọc từ cache. | Thông thường không cho request hiện tại. | Giá trị hợp lệ theo TTL **chưa chắc đúng quyền truy cập**. |
| **MISS** | Không có entry dùng được theo lookup policy. | Thường cần fetch/fill hoặc fallback. | Có thể được coalesced, từ chối hoặc lấy từ tầng cache tiếp theo. |
| **EXPIRED** | Có entry nhưng hết thời gian dùng fresh. | Phụ thuộc policy refresh/stale. | Hết TTL không tự xóa vật lý ngay ở mọi hệ thống. |
| **EVICTED** | Entry bị loại để nhường chỗ hay theo cơ chế quản lý. | Request tiếp theo có thể miss. | Không đồng nghĩa expired; cần xem nguyên nhân memory/key churn. |
| **BYPASS** | Policy cố tình không tra/dùng cache. | Thường đi origin, nhưng có thể đi tầng khác. | Không được lẫn với miss khi tính denominator nếu schema không tính bypass. |
| **REVALIDATED** | Entry cũ được kiểm tra lại với nguồn, ví dụ điều kiện cache validator. | Có round-trip hoặc validation request. | Có thể tiết kiệm payload nhưng vẫn tạo origin work. |
| **STALE SERVED** | Trả dữ liệu cũ theo quy tắc cho phép. | Có thể refresh nền, không bắt request chờ. | Latency khỏe nhưng freshness/correctness có thể sai. |
| **NEGATIVE HIT** | Cache lưu “không tồn tại” hoặc một lỗi được phép cache theo policy. | Thường tránh gọi origin tạm thời. | Giá trị mới có thể xuất hiện nhưng bị 404 cũ che; không cache lỗi tùy tiện. |
| **REFRESH IN PROGRESS** | Một actor đang xây lại entry. | Một hoặc nhiều origin fetch đang diễn ra. | Các request khác có chờ, dùng stale hay cùng đi origin? |

**Hit ratio** chỉ có nghĩa khi biết **cache boundary, loại lookup và những trạng thái nào được tính là hit/miss**. Một exporter có thể đếm revalidated là hit, nơi khác tính miss; việc so trước/sau khi đổi instrumentation có thể tạo regression giả.

### Dữ liệu không có trong cache không nhất thiết là lỗi

Đối tượng mới lần đầu được tra cứu thường **compulsory/cold miss**. Nếu origin còn capacity và latency đáp ứng SLO, đó là hoạt động bình thường. Incident xảy ra khi cache miss làm **không đạt trải nghiệm/dữ liệu hoặc làm cạn công suất**. Không cố nâng hit ratio lên 100% bất kể tính đúng và chi phí.

## 3. Ba vấn đề trọng tâm: miss, stampede và hot spot

| Vấn đề | Bản chất | Dấu hiệu đặc trưng | Ví dụ |
|---|---|---|---|
| **Cache miss tăng** | Tỷ lệ/số tra cứu không được cache phục vụ tăng. | Hit ratio giảm, miss/s tăng, origin fetch/DB QPS tăng nếu không có collapsing. | TTL ngắn, eviction, key version đổi. |
| **Cache stampede** | Nhiều request cùng tái tạo một/vài giá trị sau khi chúng không còn fresh. | Miss burst đồng thời cho cùng key, nhiều origin calls trùng, latency/locks tăng. | Khóa sản phẩm hot hết TTL lúc flash sale. |
| **Hot key/hot partition** | Lưu lượng phân bố lệch mạnh vào một key/shard/partition/POP. | Một node/core/network channel bị bão hòa trong khi tổng cluster còn rảnh. | 70% requests đọc product:flash-sale trên một shard. |

Một **hot key vẫn có thể gây lỗi khi tất cả requests đều HIT**, do node Redis hay network xử lý cùng một key quá nhiều lần. **Stampede có thể xảy ra khi key hot bị MISS**, làm tải chuyển từ cache sang DB; nhưng không phải mọi miss cao đều là stampede. Ví dụ triển khai phiên bản mới làm hàng triệu keys khác nhau cùng miss là **cold-cache/namespace churn**, dù không có hàng nghìn request cùng rebuild một key.

### Phân biệt “thundering herd”

**Thundering herd** là nhiều tác vụ đồng thời cùng thức dậy/cạnh tranh một tài nguyên hoặc thử lại vào một thời điểm; stampede là một trường hợp cụ thể quanh cache entry/fill. Herd còn có thể đến từ **autoscaling, reconnect, lock release, deploy hay retry-After đồng pha**. Tên gọi hữu ích để mô tả cơ chế đồng thời, nhưng không thay bằng chứng **cùng key, mốc expire, fetch fan-out**.

## 4. Tính hit ratio, miss rate và tải origin

### 4.1. Tỷ lệ HIT/MISS tại một tầng

Giả sử instrument mỗi lượt lookup vào đúng tầng cache, chỉ gồm hai outcome fresh_hit và miss:

\[
\text{Hit ratio}=\frac{H}{H+M}
\]

\[
\text{Miss ratio}=\frac{M}{H+M}=1-\text{Hit ratio}
\]

Trong đó \(H\) là số fresh hits, \(M\) là số misses theo **cùng cửa sổ và cùng định nghĩa**. Nếu có bypass, stale, revalidate, lỗi cache hoặc negative hits, phải **quy định rõ** chúng được đếm như thế nào trước khi tính; không tự cộng vào một mẫu số không tương thích.

### 4.2. Ví dụ miss tăng mạnh dù hit ratio giảm không quá lớn

Giả sử 12.000 requests/s, mỗi request thực hiện **đúng một lookup** tại tầng đang xét, không có bypass:

| Thời điểm | Hit ratio | Miss ratio | Miss lookups/s |
|---|---:|---:|---:|
| **Trước lỗi** | 99,5% | 0,5% | 60 |
| **Bắt đầu suy giảm** | 98% | 2% | 240 |
| **Stampede lan rộng** | 75% | 25% | 3.000 |
| **Sau mitigation một phần** | 90% | 10% | 1.200 |
| **Ổn định hơn** | 99,2% | 0,8% | 96 |

Miss lookups/s = **lookup rate × miss ratio** trong giả định này. Chuyển từ 99,5% HIT sang 75% HIT làm miss lookups **tăng 50 lần** (3.000/60), không chỉ “giảm 24,5 điểm phần trăm hit”.

**Miss lookup không mặc nhiên bằng một origin fetch.** Request coalescing có thể gộp nhiều miss thành một fetch; cache stale có thể phục vụ tạm mà không bắt request đợi; retries hoặc fan-out lại có thể biến một miss thành nhiều calls origin. Phải đo riêng **origin requests/s, successful fills/s và backend query cost**.

### 4.3. Khuếch đại origin và hiệu quả coalescing

Với cùng phạm vi, trong một cửa sổ ổn định đủ đại diện:

\[
\text{Forwarding ratio}=
\frac{N_{\text{origin fetches triggered by misses}}}
{N_{\text{cache misses}}}
\]

Nếu 1.200 misses/s nhưng chỉ 120 origin fetches/s nhờ **single-flight/stale fallback**, forwarding ratio xấp xỉ **0,10**, với điều kiện counter origin chỉ đếm fetch được kích hoạt bởi những misses đó. **Không dùng phép chia** nếu origin counter gồm prefetch, background refresh, traffic từ cache khác hoặc retries của cửa sổ trước.

Một tỷ số nhỏ **chưa đủ chứng minh khỏe**: nếu 1.080 requests/s đang chờ lock 30 giây và timeout, coalescing đã giảm origin traffic nhưng vẫn gây tác động. Cần xem **coalesced wait latency, stale served, failures và user E2E outcome**.

### 4.4. Latency trung bình có thể đổi rất mạnh

Với một mô hình có **hit latency 5 ms** và **miss latency 250 ms**, mỗi request một lookup:

~~~text
Ở 99% HIT:
mean ≈ 0,99×5 + 0,01×250 = 7,45 ms

Ở 95% HIT:
mean ≈ 0,95×5 + 0,05×250 = 17,25 ms
~~~

Như vậy chỉ giảm từ 99% xuống 95% có thể làm latency trung bình **tăng hơn hai lần** trong mô hình. Tuy nhiên:

- Đây là **trung bình lý tưởng**, không phải p95/p99; phân vị không tính bằng trung bình trọng số của các phân vị con.
- Khi miss tăng, origin latency thường **không còn cố định** mà có thể tăng do queue/locks, tạo phản hồi phi tuyến.
- Nếu 95% requests đều hit ở 5 ms và 5% miss ở 250 ms, theo **nearest-rank**, p95 tổng có thể vẫn **5 ms**, dù toàn bộ nhóm miss trải nghiệm 250 ms.

Do đó luôn xem **p95/p99 của hits, misses, origin và user journey**, kèm sample counts, không chỉ một percentile tổng.

## 5. Cache miss có những nguyên nhân gì?

### 5.1. Cache lạnh, lần truy cập đầu

Khi vừa deploy/scale, app L1 cache trên pod mới trống. Cache L2 hoặc CDN POP mới cũng có thể chưa có dữ liệu. **Cold miss** là bình thường, nhưng một đợt deploy đồng thời nhiều pods có thể tạo **warm-up storm** khi tất cả tải cùng tập keys nóng.

**Bằng chứng:** hit ratio L1 thấp trên pods mới, L2 vẫn hit tốt; misses giảm khi traffic và cache ấm dần. Điều tra **pod age, cache warm events, rollout time, CDN POP** trước khi chỉnh TTL hoặc xóa cache khác.

### 5.2. TTL hết hạn đồng loạt

Các keys được fill gần cùng lúc với TTL bằng nhau có thể **hết hạn cùng lúc**. Một chiến dịch pre-warm 50.000 keys với TTL 5 phút có thể tạo đợt origin load sau đúng 5 phút. Dấu hiệu: **spikes theo chu kỳ TTL**, expire counts tăng, hit ratio giảm đột ngột và nhiều refills trùng.

**Bằng chứng:** phân bố thời điểm tạo/expire, cache fill timestamps, policy TTL của nhóm keys, nhịp lặp của miss bursts.

### 5.3. Eviction vì capacity hoặc key churn

Memory budget, max entries, eviction policy hay workload mới có thể đẩy các key quan trọng ra khỏi cache trước TTL. Lúc đó hit ratio giảm **ngay cả khi TTL chưa hết**.

**Bằng chứng:** evictions/s, used memory, bytes/entry, working set, key churn, per-instance pressure, policy LFU/LRU/TTL nếu có. Đừng kết luận “cần TTL dài hơn” khi thực ra cache **không đủ capacity**.

### 5.4. Invalidation quá rộng hoặc deploy thay đổi key namespace

Một thay đổi cập nhật giá/stock có thể invalidate nhiều keys, hoặc deploy đổi key prefix/version khiến toàn bộ dữ liệu cũ **không còn truy cập được bằng key mới**. Một số ứng dụng còn quên giữ backward compatibility giữa pods của hai versions.

**Bằng chứng:** invalidate events, key namespace/version, rollout, invalidation fan-out, thời điểm miss tăng. Không giả định tự động là lỗi nếu cache cần bị vô hiệu vì **tính đúng nghiệp vụ**.

### 5.5. Key mismatch, Vary và tính nhất quán chuẩn hóa

Hai requests logic giống nhau nhưng khác **thứ tự query parameters, encoding, locale, Authorization, currency, device flags, headers Vary** có thể tạo nhiều cache keys ngoài ý muốn. Key cardinality tăng, hit ratio giảm và memory eviction tăng.

**Bằng chứng:** key schema, canonicalization, số lượng distinct normalized keys, top route/query patterns, cùng payload response hay không. **Không gộp key của hai người dùng/tenant chỉ để tăng HIT** nếu điều đó phá quyền truy cập hoặc tính đúng dữ liệu.

### 5.6. Bypass hoặc lỗi kết nối cache

Khi Redis timeout, SDK có thể **fallback đọc DB trực tiếp**, làm origin QPS tăng dù cache metric từ exporter **không ghi MISS**; một gateway có thể bypass do Cache-Control hoặc auth headers. Đó là **cache availability/bypass incident**, không thuần túy “TTL miss”.

**Bằng chứng:** cache client timeout, connect errors, bypass reason, origin QPS, Redis node health, CDN cache status. Nếu cache mất hoàn toàn, mở thêm app pods có thể càng đổ nhiều load trực tiếp vào DB.

### 5.7. Dữ liệu không được phép cache

Giá/ tồn kho/ quyền truy cập/ số dư và kết quả thanh toán có thể cần độ mới hoặc tính nhất quán cao. **Miss hoặc bypass chủ động** đôi khi là hành vi đúng. Tối ưu HIT mà trả dữ liệu sai có thể nghiêm trọng hơn một sự cố latency. Trước khi đổi TTL/stale policy, xác định **data classification, maximum tolerated staleness và business owner**.

## 6. TTL, freshness và eviction: hai cơ chế khác nhau

**TTL** là giới hạn thời gian một entry được coi là còn hiệu lực theo chính sách; **eviction** là việc cache chủ động loại entry theo thuật toán/capacity hoặc sự kiện. Một entry có thể bị evict **trước TTL**, hoặc còn ở memory sau TTL nhưng không được phục vụ như fresh.

| Đặc điểm | TTL/expiration | Capacity eviction |
|---|---|---|
| **Tín hiệu** | Hết hạn theo thời điểm/freshness rule. | Cache không giữ được entry vì giới hạn/ưu tiên. |
| **Cách nghi ngờ** | Miss spikes sau khoảng TTL đồng bộ, fill/expire lặp chu kỳ. | Evictions và used memory/key churn tăng; hot keys bị đẩy ra. |
| **Biện pháp khả dĩ** | TTL jitter, refresh-ahead, soft/hard TTL, coalescing. | Sizing theo working set, cache admission, key partitioning, tối ưu entry size. |
| **Rủi ro nếu “tăng TTL”** | Trả dữ liệu cũ không phù hợp, giảm invalidation responsiveness. | Có thể không sửa eviction nếu memory vẫn thiếu. |
| **Rủi ro nếu “tăng memory”** | Không xử lý expire đồng bộ. | Có thể chuyển pressure sang node/chi phí khác. |

### Soft TTL và hard TTL

Một mô hình phổ biến phân biệt:

- **Soft TTL:** qua mốc này entry cần refresh nhưng **có thể phục vụ stale** nếu business policy cho phép, trong khoảng giới hạn.
- **Hard TTL:** sau mốc này dữ liệu **không còn được phép phục vụ** dù origin đang lỗi.

Ví dụ thông tin mô tả sản phẩm công khai có thể chấp nhận stale 60 giây; **số dư thanh toán, phân quyền hoặc trạng thái mua hàng** thường cần tiêu chí chặt hơn nhiều. Soft TTL/hard TTL là **cách thiết kế**, không phải hai tham số chuẩn có sẵn trong mọi cache provider.

### TTL jitter không thay thế invalidation đúng

Thêm độ lệch ngẫu nhiên vào TTL giảm khả năng hàng nghìn keys hết hạn cùng lúc. Nhưng nếu chính sách buộc giá mới phải cập nhật ngay, **không được tăng TTL hoặc stale mà trì hoãn cập nhật giá sai**. Cần phân biệt **cache stampede về hiệu năng** với **yêu cầu invalidation do dữ liệu đã thay đổi**.

## 7. Cache stampede: hàng nghìn request cùng xây lại một giá trị

Cache stampede xảy ra khi nhiều request **đồng thời** thấy cùng entry không còn fresh và **cùng gọi origin/fill**, thay vì chia sẻ kết quả một lần tái tạo.

~~~mermaid
flowchart TD
    K["Hot key hết hạn / vừa bị invalidated"] --> M["Nhiều request MISS cùng thời điểm"]
    M --> F1["Origin fetch 1"]
    M --> F2["Origin fetch 2"]
    M --> FN["Origin fetch N"]
    F1 --> D["DB/API origin bị nhân tải"]
    F2 --> D
    FN --> D
    D --> S["Pool / locks / workers / latency bão hòa"]
    S --> T["Timeout, retry, queue, MISS kéo dài"]
    T --> M
    C["Coalescing / single-flight / refresh ownership"] -.-> M
    J["TTL jitter / soft TTL / bounded stale"] -.-> K
~~~

### 7.1. Ví dụ đồng thời

Một hot key nhận **12.000 requests/s**. Tại thời điểm TTL hết, origin mất **1,5 giây** để xây lại giá trị. Nếu **mọi request trong 1,5 giây đều bypass cache đi origin**, không có coalescing hoặc giới hạn, hệ thống có thể khởi tạo khoảng:

\[
12\,000\;\text{requests/s}\times1{,}5\;\text{s}
=18\,000\;\text{origin attempts}
\]

Con số **18.000** là mức trực quan trong giả định rất đơn giản, **không phải một dự báo chắc chắn**. Concurrency thực bị ảnh hưởng bởi request deadlines, network, queue, pool limits, early failures, backoff, throttling và thời điểm fill. Nhưng chỉ cần **một tỷ lệ nhỏ của 18.000** cũng có thể vượt công suất origin.

### 7.2. Chỉ dấu cần xác minh

- Nhiều traces cùng **cache key class/hot object** đi vào origin gần như đồng thời sau một expire/invalidate.
- **Fetches per cache-miss** hoặc origin queries/s tăng vọt, không tương ứng số logical objects thực sự cần refresh.
- Origin latency tăng, **pool pending/lock waits** tăng, timeout/retry làm vòng lặp tệ hơn.
- Cache fill attempts **thất bại hoặc bị overwrite liên tục**, khiến key chậm được lấp đầy.
- Một số request nhận stale/hit tốt, nhưng nhóm miss có **tail latency rất cao**.

Đừng xuất **raw cache keys chứa user ID/token** lên metric labels. Có thể dùng **key family/key class** có cardinality hữu hạn, hoặc log mẫu đã băm trong hệ thống có phân quyền để điều tra một hot key cụ thể.

## 8. Điểm nóng: hot key, hot shard và hot origin không đồng nhất

Một **hot key** là key được truy cập với tần suất cao vượt kỳ vọng cho đường phân phối thông thường. **Hot shard/partition** là điểm tập trung tài nguyên do nhiều keys hoặc một key cùng ánh xạ vào một node/shard. **Hot origin** là backend bị tập trung bởi nhiều misses hoặc quá trình refresh.

| Hiện tượng | Tín hiệu | Sai lầm dễ gặp |
|---|---|---|
| **Một key cực nóng, HIT liên tục** | Một Redis shard/network link/CPU core cao, origin đọc thấp. | Coi hit ratio cao là chắc chắn cache không có vấn đề. |
| **Hot key vừa EXPIRE** | Origin fetches/s bùng nổ, key refill tranh nhau. | Gọi đó là tăng nhu cầu thật thay vì stampede. |
| **Nhiều keys khác nhau trên một shard nóng** | Per-shard ops/CPU, hash distribution lệch. | Chỉ tối ưu một key mà bỏ partitioning. |
| **Hot CDN POP/region** | Một POP có cache miss/latency cao, vùng khác ổn. | Nhìn hit ratio toàn CDN rồi bỏ qua region. |
| **Hot DB query từ cache MISS** | Query count/locks tăng khi hit ratio giảm. | Tăng app pods khiến DB nhận thêm queries. |
| **Hot invalidation/write key** | Nhiều invalidation/fill conflicts, version churn. | Chỉ kéo TTL dài mà không xử lý update logic. |

### 8.1. Vì sao một shard có thể nghẽn dù cluster rảnh?

Giả sử một cụm cache có 8 shards và một key phổ biến chiếm 60% operations, tất cả truy cập key ấy được định tuyến tới **cùng shard**. Tổng cluster CPU có thể mới 25%, nhưng shard mang key đó bị quá tải do **single-threaded execution path, network I/O, bandwidth hoặc memory access hot**.

Tăng thêm shards **không chắc sửa được một key** nếu partitioning vẫn đặt key vào đúng một shard. Cần xem **top-key rate, per-node ops, latency, CPU, network, client concurrency**, và lựa chọn phù hợp như L1 locality, request batching, local replication/replicated reads nếu semantics/kiến trúc cho phép, hoặc thiết kế lại key distribution.

### 8.2. Hot key amplification xảy ra ở tầng nào?

- **L1 HIT** có thể giảm Redis calls cho key nóng.
- **Shared L2 HIT** vẫn làm Redis phục vụ rất nhiều GET, có thể khiến Redis shard nghẽn dù DB không bị tải.
- **L2 MISS/stampede** làm DB/ origin chịu duplicate requests.
- **CDN MISS** trên một POP có thể đổ tải vào gateway ngay cả khi cache ứng dụng chưa gặp vấn đề.

Do đó biện pháp “tăng Redis memory” có thể sai khi vấn đề là **per-shard network hot key**, còn “tăng database connections” sai nếu vấn đề chỉ là một POP edge cache bypass.

## 9. Cache nhiều tầng: tính đúng mẫu số trước khi kết luận

Xét 10.000 yêu cầu vào CDN trong một cửa sổ:

- CDN có **9.000 HIT**, **1.000 MISS** chuyển vào ứng dụng.
- Tại ứng dụng, L1 có **700 HIT**, **300 MISS** xuống Redis.
- Redis trả **250 HIT**, còn **50 MISS** cần xử lý tại origin (giả sử không có retries, background refresh, fallback khác).

Theo từng tầng:

| Tầng | Số lookup tại tầng | HIT | MISS | Hit ratio riêng tầng |
|---|---:|---:|---:|---:|
| **CDN** | 10.000 | 9.000 | 1.000 | 90% |
| **App L1** | 1.000 | 700 | 300 | 70% |
| **Shared L2** | 300 | 250 | 50 | ~83,3% |
| **Origin fetch** | Không phải cache lookup cùng loại | — | 50 | Không áp dụng |

Trong mô hình tuần tự lý tưởng, chỉ **50/10.000 = 0,5%** yêu cầu ban đầu cần fetch origin. **Không lấy trung bình (90%+70%+83,3%)/3** để suy ra hiệu quả toàn bộ đường đi; mỗi tầng có mẫu số khác nhau.

Nếu CDN bật **stale-while-revalidate**, nó có thể trả stale đồng thời gửi refresh nền; khi đó origin requests **không còn bằng 50** theo cách tính đường đi đơn giản. Nếu app có retry hoặc một request tạo nhiều cache lookups, càng cần đo và mô hình hóa riêng.

### Những câu hỏi giúp chọn đúng nơi can thiệp

1. Hit/miss tăng ở **CDN POP**, ở **L1 pods mới** hay **Redis cluster**?
2. Bước chuyển xuống tầng sau có thực xảy ra cho tất cả misses?
3. Có **coalescing, retries, refresh-ahead, stale fallback, invalidation** và **cache errors**?
4. Request đắt nhất ở **DB query**, **serialization**, **network**, hay **một Redis shard**?
5. Những nhóm user nào nhận dữ liệu **cũ hoặc sai**, kể cả response trả rất nhanh?

## 10. Xây dashboard để thấy cache và origin cùng lúc

Một dashboard phục vụ incident nên nối **cache → origin → user impact** chứ không chỉ hiển thị tỷ lệ hit:

| Nhóm | Số liệu chính | Tác dụng trong triage |
|---|---|---|
| **User-facing** | Logical success, client p50/p95/p99, 5xx/429/timeout, deadline misses. | Xác định tác động thực và severity. |
| **Cache lookups** | HIT/MISS/BYPASS/STALE/REVALIDATE theo cache layer, region, route/key family; sample count. | Không nhầm miss với bypass hoặc sai mẫu số. |
| **Miss load** | Miss lookups/s, unique key families, misses per hot-key class, TTL expiration counts. | Tìm miss burst, key churn, invalidation. |
| **Origin load** | Forwarded fetches/s, duplicated fetches, DB query rate, vendor calls, miss-to-origin fan-out. | Thấy cache stampede và giá thực của misses. |
| **Refresh control** | Single-flight followers/waiters, leader fetch latency, lock contentions, refresh failures, stale served/age. | Biết coalescing có giảm tải nhưng gây chờ/timeout không. |
| **Cache resources** | Redis per-node CPU/network/ops, memory/evictions, connection errors, L1 cache size. | Phân biệt cache capacity vs hot shard vs origin overload. |
| **Origin resources** | DB pool pending, locks, CPU/IO, query p95/p99, max connections, queue age. | Khoanh vùng bottleneck downstream. |
| **Correctness** | Freshness age, version mismatch, invalidation lag, permission/tenant isolation tests, data reconciliation. | Không chọn stale/cross-tenant cache chỉ vì latency. |
| **Changes** | Deploy, key schema version, TTL/invalidation changes, cache flush, failover, CDN purge. | Đối chiếu mốc nhưng không tự kết luận nhân quả. |
| **Monitoring coverage** | Cache exporter health, scrape gaps, sample counts, synthetic by region. | Không coi không có MISS là hệ thống khỏe khi cache đã chết. |

**Chỉ số nào đỏ trước không nhất thiết là nguyên nhân.** Alert DB CPU có thể phát sớm hơn cache miss alert vì cửa sổ khác nhau. Giữ timeline **event time, detected time, change time** và tìm đường nhân quả bằng traces/số liệu từng tầng.

## 11. Vì sao hit ratio toàn cục có thể đánh lừa?

### 11.1. Trọng số lưu lượng thay đổi

Xét hai nhóm dữ liệu:

- **Nhóm A:** nội dung công khai, cache rất hiệu quả.
- **Nhóm B:** dữ liệu theo phương thức thanh toán, nhiều miss hơn và có thời hạn xử lý khác.

| Giai đoạn | Nhóm A | Nhóm B | Hit ratio tổng theo số lookups |
|---|---|---|---:|
| **Trước** | 90% lookups, HIT 99% | 10% lookups, HIT 50% | \(0{,}90\times0{,}99+0{,}10\times0{,}50=\) **94,1%** |
| **Sau** | 98% lookups, HIT 99% | 2% lookups, HIT 20% | \(0{,}98\times0{,}99+0{,}02\times0{,}20=\) **97,42%** |

Hit ratio toàn hệ thống **tăng từ 94,1% lên 97,42%**, trong khi nhóm B **xấu đi từ 50% xuống 20% HIT**. Số lookups thuộc B ít đi do thay đổi traffic mix; B có thể chỉ phục vụ một nhóm ít người dùng nhưng giao dịch rất quan trọng.

Không được kết luận “cache đã phục hồi” từ aggregate. Cần xem **tỷ trọng lookups, sample count và hit/miss theo cùng nhóm trước/sau**, kết hợp **latency và correctness** của nhóm đó.

### 11.2. Những kiểu “xanh giả” khác

1. **Cache bị bypass nhưng metric HIT/MISS không tăng:** exporter chỉ ghi những request có gọi cache, làm hit ratio của số còn lại vẫn đẹp.
2. **Stale HIT tăng:** latency giảm nhờ trả dữ liệu cũ; freshness/business correctness có thể vi phạm.
3. **Request bị 429/503 trước lookup:** cache chỉ phục vụ số requests còn vào, hit ratio tăng nhưng nhiều khách bị từ chối.
4. **Một shard nóng bị tách khỏi metric tổng:** số yêu cầu thành công ở shard khác chiếm đa số; nhóm nóng có timeout.
5. **Cache cold pods không nhận traffic sau failover:** hit ratio của pods còn lại tốt lên vì traffic chuyển đi, không chứng minh vùng cũ hồi phục.
6. **Negative caching quá rộng:** 404 được trả nhanh, tạo HIT cao trong khi sản phẩm mới không xuất hiện.
7. **Tính cached response nhưng không kiểm tra quyền:** cache cross-tenant trả rất nhanh nhưng là lỗi bảo mật/dữ liệu.

**Không bao giờ dùng hit ratio như SLO duy nhất của trải nghiệm.** Nó là tín hiệu vận hành giúp giải thích hiệu năng trong phạm vi một tầng cache.

## 12. Ma trận nguyên nhân: nhìn cùng lúc TTL, miss, shard và origin

| Quan sát | Giả thuyết ưu tiên | Bằng chứng bổ sung | Không nên làm vội |
|---|---|---|---|
| Miss spikes đúng mỗi 300 giây, nhiều keys expire cùng mốc. | TTL đồng bộ, stampede theo đợt. | TTL distribution, expiration events, fill concurrency. | Flush toàn cache hoặc chỉ tăng DB pool. |
| Miss tăng sau deploy, pods mới chiếm nhiều request. | L1 cold start hoặc key namespace mới. | Pod age, version, key prefixes, L2 HIT và warm-up. | Nới TTL tùy tiện cho dữ liệu nhạy cảm. |
| Memory gần trần, evictions/s tăng, keys phổ biến liên tục miss. | Capacity/key churn, eviction trước TTL. | Bytes/key, memory policy, working set, key cardinality. | Tăng TTL mà không xem giới hạn memory. |
| HIT vẫn 99% nhưng một Redis node CPU/network rất cao. | Hot key hoặc shard imbalance. | Per-shard ops, hot-key sampling, network bytes, latency. | Tăng DB connections hoặc đọc ratio toàn cluster. |
| Cache MISS tăng và DB queries tăng gấp nhiều lần hơn MISS. | Duplicate origin fetch/retries, fan-out, stampede. | Span counts, origin calls/miss, single-flight leaders. | Scale app vào DB đang nghẽn. |
| CDN MISS tăng chỉ ở một POP. | POP cold, purge/routing hoặc key variance theo vùng. | Edge cache status, POP ID, origin shield, config. | Thay global TTL trước khi xác nhận phạm vi. |
| HIT giảm nhưng origin QPS không tăng. | Coalescing, stale response, upstream limit hoặc telemetry không đồng bộ. | Followers/waiters, revalidation, rejected requests, scrape health. | Gọi ngay là origin overload. |
| Cache timeout tăng nhưng miss counter không đổi. | Cache outage và fallback bypass. | Cache client errors, bypass metrics, origin rate. | Nghĩ cache còn khỏe do hit ratio. |
| Key không còn sau update hàng loạt, invalidate events cao. | Invalidation fan-out quá rộng hoặc cần thiết cho correctness. | Data change log, invalidation scope, versioning. | Tắt invalidation bất kể tính đúng dữ liệu. |
| Một key vừa fill xong vẫn bị miss. | Key schema mismatch, race, invalidation-after-fill, TTL quá ngắn. | Key derivation/TTL/version, log fill/invalidate sequence. | Tăng số refresh workers vô hạn. |
| Response rất nhanh nhưng sản phẩm hiển thị sai giá/tồn. | Stale data hoặc key thiếu thông tin phân biệt. | Business comparison với source of truth, version và policy. | Chỉ tối ưu latency/hit. |
| Sau bật single-flight, origin QPS thấp nhưng client p99 cao. | Followers bị chờ leader lâu, lock/lease contention. | Leader duration, follower wait, timeout, fallback. | Gọi stampede đã hết là incident resolved. |

### Cần ưu tiên kiểm tra một **phép phản chứng**

Nếu nghi TTL đồng bộ, hỏi: **có thật nhiều keys cùng expire gần mốc lỗi không?** Nếu nghi hot key, hỏi: **per-shard ops có lệch và trace có cùng key class chiếm đa số không?** Nếu nghi eviction, hỏi: **eviction tăng trước miss burst không?** Việc này giúp phân biệt **trigger** với **hậu quả**, tránh biến tương quan thành RCA quá sớm.

## 13. Đánh giá capacity và mức headroom của cache/origin

### 13.1. Origin chịu **chi phí mỗi miss**, không chỉ số misses

Một miss của sản phẩm đơn giản có thể là một query 5 ms; miss của trang có tồn kho/đề xuất có thể fan-out thành nhiều queries, aggregate hoặc gọi vendor 300 ms. Vì vậy phải đo **request mix và chi phí miss theo loại dữ liệu**.

| Chỉ số | Điều cần biết |
|---|---|
| **Miss lookups/s** | Bao nhiêu tra cứu cache không được phục vụ theo policy? |
| **Origin calls/s** | Bao nhiêu lần thực sự gọi backend do miss, refresh hoặc retry? |
| **Origin CPU/IO/DB locks/pool pending** | Backend có chịu được tải hay đang chờ/bão hòa? |
| **Origin request service time** | Thời gian tái tạo một entry, không chỉ cache lookup latency. |
| **Single-flight leader/follower counts** | Nhiều misses có thực bị gộp thành một origin fetch? |
| **Cache per-shard operations/network** | Có hot shard dù origin chưa chịu tải? |
| **Eviction/key churn và memory headroom** | Dữ liệu hot có giữ được qua TTL/working set? |
| **Origin retry attempts** | Một miss có thể tạo nhiều query/calls nếu fetch lỗi và retry. |

### 13.2. Ước lượng concurrency của origin

Với workload đủ ổn định và ranh giới đo đúng, quan hệ Little:

\[
L\approx\lambda W
\]

Nếu origin thực sự xử lý trung bình **500 fetches/s** với thời gian ở trong hệ thống **0,2 giây**, concurrency trung bình xấp xỉ **100**. Khi thời gian tăng lên 2 giây mà 500 fetches/s vẫn **thực sự hoàn tất trong trạng thái ổn định**, concurrency tương ứng xấp xỉ **1.000**.

**Không áp công thức trạng thái ổn định cho lúc backlog đang tăng dữ dội.** Và không được nhầm **offered origin attempts** với throughput hoàn tất khi phần lớn requests bị từ chối/timeout. Với cache stampede, in-flight concurrency còn có thể bị giới hạn bởi pool/queue, làm nhiều yêu cầu mới chờ trước khi tới origin.

### 13.3. Capacity theo phân đoạn

Không có một con số “Redis chịu 50.000 QPS” dùng chung cho mọi key pattern và payload. Một key 5 MB, pipeline nhiều lệnh, key scan hoặc Lua script nặng có chi phí khác một GET nhỏ. Tương tự DB cache miss trên query join nhiều bảng khác một lookup index đơn giản.

Khi định capacity/alert, phải biết:

- **Per-node/shard throughput và tail latency**, không chỉ tổng cluster.
- **Phân bố kích thước value** và key popularity, chi phí serialization/compression.
- **Client connection pool, pipelining/batching** và giới hạn network.
- **Tốc độ fill/eviction/invalidation** trong các đợt cập nhật.
- **Quota DB/vendor** khi cache cold hoàn toàn hoặc mất một shard/vùng.
- **Khả năng chuyển vùng và cold restart**, không giả định traffic failover luôn có cache warm.

### 13.4. Headroom không tự giải quyết bằng thêm replicas

Nếu một hot key ánh xạ về một Redis primary bị saturate, thêm app replicas có thể làm **nhiều GET hơn** từ primary. Nếu database bị quá tải do stampede, tăng pool connections có thể tăng lock contention. Biện pháp mở rộng phải nhắm đúng **tầng có headroom** và có giới hạn tổng concurrency từ upstream.

## 14. Thiết kế telemetry để điều tra mà không làm nổ cardinality

### 14.1. Sự kiện một cache lookup

~~~yaml
event_at: '2026-12-01T09:06:12+07:00'
service: product-catalog
environment: production
request_path_class: /product/detail
region: region-a
cache_layer: app_l1
key_family: product_public_detail
key_reference: 'Băm một chiều, chỉ trong trace có phân quyền'
outcome: miss
miss_reason: ttl_expired
lookup_duration_ms: 1.2
age_since_last_refresh_ms: 303000
freshness_policy: stale_allowed_within_60s
origin_fetch_triggered: false
origin_fetch_associated: true
single_flight_role: follower
origin_fetch_reference: 'Ref đã bảo vệ'
user_result: pending
trace_reference: 'Trace có phân quyền'
~~~

Đây là **schema minh họa**, không phải định dạng chuẩn của Redis, CDN hoặc OpenTelemetry. Tên fields, ý nghĩa timestamp và outcome phải được xác định theo thực tế. Trong ví dụ, **follower không tự khởi tạo origin fetch**, mà chỉ liên kết tới fetch chung do leader sở hữu; vì vậy trường origin_fetch_triggered là false, còn origin_fetch_associated là true. Không dùng một trường mơ hồ để tính số lần fetch thực hay fan-out.

### 14.2. Chọn labels cho metrics

**Phù hợp khi cardinality được kiểm soát:** service, environment, cache_layer, region, cache_name, key_family, route template, outcome, error class, build cohort.

**Không phù hợp làm label time-series:** raw user_id, session_id, order_id, email, access token, đầy đủ URL query, nguyên chuỗi cache key hoặc trace_id. Một hot key cụ thể có thể được tìm qua **sampled logs/traces có phân quyền, thống kê heavy hitters hoặc công cụ chuyên biệt**, không đưa vào hàng triệu time-series.

### 14.3. Cùng một từ, khác instrumentation

- **CDN HIT** thường mô tả response ở edge; một CDN cache status có thể có các trạng thái MISS, BYPASS, REVALIDATED, STALE khác nhau.
- **Application L1 HIT** có thể đếm mỗi lần gọi get, kể cả một request get 5 keys.
- **Redis keyspace_hits/keyspace_misses** phản ánh những lệnh/loại lookup được tính theo cơ chế của Redis, không tự bằng **HTTP cache hit ratio**.
- **Origin fetch** có thể do request foreground, background refresh, prewarm hoặc retry; phải tách nguồn.

Muốn so trước/sau, ghi **metric definition, unit, labels, denominator và thay đổi schema/rollout**.

## 15. PromQL minh họa giám sát cache

Giả sử service tự instrument counter **cache_lookups_total** với nhãn cache_layer, region, key_family, outcome nhận một trong **fresh_hit**, **miss**, **bypass**, **stale_served**. Bên cạnh đó có counters/gauges **cache_origin_fetches_total**, **cache_evictions_total**, **cache_refresh_failures_total**, **cache_refresh_waiters**, và histogram **cache_lookup_duration_seconds_bucket**. Tất cả tên này là **giả định minh họa**, không phải metric chuẩn có sẵn ở mọi exporter.

### 15.1. Miss rate tuyệt đối và tỷ lệ MISS đúng mẫu số

~~~promql
# Miss lookups/s theo cache layer và region:
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)

# Miss ratio trong các lookups chỉ gồm fresh_hit và miss.
# Bypass/stale/revalidate phải hiển thị riêng nếu cần đánh giá:
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)
/
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",
    outcome=~"fresh_hit|miss"
  }[5m])
)
~~~

Không diễn giải **mẫu số bằng 0** thành miss ratio 0 hoặc cache khỏe. Đó là **no-data/insufficient-traffic** theo định nghĩa metric, cần kiểm tra service health, CDN traffic shift, bypass và telemetry.

### 15.2. Origin fetch, eviction và refresh failure

~~~promql
# Origin fetches/s; bộ đếm cần phân biệt foreground và background:
sum by (region, key_family, fetch_reason) (
  rate(cache_origin_fetches_total{
    service="product-catalog"
  }[5m])
)

# Evictions tăng trong cửa sổ 5 phút:
sum by (cache_layer, region) (
  increase(cache_evictions_total{
    service="product-catalog"
  }[5m])
)

# Refresh failures/s, theo lớp và nguyên nhân:
sum by (region, error_class) (
  rate(cache_refresh_failures_total{
    service="product-catalog"
  }[5m])
)

# Số requests đang chờ một refresh chung:
sum by (region, key_family) (
  cache_refresh_waiters{
    service="product-catalog"
  }
)
~~~

**Lưu ý:** Gauge cache_refresh_waiters không nên được đưa qua **rate()** như counter. Nếu chỉ có counter số followers từng chờ thì dùng rate(counter), nhưng nó không cho biết **số đang chờ hiện tại**. Eviction counter cũng khác TTL expiration counter: cần theo dõi hai loại sự kiện khi exporter hỗ trợ.

### 15.3. p95 lookup latency theo outcome

~~~promql
histogram_quantile(
  0.95,
  sum by (le, cache_layer, region, outcome) (
    rate(cache_lookup_duration_seconds_bucket{
      service="product-catalog"
    }[5m])
  )
)
~~~

Chỉ số trên đo latency **trong phạm vi mà cache client instrument**, không tự bao gồm thời gian xây lại response ở origin hoặc E2E phía người dùng. Nếu histogram chỉ ghi những lookups **đã hoàn tất**, các requests vẫn đang chờ refresh/lock có thể chưa xuất hiện. Cần đo **coalesced follower wait, origin span latency, in-flight và user E2E**.

### 15.4. Tỷ lệ fetch/miss cho cùng đường đi

Giả sử counter chỉ đếm **foreground origin fetches được khởi tạo do cache miss** và không gồm refresh nền/retry:

~~~promql
sum by (cache_layer, region, key_family) (
  rate(cache_origin_fetches_total{
    service="product-catalog",fetch_reason="foreground_miss"
  }[5m])
)
/
sum by (cache_layer, region, key_family) (
  rate(cache_lookups_total{
    service="product-catalog",outcome="miss"
  }[5m])
)
~~~

Chỉ dùng khi nhãn cache_layer/region/key_family **thực sự cùng phạm vi**, có bộ đếm nguyên nhân rõ và mẫu số đủ đại diện. Nếu một origin fetch có thể được khởi tạo do nhiều MISS ở các tầng, hoặc cache miss ở một request không nhất thiết tới origin, phải thiết kế telemetry phù hợp, không tin tỷ số một cách mù quáng.

### 15.5. Redis/cdn exporter khác nhau

Trong hệ thống thật, có thể dùng **INFO stats/memory, keyspace hits/misses, evictions, commands, memory policies**, metric từ Redis exporter hoặc dữ liệu **CDN cache status**. Tên series Prometheus tùy exporter/version; hãy **kiểm tra metric schema hiện có** trước khi viết alert. Không giả định một metric của Redis phản ánh business cache key family hoặc hit ratio của CDN.

## 16. SQL phân tích miss theo cohort và dấu hiệu hot key

Đôi khi cần phân tích từ log/cache events trong kho dữ liệu có quyền thay vì tạo hàng triệu Prometheus labels. Ví dụ cú pháp **PostgreSQL** với bảng giả định **cache_lookup_events**, các cột event_at, cache_layer, region, key_family, key_hash, outcome, user_request_id_protected và origin_fetch_count.

### 16.1. Tỷ lệ MISS theo tầng và nhóm

~~~sql
SELECT
    cache_layer,
    region,
    key_family,
    COUNT(*) FILTER (
        WHERE outcome IN ('fresh_hit', 'miss')
    ) AS eligible_lookups,
    COUNT(*) FILTER (
        WHERE outcome = 'miss'
    ) AS misses,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE outcome = 'miss')
      / NULLIF(
          COUNT(*) FILTER (WHERE outcome IN ('fresh_hit', 'miss')),
          0
        ),
      2
    ) AS miss_pct,
    COUNT(*) FILTER (
        WHERE outcome IN ('bypass', 'stale_served')
    ) AS other_outcomes
FROM cache_lookup_events
WHERE event_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
GROUP BY cache_layer, region, key_family
ORDER BY misses DESC;
~~~

Khi so trước/sau, giữ **cùng event semantics, sampling, route/key family và cache layer**. Nếu một CDN thay cách gán status, phải chuẩn hóa dữ liệu trước. Kết quả có thể bị lệch nếu logs chỉ sampling một nhóm requests; cần biết sampling rate và cơ chế chọn mẫu.

### 16.2. Tìm key được truy cập nhiều trong một dataset đã bảo vệ

~~~sql
SELECT
    cache_layer,
    region,
    key_family,
    key_hash,
    COUNT(*) AS lookup_events,
    COUNT(*) FILTER (WHERE outcome = 'miss') AS miss_events,
    SUM(origin_fetch_count) AS recorded_origin_fetches
FROM cache_lookup_events
WHERE event_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-01 09:01:00+07'
GROUP BY cache_layer, region, key_family, key_hash
HAVING COUNT(*) >= 100
ORDER BY lookup_events DESC
LIMIT 20;
~~~

**Chú ý:** Đây là truy vấn phân tích **trên kho dữ liệu có quyền**, không phải câu lệnh chạy trực tiếp trên Redis đang bão hòa. **key_hash** phải được thiết kế để không đảo ngược hoặc rò dữ liệu cá nhân; kể cả hash có thể nhạy cảm nếu cho phép liên kết hành vi. **origin_fetch_count** có thể là 0/1 hoặc số cao hơn tùy instrumentation; cần tránh đếm đôi origin fetch cùng shared refresh. Trong dữ liệu thực, một số keys hiếm cần được gộp hoặc ẩn khi báo cáo ra ngoài.

### 16.3. Phân biệt hot key với hot shard

Truy vấn top keys gợi ý **key popularity**; để khẳng định hotspot ở Redis shard hoặc CDN POP, cần **mapping key→shard/POP tại thời điểm request** cùng per-node CPU/ops/network và client latency. Không suy “top key = bottleneck” chỉ từ một bảng thống kê.

## 17. Cây quyết định triage cache miss/stampede/hot spot

~~~mermaid
flowchart TD
    A["Client latency / errors hoặc origin load tăng"] --> B["Xác định cache layer và user cohort"]
    B --> C{"Hit/miss/bypass có thay đổi?"}
    C -->|"Miss tăng"| D{"Nhiều requests cùng miss một key/class?"}
    D -->|"Có"| E["Stampede? TTL/invalidation/fill race/coalescing"]
    D -->|"Không"| F["Cold cache, eviction, namespace churn, traffic mix"]
    C -->|"HIT cao nhưng cache latency tăng"| G["Hot key/shard, per-node ops/CPU/network"]
    C -->|"Bypass/error tăng"| H["Cache outage, policy bypass hoặc routing"]
    C -->|"Metric không rõ"| I["Kiểm tra telemetry, traffic, definitions, no-data"]
    E --> J["So origin fetch, pool, timeout, stale và business outcome"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Severity theo impact; mitigation theo bottleneck và freshness"]
    K --> L["Đo hồi phục theo cohort + data correctness + TTL cycle"]
~~~

### Quy trình thực hành

1. **Định nghĩa tác động:** trang/route nào, người dùng/vùng/tenant nào, latency p95/p99, timeout, tỷ lệ lỗi, doanh thu hoặc tính đúng dữ liệu.
2. **Kiểm tra cache boundary:** CDN, gateway, L1, L2 hay database query/result cache; metric đang đo cái gì?
3. **So traffic và mix:** user demand, request attempts, bypass, lookups/s; có chiến dịch, deploy hay failover?
4. **Đo MISS và origin:** miss/s, origin fetches/s, duplicate fetch, query cost, per-shard saturation.
5. **Tìm trigger:** TTL/expiry, eviction, invalidation, key schema/version, cold pods, cache errors, policy bypass.
6. **Phân biệt hot key/partition:** top key class, per-node/POP ops, CPU/network, latency, hash distribution.
7. **Đánh dữ liệu:** có entry nhạy cảm, quyền theo user/tenant, freshness, thay đổi giá/tồn kho/đơn hàng không?
8. **Phân công và declare theo severity:** nếu tác động/đe dọa đủ ngưỡng, tổ chức IC, Technical Lead, cache/DB SMEs, data owner, Comms, Scribe.
9. **Mitigate có kiểm chứng:** coalescing, giới hạn origin concurrency, TTL jitter/refresh, cache warming có budget, rollback key change hoặc capacity theo nút nghẽn.
10. **Kiểm tra sau thay đổi:** latency E2E, miss/origin, backend health, stale age, data correctness, DLQ/queue và nhóm từng bị ảnh hưởng.
11. **Monitoring và Resolved:** đủ cửa sổ/chu kỳ TTL đại diện, có người theo dõi, không đóng chỉ vì hit ratio đã tăng.

### Các câu hỏi để tránh lạc hướng

**Nếu origin QPS tăng:** đó là do nhiều unique keys thật sự cần fetch hay do nhiều requests tranh rebuild **một key**? Nếu nhiều keys mới, coalescing theo key **ít cải thiện**; cần xử lý cold cache, key churn, capacity hoặc admission.

**Nếu Redis CPU cao:** hit ratio tăng hay giảm? Hot key HIT có thể làm Redis nghẽn, trong khi origin gần như không có tải. Đừng chỉ tối ưu DB.

**Nếu app CPU giảm sau bật stale:** người dùng có đang thấy **giá/tồn kho cũ** hoặc thông tin không được phép cache? Latency tốt nhưng correctness vi phạm vẫn là incident.

## 18. Biện pháp giảm thiểu: chọn đúng trường hợp

| Biện pháp | Khi phù hợp | Điều kiện và rủi ro | Bằng chứng hiệu quả |
|---|---|---|---|
| **Request coalescing/single-flight** | Nhiều MISS đồng thời cùng một key/cùng phép tính. | Leader timeout, followers chờ lâu, multi-instance scope. | Origin fetch/key giảm; follower E2E latency và error vẫn đạt. |
| **TTL jitter** | Nhiều keys hết hạn đồng bộ do fill cùng mốc. | Không sửa hotspot một key, không được kéo dài staleness quá hợp đồng. | Miss spikes phân tán, origin peak giảm qua nhiều TTL cycles. |
| **Refresh ahead/background refresh** | Keys quan trọng, dự đoán được traffic và nguồn cho phép làm mới trước hạn. | Extra background load, sai dữ liệu/capacity khi refresh hàng loạt. | Fresh HIT tăng, origin load ổn, refresh failures theo dõi. |
| **Stale-while-revalidate** | Đọc nội dung chấp nhận stale ngắn. | Độ cũ/dữ liệu sai; quyền và invalidation bắt buộc. | User latency giảm, stale age dưới guard, refresh thành công. |
| **Stale-if-error/fallback** | Origin lỗi tạm nhưng dữ liệu được phép dùng cũ có giới hạn. | Dễ che outage kéo dài; dữ liệu critical có thể không được phép stale. | Error impact giảm có giới hạn, health alert vẫn phát. |
| **Negative caching** | Nhiều request cho cùng ID không tồn tại được xác minh. | 404 stale che object mới; cache 403/500 có thể lộ rủi ro. | Origin load giảm, invalidation và TTL ngắn đúng contract. |
| **Hot-key protection/L1 replication** | Một key HIT quá nhiều trên một shard. | Cache duplication, memory, cập nhật không đồng nhất. | Per-shard CPU/latency giảm, data consistency pass. |
| **Origin concurrency limit/admission** | Backend đang quá tải vì MISS hoặc refresh. | Một số người dùng phải chờ/bị từ chối; queue có deadline. | Backend tốt hơn, rejected/timeout và logical outcomes minh bạch. |
| **Rate limit retry to origin** | Miss fill failure gây nhiều retry/fetch. | Cache có thể stale hoặc trả lỗi sớm; cần policy. | Retries/fetches giảm, goodput tăng, không thổi phồng errors. |
| **Tăng cache capacity đúng nơi** | Eviction vì working set không đủ, node có headroom. | Memory pressure, chi phí, shard skew không tự sửa. | Eviction giảm, hot keys được giữ, E2E latency tốt lên. |
| **Rollback key/invalidation regression** | Deploy đổi key namespace hoặc invalidate phạm vi quá rộng. | Compatibility đa version, freshness và auth. | MISS giảm mà dữ liệu vẫn đúng theo phiên bản. |
| **Prewarm theo ngân sách** | Cold cache trước sự kiện đã biết. | Thổi tải origin, ghi đè hot keys, giá/tồn kho stale. | Warm-up được throttle, HIT tăng, origin không vượt capacity. |
| **Failover cache có kiểm soát** | Node/POP hỏng, có vùng dự phòng. | Cache dự phòng lạnh, mất data session/routing; stampede sau chuyển. | Cohort nguồn/đích đều đạt guard, không chuyển lỗi. |

### Không có một phương án mặc định cho mọi dữ liệu

Với **trang giới thiệu sản phẩm**, có thể chấp nhận stale nhỏ. Với **giá chốt đơn, tồn kho khả dụng, quyền truy cập hoặc số dư**, việc trả cũ/cross-tenant có thể gây sai dữ liệu, vi phạm chính sách hoặc mất tiền. IC phải có **data/business owner** chấp thuận nếu biện pháp thay đổi freshness hoặc consistency.

## 19. Single-flight và distributed refresh ownership

### 19.1. Single-flight cùng tiến trình

Một thuật toán phổ biến: khi nhiều threads cùng miss key K, **một leader fetch origin**, các followers chờ kết quả của leader; khi fill thành công, tất cả dùng chung kết quả đã được kiểm tra.

~~~text
lookup(K):
    if cache_has_fresh(K):
        return fresh_value(K)

    result = single_flight_by_key(K, function():
        # Bên trong vùng leader, kiểm tra lại cache để tránh race:
        if cache_has_fresh(K):
            return fresh_value(K)

        if not origin_budget.try_acquire(K.family):
            return permitted_stale_or_explicit_unavailable(K)

        value = fetch_origin_with_deadline(K)
        validate_authorization_and_data_version(value, K)
        store_cache_if_version_current(K, value)
        return value
    )

    if result.ready_within_request_deadline:
        return result.value

    return permitted_stale_or_explicit_unavailable(K)
~~~

Pseudocode này **không chạy được nguyên xi**; nó mô tả nguyên tắc. Với cache key có dữ liệu nhạy cảm, phép kiểm tra authorization phải được thực hiện **trong cả cache hit/follower path**, không chỉ leader. Cache key/namespace phải phân tách quyền từ đầu; không thể thay thế bằng một kiểm tra rời rạc không đúng vị trí.

### 19.2. Multi-instance: single-flight cục bộ chưa đủ

Nếu có **100 pods**, mỗi pod thực hiện single-flight cục bộ, vẫn có thể có **100 leaders cùng fetch một key**. Có thể cần:

- **Shared refresh lock/lease** với TTL hữu hạn, phân quyền và quan sát waiters.
- **Origin request coalescing** ở gateway/shared cache.
- **Stale serving** có giới hạn để followers không phải chờ.
- **Admission budget** để tối đa N refreshes toàn hệ thống theo key family/dependency.

Đây là đánh đổi thiết kế: shared lock có độ trễ/chi phí/điểm lỗi riêng. Nếu distributed lock store lại đang suy giảm, một cơ chế chống stampede không được phép trở thành nút nghẽn mới khiến mọi request treo.

### 19.3. Các race nguy hiểm

| Race | Nguy cơ | Guard |
|---|---|---|
| Leader chết khi đang fetch. | Followers chờ vô hạn. | Lease timeout, cancellation, retry có budget, fallback an toàn. |
| Lease hết, leader cũ vẫn chạy. | Hai leaders fill, bản cũ overwrite dữ liệu mới. | Version/CAS, fencing hoặc validation theo nguồn có thứ tự thích hợp. |
| Invalidation diễn ra giữa fetch và fill. | Dữ liệu cũ được đưa lại vào cache sau khi update. | Versioned keys, compare-version, invalidation epoch và commit ordering. |
| Followers không có deadline riêng. | Origin QPS giảm nhưng user requests treo đến timeout. | Follower wait deadline, stale/error outcome rõ. |
| Lock key quá rộng. | Nhiều keys không liên quan bị serialize vào một lock. | Scope theo key/group đúng, tính fairness. |
| Lock key quá hẹp/khác giữa pods. | Duplicate leaders không được gộp. | Canonical key format và ownership thống nhất. |
| Retry khi leader thất bại không có jitter. | Herd thứ hai sau lock release. | Backoff, budget và điều kiện failure handling. |

**Không dùng distributed lock để hứa exactly-once side effects.** Chống stampede là giảm duplicate fetch; tính đúng nguồn dữ liệu cần versioning/transactions/authorization phù hợp.

### 19.4. Đo hiệu quả thật

Coalescing hiệu quả khi đồng thời:

- **Origin fetches/s giảm** so với miss lookups/s cùng scope.
- **Leader fetch latency và failures** không tăng quá mức.
- **Follower wait p95/p99** và user E2E trong deadline.
- Không có **refresh lock contention** kéo dài hoặc thắt nút tại một service.
- Khi leader thất bại hoặc pod restart, không tạo **recovery herd**.

## 20. TTL jitter, refresh-ahead và phục vụ stale có ranh giới

### 20.1. TTL jitter

Giả sử TTL cơ sở \(T=300\) giây và policy cho phép lệch \(\pm10\%\):

\[
T_{\text{actual}}=T\times U(0{,}9,\;1{,}1)
\]

Các entries sẽ có TTL khoảng **270–330 giây** nếu không bị invalidate/evict sớm. Phân bố đồng đều là **ví dụ**, có thể chọn thuật toán khác. Với dữ liệu có **hard max freshness**, jitter **không được** kéo TTL vượt giới hạn cho phép; có thể chỉ jitter theo hướng làm hết hạn sớm hơn.

**TTL jitter giúp phân tán expire của nhiều keys**, không chắc ngăn được stampede cho **một hot key duy nhất**: nhiều requests vẫn có thể cùng miss tại thời điểm key đó hết hạn. Khi đó cần coalescing/refresh/stale/admission theo key.

### 20.2. Refresh-ahead và probabilistic early expiration

**Refresh-ahead:** chủ động làm mới một key trước khi TTL hết, thường dựa vào truy cập gần đây, độ quan trọng và ngân sách origin. Tránh refresh toàn bộ keyspace cùng lúc; nếu lịch refresh có cùng giờ, bạn lại tự tạo một burst mới.

**Probabilistic early expiration:** một số requests bắt đầu refresh sớm với xác suất thay đổi theo thời điểm gần hết TTL, để key có cơ hội được fill trước hạn. Phải có **refresh ownership/coalescing và budget**, nếu không nhiều requests đồng loạt “được chọn” lại tạo stampede.

### 20.3. Stale-while-revalidate

Khi entry qua soft TTL nhưng chưa qua hard TTL:

1. Có thể **trả stale** nếu dữ liệu thuộc loại được phép.
2. Một leader được phép refresh **không làm nhiều requests cùng đợi**.
3. Giữ metrics **stale_served_count, data age, background refresh success/failures**.
4. Nếu refresh liên tục lỗi đến hard TTL, quyết định **explicit error/fallback khác** theo policy; không kéo stale vô hạn.

Nếu dữ liệu **bảo mật, quyền truy cập hoặc tài chính** cần độ mới mạnh, không được tự bật stale để làm latency xanh. Một thay đổi freshness trong incident cần **đánh giá người chịu trách nhiệm dữ liệu**.

### 20.4. Negative caching

Khi rất nhiều requests tra cùng một object chắc chắn **không tồn tại**, caching kết quả 404 ngắn có thể giảm origin load. Nhưng cần:

- Khóa cache phải chứa đúng **tenant, scope và đối tượng** để tránh lộ thông tin.
- TTL đủ ngắn và có invalidation khi object mới được tạo.
- Không cache lỗi authorization/permission tùy tiện, vì một policy change có thể không được phản ánh.
- Không cache **transient 500/timeout** như “not found” làm người dùng nhận kết quả sai.
- Đo riêng **negative hits, stale negative outcomes** và tỷ lệ truy vấn mới xuất hiện.

### 20.5. Mẫu quyết định theo tính chất dữ liệu

| Loại dữ liệu | Stale có thể chấp nhận? | Chú ý |
|---|---|---|
| **Ảnh/tài nguyên tĩnh có version** | Thường có, nếu URL/cache key đã bất biến hợp lệ. | Không cache nhầm asset private/public; purge/versioning đúng. |
| **Mô tả sản phẩm công khai** | Có thể trong khoảng được product owner duyệt. | Nội dung pháp lý/giá có thể yêu cầu cập nhật ngay. |
| **Giá bán và khuyến mãi** | Phụ thuộc chính sách sản phẩm và điểm chốt giá. | Giá hiển thị cũ có thể gây khiếu nại hoặc xử lý sai. |
| **Tồn kho/giữ chỗ** | Thường cần ranh giới consistency chặt. | Không dựa vào cached stock để cam kết một đơn đã giữ hàng. |
| **Quyền truy cập/tenant ACL** | Thường không chấp nhận stale vượt policy bảo mật. | Nguy cơ lộ dữ liệu cross-tenant; invalidation phải đáng tin. |
| **Số dư/charge/payment status** | Cần xác minh nguồn và hợp đồng mạnh. | Không dùng stale để báo “đã thanh toán” hoặc “chưa trừ tiền” thiếu căn cứ. |
| **Gợi ý/nội dung không thiết yếu** | Thường linh hoạt hơn nếu được cho phép. | Stale vẫn phải có thời hạn và quan sát. |

**Nguyên tắc:** Giảm stampede bằng **cách giảm origin fan-out**, nhưng không đánh đổi tính đúng dữ liệu một cách âm thầm.

## 21. Tính đúng dữ liệu, phân quyền và an toàn khi cache bị lỗi

Một cache incident đôi khi trông như sự cố hiệu năng nhưng có thể tạo **rủi ro bảo mật hoặc mất tính đúng nghiệp vụ**. Ví dụ, để tăng hit ratio, một thay đổi bỏ tenant ID khỏi cache key có thể làm khách hàng A thấy dữ liệu B. Hoặc một stale price đã hết hiệu lực được dùng để tính tiền trong checkout.

### 21.1. Checklist correctness trước khi đổi policy

1. **Source of truth:** dữ liệu chuẩn nằm ở đâu; cache chỉ là bản sao hay có vai trò lưu trạng thái chính?
2. **Định danh và namespace:** key có phân biệt tenant, vùng, locale, permission, variant, version và đối tượng đúng không?
3. **Freshness contract:** có hard maximum age, invalidation trên cập nhật và fail-closed rule không?
4. **Authorization:** kiểm tra quyền ở request và cache layer có còn đúng khi serving stale hoặc coalesced?
5. **Write/read consistency:** sau khi cập nhật giá/tồn kho, entry cũ có thể phục vụ trong bao lâu và tại điểm chốt đơn thế nào?
6. **Race invalidate–refresh:** fetch bắt đầu trước khi update có thể ghi đè phiên bản mới không?
7. **Cache key collision:** key normalization, encoding, hash version, đặc biệt khi deploy hai versions cùng lúc.
8. **Error caching:** negative cache và transient error có bị nhầm, có ẩn object mới hoặc trạng thái quyền vừa thay đổi không?
9. **Dữ liệu nhạy cảm:** cache logs, key/value và debug dumps có lộ PII/token không; quyền đọc trace được kiểm soát?
10. **Hành vi failover:** vùng dự phòng, CDN POP hoặc Redis replica có cùng mức freshness và authorization policy không?

### 21.2. Tách đường đọc an toàn với đường ghi/giao dịch

Trong tình huống e-commerce, có thể:

- Cho phép **mô tả sản phẩm** dùng stale 30–60 giây khi origin chậm, nếu product owner đã duyệt.
- Bắt buộc **giá cuối, khả năng giữ chỗ và trạng thái thanh toán** được xác minh tại nguồn đáng tin khi thực hiện giao dịch, bất kể trang danh mục trước đó dùng cache.
- Nếu nguồn để xác nhận giá/tồn kho đang không khả dụng, **không giả vờ thanh toán thành công** chỉ vì trang chi tiết được cache.
- Giữ **idempotency và đối soát** cho thao tác ghi khi người dùng retry do trang/checkout chậm.

Một biện pháp giúp p95 xuống nhưng khiến **khách nhìn nhầm giá hoặc bị lộ thông tin tenant khác** không phải mitigation thành công. Nếu có rủi ro bảo mật/dữ liệu, cần kích hoạt quy trình phù hợp và đánh severity theo rủi ro, kể cả chỉ một nhóm nhỏ bị ảnh hưởng.

### 21.3. Tránh “flush toàn cache”

Lệnh xóa toàn bộ dữ liệu cache có thể:

- Biến **mọi request tiếp theo** thành miss, gây **cold-cache stampede** toàn hệ thống.
- Tạo DB CPU, lock, connection pool và vendor calls vượt công suất.
- Làm mất trạng thái nếu một phần cache đang được dùng như store chính/phiên.
- Phá thời hạn dữ liệu cần giữ hoặc làm lệch các phiên ứng dụng cũ.

Chỉ xem xét invalidation **có phạm vi, có chủ sở hữu và có kế hoạch warm-up/admission** khi cần sửa dữ liệu sai; không dùng flush như phản xạ mặc định đối với hit ratio thấp.

## 22. Phân cấp severity và tổ chức Incident Command

### 22.1. Tác động quan trọng hơn tỷ lệ MISS

Không có ngưỡng chung “HIT dưới 90% là SEV2”. Mức severity phải dựa trên:

| Yếu tố | Câu hỏi |
|---|---|
| **User impact** | Bao nhiêu người dùng, request hay logical transactions bị chậm, lỗi hoặc vượt deadline? |
| **Business criticality** | Trang tĩnh chậm hay checkout/tính giá/truy cập dữ liệu nhạy cảm bị ảnh hưởng? |
| **Phạm vi** | Một POP, region, shard, tenant, key family hay toàn hệ thống? |
| **Xu hướng và blast radius** | Miss/s, origin fetch, backend queue, pool wait đang tăng nhanh hoặc lan sang service khác? |
| **Dữ liệu/bảo mật** | Có stale sai giá/tồn, cross-tenant leak, auth mismatch hoặc tác dụng phụ giao dịch không? |
| **Khả năng xử lý** | Có coalescing, safe stale, origin capacity, failover, rollback và người phê duyệt không? |
| **Thời gian** | Deadline bị vượt bao lâu, cache expire chu kỳ tiếp theo có nguy cơ kích hoạt lại không? |

Ví dụ hit ratio giảm 20 điểm phần trăm trên một cache không trọng yếu chưa chắc là incident nghiêm trọng. Ngược lại **một key quyền truy cập bị cache sai** có thể cần xử lý bảo mật khẩn cấp dù tỷ lệ MISS và latency vẫn bình thường.

### 22.2. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Xác định phạm vi/tác động, severity, ưu tiên phục hồi, điều phối thay đổi, nhịp cập nhật và quyết định state. |
| **Technical Lead** | Vẽ request/cache/origin path, phân tích miss/eviction/stampede/hot shard, giả thuyết và phản chứng, kế hoạch mitigation. |
| **CDN/gateway owner** | POP, purge, cache status, stale/revalidation, edge-to-origin routing, WAF/limits. |
| **Application/cache owner** | L1/L2 key schema, TTL, coalescing, refresh, cache client errors, rollout config. |
| **Redis/infra/platform SME** | Node/shard ops, CPU/network/memory/evictions, replication, quotas, failover và capacity. |
| **Database/origin SME** | Origin query cost, locks, pool pending, downstream capacity, correctness khi refill. |
| **Data/security/product owner** | Tính đúng của stale/negative cache, quyền truy cập, giá/tồn kho, dữ liệu nhạy cảm, mức chấp nhận. |
| **Communications Lead** | Thông báo user journey bị chậm/sai, workaround an toàn, phạm vi và mốc cập nhật. |
| **Scribe** | Timeline, metrics, thay đổi, actor, giả thuyết, bằng chứng, approval và handoff. |

Một đội nhỏ có thể kiêm nhiều vai trò. Tuy nhiên, **thay đổi freshness/authorization hoặc dữ liệu giao dịch cần phê duyệt theo policy**; IC không được tự bỏ qua guard chỉ vì origin đang bão hòa.

### 22.3. Một incident hay nhiều incident?

Một TTL stampede có thể đồng thời phát cảnh báo **CDN MISS, Redis latency, DB connection pool, 5xx và checkout latency**. Nếu cùng nguồn và đợt ảnh hưởng, nên **liên kết các alert vào một incident** và tạo workstream theo dependency. Nếu phát hiện một sự cố khác **độc lập hoặc tác động thứ cấp cần phục hồi riêng**, áp dụng chính sách incident liên quan và liên kết causal evidence; không gộp vô điều kiện để che scope.

### 22.4. Mẫu thông tin khi declare

~~~text
Incident: INC-CACHE-271
State: RESPONDING; Severity: SEV2 tạm theo impact policy
Tác động: trang sản phẩm và một phần checkout chậm/lỗi tại vùng A
Impact start: 09:02, ước lượng từ client RUM và origin metrics
Cache scope: CDN → app L1 → shared L2, key family product_public_detail
Evidence: HIT giảm 99,5%→75%, miss/s ~60→3.000, DB pool wait tăng
Giả thuyết: TTL/invalidation burst và nhiều origin fills cùng key
Chưa biết: giá/tồn kho có chịu ảnh hưởng correctness không
IC: ca trực; TL: Product service; SMEs: cache/DB/data
Hành động tiếp: trace sampled hot key, giới hạn origin concurrency
Next update: 09:20; Comms theo phạm vi đã xác minh
~~~

Trong thực tế phải ghi **ngày, múi giờ, actor và nguồn dữ liệu**, không chỉ giờ phút. Nhiều đội cùng phát hiện với độ trễ metrics khác nhau, nên “alert xuất hiện đầu” không đồng nghĩa “impact bắt đầu ở đó”.

## 23. Tình huống xuyên suốt: flash sale, hot key và stampede

**Bối cảnh giả định:** Một trang sản phẩm nổi bật nhận tổng **12.000 requests/s**; nhóm dữ liệu **product_public_detail** chiếm phần lớn traffic. Bản ghi sản phẩm công khai được cache tại edge, app và Redis; phần dữ liệu mô tả cho phép **stale tối đa 60 giây** nếu product owner đã phê duyệt, nhưng **giá cuối/tồn kho** phải được kiểm tra qua đường nghiệp vụ riêng trước khi xác nhận đơn.

Trước sự kiện, cache layer được theo dõi có HIT **99,5%**, tương ứng khoảng **60 misses/s** khi mỗi request thực hiện một lookup. Một key sản phẩm nổi bật chiếm **70% traffic** tại tầng này (~8.400 lookups/s). Nhiều keys được warm cùng thời điểm với TTL giống nhau; một đợt invalidation do cập nhật catalog làm nhiều entry hết fresh đúng lúc origin chậm.

### 23.1. Dữ liệu ở từng giai đoạn

| Tín hiệu | 08:55 — baseline | 09:06 — incident | 09:19 — giảm tác động | 09:33 — ổn định hơn |
|---|---:|---:|---:|---:|
| **Lookup requests/s ở tầng theo dõi** | 12.000 | 12.000 | 12.000 | 12.000 |
| **Fresh HIT ratio** | 99,5% | 75% | 90% | 99,2% |
| **Miss lookups/s** | 60 | 3.000 | 1.200 | 96 |
| **Origin fetches/s do misses** | ~55 | ~2.600 | ~120 | ~75 |
| **Origin capacity an toàn cho request mix** | ~500 fetches/s | ~500 fetches/s, đang quá tải | ~500 fetches/s | ~500 fetches/s |
| **p95 user-facing product page** | ~170 ms | ~4.500 ms | ~350 ms | ~190 ms |
| **Client timeout/5xx** | Thấp | Tăng mạnh | Giảm nhưng vẫn còn | Về dải chấp nhận theo policy |
| **DB pool wait / query latency** | Thấp | Cao | Giảm | Ổn định |
| **Refresh waiters / stale served** | Thấp | Không kiểm soát tốt | Có coalescing và stale có giới hạn | Thấp và được quan sát |
| **Dữ liệu giá/tồn tại checkout** | Đúng theo nguồn | Phải kiểm tra riêng | Vẫn bắt buộc xác minh riêng | Đối soát và E2E pass |

**Cách đọc:**

- Lúc 09:06, **3.000 misses/s** không đồng nghĩa **3.000 origin fetches/s**. Dashboard riêng ghi khoảng **2.600 forwarded fetches/s**; phần còn lại có thể coalesced, từ chối, phục vụ stale hoặc khác semantics, phải đo từng nhóm.
- Origin có capacity đã kiểm chứng **~500 fetches/s** với request mix này, nên offered **~2.600** tạo nguy cơ quá tải rõ. Không suy chính xác bao nhiêu requests nằm trong DB queue bằng phép trừ 2.600−500 vì còn timeout/drop/in-flight.
- Lúc 09:19, HIT mới đạt **90%** nhưng origin fetches chỉ **~120/s** nhờ coalescing/stale với guard. Đó là dấu hiệu giảm tải kỹ thuật; vẫn có khách bị lỗi và phải kiểm tra stale correctness.
- Lúc 09:33, origin fetches giảm, user latency phục hồi; **chưa tự Resolved** vì cần xác minh chu kỳ TTL tiếp theo, đường checkout và dữ liệu.

### 23.2. Chuỗi nguyên nhân giả định để điều tra

~~~mermaid
flowchart TD
    A["Warm nhiều keys cùng giờ / invalidation catalog"] --> B["TTL expire nhiều entry; hot key trở thành MISS"]
    B --> C["Nhiều pods đồng thời rebuild / origin fetch"]
    C --> D["DB query và connection pool quá tải"]
    D --> E["Origin latency tăng / refresh fail"]
    E --> F["MISS kéo dài; client retries và timeout"]
    F --> C
    G["Single-flight + bounded stale + origin budget"] -.-> C
    H["TTL jitter + targeted refresh + version guard"] -.-> B
~~~

**Đây là giả thuyết điều tra**, không phải kết luận chỉ vì deploy và miss tăng cùng thời điểm. Cần trace, cache fill/invalidation events và DB query timing để phân biệt trigger TTL, invalidation hoặc vấn đề origin có trước.

### 23.3. Timeline Incident Command

| Giờ (UTC+07:00) | Quan sát/quyết định | Bằng chứng/owner |
|---|---|---|
| **08:55** | Baseline cache và origin ổn, chiến dịch sắp bắt đầu. | On-call kiểm tra prewarm, cache hit/miss, DB quota, synthetic. |
| **09:00** | Mở bán, demand ổn định ở khoảng 12.000 lookups/s tầng theo dõi. | Ghi mốc marketing/traffic; chưa tự declare. |
| **09:02** | Product page p95 và một phần checkout deadline misses bắt đầu tăng. | **Impact start ước lượng**, RUM và synthetic. |
| **09:05** | Alert origin pool wait/miss burst và user SLI phát. | **DETECTED**, kiểm tra sample/telemetry. |
| **09:06** | HIT 75%, ~3.000 misses/s, ~2.600 origin fetches/s, DB quá tải. | On-call nghi stampede; xác minh layer và hot key. |
| **09:08** | IC declare SEV2 tạm theo impact, mở bridge và phân vai. | IC, Product TL, CDN/Redis/DB SME, data owner, Comms, Scribe. |
| **09:11** | Traces cho thấy nhiều requests cùng refill một key; expire/invalidation cùng thời điểm. | Giả thuyết TTL + refill race có bằng chứng, chưa biết đúng root cause duy nhất. |
| **09:15** | IC duyệt giới hạn origin fetch, bật coalescing theo key và stale tối đa 60 giây **chỉ cho mô tả công khai**; không cho giá/tồn kho dùng stale. | Change owner, data approval, rollback plan và success metrics. |
| **09:19** | Origin fetches ~120/s, p95 trang cải thiện ~350 ms; HIT 90%, còn một số lỗi. | **Mitigating**, không tuyên bố Resolved. |
| **09:24** | Đội kiểm tra invalidation ordering, cache version và checkout E2E, phát hiện một POP còn MISS cao. | Mở workstream POP, giữ scope user rõ ràng. |
| **09:29** | POP còn lỗi được xử lý có kiểm soát; DB pool và cache refresh stable, không xóa cache toàn cục. | Technical Lead xác nhận scope mở rộng đã được xử lý. |
| **09:33** | HIT 99,2%, miss ~96/s, origin fetch ~75/s; user latency/timeout đạt guard bước đầu. | IC chuyển **MONITORING**, cửa sổ minh họa 20 phút, theo dõi TTL cycle. |
| **09:43** | Một chu kỳ expire/refresh có tính đại diện không tạo spike thứ hai; giá/tồn kho checkout vẫn đúng. | Data owner + Cache owner kiểm tra, tiếp tục Monitoring. |
| **09:53** | Đủ cửa sổ ổn định, các cohort từng lỗi và E2E/dữ liệu đạt tiêu chí. | IC xác nhận **RESOLVED**, source và rủi ro còn lại. |
| **09:58** | Communications Lead cập nhật khách hàng đã phục hồi. | Mốc thông báo khác recovered_at. |
| **10:10** | Đóng bridge, bàn giao thử nghiệm TTL jitter/prewarm/alert. | CLOSED; postmortem và action items có owner. |

### 23.4. Đọc thời gian đúng

- **Impact start:** 09:02, **detected:** 09:05 → detection delay **3 phút**.
- **Declared:** 09:08 → từ detected đến declare **3 phút**.
- **Mitigation action:** 09:15; **hiệu quả ban đầu:** 09:19, không đồng nhất hai mốc.
- **Monitoring:** 09:33–09:53 → **20 phút liên tục** theo tiêu chí minh họa.
- **Impact start đến recovered decision:** 09:02–09:53 = **51 phút** theo quy ước ghi nhận.
- **Public update:** 09:58, **Closed:** 10:10; không tự cộng chúng vào downtime nếu tác động đã được chứng minh kết thúc trước đó.

Đây là thời lượng của **một incident**, không tự gọi là MTTD/MTTR trung bình trên nhiều vụ. Nếu về sau phát hiện impact end khác thời điểm IC ghi recovered, lưu **actual impact end dựa trên evidence** và **decision timestamp** tách biệt, có correction/audit thay vì sửa lặng lẽ lịch sử.

### 23.5. Tại sao không flush cache hoặc tăng DB pool?

**Flush cache:** làm tất cả keys thành miss, đẩy nhiều traffic vào DB cùng lúc. Nếu chỉ một hot key/nhóm keys gặp stampede, flush toàn hệ thống sẽ mở rộng blast radius rất lớn.

**Tăng DB pool:** có thể tăng số queries cạnh tranh trên DB đang quá tải; connection quota không phải throughput capacity. Cần xác minh query/lock/IO và ưu tiên **coalescing + admission theo origin budget**.

**Bật stale cho mọi dữ liệu:** có thể giúp trang nhanh nhưng làm **giá chốt đơn/stock/auth sai**. Chỉ stale loại dữ liệu được phép, có hard bound, phiên bản và dữ liệu giao dịch vẫn xác minh nguồn tin cậy.

**Nới TTL vô hạn:** che đợt expiry tiếp theo nhưng tạo nợ correctness; cũng không sửa hot shard bị quá tải do nhiều HIT.

## 24. Mẫu action card và phê duyệt thay đổi

~~~yaml
incident_id: INC-CACHE-271
severity: SEV2
state: RESPONDING
action_id: MIT-03
reason: 'Product detail MISS burst; nhiều origin fetches cùng hot key'
hypothesis_confidence: probable_not_confirmed
scope:
  cache_layer: app_l1_and_shared_l2
  key_family: product_public_detail
  region: region-a
owner: 'Product Technical Lead'
decision_owner: 'Incident Commander'
approval:
  change_policy: required
  data_owner: 'Cho phép stale mô tả công khai tối đa 60 giây'
action:
  single_flight: enabled_for_public_product_details
  max_stale_age_seconds: 60
  origin_concurrency_budget: 'Giới hạn theo capacity đã kiểm chứng'
excluded_from_stale:
  - final_checkout_price
  - inventory_reservation
  - authorization_and_tenant_acl
risks:
  - 'Followers có thể timeout nếu leader fetch quá chậm'
  - 'Invalidation race có thể phục vụ version cũ'
  - 'Cache L1 mỗi pod không gộp được toàn bộ traffic nếu không có shared guard'
rollback: 'Khôi phục config theo change policy, không xóa toàn cache'
verify:
  - 'Origin fetch/s và DB pool wait giảm'
  - 'Client p95/p99, errors, deadline miss giảm'
  - 'Stale age dưới hard limit, giá/tồn kho đúng'
  - 'Không có stampede lặp ở chu kỳ TTL'
next_check_at: '2026-12-01T09:19:00+07:00'
~~~

**Schema chỉ minh họa** để ghi quyết định điều phối, không phải file cấu hình dùng trực tiếp cho Redis, CDN hoặc Kubernetes. Số giới hạn concurrency cần xác định theo **năng lực origin thực tế**, và phải ghi cách fallback khi limit được sử dụng hết. Mọi hành động có **người thực hiện, người duyệt, mốc kiểm tra và đường hoàn nguyên**, giữ audit.

## 25. Truyền thông trong sự cố cache và trang sản phẩm

Từ góc nhìn khách hàng, “cache stampede” chỉ là một cơ chế nội bộ. Thông báo công khai nên nói **tính năng nào chậm/lỗi, nhóm nào bị ảnh hưởng, có rủi ro dữ liệu cần lưu ý và khi nào cập nhật tiếp**. Không công bố key nhạy cảm, cấu hình shard, endpoint nội bộ hoặc root cause chưa xác nhận.

### Mẫu ban đầu

> **09:10 — Đang điều tra.** Một phần người dùng tại vùng A đang gặp tình trạng tải trang sản phẩm chậm hoặc không truy cập được một số nội dung. Chúng tôi đang kiểm tra hệ thống phục vụ dữ liệu sản phẩm và ảnh hưởng liên quan đến thao tác mua hàng. Cập nhật tiếp lúc 09:25.

### Mẫu đang giảm tác động

> **09:20 — Đang giảm tác động.** Chúng tôi đã điều chỉnh cơ chế phục vụ và làm mới nội dung sản phẩm. Thời gian tải trang đã cải thiện, nhưng một số yêu cầu vẫn có thể chậm. Những thông tin cần xác nhận tại bước đặt hàng tiếp tục được kiểm tra bằng luồng nghiệp vụ thích hợp. Cập nhật tiếp lúc 09:35.

### Mẫu Monitoring

> **09:35 — Đang theo dõi.** Các trang sản phẩm đang hoạt động ổn định hơn, và đội kỹ thuật tiếp tục kiểm tra các vùng từng bị ảnh hưởng, dữ liệu hiển thị và khả năng duy trì ổn định qua các đợt làm mới nội dung. Chúng tôi sẽ cập nhật khi hoàn tất xác minh.

### Mẫu Resolved

> **09:58 — Đã xác nhận phục hồi.** Dịch vụ hiển thị nội dung sản phẩm được xác minh hoạt động ổn định trở lại lúc 09:53. Đội kỹ thuật đã kiểm tra trải nghiệm trang sản phẩm, kết quả giao dịch liên quan và độ chính xác dữ liệu theo tiêu chí phục hồi. Chúng tôi tiếp tục cải tiến khả năng phục vụ khi lưu lượng tăng cao.

**Nếu có bằng chứng sai giá, sai tồn hoặc lộ dữ liệu**, không dùng mẫu “chỉ chậm” ở trên. Phải cập nhật impact statement và phối hợp chủ sở hữu nghiệp vụ/bảo mật cùng Communications Lead theo quy trình phù hợp.

## 26. Tiêu chí Monitoring và Resolved: không chỉ HIT xanh

### 26.1. Điều kiện vào Monitoring

- **User p95/p99, logical success và deadline misses** đã cải thiện về dải dự kiến cho các nhóm bị ảnh hưởng.
- **Miss/s, origin fetches/s, refresh duplicates và backend queue/pool** không còn tăng mất kiểm soát.
- Cache layer lỗi/POP/hot shard đã có owner, không còn một vùng bị che trong aggregate.
- Biện pháp stale, negative caching, TTL và coalescing đang chạy **trong giới hạn correctness** và được data owner chấp nhận.
- Nếu còn backlog/refresh failures hoặc một nhóm chưa đủ mẫu, đã có **phương án, người theo dõi và cách kiểm chứng chủ động**.
- Có kế hoạch quan sát qua **chu kỳ TTL/expire hoặc thay đổi dữ liệu có ý nghĩa**, không chỉ chờ 2 phút đầu sau warm-up.

### 26.2. Recovery evidence pack

| Nhóm điều kiện | Bằng chứng bắt buộc theo phạm vi | Bẫy cần tránh |
|---|---|---|
| **User journey** | E2E product page/checkout, latency, errors và deadline theo cohort. | Cache hit ratio đẹp nhưng client timeout. |
| **Cache semantics** | HIT/MISS/BYPASS/STALE/REVALIDATE và sample count đúng tầng. | Nhầm bypass/no-data với miss thấp. |
| **Origin capacity** | Origin fetches, pool pending, DB query p95/locks/IO ổn và có headroom. | Chỉ xem app CPU hoặc Redis HIT. |
| **Stampede guard** | Duplicated fills/leader/follower, lock wait và refresh failures trong ngưỡng; không lặp qua chu kỳ expire. | Single-flight giảm origin QPS nhưng followers vẫn timeout. |
| **Hot spot** | Per-shard/per-POP ops, latency và CPU/network đã được xác minh. | Cluster CPU trung bình thấp che một shard bão hòa. |
| **Freshness** | Stale age/hard TTL, invalidation lag và dữ liệu đúng theo source of truth. | Latency giảm nhưng giá/tồn kho/ACL stale sai. |
| **Privacy/security** | Không lộ cross-tenant, cache key/headers tách đúng quyền; data owner duyệt. | Gộp keys để tăng HIT bất chấp permission. |
| **Cohort coverage** | Vùng, tenant, route, version và key family từng lỗi có phép đo/synthetic đại diện. | Một POP không traffic được coi đã khỏe. |
| **Backlog/secondary impact** | Queue pending, retry/DLQ, giao dịch liên quan được kiểm tra/đối soát. | Đóng khi cache khỏe nhưng order pipeline còn lỗi. |
| **Độ ổn định** | Monitoring window hoặc chu kỳ nghiệp vụ đủ đại diện và không có tái phát. | Một datapoint xanh ngay sau fill. |
| **Quyết định** | Technical Lead/cache+origin SMEs và data owner khi cần xác nhận; IC phê duyệt, ghi nguồn/mốc. | Bot tự Resolved khi HIT vượt ngưỡng. |

### 26.3. Recovery phải bao gồm đợt TTL tiếp theo

Một biện pháp chỉ **prewarm lại toàn bộ keyset** sẽ làm hit ratio tăng ngay. Nếu keys vẫn có TTL 300 giây cùng thời điểm fill, **5 phút sau stampede có thể tái phát**. Vì vậy recovery validation nên có **chu kỳ expire/refresh đại diện** hoặc game day/synthetic có kiểm soát chứng minh guard chịu được chu kỳ đó. Cửa sổ 20 phút trong case chỉ là **ví dụ**, không phải ngưỡng áp dụng mọi service.

Nếu tốc độ traffic thấp khiến không có key expire trong cửa sổ theo dõi, cần phép đo chủ động và ghi **giới hạn bằng chứng**; không coi im lặng là kết luận mọi nhóm khỏe.

### 26.4. Khi mitigation chỉ bảo vệ một phần

Một origin concurrency cap có thể giúp DB ổn nhưng **15% người dùng nhận 503**. Một stale mode có thể phục vụ trang sản phẩm nhưng **không phục vụ được giá/tồn kho để chốt đơn**. Trong các tình huống đó, trạng thái phù hợp có thể là **MITIGATING/RESPONDING hoặc MONITORING có điều kiện theo policy**, nhưng **chưa thể xác nhận toàn bộ phạm vi đã Resolved** nếu tác động khách hàng còn nghiêm trọng.

### 26.5. Tái phát

Nếu miss/origin burst quay lại trong Monitoring, IC đánh giá severity lại, cập nhật workstreams và quay **RESPONDING** theo policy; nếu cửa sổ phải liên tục thì **reset** khi tái phát. Sau Resolved, tạo event và quyết định **reopen hoặc linked incident** theo chính sách, giữ lịch sử và thời điểm tác động thật.

## 27. Postmortem không đổ lỗi và action items có nghiệm thu

### 27.1. Câu hỏi hậu kiểm

1. **Ai bị ảnh hưởng?** Bao nhiêu users/operations, vùng/POP/tenant, latency, errors, giá/tồn kho/correctness?
2. **Trigger ban đầu?** TTL expire đồng bộ, invalidation change, Redis outage, L1 cold start, deploy key schema hay traffic flash crowd?
3. **Đường khuếch đại?** Có bao nhiêu cache lookups, misses, origin fetches, retries và duplicate fills cùng key?
4. **Tầng nào nghẽn?** Edge, L1, L2 shard, DB pool, query/locks, vendor quota, network hay coalescing leader wait?
5. **Khả năng quan sát:** tại sao dashboard chỉ có hit ratio tổng; có metrics per-region, expired, evicted, stale, bypass và hot shard không?
6. **Định nghĩa dữ liệu:** freshness contract, permission và invalidation ordering có được biết/truy cập trong incident không?
7. **Mitigation:** vì sao chọn stale/coalescing/admission hay rollback; có tác động cho user bị từ chối hoặc dữ liệu cũ không?
8. **Hệ quả thứ cấp:** DB queue, payment/order retry, DLQ, client timeout hay một POP/vùng nhận tải có ảnh hưởng kéo dài?
9. **Recovery:** guard có thử chu kỳ TTL sau warm-up, hot key và nhóm ít traffic không?
10. **Prevention:** cache capacity, key partitioning, TTL jitter, prewarm budget, test data correctness và fault injection thiếu gì?
11. **Vai trò/quyền:** IC, technical owners, security/data owner và approval có đủ rõ để hành động an toàn không?
12. **Bài học:** action item có owner, deadline và test chứng minh hiệu quả hay chỉ mô tả ý định?

### 27.2. Phân tích hệ thống thay vì trách cá nhân

Một kết luận yếu là **“on-call quên warm cache”**. Phân tích hữu ích hơn:

> “Công cụ warm-up đặt TTL cùng một giá trị và khởi chạy toàn bộ keys trong một phút; hệ thống không có jitter hay refresh ownership trên nhiều pods. Dashboard chỉ theo dõi HIT tổng, không có duplicate origin fetches và per-key-family miss, nên tín hiệu stampede ban đầu bị phát hiện qua DB pool wait. Runbook không nêu hard freshness guard cho dữ liệu giá.”

Phân tích này nêu **điều kiện thiết kế và quan sát** có thể sửa, thay vì chỉ đòi người trực “cẩn thận hơn”.

### 27.3. Action items minh họa

| Phát hiện | Hành động | Owner minh họa | Tiêu chí nghiệm thu |
|---|---|---|---|
| TTL 300s của nhiều keys hết hạn cùng lúc. | Áp TTL jitter hợp lệ và targeted refresh-ahead có budget. | Cache/platform owner | Game day expire 50.000 keys: origin peak trong guard, freshness đúng. |
| Nhiều pods cùng fetch một hot key. | Thêm coalescing/shared refresh ownership, timeout và version guard. | Application owner | Load test một key 10k QPS: origin calls và follower p99 đạt chỉ tiêu. |
| Redis shard nóng dù hit ratio tốt. | Thêm per-shard ops/latency, phân tích hot key, tối ưu L1/read distribution. | Redis/platform owner | Inject hot key, cảnh báo đúng shard, không tạo dữ liệu stale sai. |
| Cache evictions không được theo dõi. | Thêm working-set/key churn/eviction counters và capacity sizing. | Observability owner | Test memory pressure: phân biệt eviction với TTL expiry. |
| Origin tự nhân fetches khi cache miss. | Thêm origin concurrency budget và metric fetch/miss đúng scope. | Backend owner | Simulate cold cache, backend không vượt capacity, rejection được ghi. |
| HIT tổng che nhóm vùng A. | Dashboard cache layer × POP/region × key family kèm sample count. | Monitoring owner | Inject một POP miss tăng, alert phát dù aggregate xanh. |
| Stale có thể che giá sai. | Phân loại dữ liệu theo freshness và test checkout price/inventory source checks. | Data/product owner | Game day stale catalog: chốt đơn vẫn lấy giá/tồn đúng. |
| Cache key thiếu tenant hoặc quyền. | Review canonical key, Vary/auth policy và kiểm thử cross-tenant. | Security/backend owner | Test tenant A/B không đọc chéo dù cache warm/cold. |
| Recovery chưa thử TTL cycle. | Bổ sung guard quan sát expire/refresh representative, synthetic. | Reliability owner | Game day key expire lại sau refill: không tái phát. |
| Runbook đề xuất flush rộng. | Sửa runbook targeted invalidation, prewarm/admission và approval. | Incident program owner | Diễn tập on-call không flush global và phục hồi an toàn. |

Mỗi item trong hệ thống thật phải có **owner, deadline, mức ưu tiên, ticket và phép kiểm nghiệm thu được lưu**. Không đánh dấu hoàn thành chỉ vì đã thêm Redis memory hoặc đổi TTL mà chưa chứng minh **trải nghiệm và dữ liệu** tốt hơn.

## 28. Game day: tái hiện cache miss, stampede và hot key

### 28.1. Mục tiêu

Diễn tập phải kiểm tra ba loại sự cố **khác nhau nhưng liên quan**: nhiều misses vì working set/TTL, nhiều origin fetches trùng do stampede, và một shard nóng ngay khi hit ratio còn cao. Chạy trong **môi trường được phê duyệt**, có capacity guard, dữ liệu giả/sandbox, kế hoạch dừng và rollback.

| Bài diễn tập | Fault injection an toàn | Cần chứng minh |
|---|---|---|
| **Cold L1 pods** | Rollout canary với cache trống trên vài pods. | Thấy HIT L1 giảm nhưng L2/origin có thể vẫn ổn; prewarm theo budget. |
| **TTL synchronized** | Fill nhiều test keys cùng TTL và tăng traffic ở mốc expire. | Miss burst được nhận diện; jitter/refresh giảm peak. |
| **Một hot key hết TTL** | Một key công khai nhận traffic cao và origin test chậm. | Single-flight/coalescing giới hạn duplicate fetch, follower latency đạt guard. |
| **Hot Redis shard nhưng HIT cao** | Synthetic read skew vào một shard test. | Per-shard metric phát hiện, không suy từ cluster average. |
| **Capacity eviction** | Giảm cache memory sandbox hoặc thêm key churn có giới hạn. | Phân biệt eviction với expiration, tránh giải pháp TTL sai. |
| **Invalidation-after-fill race** | Thay dữ liệu test trong lúc refresh đang chạy. | Version/CAS ngăn ghi đè stale lên mới. |
| **CDN POP cold hoặc failover** | Routing một cohort test sang POP/vùng chưa warm. | Region/POP dashboard và origin budget nhận biết đúng. |
| **Cache outage → bypass** | Cho test cache client timeout trong giới hạn. | Origin admission bảo vệ backend; metric BYPASS/no-data đúng. |
| **Stale catalog vs price** | Catalog test stale, checkout dùng nguồn giá/tồn riêng. | Trang có thể nhanh nhưng giao dịch vẫn đúng. |
| **Recovery herd** | Đồng thời nới giới hạn sau khi origin test hồi phục. | Coalescing, jitter và rate-control không gây đỉnh thứ hai. |

### 28.2. Trình tự game day

1. **Baseline:** công bố expected HIT/MISS/origin fetches, user p95, correctness và cache resources.
2. **Tạo fault giới hạn:** chọn một trong các nhánh TTL/cold/hot shard/invalidation.
3. **Quan sát mốc:** đội xác minh event start, detect và phạm vi cohort; so MISS/s với origin/s.
4. **Declare giả lập và phân vai:** IC, Technical Lead, CDN/cache/DB owners, data/security, Comms và Scribe.
5. **Chọn mitigation:** giả thuyết, phản chứng, owner, approval, scope, rollback, expected metrics.
6. **Kiểm chứng tác động:** người dùng còn bị từ chối/timeout không; stale có hợp lệ không; origin có khỏe thật không?
7. **Thử chu kỳ TTL tiếp:** không chỉ warm cache một lần rồi kết thúc.
8. **Bàn giao và postmortem:** timeline, guard thiếu, owner và acceptance tests.

### 28.3. Tiêu chí đạt

- Đội phân biệt được **miss nhiều keys, stampede một key và hot shard HIT cao**.
- Đo cùng lúc **cache hit/miss, origin fetch, duplicate fills, backend saturation và user E2E**.
- Không **flush toàn cache** hoặc tăng DB pool vô điều kiện.
- Các biện pháp stale/TTL/negative cache được **data owner phê duyệt**, không lộ cross-tenant.
- Hành động có **rollback, origin concurrency budget và monitoring owner**.
- Recovery validation đi qua **TTL/refresh cycle**, có synthetic theo cohort.
- Postmortem có **action items và test nghiệm thu** cụ thể.

Không gây traffic spike, keyspace flush, mass invalidation hoặc lỗi dữ liệu thử nghiệm trên production đang phục vụ thật nếu chưa có phê duyệt, phạm vi cô lập, kiểm soát tác động và phương án khôi phục.

## 29. Runbook ứng phó: từ miss burst đến phục hồi

~~~text
1. XÁC NHẬN USER IMPACT
   Client p95/p99, errors/timeouts, logical outcomes, data correctness.

2. XÁC ĐỊNH CACHE BOUNDARY
   Browser/CDN/POP, gateway, L1 pods, Redis L2, DB/result cache.

3. ĐỌC TRẠNG THÁI VÀ DENOMINATOR
   Fresh HIT, MISS, BYPASS, STALE, REVALIDATE, sample counts.

4. SO LƯU LƯỢNG
   User requests, cache lookups/s, MISS/s, origin fetches/s, retries.

5. TÌM TRIGGER
   TTL expiry, eviction, invalidate/purge, key version, cold start, outage.

6. TÌM HOT SPOT
   Hot key class, per-shard/POP ops, CPU/network, origin query hot path.

7. KIỂM TRA ĐƯỜNG CHẬM
   Single-flight leader/followers, refresh locks, pool waits, DB latency.

8. ĐÁNH GIÁ FRESHNESS VÀ QUYỀN
   Tenant isolation, auth/ACL, giá/tồn kho, negative/stale policy.

9. DECLARE VÀ PHÂN VAI
   Severity theo impact, IC, TL, CDN/cache/DB/data SMEs, Comms/Scribe.

10. MITIGATE AN TOÀN
    Coalescing, origin budget, targeted TTL/refresh, rollback đúng scope.

11. KIỂM CHỨNG BẰNG USER + ORIGIN
    Không chỉ HIT tăng: p95, goodput, 429/5xx, pool, stale age, correctness.

12. THEO DÕI CHU KỲ TÁI PHÁT
    Expire/refresh, origin warm, vùng/POP từng lỗi, owner và window.

13. RESOLVE / COMMUNICATE
    IC ghi evidence/timestamp, Communications thông báo đúng phạm vi.

14. LEARN
    Blameless postmortem, sizing, alerts, runbook và game day.
~~~

### Checklist cho Incident Commander

- [ ] Đã xác nhận **tác động người dùng và dữ liệu**, không chỉ HIT/MISS ratio?
- [ ] Đã biết **cache layer và denominator** của mọi chỉ số quan trọng?
- [ ] Đã phân biệt **MISS, BYPASS, STALE và REVALIDATION**, cùng số mẫu?
- [ ] Đã tính **MISS lookups/s và origin fetches/s** ở cùng phạm vi?
- [ ] Có xem **triggers TTL/expiry, eviction, invalidation, key namespace, cold pods**?
- [ ] Có xem **per-shard/POP/key-family hot spots** thay vì trung bình cluster?
- [ ] Có biết **một hot key HIT cao** vẫn có thể làm Redis shard nghẽn?
- [ ] Đã kiểm tra **follower wait, leader fetch, refresh failure và retry fan-out**?
- [ ] Có đối chiếu **origin DB pool/locks/IO và overall logical goodput**?
- [ ] Mọi biện pháp stale/TTL/cache key có **data/security owner và freshness guard**?
- [ ] Không thay đổi quyền truy cập/tenant isolation chỉ vì muốn tăng HIT?
- [ ] Mọi mitigation có **actor, người duyệt, scope, rollback, mốc kiểm chứng**?
- [ ] Nếu dùng admission/load shedding, có tính **người dùng bị từ chối**?
- [ ] Có thử **chu kỳ TTL tiếp theo hoặc synthetic tương đương**, tránh warm cache xanh giả?
- [ ] Các **cohort/POP/vùng từng lỗi** đã có bằng chứng phục hồi, không no-data giả?
- [ ] Hậu quả ở **DB, queue, checkout và dữ liệu giá/tồn** đã kiểm tra?
- [ ] IC quyết định Resolved dựa trên **evidence**, Communications ghi giờ thông báo riêng?
- [ ] Postmortem có **owner/acceptance test** kiểm chứng guard bị thiếu?

## 30. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách tránh |
|---|---|---|
| **HIT ratio 99% nghĩa là không thể có vấn đề cache.** | Một hot key/shard có thể nghẽn dù HIT cao. | Per-shard ops/latency, hot keys và user E2E. |
| **HIT giảm 2% là tác động nhỏ.** | Miss/s có thể tăng nhiều lần khi baseline rất cao. | Tính MISS/s, origin fetch và capacity. |
| **MISS bằng origin request.** | Coalescing, stale, bypass, refresh, retries thay đổi quan hệ. | Tách counters cùng scope và fetch reasons. |
| **Cache miss là do TTL.** | Có thể eviction, cold, key churn, bypass hoặc cache errors. | Kiểm tra expiration/eviction/invalidation và layer. |
| **Tất cả misses là stampede.** | Nhiều unique keys cold không có duplicate same-key fills. | Traces theo key class/hash có quyền và fetch duplication. |
| **Bật single-flight cục bộ đủ toàn hệ thống.** | N pods vẫn có thể có N leaders. | Shared refresh ownership/budget khi cần. |
| **Thêm Redis shards luôn sửa hot key.** | Cùng key vẫn có thể nằm trên một shard. | L1, read distribution, replication/fan-out đúng semantics. |
| **Tăng TTL vô hạn.** | Data stale và invalidation chậm, rủi ro giá/quyền. | Freshness contract, soft/hard TTL, data approval. |
| **Cache negative mọi lỗi.** | 500/403 có thể bị phục vụ sai hoặc lộ thông tin. | Chỉ negative caching theo hợp đồng và TTL/invalidations. |
| **Flush cache để làm sạch.** | Tạo cold-cache stampede và origin overload. | Targeted invalidation/warm-up có giới hạn. |
| **Tăng DB pool khi DB đang chậm.** | Lock/IO và concurrency có thể tệ hơn. | Origin budget, query analysis, coalescing. |
| **p95 thấp sau stale nghĩa là đã phục hồi.** | Có thể trả dữ liệu cũ/sai hoặc còn nhiều 429. | Business correctness, age, errors, user deadline. |
| **Origin QPS thấp nghĩa là mọi requests tốt.** | Followers có thể chờ lâu hoặc bị reject. | Coalesced wait, timeouts, logical goodput. |
| **Một POP khỏe nghĩa là toàn CDN khỏe.** | Vùng khác có cache cold/miss cao. | Recovery theo POP/region/cohort. |
| **Không có metrics nghĩa là không có MISS.** | Cache exporter lỗi hoặc traffic bypass cache. | Coverage, origin/edge/client observations, synthetic. |
| **Sửa invalidation bằng bỏ tenant khỏi cache key.** | Có nguy cơ leak cross-tenant. | Key schema đúng scope, authorization và test bảo mật. |
| **Resolved ngay sau prewarm.** | TTL chu kỳ tiếp có thể stampede lại. | Giám sát refresh/expiration cycle và guard. |
| **Đổ lỗi người trực “không tăng cache memory”.** | Che nguyên nhân concurrency, key skew hoặc change design. | Blameless analysis về capacity, guard và observability. |

## 31. Bài tập tự kiểm tra và đáp án

### Bài 1 — Tính số MISS

Một tầng cache nhận 12.000 lookups/s, mỗi request chỉ lookup một lần, có 99,5% fresh HIT. Số miss/s là bao nhiêu?

**Đáp án:** \(12.000\times0{,}005=60\) misses/s. Kết quả chỉ đúng với **cùng cache boundary** và denominator như giả định.

### Bài 2 — MISS tăng bao nhiêu lần?

Vẫn 12.000 lookups/s nhưng HIT giảm từ 99,5% xuống 75%. Số misses/s mới và hệ số tăng?

**Đáp án:** Miss ratio mới 25%, tức **3.000 misses/s**. Hệ số tăng từ 60 lên 3.000 là **50 lần**. Không được kết luận origin cũng tăng đúng 50 lần nếu có coalescing/fallback.

### Bài 3 — Origin fetch khác MISS

Hệ thống đo 1.200 miss lookups/s và 120 foreground origin fetches/s do những misses đó; các counters cùng phạm vi, không có background/retry. Forwarding ratio là bao nhiêu?

**Đáp án:** \(120/1.200=0{,}10\) hay **10%**. Có thể có collapsing/stale, nhưng cần kiểm tra **follower latency, rejected demand và correctness** trước khi nói phục hồi.

### Bài 4 — Stampede một key

Một key nhận 12.000 requests/s, cache entry vừa expire, origin cần 1,5 giây để fill, không có coalescing và mọi request đi origin. Xấp xỉ bao nhiêu origin attempts có thể được tạo trong 1,5 giây?

**Đáp án:** \(12.000\times1{,}5=18.000\) attempts theo mô hình lý tưởng. Thực tế còn pool/timeouts/admission/network nên có thể khác; đó là **cảnh báo về duplicate fan-out**, không dự báo tuyệt đối.

### Bài 5 — HIT 99% nhưng Redis chậm

Cluster Redis trung bình CPU 25%, HIT 99%, nhưng một shard 100% CPU và phần lớn traffic vào một hot key. Có thể loại trừ cache bottleneck không?

**Đáp án:** **Không.** Hot shard có thể nghẽn ngay khi dữ liệu luôn HIT. Cần per-node/shard ops, network, latency và key popularity; thêm DB pool không phù hợp.

### Bài 6 — TTL hay eviction?

Cache có TTL 10 phút nhưng hot keys bị mất sau 40 giây, evictions/s tăng cùng memory usage chạm limit. Nguyên nhân nào đáng xem trước?

**Đáp án:** **Capacity eviction/key churn**, không phải TTL đến hạn. Kiểm tra working set, entry size, policy, churn và memory/sharding; tăng TTL có thể không giúp.

### Bài 7 — Cold cache sau deploy

Một rollout tạo 20 pods mới. HIT L1 giảm đột ngột, Redis L2 HIT vẫn cao và DB QPS không đổi. Có thể kết luận stampede origin không?

**Đáp án:** **Chưa.** Có thể chỉ là L1 cold start, L2 đang hấp thụ misses. Kiểm tra pod age/rollout, L2 requests/latency và origin fetches; không coi mọi L1 miss là DB miss.

### Bài 8 — Cùng tỷ lệ HIT nhưng traffic thay đổi

Trước: A chiếm 90% lookups và hit 99%; B chiếm 10%, hit 50%. Sau: A chiếm 98%, vẫn hit 99%; B còn 2%, hit 20%. Hit ratio tổng trước/sau?

**Đáp án:** Trước **94,1%**; sau **97,42%**. Dù tổng đẹp hơn, nhóm B suy giảm nghiêm trọng. Phải so theo **cohort và traffic mix**.

### Bài 9 — Hai tầng cache

CDN có 10.000 requests, 9.000 hits. 1.000 đi tiếp vào L1, L1 hit 700, 300 đi Redis; Redis hit 250, còn 50 misses tới origin. Tỷ lệ yêu cầu đầu vào cần origin fetch trong giả định tuần tự này?

**Đáp án:** **50/10.000 = 0,5%**. Không lấy trung bình ba hit ratios vì mẫu số khác nhau. Nếu có refresh nền/retry, phép tính cần điều chỉnh.

### Bài 10 — Coalescing trong 100 pods

Mỗi pod dùng single-flight cục bộ, 100 pods cùng gặp MISS trên một key. Tối đa có thể còn bao nhiêu leaders nếu mỗi pod có ít nhất một request đúng lúc?

**Đáp án:** Có thể **100 leaders**, mỗi pod một leader. Muốn giảm sâu hơn cần shared refresh ownership, origin budget hoặc cơ chế coalescing ở tầng dùng chung, và follower deadlines.

### Bài 11 — Trả stale cho giá chốt đơn

Origin giá chốt đơn bị chậm; on-call đề xuất stale-while-revalidate tối đa 5 phút cho toàn bộ API checkout để hạ latency. Có hợp lý không?

**Đáp án:** **Không mặc định.** Giá cuối/tồn kho và điều kiện thanh toán có rủi ro correctness, phải theo hợp đồng và data owner. Có thể chỉ cho **nội dung giới thiệu sản phẩm** stale trong giới hạn được duyệt, còn checkout xác minh nguồn đáng tin.

### Bài 12 — Negative caching sai loại lỗi

Catalog origin trả 500 do DB timeout; một thay đổi định cache kết quả này như “product not found” trong 30 phút. Rủi ro?

**Đáp án:** **Sai semantics.** Transient 500 không phải 404; cache “not found” có thể làm sản phẩm hợp lệ biến mất dù DB đã hồi phục. Phải phân loại lỗi, TTL/invalidations theo contract, không cache sai kết quả.

### Bài 13 — TTL jitter

TTL 300 giây với jitter đều từ 90% tới 110% của TTL. Khoảng TTL có thể là bao nhiêu?

**Đáp án:** **270–330 giây**, nếu freshness policy cho phép kéo dài tới 330 giây. Với hard maximum 300 giây, không được chọn mô hình có thể vượt hard limit; chỉ jitter trong giới hạn an toàn.

### Bài 14 — Leader refresh thất bại

Single-flight giúp origin QPS giảm từ 2.000 còn 10/s, nhưng followers chờ 20 giây rồi timeout vì leader bị kẹt. Có thể tuyên bố mitigation thành công không?

**Đáp án:** **Chưa.** Origin load giảm nhưng người dùng vẫn không hoàn tất. Cần leader lease/deadline, follower timeout, stale/error fallback có policy và đo E2E/outcomes.

### Bài 15 — Invalidation race

Worker A fetch version cũ, worker B cập nhật dữ liệu và invalidate key, sau đó A fill bản cũ lại. Vấn đề và hướng guard?

**Đáp án:** **Stale overwrite sau invalidation**. Cần version/CAS, invalidation epoch hoặc cách kiểm soát commit/fill ordering để cache không phục hồi giá trị cũ khi nguồn đã đổi.

### Bài 16 — Cache hit cao có chứng minh quyền đúng?

Một trang trả rất nhanh nhưng cache key không chứa tenant ID và có thể dùng lại dữ liệu từ tenant khác. Đây là performance improvement chấp nhận được?

**Đáp án:** **Không.** Có rủi ro lộ dữ liệu cross-tenant, phải xử lý theo bảo mật/tính đúng, sửa key scope/authorization và kiểm tra dữ liệu. Hit ratio không được ưu tiên hơn quyền truy cập.

### Bài 17 — Queue origin sau stampede

Sau coalescing, cache HIT tăng và Redis ổn nhưng DB vẫn có nhiều pending queries, checkout timeout tăng. Có thể Resolved toàn bộ incident?

**Đáp án:** **Không.** Cần đánh giá backlog/DB queue, client outcomes, origin retries và các nhóm bị ảnh hưởng. Cache layer cải thiện không đồng nghĩa business journey đã hồi phục.

### Bài 18 — Mốc thời gian

Ảnh hưởng bắt đầu 09:02, detected 09:05, declare 09:08, mitigation 09:15, Monitoring 09:33, Resolved 09:53, public update 09:58 và Closed 10:10. Detection delay và khoảng impact start đến recovered decision?

**Đáp án:** Detection delay **3 phút**; từ 09:02 đến 09:53 là **51 phút** theo quy ước tình huống. Giờ gửi thông báo và Closed không tự là thời gian hết tác động.

### Bài 19 — Không có traffic sau chuyển POP

Sau failover, cache hit ratio tại POP vùng A không còn metric và error rate được hiển thị 0; các yêu cầu đã chuyển sang POP B. Đủ bằng chứng POP A phục hồi chưa?

**Đáp án:** **Chưa.** Không có request tại A là no-data, không chứng minh POP A healthy. Cần kiểm tra routing/POP B, synthetic hợp lệ hoặc chu kỳ traffic đại diện và xác minh A nếu còn thuộc scope.

### Bài 20 — Kiểm tra chu kỳ TTL sau prewarm

Đội warm toàn bộ 100.000 keys với TTL đồng nhất 5 phút. Sau warm-up HIT 99,9%, user latency tốt, nhưng chưa thử thời điểm expire tiếp. Có nên Resolved ngay?

**Đáp án:** **Chưa đủ bằng chứng chống tái phát stampede.** TTL đồng nhất có thể làm 100.000 keys hết hạn gần nhau 5 phút sau. Cần quan sát/diễn tập chu kỳ expire với origin budget, jitter/coalescing và xác nhận correctness.

## 32. Kết luận

**Cache miss, cache stampede và điểm nóng là ba vấn đề có liên quan nhưng có cơ chế và biện pháp xử lý khác nhau.** Miss ratio nói về xác suất không được cache phục vụ tại một tầng; stampede nói về **nhiều attempts tái tạo trùng nhau** khi entry không còn fresh; hot key/shard nói về **phân bố tải lệch**, có thể gây nghẽn ngay cả lúc HIT rất cao.

Muốn đánh giá đúng, hãy đọc **cache layer, định nghĩa HIT/MISS/BYPASS/STALE, số lookups, miss/s, origin fetches, key/shard/POP distribution, TTL/evictions và user E2E outcomes** trên cùng thời gian. Một giảm nhỏ trong hit ratio khi tải lớn có thể nhân số misses nhiều lần; một coalescing tốt có thể giảm origin fetches nhưng vẫn làm followers chờ; và một stale policy không an toàn có thể biến lỗi latency thành lỗi dữ liệu nghiêm trọng.

Trong sự cố, Incident Commander cần điều phối các biện pháp **TTL jitter, coalescing, bounded refresh/stale, hot-key protection, admission và capacity guard** với người duyệt và đường lui. **Không Resolved chỉ vì cache HIT xanh**: phải xác minh hậu quả ở origin, từng nhóm người dùng, tính đúng dữ liệu và khả năng không tái phát qua chu kỳ TTL/refresh đại diện. Postmortem không đổ lỗi, runbook và game day giúp biến những bài học ấy thành **khả năng phòng ngừa và phục hồi đáng tin cậy cho hệ thống vận hành thực**.
