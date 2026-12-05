# Lựa chọn vị trí cache theo vùng và trung tâm dữ liệu

> **Chương:** Cache phân tán  
> **Module:** DATA_CACHING

Một dịch vụ phục vụ người dùng ở Việt Nam và châu Âu nhưng chỉ có Redis tại một trung tâm dữ liệu ở châu Âu. Cùng một kết quả sản phẩm được cache đúng, TTL còn hạn, hit rate rất cao; tuy nhiên request từ Việt Nam vẫn chậm vì mỗi lần đọc Redis phải đi qua mạng liên vùng. Đặt thêm Redis gần người dùng có thể giảm latency, nhưng cũng đặt ra câu hỏi: **hai vùng có cùng dữ liệu không, khi một vùng bị cô lập thì đọc bản nào, và dữ liệu có được phép lưu ở đó không?**

Đây là bài toán **lựa chọn vị trí cache** (*cache placement*) trong hệ thống phân tán. Không thể chỉ chọn “Redis có ping thấp nhất”: một cache gần request nhưng chứa bản cũ, vi phạm phân tách tenant hoặc thiếu phương án failover vẫn có thể gây lỗi nghiệp vụ.

Bài học thuộc **DATA_CACHING**, module thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với Caffeine, Redis, Spring Cache và đo lường vận hành. Trọng tâm là chọn **tầng cache và vị trí triển khai theo vùng (region), trung tâm dữ liệu (data center, DC) và miền lỗi**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **region**, **availability zone**, **data center**, **cache trong instance**, **regional cache** và **cross-region cache**.
2. Phân tích RTT, số lần gọi liên vùng, chi phí truyền dữ liệu, data residency và failure domain trước khi quyết định placement.
3. So sánh Caffeine cục bộ, Redis chung một vùng, Redis tập trung xuyên vùng và nhiều Redis vùng độc lập.
4. Thiết kế cache routing, fallback và rate limit khi một vùng, Redis node hoặc đường mạng gặp sự cố.
5. Kết hợp TTL, source version, invalidation, read-your-writes và chống stale repopulation giữa các vùng.
6. Tránh nhầm Redis Cluster/replica với cơ chế tự động đồng bộ cache nhất quán trên nhiều quốc gia.
7. Ước lượng memory, origin QPS, traffic liên vùng và xây kịch bản kiểm thử triển khai.

## 2. Bản đồ một đường đọc nhiều vùng

~~~mermaid
flowchart LR
    UA[Người dùng vùng A] --> AA[App vùng A]
    UB[Người dùng vùng B] --> AB[App vùng B]
    AA --> LA[Caffeine L1 vùng A]
    AB --> LB[Caffeine L1 vùng B]
    LA --> RA[(Redis L2 vùng A)]
    LB --> RB[(Redis L2 vùng B)]
    RA --> DA[(Nguồn dữ liệu A)]
    RB --> DB[(Nguồn/replica B)]
    DA -. Đồng bộ nguồn theo thiết kế .-> DB
    RA -. Invalidation/version event .-> RB
~~~

Sơ đồ minh họa **một kiến trúc**, không mặc định hai database đều nhận ghi hoặc hai Redis tự replication. Mỗi tuyến phải chỉ rõ ai là primary, bản sao nào đủ mới và cơ chế invalidation hoạt động ra sao.

Một request có thể đi qua:

~~~text
Client -> CDN/edge (nếu HTTP response cho phép)
       -> Application region được chọn
       -> Caffeine L1 trong JVM
       -> Redis L2 cùng region hoặc ở xa
       -> Database primary/replica hoặc upstream API
~~~

Càng nhiều tầng, khả năng hit càng tốt trong một số workload, nhưng metadata, TTL, invalidation và phân phối lỗi càng khó. **Cache hit** chỉ nói entry còn và backend cho phép đọc, không chứng minh nó đã có bản ghi nguồn mới nhất.

## 3. Hiểu đúng region, AZ, DC và miền lỗi

| Khái niệm | Ý nghĩa thực hành | Hệ quả với cache |
| --- | --- | --- |
| **JVM/pod/instance** | Một tiến trình có heap riêng | Caffeine không tự chia sẻ entry với JVM khác |
| **Availability zone (AZ)** | Miền triển khai có hạ tầng tương đối độc lập trong một cloud region | Cross-AZ có network hop/chi phí; failover cần test |
| **Data center (DC)** | Cơ sở vật lý, topology phụ thuộc nhà cung cấp | Độ trễ, băng thông, nguồn điện, đường mạng và miền lỗi |
| **Region** | Vùng triển khai địa lý/hạ tầng cấp cao | Đọc xuyên vùng, egress, lưu trú dữ liệu và disaster recovery |
| **Edge/PoP** | Điểm hiện diện gần client, thường cache HTTP | Phù hợp nội dung public; phải kiểm soát cá nhân hóa/PII |

Không mặc định “cùng region” nghĩa cùng LAN, “khác AZ” nghĩa khác quốc gia, hay “hai DC” chắc chắn độc lập mọi rủi ro. Topology của provider và ứng dụng quyết định **RTT, khả năng cách ly sự cố và chi phí** thực tế.

Ba câu hỏi cốt lõi:

- Cache đặt **gần client, gần application hay gần nguồn**? Mục tiêu latency có thể khác nhau.
- Dữ liệu **được phép lưu, nhân bản và truyền** ở những vùng nào?
- Khi nguồn thay đổi, **ai có quyền công bố/thu hồi** entry tại mỗi vùng?

## 4. Độ trễ đường đọc: local hit và remote hit

Độ trễ request có thể phân rã:

~~~text
T_request ≈ T_app + T_cache_lookup + T_fallback
          + T_serialize + T_network + T_queue

L1 hit:          gần như không có RTT tới Redis.
Regional L2 hit: round trip trong vùng, có serialize/network.
Remote L2 hit:   thêm cross-region RTT và network jitter.
Origin miss:     thêm thời gian database/API, pool wait và tải nguồn.
~~~

Ví dụ **số đo giả định**, không phải benchmark cố định:

| Nơi đọc | Thời gian thêm minh họa |
| --- | ---: |
| Caffeine trong JVM | 0,2 ms |
| Redis cùng region | 2 ms |
| Redis khác region | 80 ms |
| Query nguồn sau cache miss | 50 ms ngoài cache lookup |

Nếu vùng A có 1.000 request/giây, L1 hit 70% và Redis tại B, thì khoảng **300 request/giây** vẫn phải đi qua mạng liên vùng dù Redis hit 100% trên phần đó. Khi Redis cùng vùng, phần RTT này có thể giảm, nhưng **nếu nguồn chỉ ở B, L2 miss vẫn cần đường đi tới B**.

Đừng suy p95/p99 từ latency trung bình. Trong một hệ thống L1 hit 95%, p99 thường chịu ảnh hưởng lớn từ những request còn lại phải đi Redis/nguồn, nhất là khi link liên vùng có đuôi độ trễ cao.

## 5. Bốn mô hình placement điển hình

| Mô hình | Đường đi | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **A. Caffeine L1 trong mỗi JVM** | App → RAM local | Gần như không có RTT, giảm Redis request | Working set nhân theo instance, invalidation khó |
| **B. Một Redis tập trung** | Mọi app region → một Redis region | Chia sẻ keyspace dễ, ít bản sao vùng | Cross-region RTT/egress, failure blast radius |
| **C. Redis riêng từng region** | App mỗi region → Redis cùng vùng | Locality, cô lập lỗi, tối ưu hot set địa phương | Nhân memory và cần đồng bộ version/invalidation |
| **D. CDN/edge** | User → PoP | Hiệu quả với ảnh và HTTP content public | Quy tắc HTTP, purge, rò dữ liệu nếu cache sai scope |

Các mô hình có thể kết hợp: CDN cho ảnh, Caffeine L1 cho DTO nhỏ, Redis L2 trong từng region, nguồn primary/replica được chọn theo độ mới. Không cần cache mọi loại dữ liệu ở mọi tầng.

## 6. Mô hình A: Caffeine trên từng instance

~~~text
App-A tại vùng VN: Caffeine-A -> nguồn
App-B tại vùng VN: Caffeine-B -> nguồn
App-C tại vùng EU: Caffeine-C -> nguồn
~~~

Phù hợp với dữ liệu nhỏ, hot set dễ tái tạo, truy vấn nguồn rẻ và nhu cầu giảm latency trong JVM. Nhưng:

- Caffeine-A, B, C là **ba bộ nhớ khác nhau**; PUT/`invalidate` ở A không tự tác động tới B/C.
- Autoscale hoặc rolling deploy tạo **cache lạnh**; nhiều instance có thể cùng nạp một key.
- TTL/eviction riêng theo JVM; heap/GC và copy dữ liệu tăng với số instance.
- Một entry stale trong B vẫn có thể hit sau khi Redis hoặc database đã thay đổi.

Ví dụ năm JVM cùng cấu hình `maximumWeight(64 MiB)`: tổng hạn trọng số cấu hình là **5 × 64 = 320 MiB**, chưa phải byte heap thật vì overhead và cách weigher tính.

Khi source load đắt và nhiều JVM cùng dùng hot set, thêm Redis L2 có thể giúp tránh việc nạp lại nguồn nhiều lần. Nhưng L2 không tự giải quyết data consistency.

## 7. Mô hình B: Redis tập trung cho các vùng

~~~mermaid
flowchart LR
    AA[App vùng A] -->|cross-region network| R[(Redis tại vùng B)]
    BB[App vùng B] --> R
    R --> D[(Nguồn dữ liệu vùng B)]
~~~

**Ưu điểm:** một Redis keyspace đơn giản để chia sẻ, quan sát TTL/eviction, cập nhật và phân bổ memory tập trung. Nếu phần lớn application và nguồn đều ở B, kiến trúc có thể hợp lý.

**Nhược điểm:** app-A phải chịu RTT liên vùng khi L1 miss; link giữa A/B có thể đứt; egress theo payload tăng; sự cố Redis tại B ảnh hưởng nhiều vùng; yêu cầu lưu trú dữ liệu có thể cấm việc sao chép dữ liệu về B.

Không khẳng định Redis tập trung luôn sai. Cần đo tỷ lệ người dùng mỗi vùng, độ trễ mục tiêu và consistency. Nếu app-A vẫn phải gọi DB tại B cho hầu hết request, chuyển riêng Redis về A có thể giảm một hop nhưng không xóa toàn bộ latency.

## 8. Mô hình C: Redis độc lập theo region

~~~text
Region A: App-A -> Caffeine-A -> Redis-A -> source đủ mới
Region B: App-B -> Caffeine-B -> Redis-B -> source đủ mới
~~~

**Ưu điểm:** giảm RTT cho L2 hit, giảm read traffic xuyên vùng, có thể điều chỉnh hot set/capacity theo traffic địa phương; sự cố link A↔B không nhất thiết làm mất mọi cache hit hợp lệ tại B.

**Đánh đổi:**

1. Cùng key có thể chiếm RAM tại tất cả vùng.
2. Một lần cập nhật nguồn cần được truyền tới tất cả cache vùng bị ảnh hưởng.
3. Event trễ/lạc có thể làm vùng A phục vụ v12 trong khi B vẫn v11.
4. Mỗi vùng cần warm-up sau deploy/failover, health check và fallback riêng.
5. Nhiều Redis cluster mang thêm chi phí hạ tầng, giám sát, TLS, ACL và vận hành.

**Hai Redis instance/cluster độc lập không tự replication.** Redis OSS/Redis Cluster thông thường không tự cung cấp strong-consistent active-active xuyên vùng chỉ vì có nhiều node ở các DC khác nhau. Một dịch vụ Redis thương mại/managed có thể có tính năng geo-replication, nhưng semantics phụ thuộc **đúng sản phẩm, edition, phiên bản và cấu hình**: asynchronous/synchronous, conflict resolution, event order và failover.

## 9. Mô hình D: cache edge/CDN

Edge phù hợp với ảnh, JavaScript/CSS versioned, nội dung public hoặc response HTTP được phép cache. Có thể giảm request về region gốc trước cả application.

**Lỗi nghiêm trọng:** để một response có profile/giá riêng/user token được cache `public` với key thiếu cookie/authorization/tenant. Khi ấy edge có thể phục vụ dữ liệu riêng cho người khác. Cần cấu hình `Cache-Control`, `Vary`, query parameters, key normalization và purge theo đúng HTTP/CDN contract.

CDN thường phục vụ **HTTP response**; Redis/Caffeine phục vụ **DTO/query result** trong ứng dụng. Hai cơ chế khác nhau và có thể cùng tồn tại, nhưng phải có version/TTL/invalidation theo từng tầng; invalidate Redis không mặc nhiên purge CDN.

## 10. Chọn vị trí bằng yêu cầu và dữ liệu đo

| Câu hỏi | Dữ liệu thu thập | Tác động tới quyết định |
| --- | --- | --- |
| Client/app ở vùng nào? | Request QPS, RTT, p95/p99 theo vùng | Nên có L2 gần app ở nơi có traffic |
| Nguồn ghi ở đâu? | Primary, replica, commit lag | Nơi loader được phép đọc đủ mới |
| Dữ liệu lưu ở đâu được phép? | Quy định residency, hợp đồng/tenant, PII | Loại kiến trúc vi phạm trước khi tối ưu latency |
| Hot set kích thước bao nhiêu? | Cardinality, payload p50/p95/p99, memory | Cân ngân sách L1/L2 từng vùng |
| Tần suất dữ liệu thay đổi? | Write rate, dependency fan-out | Chọn TTL, invalidation, generation |
| Cần RYW/strong read? | Session token, version/watermark | Bỏ qua cache cũ; primary fallback |
| Mạng đứt thì xử lý sao? | RTO/RPO, stale tolerance, failover | Thiết kế fail-open/fail-closed theo dữ liệu |
| Chi phí nguồn và network? | Origin QPS, RTT, inter-region bytes | Tối ưu lợi ích ròng |

**Thứ tự ưu tiên thường là:** bảo mật và nơi lưu dữ liệu → consistency contract → khả năng phục hồi → latency và chi phí. Một cache rất nhanh nhưng trả sai tenant hoặc dữ liệu cũ vượt giới hạn không đáp ứng mục tiêu.

## 11. Tính Redis QPS, origin load và traffic liên vùng

Gọi `Q` là tổng read QPS của một region, `h1` là L1 hit trên toàn bộ request, `h2` là L2 hit **trên những lần L1 miss**, và `s` là payload Redis hit trung bình:

\[
Q_{\mathrm{Redis}}=Q(1-h_1)
\]

\[
Q_{\mathrm{source}}=Q(1-h_1)(1-h_2)
\]

Nếu Redis ở vùng khác, payload trả về từ các lần Redis hit xấp xỉ:

\[
B_{\mathrm{remote\ hit}} \approx Q(1-h_1)h_2s
\]

Ví dụ giả định:

~~~text
Read QPS vùng A:            2.000
L1 hit rate:                  80%
L2 conditional hit rate:     90%
Payload Redis hit:            8 KiB

Redis reads = 2000 × 0,20 = 400/s.
Origin loads = 400 × 0,10 = 40/s.
Redis hit payload = 400 × 0,90 × 8 = 2880 KiB/s ≈ 2,81 MiB/s.
~~~

Nếu Redis ở vùng khác, khoảng **2,81 MiB/s payload hit** phải được truyền qua link liên vùng trong giả định này, chưa tính lệnh, overhead mạng, miss, retry, replication và các loại dữ liệu khác. Không đồng nhất công thức này với hóa đơn egress: phải đo traffic thật.

**Giới hạn:** nếu single-flight gộp nhiều request cùng key, `origin loads` thực tế có thể thấp hơn số request miss cả hai tầng; timeout/retry có thể làm tăng. Phép nhân chỉ là mô hình một request miss dẫn tới một source load.

## 12. Memory và chi phí khi nhân bản vùng

Giả sử mỗi regional Redis cần **10 GiB working set đo được**:

~~~text
1 Redis region:       ~10 GiB dataset.
3 Redis regions:      ~30 GiB nếu đều giữ cùng hot set.
Chưa bao gồm replica/failover, allocator/fragmentation,
buffers, persistence, headroom, Caffeine L1 trên mỗi JVM.
~~~

Đặt Redis ở nhiều nơi có thể tiết kiệm cross-region network nhưng tăng memory/cost. Nếu hot set ở mỗi nước khác nhau, không nhất thiết phải sao chép toàn bộ key; có thể ưu tiên **local hot keys** và lazy load phần còn lại.

Ngoài memory: chi phí CPU serialize, TLS, inter-region traffic, connection pools, event bus/outbox, replication, metrics, warming, disaster recovery và thay đổi topology. Việc chọn vị trí cache cần xét **tổng chi phí mỗi request và rủi ro lỗi**, không chỉ chi phí RAM Redis.

## 13. Request routing khác cache routing

Quy trình điển hình:

1. Global load balancer đưa client tới **app region được phép** theo latency/residency.
2. App kiểm tra **Caffeine L1** trong chính JVM.
3. L1 miss → **Redis cùng app region** nếu phù hợp.
4. L2 miss → **nguồn đủ mới**, có thể là local read replica hoặc primary tại vùng khác.

~~~text
User A -> App A -> Caffeine A -> Redis A -> primary/replica phù hợp
User B -> App B -> Caffeine B -> Redis B -> primary/replica phù hợp
~~~

Chỉ vì region B có local read replica không có nghĩa nó đã áp dụng lần ghi vừa commit ở A. **Sticky session** giảm việc chuyển vùng nhưng không tự chứng minh RYW: các JVM/Caffeine trong cùng region khác nhau, Redis có thể nhận event chậm, và load balancer vẫn có thể failover.

## 14. Fallback khi cache region lỗi

Nếu Redis-A không khả dụng, có thể:

| Phương án | Khi có ích | Nguy cơ |
| --- | --- | --- |
| Bypass Redis, đọc nguồn được phép | Duy trì tính đúng đắn nếu nguồn đủ mới | Dồn tải DB/API, p99 tăng |
| Đọc Redis-B ở region khác | Có thể tránh nguồn và bảo toàn cache hit | Cross-region RTT, stale, residency, blast radius |
| Trả lỗi tạm thời có kiểm soát | Không thể bảo đảm độ mới/quyền hoặc source đang quá tải | Giảm availability theo chủ đích |

Không nên thiết kế “cache miss/lỗi → thử tất cả vùng” theo vòng lặp không giới hạn. Một Redis chết có thể làm request đồng loạt chuyển tới Redis còn lại, gây cascade failure rồi làm DB quá tải. Cần **deadline, circuit breaker, concurrency limit, retry budget và backpressure**.

Ví dụ contract theo loại dữ liệu:

~~~text
Catalog public:      Có thể remote cache hoặc stale-if-error giới hạn.
Profile vừa sửa:     Cần minVersion; fallback primary/replica đủ mới.
Quyền/hạn mức/giá chốt đơn: Theo nguồn có thẩm quyền hoặc fail closed;
                    không tùy tiện trả một cache remote có bản cũ.
~~~

Fallback còn phải tôn trọng nơi dữ liệu **được phép di chuyển**. Nếu tenant chỉ được xử lý tại vùng A, đọc Redis-B hoặc route request sang B không được tự động cho phép.

## 15. Cache key: region có phải một phần của định danh?

Cache key phản ánh **ngữ nghĩa giá trị**, không chỉ nơi đặt máy chủ.

~~~text
product:v3:tenant:acme:id:42:currency:VND
product:v3:tenant:acme:id:42:currency:EUR
category:v2:tenant:acme:locale:vi-VN:page:1
pricing:v2:tenant:acme:market:VN:product:42
~~~

Trong một Redis chung cho nhiều region, nếu kết quả phụ thuộc **market, currency, locale, tenant, permission scope**, những tham số ấy phải có trong key hoặc cơ chế phân tách tương đương. Nếu hai thị trường cùng dùng `product:42` nhưng giá khác nhau, trả cache hit là **sai dữ liệu** dù TTL còn hạn.

### Có nên gắn region vào mọi key?

**Không bắt buộc.** Nếu Redis-A và Redis-B là hai keyspace tách biệt, key logic `product:v3:tenant:acme:id:42` có thể xuất hiện tại cả hai vùng. Cấu hình client/endpoint đã chỉ rõ vị trí lưu. Chỉ thêm region vào key nếu:

- Value thật sự khác theo region/market.
- Một Redis keyspace chung lưu nhiều biến thể vùng.
- Cần phân biệt namespace/cách tính hoặc migration theo vùng.

Không nên nhân cardinality vô ích chỉ bằng cách gắn region vật lý vào mọi key. Ngược lại, nếu giá trị phụ thuộc region mà key **không** chứa region/market, việc chuyển cache qua failover có thể phục vụ nhầm giá trị.

### Schema version và source version là hai thứ khác nhau

`product:v3:...` thường là **version cấu trúc key/payload/logic tính**. `sourceVersion=18` là **phiên bản bản ghi nguồn** đã được commit hoặc xác minh. Một key v3 vẫn có thể chứa source version 17 đã cũ; không nhầm hai version này.

## 16. Read replica và read-your-writes xuyên vùng

Giả sử primary tại region A commit sản phẩm version 11; replica ở B mới áp dụng version 10:

~~~text
t1  U tại A PUT product 42 -> primary COMMIT version 11.
t2  Event invalidation đến Redis-B -> xóa key cũ.
t3  U di chuyển/routing sang app vùng B.
t4  B Redis MISS -> loader đọc replica-B version 10.
t5  B SET Redis-B version 10.
t6  U GET thấy version 10: vi phạm read-your-writes.
~~~

**Xóa cache đúng lúc cũng không đủ nếu loader dùng nguồn chưa theo kịp.** Những yêu cầu đọc sau ghi cần một rào chắn độ mới (*version barrier*) theo cùng phạm vi dữ liệu:

~~~text
PUT trả committedVersion=11.
Session giữ minimumVersion(product:42)=11.
GET vùng B đọc cache:
  cachedVersion >= 11 -> có thể dùng nếu quyền/tuổi hợp lệ.
  cachedVersion < 11  -> bỏ qua.
Nếu replica B chưa đạt commit watermark:
  chờ giới hạn hoặc đọc primary A nếu được phép.
Nếu vẫn không thể đạt version 11:
  trả lỗi tạm thời; không nói version 10 là bản đủ mới.
~~~

**RYW không đồng nghĩa linearizability.** Session phải nhìn thấy lần ghi của chính nó hoặc một version mới hơn; người dùng khác có thể tạm thấy version cũ nếu hợp đồng cho phép eventual consistency. Muốn không đọc lùi giữa nhiều replica còn cần monotonic reads hoặc duy trì version lớn nhất đã thấy.

### Query dẫn xuất khó hơn một row

Một search page có thể không chứa product 99 trước khi product 99 được INSERT. Version của **các row đang có trong list** không chứng minh nó phản ánh INSERT mới, thứ tự sort hoặc phân trang. Nếu yêu cầu consistency trên query, dùng **snapshot/index watermark hoặc generation của nhóm query** bao phủ các thay đổi liên quan.

## 17. Invalidation giữa các DC: phát sau commit và xử lý trễ

Một write thay đổi dữ liệu nguồn có thể làm các bản sao mất hiệu lực ở Redis-A, Redis-B, Caffeine của mọi JVM, thậm chí CDN:

~~~mermaid
sequenceDiagram
    participant W as Writer vùng A
    participant DB as Primary DB
    participant E as Outbox / Event stream
    participant RA as Redis A
    participant RB as Redis B
    participant LA as L1 vùng A
    participant LB as L1 vùng B
    W->>DB: Update product v11
    DB-->>W: COMMIT thành công
    DB->>E: ProductChanged v11 (outbox/CDC)
    E->>RA: Evict / bump generation
    E->>RB: Evict / bump generation
    E->>LA: Local invalidation
    E->>LB: Local invalidation
~~~

Sơ đồ thể hiện **mục tiêu giao sự kiện**, không nói mọi consumer xử lý tức thời. Nếu vùng B mất kết nối với event bus:

~~~text
Region A đã invalidate v10 sau commit v11.
Region B chưa nhận event -> Redis-B và Caffeine-B có thể còn v10.
~~~

Một thiết kế tương đối tin cậy nên có:

1. **Commit trước, invalidate sau**. Không công bố DTO mới vào cache trước khi transaction nguồn commit.
2. **Transactional outbox hoặc CDC** khi cần sự kiện tồn tại bền vững dù process sập ngay sau commit.
3. Event ID, tenant, aggregate, source version, old/new group khi thay đổi membership.
4. Consumer idempotent; tránh việc event v11 tới muộn **ghi đè v12**.
5. Replay/backlog/dead-letter và giám sát **commit-to-invalidation lag theo region**.
6. TTL/version barrier bảo vệ đường đọc trong khoảng event chưa được xử lý.

**Pub/Sub thường không đủ để bảo đảm delivery khi subscriber offline** nếu không có durable replay. Redis `DEL` tại L2 cũng không tự xóa Caffeine của từng JVM. Nếu dùng group generation `INCR`, cần deduplication khi event có thể lặp, tránh làm group đổi generation nhiều lần không cần thiết.

## 18. TTL/hard deadline khi copy giữa các region

Giả sử snapshot version 11 được xác minh lúc 10:00 và nghiệp vụ chỉ cho dùng tối đa tới 10:05:

~~~text
10:00  Source snapshot version 11 được xác minh.
10:01  Redis-A giữ snapshot version 11.
10:04  Redis-B nhận bản copy từ A.
10:04  Sai: Redis-B SET EX 300 cho snapshot đã 4 phút tuổi.
10:09  Redis-B vẫn có thể trả bản đó dù hạn chung là 10:05.
~~~

Giải pháp là truyền theo **value envelope** một deadline không được reset khi copy:

~~~json
{
  "schemaVersion": 3,
  "sourceVersion": 11,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "kind": "FOUND",
  "payload": {"id":42,"price":149000}
}
~~~

Mỗi vùng hoặc tầng L1 chỉ cấp TTL theo thời gian hợp lệ còn lại:

\[
\mathrm{TTL}_{\mathrm{effective}} =
\max\left(0,\min\left(\mathrm{TTL}_{\mathrm{localCap}},
\mathrm{hardDeadline}-\mathrm{now}-\delta\right)\right)
\]

`δ` là biên an toàn cho clock skew, RTT và sai số thời gian. Nếu còn 20 giây tới deadline và local cap 5 phút, TTL của bản copy chỉ tối đa khoảng **20 giây** (trừ margin), không phải 5 phút.

### Deadline theo nguồn khác storage TTL

- Redis `EXPIRE`/`EX` quy định thời hạn entry tại Redis; nó không biết DB vừa thay đổi.
- Caffeine `expireAfterAccess` hoặc Redis `GETEX ... EX` có thể gia hạn TTL khi được đọc; **không được coi việc đọc cache là xác minh lại nguồn**.
- `validatedAt=now` khi copy từ replica trễ có thể gây hiểu nhầm; snapshot có thể đã cũ trước khi cache nhận nó.
- TTL jitter phân tán deadline của nhiều key, nhưng không bảo đảm source data đúng.
- Nếu muốn *stale-if-error*, phải có **stale grace deadline** và contract riêng; không gọi bản quá hạn là fresh.

Trong hệ thống nhiều máy, dùng synchronized clock và safety margin nếu so timestamp tuyệt đối. Với freshness mạnh, kiểm tra source version/replication watermark thay vì chỉ dựa vào giờ hệ thống.

## 19. Redis Cluster, Redis replica và regional caches không giống nhau

| Thành phần | Giải quyết chủ yếu | Không tự cung cấp |
| --- | --- | --- |
| **Redis Cluster** | Shard key theo hash slot, hỗ trợ replication/failover theo topology | Strong-consistent geo active-active giữa các DC |
| **Redis primary/replica** | Bản sao phục vụ khả dụng/read scale tùy cấu hình | Mọi read replica lập tức thấy commit mới, RYW tự động |
| **Hai Redis cluster độc lập** | Hai cache keyspace có memory/traffic riêng | Invalidation/replication giữa vùng |
| **Event bus/outbox/CDC** | Phát và vận chuyển thay đổi nguồn đã commit | Cache luôn mới ngay khi commit và không có reader race |
| **Distributed lock** | Giới hạn người thực thi một công việc theo giao thức | Version correctness, TTL freshness, toàn bộ followers nhận kết quả |

Nếu dùng Redis Cluster trải node qua nhiều DC xa nhau, thời gian xử lý nội bộ, độ trễ, mạng và failover cần được đánh giá nghiêm túc. Một lựa chọn dễ phân tích hơn trong nhiều trường hợp là **cluster được đặt ổn định bên trong từng region**, còn consistency giữa region được xử lý bằng event/version hoặc tính năng geo-replication thực sự được xác nhận của dịch vụ cụ thể.

Không được gán các tính năng của Redis managed/proprietary edition sang Redis OSS bằng suy đoán. Trước triển khai, kiểm tra chính xác edition, version, semantics replication/conflict và mức hỗ trợ multi-region.

## 20. Network partition: cách chọn giữa availability và tính đúng đắn

Giả sử vùng B mất kết nối với primary A, nhưng Redis-B còn bản version 10:

~~~text
User vùng B -> App-B -> Redis-B HIT(version 10).
Primary A có thể vừa commit version 11.
Event A -> B đang bị gián đoạn.
~~~

Đặt `TTL=5 phút` không giúp B biết mọi commit chưa được nhận. Cần nêu rõ chính sách theo loại dữ liệu:

| Dữ liệu | Hướng xử lý khi không liên lạc được nguồn |
| --- | --- |
| Nội dung public ít thay đổi | Có thể phục vụ stale trong grace đã giới hạn và công khai |
| Catalog tham khảo | Có thể tạm phục vụ bản cũ, nhưng không dùng thay giá/tồn kho lúc chốt đơn |
| Profile vừa được cập nhật | Cần minVersion; route nơi đủ mới hoặc trả lỗi nếu không đạt |
| Quyền truy cập/hạn mức/số dư | Dùng nguồn nhất quán theo contract hoặc **fail closed** khi không thể xác minh |

### Tránh hiệu ứng domino

Redis-B chết → tất cả request sang Redis-A → Redis-A quá tải → mọi request xuống DB là chuỗi sự cố dễ xảy ra. Các biện pháp cần phối hợp:

- Deadline và timeout cho cross-region call.
- Circuit breaker và retry budget, có backoff + jitter.
- Rate limit/concurrency limit riêng cho các origin loads.
- Single-flight theo key và backpressure khi nhiều key cùng miss.
- Selective warm-up sau khi vùng khôi phục, không nạp toàn bộ dữ liệu tức thì.
- Fallback riêng theo security/freshness; không “fail open” mặc định.

## 21. Lưu trú dữ liệu, PII, tenant và quyền truy cập

**Cache cũng là nơi lưu dữ liệu.** Khi copy một giá trị sang region mới, phải xét:

1. **Data residency:** pháp luật, hợp đồng và chính sách nội bộ có thể giới hạn vùng lưu trữ/backup/replication, không chỉ database primary.
2. **PII và dữ liệu nhạy cảm:** Redis payload, key, snapshot, log và tracing đều có thể chứa thông tin nhạy cảm.
3. **Tenant isolation:** key bao gồm tenant khi cần; authorization được kiểm tra ở mỗi request trước khi trả cache hit.
4. **TLS và ACL:** đường truyền liên vùng, connection credential/secret scope theo dịch vụ/vùng; không để Redis public internet ngoài ý muốn.
5. **Encryption at rest và backup:** tùy yêu cầu doanh nghiệp, quản trị key encryption và nơi đặt replica/snapshot.
6. **Quyền thay đổi:** revoke quyền cần invalidation hoặc validation đúng thời điểm, không trông chờ TTL dài.
7. **Metric/log:** không dùng raw user ID/token/PII hoặc toàn bộ cache key làm label cardinality cao.

Ví dụ tenant A chỉ được lưu tại region A thì “fallback Redis-B nhanh hơn source” **không hợp lệ** nếu Redis-B nằm ngoài phạm vi được phép. Có thể chỉ cache metadata public ở vùng B, còn dữ liệu tenant được xử lý ở vùng A, hoặc không cache phần đó.

## 22. Spring Boot: regional Redis + Caffeine qua service điều phối

Spring Cache `@Cacheable` tiện khi một CacheManager có semantics đủ đơn giản. Với **L1 cục bộ + regional L2 + source router + version barrier**, một service điều phối rõ ràng thường dễ kiểm thử hơn việc kỳ vọng annotation tự chọn region.

~~~text
ProductController
   -> authorization/key policy
   -> ProductReadService
        -> Caffeine L1 theo JVM
        -> regionalRedis theo vùng triển khai
        -> sourceRouter tới primary/replica đủ watermark
        -> version/freshness checker
~~~

### Đặt client Redis theo deployment region

~~~java
@Configuration
public class RegionalCacheConfig {
    @Bean("regionalRedis")
    StringRedisTemplate regionalRedis(
            @Qualifier("regionalRedisConnectionFactory")
            RedisConnectionFactory factory) {
        return new StringRedisTemplate(factory);
    }
}
~~~

`regionalRedisConnectionFactory` là một bean do hạ tầng cấu hình với endpoint, TLS, ACL, timeout, pool và observability **phù hợp region hiện tại**. Ví dụ giả định các import Spring đã có; không hardcode credential hoặc địa chỉ production trong mã.

### Đường đọc có kiểm tra version và deadline

~~~java
record CacheEnvelope<T>(
    T value, long sourceVersion, Instant hardDeadline
) {}

boolean canServe(CacheEnvelope<ProductDto> entry,
                 long minimumVersion, Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline());
}

ProductDto getProduct(String tenantId, long productId,
                      long minimumVersion) {
    // Authorization đã được thực hiện trước đoạn này.
    String key = "product:v3:tenant:" + tenantId + ":id:" + productId;

    CacheEnvelope<ProductDto> l1Value = caffeine.getIfPresent(key);
    if (canServe(l1Value, minimumVersion, clock.instant())) {
        metrics.l1Hit();
        return l1Value.value();
    }

    CacheEnvelope<ProductDto> l2Value = regionalRedisCache.get(key);
    if (canServe(l2Value, minimumVersion, clock.instant())) {
        metrics.l2Hit();
        // L1 phải có Expiry chặn bởi cùng hardDeadline.
        caffeine.put(key, l2Value);
        return l2Value.value();
    }

    CacheEnvelope<ProductDto> fresh =
        sourceRouter.loadSatisfying(tenantId, productId, minimumVersion);
    if (!canServe(fresh, minimumVersion, clock.instant())) {
        throw new ConsistencyUnavailableException("Source is not fresh enough");
    }

    // Publisher dùng version/generation fencing để tránh ghi lùi.
    cachePublisher.putIfVersionAndGenerationAllow(key, fresh);
    return fresh.value();
}
~~~

Đoạn trên là **pseudocode kiến trúc**, không phải class tự biên dịch: các kiểu DTO, service, clock, exception, region client và publisher là abstraction của ứng dụng. `cachePublisher` phải ghi có điều kiện nguyên tử tại store thích hợp nếu cần ngăn loader cũ ghi đè bản mới. Caffeine dùng `Expiry` hoặc kiểm tra deadline ở read path; `@Cacheable` thông thường không tự thêm source version vào value.

**Quan trọng:** `minimumVersion` chỉ được so trong cùng miền phiên bản. Với query tổng hợp, cần snapshot watermark/generation tương thích. Không sử dụng một giá trị phiên bản do client tự khai tùy ý mà không xác thực quyền và tính hợp lệ.

### CompositeCacheManager có tự triển khai L1 → L2 không?

Không nên giả định. `CompositeCacheManager` của Spring chủ yếu lựa chọn manager có cache name cần dùng; nó không tự định nghĩa full pipeline **L1 miss → L2 lookup → source, đồng bộ invalidation, TTL clamp và version barrier**. Khi yêu cầu đó tồn tại, dùng service/coordinator hoặc custom cache abstraction có semantics được kiểm thử.

## 23. Warm-up, TTL jitter và capacity theo vùng

~~~text
Region A: traffic đều, cache được nạp rải rác.
Region B: vừa deploy 20 JVM, Caffeine L1 trống.
          Mỗi JVM cố warm cùng 500 key từ source.
~~~

Không điều phối có thể tạo **20 × 500 = 10.000 source loads** dù chỉ có 500 key duy nhất. Cần chọn giải pháp theo chi phí:

- Warm Redis L2 region B cho **tập hot key nhỏ**, rồi Caffeine L1 lấy từ L2 khi cần.
- Chia candidate set theo app hoặc dùng job dedup/rate limiter nếu nhiều worker cùng warm.
- Dùng **single-flight** khi nhiều request cùng miss một key trong một JVM, nhưng hiểu rằng nó không tự gộp toàn cụm.
- Áp dụng **TTL jitter** cho những key được warm gần nhau để tránh hết hạn đồng loạt sau cùng một mốc.
- Giới hạn memory/weight, tránh warm key hiếm gặp rồi đẩy mất hot set.
- Ưu tiên request thật hơn job nền khi DB/API bị áp lực.

Regional cache không nhất thiết có TTL, size và working set giống nhau. Một region ít traffic có thể dùng ngân sách thấp hơn; nhưng region dự phòng phải tính **lượng traffic tăng khi failover** và cold miss tới nguồn.

## 24. Lựa chọn placement cho các nghiệp vụ khác nhau

### Catalog public đọc nhiều

Có thể thử: CDN cho ảnh/public HTTP content → Caffeine L1 → Redis L2 cùng region → source. Cache key có schema, market/currency; TTL có jitter; thay đổi sản phẩm phát invalidation theo group/generation sau commit. Theo dõi stale window và tải nguồn khi nhiều catalog entry đổi cùng lúc.

### Hồ sơ người dùng và giỏ hàng

Regional cache có thể giảm latency nhưng key phải phân tách tenant/user và kiểm tra quyền. Khi user vừa ghi ở A rồi chuyển sang B, **minVersion** phải theo session; cache B thấp version phải được bỏ qua hoặc load đủ mới. Không lấy sticky routing làm cam kết RYW.

### Tồn kho hoặc giá khi chốt đơn

Cache có thể phục vụ hiển thị tham khảo, nhưng bước xác nhận nghiệp vụ dùng nguồn/transaction có thẩm quyền theo yêu cầu nhất quán. Không để một Redis vùng xa chưa nhận event quyết định số lượng tồn kho hay mức thanh toán cuối cùng.

### Multi-tenant có ràng buộc quốc gia

Tenant X chỉ được ở vùng X, tenant Y chỉ được ở vùng Y. Tách cache key theo tenant **chưa đủ**: client Redis, backup, replica, queue/event và failover path cũng phải đúng phạm vi. Có thể cần pinned region cho tenant thay vì định tuyến tới cache gần nhất theo RTT.

## 25. Metrics theo region, DC và đường đọc

| Chỉ số | Ý nghĩa |
| --- | --- |
| `l1_hit_total` / `l1_miss_total` | Local cache hiệu quả thế nào theo JVM/region |
| `l2_hit_total` / `l2_miss_total` | Redis hit trên tập **request đã miss L1** |
| `redis_rtt_p50_p95_p99` | Phát hiện latency liên AZ/liên vùng |
| `cross_region_cache_reads_total` | Request nào phải gọi remote Redis |
| `cross_region_bytes` | Tải mạng và chi phí egress |
| `origin_load_qps` / error / latency | Dồn tải source khi cache vùng lạnh/lỗi |
| Redis memory/evictions và Caffeine heap/GC | Ngân sách theo tầng, theo region |
| `commit_to_invalidation_lag` từng vùng | Khoảng từ commit tới mỗi vùng ngừng dùng version cũ |
| `version_barrier_rejected_total` | Cache hit bị từ chối vì không đủ version |
| Replica applied watermark/lag | Nguồn read vùng đó có đủ mới không |
| API p50/p95/p99 và error rate | SLO người dùng theo region |
| Warm-up jobs, single-flight joins, retry/circuit open | Sự cố và cold start có tạo stampede không |

Một hit rate Redis toàn hệ thống 95% có thể che việc vùng A hit 99% nhưng vùng B hit 40% và đang quá tải database. **Chia số liệu theo đường đi**, chẳng hạn:

~~~text
L1_HIT
L2_REGIONAL_HIT
L2_REMOTE_FALLBACK_HIT
ORIGIN_LOAD
FRESHNESS_REJECT
UNAVAILABLE
~~~

Định nghĩa outcome cho mỗi request rõ ràng, để không đếm một request vừa là L1 hit vừa là origin load. Không dùng raw user ID, token hay cache key cardinality cao làm metric labels.

## 26. Kiểm thử topology và diễn tập failover

| Kịch bản | Kỳ vọng |
| --- | --- |
| App A đọc bình thường | Không phát sinh remote Redis GET ngoài ý muốn |
| Redis-A lỗi, remote Redis được phép | Có timeout, circuit breaker, rate limit, kiểm tra version |
| Remote Redis bị cấm do residency | Không route vi phạm chính sách |
| User commit v11 ở A rồi đọc B còn v10 | Không trả v10 nếu yêu cầu RYW |
| Invalidation event bị giữ 2 giây trước vùng B | Có đo lag; đường đọc cần version không trả stale |
| Event v12 tới trước v11 | Không SET payload v11 ghi lùi bản v12 |
| Event bị phát lại | Consumer idempotent, không tạo generation churn vô hạn |
| Replica-B chưa áp dụng v11 sau Redis miss | Không cache/return v10 trái freshness contract |
| L1 có v10 và L2 có v11 | Bỏ qua L1 v10 khi minVersion≥11 |
| Region B down, traffic chuyển A | Memory/connection/source load trong budget đã tính |
| Network partition A↔B, Redis-B còn data | Chính sách stale/fail-closed theo loại dữ liệu |
| v2/v3 serializer cùng tồn tại | Không decode nhầm payload không tương thích |
| Key thiếu market/currency/tenant | Test phát hiện trả sai data hoặc lỗi quyền |
| Copy cache A→B sát hardDeadline | Không reset tuổi nguồn |
| Hàng chục instance cùng warm top key | QPS/concurrency được giới hạn phù hợp |

### Test concurrency xuyên vùng

~~~text
T1: Writer tại A commit product version 11.
T2: Giữ event invalidation chưa đến B.
T3: Request của cùng session đi tới B với minVersion=11.
T4: Redis-B trả cache version 10.
Assert: không trả v10; route nguồn đủ mới hoặc lỗi có chủ đích.
T5: Thả event; xác minh Redis-B và Caffeine-B hết bản cũ.
~~~

### Diễn tập chaos có giới hạn

1. Tăng RTT app-A → Redis remote để đo p99 và timeout.
2. Mô phỏng Redis regional unavailable trong canary/test environment.
3. Giữ event A→B để đo stale window và backlog replay.
4. Chuyển traffic nhỏ sang vùng dự phòng; đo cache warm-up, origin load và DB pool.
5. Khôi phục, kiểm tra phiên bản, TTL và metrics quay về bình thường.

Không thực hiện `FLUSHALL` hoặc xóa keyspace production như một bài test nếu không có kế hoạch/phạm vi kiểm soát và ủy quyền vận hành.

## 27. Bài tập thực hành

### A. Redis ở xa

App VN có L1 hit 80%; khi miss phải tra Redis EU với RTT giả định 80 ms. Redis VN có RTT 2 ms nhưng cần cơ chế invalidation riêng. Lợi ích và hai rủi ro chính?

**Gợi ý:** giảm RTT của 20% request phải tra Redis và băng thông liên vùng; đánh đổi là nhân bản memory, event lag/invalidation và data residency.

### B. Hit rate tổng 99%

Ba region dùng một Redis tập trung với hit rate 99%. Có thể kết luận placement đã tối ưu?

**Gợi ý:** chưa; cần RTT/p99 từng region, L1 hit, egress, sự cố link, nguồn dữ liệu và consistency. Một remote hit có thể vẫn chậm.

### C. Hai Redis không replication

Redis-A và Redis-B đều có `product:42`. Writer ở A commit version mới và chỉ `DEL` Redis-A. Người dùng ở B thấy gì?

**Gợi ý:** có thể hit bản cũ tới TTL/eviction. Phải phân phối invalidation hoặc version barrier cho vùng B.

### D. Tính QPS

Region A có 5.000 read/giây, L1 hit 90%, L2 hit 80% trên số lần miss L1. Bỏ qua gộp request và retry, tính L2 QPS và origin QPS.

**Gợi ý:** L2 `5000 × 0,10 = 500` read/s; origin `500 × 0,20 = 100` loads/s.

### E. Copy bản cũ sang vùng khác

Nguồn xác minh snapshot lúc 10:00, hardDeadline 10:05. Region B copy lúc 10:04 và đặt TTL 300 giây. Vì sao sai?

**Gợi ý:** có thể dùng bản đó tới 10:09; phải giữ deadline 10:05, clamp TTL còn ~60 giây trừ margin.

### F. Đứt link giữa các vùng

Region B không liên hệ được primary A. Một API catalog public và API kiểm tra quyền có nên dùng cùng stale fallback?

**Gợi ý:** không. Catalog có thể cho stale theo grace; quyền thường phải xác minh nguồn đáng tin hoặc fail closed.

### G. Event sai thứ tự

Nguồn commit v11 rồi v12, nhưng consumer B nhận event v12 trước v11. Nếu consumer `SET` value theo event, rủi ro gì?

**Gợi ý:** v11 tới muộn có thể ghi lùi v12; cần version-aware atomic write/fencing hoặc xử lý event theo thứ tự. `DEL` trễ không ghi lùi payload nhưng gây miss thừa.

### H. Failover và residency

Tenant X chỉ được lưu dữ liệu trong quốc gia A. Redis-A lỗi; Redis-B ở quốc gia B đang có bản sao không đúng chính sách. Có thể dùng B để giữ SLO latency không?

**Gợi ý:** không. Phải chọn fallback trong phạm vi được phép hoặc báo lỗi thích hợp, sau đó khắc phục kiến trúc sao chép sai.

## 28. Checklist thiết kế production

- [ ] Có bản đồ client → app → L1 → L2 → source theo region/AZ/DC và failure domain.
- [ ] Đo RTT p95/p99, regional QPS, origin loads và egress trước khi chốt placement.
- [ ] Xác minh data residency, PII, backup/replica và quyền theo tenant/vùng.
- [ ] Phân biệt Redis Cluster, Redis replica và **những regional clusters độc lập**.
- [ ] Regional cache routing rõ ràng, không tự thử mọi region khi lỗi.
- [ ] Key đầy đủ tenant, market/currency/locale/quyền/schema khi ảnh hưởng kết quả.
- [ ] L1/L2 có TTL, capacity, eviction, metrics riêng và memory nhân theo instance/vùng.
- [ ] Không reset source freshness deadline khi copy giữa vùng hoặc promote L2→L1.
- [ ] Event invalidation/update chạy sau commit và đến mọi vùng phụ thuộc; outbox/CDC nếu cần delivery bền vững.
- [ ] Consumer xử lý event trễ/lặp/sai thứ tự, có replay/alert.
- [ ] Read-your-writes và read quan trọng dùng version/watermark và nguồn đủ mới.
- [ ] Không cache bản cũ từ replica lag sau khi Redis vừa invalidated.
- [ ] Có guard ngăn stale loader/warm job ghi đè version mới hơn.
- [ ] Caffeine L1 của các JVM nhận invalidation hoặc có TTL/version fallback.
- [ ] Fallback có deadline, circuit breaker, rate limit, retry budget và theo đúng loại dữ liệu.
- [ ] Warm-up có chọn lọc, TTL jitter, single-flight và concurrency cap bảo vệ nguồn khi failover.
- [ ] Test region failover, network partition, serialization version và cross-region race.
- [ ] Đo hit L1/L2, Redis RTT, origin QPS, memory/eviction, stale incidents theo từng vùng.
- [ ] Với nghiệp vụ giao dịch, không để cache remote quyết định thay nguồn có thẩm quyền.

## Tổng kết

**Lựa chọn vị trí cache theo vùng và trung tâm dữ liệu** là bài toán cân bằng **độ trễ mạng, bộ nhớ, tính nhất quán, khả năng chịu lỗi, quyền và chi phí**, chứ không chỉ chọn Redis có ping thấp nhất. Caffeine L1 giảm round trip trong JVM; Redis dùng chung một region giúp chia sẻ working set; Redis mỗi region giảm cross-region read nhưng nhân bản giá trị và cần invalidation/version; Redis tập trung đơn giản hơn về quản trị nhưng có thể tăng RTT, egress và blast radius; CDN phù hợp nội dung HTTP thực sự cacheable.

Hãy quyết định từ **QPS/hot set theo region, vị trí nguồn, TTL/freshness contract, data residency và kế hoạch failover**. Với bản sao trải nhiều vùng, cần **hardDeadline không bị reset khi copy, event sau commit, version barrier, nguồn đọc đủ mới, chống stale repopulation và giới hạn tải khi mất cache**. Đo hiệu quả bằng **p95/p99 theo vùng, L1/L2 hit có điều kiện, origin QPS, bộ nhớ/eviction, network traffic và số lần phục vụ bản cũ**, không chỉ hit rate tổng.
