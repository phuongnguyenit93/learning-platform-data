# Đánh giá chi phí và độ phức tạp trước khi thêm một tầng

## 1. Thêm một tầng cache không chỉ là thêm một lần tra cứu nhanh

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải lên nguồn dữ liệu chuẩn, đồng thời phải kiểm soát tính đúng đắn, độ mới và dung lượng. Khi hệ thống tăng trưởng, một đề xuất thường gặp là: “Redis đã có rồi, thêm Caffeine trước Redis sẽ nhanh hơn”, hoặc “Đã có hai tầng, thêm một tầng edge/CDN nữa để giảm truy cập”.

Đề xuất đó **có thể đúng**, nhưng mỗi tầng mới cũng tạo thêm một bản sao dữ liệu, một bộ quy tắc TTL/eviction, một điểm có thể trả dữ liệu cũ, một đường lỗi và một tập chỉ số cần vận hành. Chi phí không chỉ nằm ở RAM hay tiền máy chủ.

Giả sử API sản phẩm hiện tra **Redis → database**. Nhóm kỹ thuật muốn thêm **Caffeine L1** ở mỗi JVM:

~~~mermaid
flowchart LR
    U["Request"] --> L1["Caffeine L1: cache local"]
    L1 -->|"MISS"| L2["Redis L2: cache chia sẻ"]
    L2 -->|"MISS"| D[("Database / nguồn chuẩn")]
    D --> L2
    L2 --> L1
~~~

Một lần L1 hit có thể tránh network hop tới Redis. Nhưng việc xóa giá sản phẩm trên Redis không tự xóa L1 của mọi JVM. Nếu có tám instance, cùng một key có thể có **tám bản sao L1**, chưa tính bản sao Redis và cache ở client hoặc CDN.

> **Nguyên tắc quyết định:** Chỉ thêm tầng khi có bằng chứng về nút thắt mà tầng mới giải quyết được, lợi ích được lượng hóa trên đường đọc thực tế và chi phí nhất quán/vận hành nằm trong giới hạn chấp nhận được.

Bài thuộc chương **Cache nhiều tầng** này hướng dẫn cách lập luận trước khi triển khai, không mặc định rằng “nhiều tầng hơn luôn tốt hơn”.

## 2. Phân biệt vai trò của các tầng trước khi đánh giá

Một kiến trúc thông dụng có các vị trí lưu khác nhau:

| Tầng | Ví dụ | Ưu điểm thường có | Đánh đổi đáng kể |
| --- | --- | --- | --- |
| **Cache trong request** | Memoization trong một HTTP request | Tránh lặp tính toán ngay trong request | Không giúp request khác; phạm vi rất hẹp |
| **L1 trong tiến trình** | Caffeine tại từng Spring Boot JVM | Tra cứu không cần network, độ trễ thấp | Mỗi instance giữ bản sao riêng, mất khi restart |
| **L2 chia sẻ** | Redis được nhiều instance truy cập | Chia sẻ bản sao, có thể tiết kiệm DB QPS toàn cụm | Network/serialization, maxmemory, vận hành cụm |
| **Edge/browser/CDN** | HTTP cache cho tài nguyên được phép cache | Giảm round trip đến backend và giảm traffic đến origin | Khó kiểm soát purge, quyền, vary key và độ mới tại edge |
| **Nguồn chuẩn** | DB primary hoặc dịch vụ sở hữu dữ liệu | Căn cứ đúng theo hợp đồng nhất quán của nguồn | Chi phí truy vấn, độ trễ, contention và giới hạn QPS |

**Tên L1/L2 có tính tương đối theo luồng đọc.** Ví dụ Caffeine là L1 và Redis là L2 cho một Java service; nhưng CDN có thể đứng trước cả service và trở thành tầng truy cập đầu tiên đối với trình duyệt.

Cần phân biệt **cache** với **read replica**. Một read replica có thể giảm tải trên primary nhưng có thể trễ do replication; nó không đơn giản tương đương một cache có TTL. Đưa read replica vào kiến trúc vẫn cần đánh giá mức nhất quán, nguồn đọc và hành vi failover.

Thêm một tầng không có nghĩa mọi tầng phải cache mọi loại dữ liệu. Có thể chọn chỉ cache dữ liệu catalog công khai ở CDN, chỉ giữ vài nghìn hot keys trong Caffeine, phần còn lại lưu Redis và luôn đưa quyết định thanh toán qua nguồn có thẩm quyền.

## 3. Bắt đầu từ mục tiêu có thể kiểm chứng, không bắt đầu từ sản phẩm

Trước khi thêm cache, ghi rõ **vấn đề hiện tại** và chỉ số mục tiêu:

1. **Độ trễ:** API có vượt p95/p99 SLO vì truy vấn Redis, DB hay serialize payload không?
2. **Tải nguồn:** database bị quá QPS hoặc connection pool do cache miss, hay Redis mới là điểm nghẽn?
3. **Băng thông:** chi phí mạng tới cache chia sẻ có đáng kể, nhất là khi payload lớn?
4. **Độ khả dụng:** tầng mới có giúp giảm tác động của sự cố một tầng, hay tạo thêm một phụ thuộc dễ hỏng?
5. **Ngân sách độ cũ:** nghiệp vụ chấp nhận thấy phiên bản cũ bao lâu? Có yêu cầu read-your-writes không?
6. **Dung lượng:** dữ liệu nóng có thực sự vừa trong RAM của từng instance sau khi tính overhead?
7. **Độ phức tạp:** nhóm có thể triển khai invalidation, monitoring, rollout và xử lý lỗi đúng không?

Ví dụ mục tiêu tốt: **giảm 65% lượng GET Redis trên endpoint xem sản phẩm mà không làm stale-read vượt giới hạn 10 giây và không làm p99 tệ hơn khi một JVM restart**.

Ví dụ mục tiêu chưa đủ: **“thêm Caffeine để hit rate cao hơn”**. Hit rate có thể tăng trong khi tổng chi phí, độ cũ và độ ổn định đều xấu đi.

### Định nghĩa rõ request nào được phép đi qua cache

| Loại thao tác | Có thể hưởng lợi từ L1? | Điều kiện |
| --- | --- | --- |
| Đọc danh mục sản phẩm, ít thay đổi | Thường có | Key đúng tenant/locale; TTL và invalidation |
| Đọc cấu hình tần suất cao | Có thể | Biết cách cập nhật trên mọi instance |
| Đọc dữ liệu cá nhân theo quyền | Có thể rất hạn chế | Không trộn scope; kiểm tra ủy quyền đúng |
| Hiển thị tồn kho gần đúng | Có thể | Giao diện ghi rõ không phải cam kết giữ hàng |
| Chốt giá thanh toán, giữ hàng, chuyển tiền | Không nên tin bản sao làm quyết định | Lệnh nghiệp vụ tại nguồn có thẩm quyền với kiểm tra/ghi nguyên tử |
| Kết quả export/batch một lần | Thường không đáng nạp L1 | Tránh đẩy hot keys khỏi cache tương tác |

## 4. Mô hình xác suất hit theo điều kiện ở từng tầng

Đừng cộng hoặc nhân các hit rate được lấy từ những tập request không cùng mẫu số.

Ký hiệu:

- \(\lambda\): tổng số request/giây tới đường đọc cần đo.
- \(h_1=P(\text{L1 HIT})\): xác suất hit L1 trên **tất cả request**.
- \(h_2=P(\text{L2 HIT}\mid\text{L1 MISS})\): xác suất hit L2 **trong những request đã miss L1**.
- \(t_1\): thời gian tra L1 trên mỗi request.
- \(t_2\): thời gian tra L2 của một request đã miss L1.
- \(t_D\): thời gian đọc nguồn chuẩn khi miss cả hai tầng.

Trong mô hình đơn giản, bỏ qua lỗi và tác động đồng thời, kỳ vọng số request đến Redis và database:

\[
\mathrm{RedisQPS}\approx \lambda(1-h_1)
\]

\[
\mathrm{SourceQPS}\approx \lambda(1-h_1)(1-h_2).
\]

Tỷ lệ hit cuối cùng của **toàn tuyến cache**, nếu chỉ tính FOUND/hit theo cùng hợp đồng, là:

\[
H_{\mathrm{combined}}
=h_1+(1-h_1)h_2.
\]

Công thức không giả định hai sự kiện hit độc lập: \(h_2\) được định nghĩa **có điều kiện** trên miss L1. Đây là chi tiết quan trọng vì phần request đi đến Redis sau L1 thường là tập key “lạnh hơn” và có phân bố khác traffic ban đầu.

### Kỳ vọng độ trễ truy cập của mô hình đơn giản

Nếu các thời gian gần như không đổi trong mỗi nhánh và không có lỗi:

\[
E[T]\approx t_1+(1-h_1)\left[t_2+(1-h_2)t_D\right].
\]

Công thức này dành cho **kỳ vọng/giá trị trung bình**, không phải công thức tính **p95/p99**. Độ trễ thực tế còn gồm xử lý ứng dụng, marshal/serialize, queue, cache write, lock wait và biến động network/GC. Với dữ liệu miss không đồng nhất, có thể phải thay các \(t\) bằng giá trị kỳ vọng có điều kiện.

## 5. Ví dụ định lượng: có lợi bao nhiêu và giả định nào chưa chắc đúng?

Giả sử hệ thống nhận **10.000 request/giây** đọc sản phẩm.

**Phương án A — Redis rồi DB:** Quan sát Redis hit rate 95% trên chính traffic này. Nếu mỗi miss Redis cần một lượt đọc DB, nguồn nhận xấp xỉ:

\[
10{,}000\times 0.05=500\ \text{lượt đọc/giây}.
\]

**Phương án B — Caffeine L1 rồi Redis L2 rồi DB:** Một thử nghiệm có L1 hit 70%, còn Redis hit 90% **trên nhóm request đã miss L1**:

\[
\mathrm{RedisQPS}=10{,}000\times0.30=3{,}000.
\]

\[
\mathrm{SourceQPS}=10{,}000\times0.30\times0.10=300.
\]

Nếu độ trễ tham khảo là **0,1 ms** tra L1, **2 ms** tra Redis và **15 ms** tra DB:

\[
E[T_A]\approx2+0.05\times15=2.75\ \mathrm{ms}.
\]

\[
E[T_B]\approx0.1+0.30(2+0.10\times15)=1.15\ \mathrm{ms}.
\]

| Chỉ số minh họa | Redis → DB | Caffeine → Redis → DB |
| --- | ---: | ---: |
| Request đầu vào | 10.000/s | 10.000/s |
| Hit rate L1 | Không có | 70% |
| Hit rate Redis trên nhóm đi tới Redis | 95% | 90% |
| Redis lookups | 10.000/s | 3.000/s |
| DB lookups | 500/s | 300/s |
| Độ trễ trung bình mô hình | 2,75 ms | 1,15 ms |

**Không suy ra rằng thêm L1 luôn giảm DB QPS từ 500 xuống 300.** Các hit rate trên là **hai tình huống giả định/quan sát riêng**. Nếu nhiều hot key vốn đã hit Redis, L1 chủ yếu tiết kiệm Redis QPS và network, chưa chắc giảm lượng miss DB. Việc tăng TTL ở L1 hoặc Redis còn có thể làm số liệu đẹp hơn nhưng vi phạm giới hạn độ mới.

Cần chạy A/B hoặc canary trên workload tương đương, so sánh p99 và stale-read thực tế thay vì lấy các giả định trong bảng làm cam kết.

## 6. Những chi phí mới có thể lớn hơn lợi ích tra cứu

Đánh giá tổng chi phí sở hữu (**total cost of ownership**) nên gồm:

| Nhóm chi phí | Một tầng mới có thể phát sinh | Cách ước lượng |
| --- | --- | --- |
| **Bộ nhớ** | Mỗi JVM giữ bản sao L1, overhead object/key | MB mỗi instance × số instance + headroom |
| **CPU/GC** | Object allocation, serialization, thống kê, invalidation | CPU, allocation rate, GC pause trước/sau |
| **Network** | Giao thức L2 vẫn cần trên miss; thêm sự kiện invalidation | Bytes/s và request count theo tier |
| **Cache operations** | Nạp vào nhiều tầng, xóa nhiều tầng, refresh | GET/SET/DEL/s, queue và CPU |
| **Độ phức tạp code** | Multi-cache adapter, trạng thái lỗi và reconciliation | Số luồng xử lý, test và review bắt buộc |
| **Hạ tầng** | Redis HA, monitoring, event bus, broker bền nếu cần | Tài nguyên và chi phí vận hành |
| **Độ cũ** | Tầng local có thể không nhận invalidation | Stale-read rate, độ trễ hội tụ, hậu quả nghiệp vụ |
| **Triển khai** | Cold start, warm-up nhiều instance, cache phiên bản cũ | DB QPS và request p99 khi rollout |
| **Sự cố** | Fallback, retry storm, từng tầng mất kết nối | Khả năng chịu lỗi và runbook |
| **Nhân sự** | Thiết kế, trực sự cố, capacity planning, đào tạo | Công sức bảo trì định kỳ |

Nếu chi phí tiết kiệm mạng Redis chỉ nhỏ nhưng phải dựng thêm một hệ thống pub/sub bảo đảm invalidation cho hàng chục JVM, phương án L1 có thể **không đáng** với đội và ứng dụng hiện tại.

## 7. Dung lượng: một key có thể tồn tại ở nhiều máy cùng lúc

Giả sử Caffeine L1 giữ trung bình **80 MiB payload mỗi instance** và hệ thống có **8 instance**. Chỉ riêng payload local đã khoảng:

\[
8\times80=640\ \mathrm{MiB}.
\]

Nếu autoscale lên **20 instance**, payload local có thể tới **1.600 MiB** trước khi tính overhead của object Java, key, metadata và heap headroom. Redis vẫn có thể lưu một bản sao khác của những key đó.

Không chỉ quan tâm **tổng byte**, cần xem liệu L1 có đủ chỗ cho **working set được truy cập lặp lại trên mỗi instance** hay không. Nếu cân bằng tải phân phối request rộng, cùng hot key có thể nằm ở nhiều instance. Nếu traffic phân vùng theo tenant hoặc session, các instance có thể giữ những hot set khác nhau.

### Số entry và byte là hai ngân sách khác nhau

~~~java
Cache<String, ProductView> local = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
~~~

`maximumSize(10_000)` giới hạn số entry danh nghĩa, **không** giới hạn heap đúng bằng một số byte. Nếu value có kích thước rất khác nhau, cân nhắc `maximumWeight` và `weigher` được thiết kế đúng, rồi đo heap thực tế. Trọng số ứng dụng thường chưa bao gồm toàn bộ overhead nội bộ.

### Eviction có thể làm tầng mới phản tác dụng

Một lượt export quét 100.000 key ít được đọc lại có thể nạp vào L1 và **đẩy hot keys** ra khỏi Caffeine. Sau đó API tương tác miss L1, tăng Redis QPS dù trước khi thêm L1 mọi thứ ổn định.

Giải pháp là **không admission** cho kết quả batch một lần, dùng cache riêng có ngân sách thật, hoặc tận dụng chính sách như Window TinyLFU của Caffeine để giảm tác động quét. Tách hai cache name trong một Redis instance **không tự cách ly dung lượng maxmemory**.

## 8. TTL nhiều tầng: TTL ngắn ở L1 chưa chắc dữ liệu đủ mới

Giả sử Redis L2 chứa sản phẩm giá v1 với TTL **120 giây**, còn Caffeine L1 có TTL **20 giây**. Nhiều người cho rằng “L1 chỉ giữ 20 giây nên sẽ không có dữ liệu cũ lâu hơn 20 giây”. Kết luận đó **sai** nếu L1 có thể nạp lại từ Redis đang giữ v1.

Một timeline có thể xảy ra:

~~~text
T0: Redis SET v1, TTL L2 = 120 giây.
T1: Nguồn chuẩn commit v2, nhưng invalidation bị mất.
T2: L1 của instance A hết hạn; A tra Redis vẫn nhận v1.
T3: Gần mốc Redis hết hạn, A lại đọc v1 và nạp vào L1.
T4: Redis hết hạn, nhưng L1 A vẫn giữ v1 thêm gần 20 giây.
~~~

Như vậy **TTL L1 < TTL L2 không tạo bảo đảm độ cũ tuyệt đối bằng TTL L1**. Trong một số kiểu nạp, bản sao cũ có thể được kéo dài qua ranh giới hết hạn L2. Có thể cần giữ metadata **source version, loadedAt, expiresAt gốc**, đồng thời không cho L1 gia hạn tuổi của một bản sao mà nguồn không còn xác nhận.

| Câu hỏi | Cần quyết định trước khi thêm tầng |
| --- | --- |
| TTL L1 và L2 được tính từ lúc nào? | Lúc source load, lúc ghi Redis, hay lúc promote Redis → Caffeine? |
| Tầng nào giữ metadata độ mới? | Version nguồn, logical expiry, timestamp đáng tin |
| L1 có được sống lâu hơn L2 không? | Có thể, nhưng phải chứng minh phù hợp với ngân sách độ cũ |
| Có refresh-ahead/stale-while-revalidate không? | Nếu có, quy định rõ cửa sổ stale được phép |
| Eviction có phá cam kết không? | Miss sớm là bình thường; fallback cần lấy dữ liệu hợp lệ |
| Có negative cache không? | NOT_FOUND phải có TTL ngắn và invalidation khi đối tượng được tạo |

Đừng cộng TTL các tầng thành một “SLA độ cũ” khi chưa xác định đường nạp, invalidation và hành vi replica. Với dữ liệu cần tính đúng đắn cao, chọn đường **xác minh có thẩm quyền** cho quyết định thay vì suy ra độ mới từ TTL.

## 9. Invalidation: thêm L1 là thêm một bài toán phân tán

Nếu ban đầu chỉ dùng Redis, một lệnh xóa sau commit có thể làm key trong Redis không còn truy cập được. Khi thêm Caffeine, **mỗi JVM có một bản sao riêng**. Xóa Redis không tự xóa L1 trên tám instance.

~~~mermaid
sequenceDiagram
    participant A as App A
    participant CA as Caffeine A
    participant CB as Caffeine B
    participant R as Redis
    participant D as Nguồn chuẩn
    A->>D: UPDATE sản phẩm v2
    D-->>A: COMMIT
    A->>R: DEL key
    R-->>A: Thành công
    Note over CB: Caffeine B vẫn có v1
    A->>CA: INVALIDATE local key
    Note over CB: Nếu không có thông điệp tới B, B vẫn HIT v1
~~~

Một chính sách invalidation cần xác định:

1. **Thứ tự:** nguồn chuẩn commit trước khi công bố invalidation; không xóa khi transaction chưa thành công mà tưởng dữ liệu mới đã có hiệu lực.
2. **Phạm vi:** tất cả key liên quan và mọi tầng có thể phục vụ bản sao cũ, gồm danh sách/tổng hợp và tenant/locale khác nhau nếu bị ảnh hưởng.
3. **Giao nhận:** dùng pub/sub, event bus, outbox, TTL hoặc version/generation theo yêu cầu; xử lý sự kiện mất, lặp và đảo thứ tự.
4. **Racing loader:** request đã đọc v1 trước commit có thể SET v1 sau khi thông điệp xóa đã đến; cần chống stale publish nếu yêu cầu độ mới cao.
5. **Chi phí:** sự kiện invalidation lớn trên hàng trăm instance có thể tăng CPU/traffic và làm tất cả L1 miss cùng lúc.

**Redis Pub/Sub thông thường không phải hàng đợi bền có replay cho subscriber offline.** Nếu ứng dụng restart hoặc tạm mất kết nối, nó có thể bỏ lỡ thông điệp. Có thể dùng TTL giới hạn độ cũ, phiên bản/generation, hệ thống sự kiện bền hoặc cơ chế reconciliation phù hợp.

Với dữ liệu như quyền truy cập bị thu hồi, tồn kho chốt đơn, tiền hay giá thanh toán, không nên chọn L1 lâu sống rồi hy vọng invalidation “gần như luôn đến”. Quyết định quan trọng phải được thực hiện tại nơi có thẩm quyền và giữ bất biến theo cơ chế đồng thời.

## 10. Độ phức tạp của coherence khi một tầng bị lỗi

Thêm tầng làm tăng số trạng thái cần phân biệt:

| Trạng thái | Rủi ro | Ứng xử nên thiết kế |
| --- | --- | --- |
| L1 HIT, L2 đang lỗi | Trả dữ liệu nhanh nhưng có thể đã cũ | Kiểm tra ngân sách độ cũ/version và loại dữ liệu |
| L1 MISS, L2 lỗi | Hàng loạt request có thể dồn xuống DB | Bulkhead, timeout, circuit breaker, single-flight |
| L1 HIT v1, L2 HIT v2 | Hai tầng bất đồng | Invalidate/promote theo version; đo stale count |
| L1 MISS, L2 HIT bản cũ | L1 có thể nhân bản dữ liệu cũ | Kiểm tra logical expiry/version trước khi promote |
| L1 HIT v2, L2 vừa bị xóa | Không biết liệu v2 đã lỗi thời | Định nghĩa nguồn có thẩm quyền và invalidation |
| L2 HIT v2, DB đã v3 | Giá trị chia sẻ chưa cập nhật | TTL/invalidation; không dùng cho quyết định mạnh |
| Một số instance L1 chưa nhận sự kiện | Kết quả không nhất quán theo cân bằng tải | Fanout đáng tin hoặc cơ chế version/TTL |
| Cache key/schema đổi khi rollout | App cũ đọc entry không tương thích | Namespace version, serializer tương thích, rollout strategy |

Nếu lỗi Redis khiến hệ thống **bypass sang DB**, có thể tạo một **cache stampede qua nhiều instance**: mỗi JVM tự nạp cùng key. Caffeine atomic loader chỉ gom các thread trong cùng JVM. Cần rate limit toàn cụm hoặc kiểm soát nguồn khi L2 mất khả dụng.

Nếu Redis timeout nhưng dữ liệu có thể đã được SET thành công, không nên suy diễn từ timeout rằng “chắc chắn chưa có key”. Những thao tác ghi lặp phải an toàn và không được dùng trạng thái cache làm thẩm quyền nghiệp vụ.

## 11. Tail latency: một tầng mới có thể làm p99 tệ hơn

L1 hit rất nhanh, nên **trung bình** thường cải thiện khi hot set đủ lớn. Nhưng mỗi miss L1 phải trả chi phí **tra L1 trước**, rồi mới tra Redis hoặc DB. Nếu \(h_1\) thấp, đường miss dài hơn so với không có L1.

Các nguồn tăng tail latency:

- **Garbage collection / object allocation** trong JVM vì giữ nhiều value hoặc deserialize payload.
- **Lock contention** khi nhiều thread cùng load một key nóng; follower chờ loader đầu tiên.
- **Redis timeout** sau khi L1 miss làm request chờ lâu trước khi fallback.
- **Request phân bố lệch theo instance:** một node ít traffic chưa warm, dẫn tới p99 khác các node nóng.
- **Làm nóng đồng loạt sau rollout:** hàng loạt node vừa restart và nạp cùng dữ liệu.
- **Eviction churn:** bộ nhớ L1 quá nhỏ hoặc bị quét bởi key chỉ dùng một lần, không tạo hit ổn định.
- **Cơ chế invalidation lan rộng:** một lần cập nhật xóa nhiều L1 key rồi gây miss burst.

Không tính p99 bằng cách thế các p99 của từng tầng vào công thức kỳ vọng ở mục 4. **Percentile của hỗn hợp đường HIT/MISS không bằng tổng có trọng số của percentile các thành phần.** Cần đo end-to-end histogram của request thật và tách kết quả theo đường L1 hit, L2 hit, nguồn hit/miss, lỗi và restart.

Đánh giá các mốc có traffic thấp, burst cao, GC pause và Redis chậm chứ không chỉ một lần benchmark ổn định.

## 12. Spring Cache không tự ghép hai cache manager thành pipeline L1 → L2

Spring Cache cung cấp trừu tượng `CacheManager`, `@Cacheable`, `@CachePut` và `@CacheEvict`. Việc cấu hình **CaffeineCacheManager và RedisCacheManager** trong cùng application **không mặc nhiên** tạo hành vi:

~~~text
GET: Caffeine -> Redis -> DB
PUT: write Caffeine and Redis
EVICT: invalidate both tiers
~~~

Chẳng hạn, `CompositeCacheManager` chủ yếu **tìm cache theo tên từ các manager được khai báo theo thứ tự**; nó không phải một multi-level cache tự động tìm kiếm qua tất cả manager trên từng lần GET, promote khi L2 hit và fanout PUT/EVICT theo đúng hợp đồng của ứng dụng.

Muốn thực sự có hai tầng, cần:

- Một **adapter/composite Cache implementation** có semantics đọc, ghi, TTL, lỗi và invalidation rõ ràng; hoặc
- Một **service cache-aside** tự điều phối đường L1 → L2 → nguồn chuẩn; hoặc
- Một thư viện/framework nhiều tầng đã được kiểm tra kỹ semantics/version đang dùng.

**`@Cacheable(sync = true)`** có thể nhờ provider phối hợp loader theo key trong phạm vi nó hỗ trợ; không nên suy ra annotation này làm distributed single-flight trên tất cả JVM hay khóa cả hai tầng và DB trong một transaction.

Spring AOP proxy còn có giới hạn self-invocation và thời điểm transaction commit. Đường ghi có `@CacheEvict` không nên được coi là chắc chắn xóa sau commit nếu chưa kiểm tra thứ tự advice/transaction của cấu hình thực.

## 13. Ví dụ Java: hai tầng đọc rõ ràng, không che giấu rủi ro

Một phác thảo đường đọc dùng **Caffeine L1** và **Redis L2**:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.data.redis.core.RedisTemplate;

public final class ProductReadCache {
    private final Cache<String, ProductView> l1 = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    private final RedisTemplate<String, ProductView> redis;
    private final ProductRepository repository;

    public ProductReadCache(
            RedisTemplate<String, ProductView> redis,
            ProductRepository repository) {
        this.redis = redis;
        this.repository = repository;
    }

    public ProductView get(String tenantId, long productId) {
        String key = "product:v3:" + tenantId + ":" + productId;

        return l1.get(key, k -> {
            ProductView shared = redis.opsForValue().get(k);
            if (shared != null) {
                return shared; // Promote L2 hit lên L1.
            }

            ProductView loaded = repository.findView(tenantId, productId)
                    .orElse(null);
            if (loaded != null) {
                redis.opsForValue().set(k, loaded, Duration.ofMinutes(2));
            }
            return loaded;
        });
    }

    // Ví dụ hàm local: những JVM khác phải invalidation riêng.
    public void invalidateLocal(String tenantId, long productId) {
        l1.invalidate("product:v3:" + tenantId + ":" + productId);
    }
}
~~~

Giả định `RedisTemplate` đã có serializer nhất quán và `ProductView` là dữ liệu thích hợp để cache. Code trên là **ví dụ giáo dục**, chưa có xử lý failure/fallback, invalidation sau commit, quyền truy cập, version chống stale load hay negative caching.

Những điểm nên kiểm tra khi đọc code:

1. `l1.get(key, loader)` phối hợp nạp theo key **trong một Caffeine cache instance**; không phối hợp các JVM khác.
2. Redis vẫn có thể bị nhiều instance cùng miss rồi query DB; `GET Redis → DB → SET` không phải thao tác atomic xuyên hệ thống.
3. Nếu DB trả `null` thông qua đường `orElse(null)`, Caffeine không giữ entry đó; cùng key không tồn tại có thể gây **cache penetration**. Cần kiểu `NOT_FOUND` rõ ràng và TTL âm nếu muốn cache vắng mặt.
4. L1 TTL 20 giây và Redis TTL 2 phút **không đồng nghĩa bản sao luôn mới trong 20 giây**.
5. Việc xóa local chỉ tác động JVM hiện tại; cần một giao thức invalidation cho L2 và các L1 liên quan sau khi nguồn commit.
6. Khi Redis lỗi, lambda có thể ném exception; không nên âm thầm coi lỗi cache là kết quả NOT_FOUND. Cần policy timeout, fallback và tải nguồn theo ngân sách.

Nếu yêu cầu độ mới cao, thêm **source version/logical expiry** vào value; khi promote lên L1, quyết định dựa vào metadata và hợp đồng dữ liệu, không chỉ dựa trên việc Redis trả khác null.

## 14. Những phương án rẻ hơn trước khi bổ sung một tầng

Trước khi thêm Caffeine, thử tối ưu các điểm hiện có:

| Vấn đề quan sát | Tối ưu có thể thử trước | Khi nào vẫn nên thêm L1? |
| --- | --- | --- |
| Redis bị nhiều GET giống nhau trong cùng request | Request-scoped memoization | Nếu nhiều request khác nhau cùng đọc hot keys |
| DB miss rate cao do TTL quá ngắn | Điều chỉnh TTL theo ngân sách độ mới, invalidation tốt hơn | Nếu Redis QPS/latency vẫn là nút thắt |
| Hot key bị nhiều thread cùng load | Atomic loader, single-flight | Nếu network Redis của hit mới là chi phí chính |
| Redis network latency lớn | Connection pool, vùng đặt cache, payload gọn | Khi số hit hot local đủ lớn để tiết kiệm network |
| Payload serialize quá nặng | Giảm payload, mã hóa hiệu quả, query projection | Nếu việc decode vẫn chậm dù đã tối ưu |
| Cache bị eviction vì thiếu dung lượng | Sizing, admission, trọng số/working set | Nếu dữ liệu nóng thật vừa trong L1 nhỏ |
| Lượng key filter/page quá cao | Chuẩn hóa key, chọn đối tượng cache hợp lý | Nếu đã có locality nhưng Redis vẫn quá tải |
| Miss dồn lúc hết hạn đồng loạt | TTL jitter, refresh-ahead và bảo vệ nguồn | Nếu hot hits thường ngày vẫn gây áp lực Redis |

Một cách quan trọng để tránh phức tạp không đáng có là **giảm nhu cầu truy cập trước khi tăng số bản sao**: query hợp nhất, batch load, tránh N+1, chỉ cache dữ liệu có khả năng tái sử dụng và tách tác vụ quét khỏi cache tương tác.

## 15. Ma trận quyết định: khi nào thêm L1, khi nào giữ kiến trúc hiện tại?

| Tiêu chí | Nghiêng về **thêm L1 Caffeine** | Nghiêng về **chưa thêm L1** |
| --- | --- | --- |
| Phân bố truy cập | Hot set nhỏ, lặp nhiều trên cùng JVM | Phần lớn key chỉ đọc một lần hoặc phân bố rất đều |
| Redis/network | Là nút thắt có số liệu | Redis đủ nhanh, bottleneck ở business logic/DB |
| Bộ nhớ JVM | Có headroom đo được | GC/heap đã căng; autoscale tạo bản sao tốn kém |
| Độ mới | Chấp nhận stale có kiểm soát; invalidation khả thi | Yêu cầu cập nhật tức thời, lỗi stale hậu quả cao |
| Đường ghi | Ít cập nhật hoặc sự kiện invalidation đáng tin | Nhiều write, key dẫn xuất phức tạp, invalidation fanout đắt |
| Quy mô cụm | Ít node hoặc kiểm soát được L1 replication | Rất nhiều node, thường xuyên scale/restart |
| Độ sẵn sàng | Có runbook khi Redis lỗi và L1 không đồng bộ | Chưa có khả năng quan sát/failure testing |
| Đội ngũ | Có thời gian triển khai và trực vận hành | Lợi ích nhỏ hơn chi phí thay đổi |
| Lợi ích thực nghiệm | p99, Redis QPS và/hoặc chi phí được cải thiện | Chỉ có benchmark tổng hợp hoặc hit rate tưởng tượng |

**Không nên thêm tầng chỉ vì một thư viện có sẵn trong dependency.** Cũng không cần phản đối mọi L1: khi hàng triệu lượt đọc cùng một hot set nhỏ, một cache local được giới hạn chặt và invalidation rõ có thể là tối ưu rất đáng giá.

## 16. Thử nghiệm có đối chứng trước khi chấp nhận thiết kế

Đánh giá theo ba cấu hình:

- **A — Baseline:** Redis L2 → nguồn chuẩn như hiện tại.
- **B — L1 nhỏ:** Caffeine giữ hot set có giới hạn, TTL ngắn, L2 Redis giữ nguyên.
- **C — Tối ưu một tầng:** giữ Redis-only nhưng cải thiện key, TTL, payload hoặc connection pool.

Giữ **cùng dạng traffic**, thời gian đo, sự kiện ghi và tỷ lệ key nóng/lạnh. Không so kết quả của B lúc chỉ có request dễ với A lúc hệ thống đang quá tải.

### Những nhóm metric bắt buộc

| Chỉ số | Tại sao cần |
| --- | --- |
| L1 hit rate | Đo tỷ lệ request tránh được truy cập Redis |
| **L2 conditional hit rate** | Đo Redis trên tập request thật sự tới L2 |
| Redis GET/SET/DEL QPS, network bytes | Chứng minh L1 giảm tải nơi mong muốn |
| DB/API nguồn QPS và p99 | Biết có cải thiện hay dồn tải xuống nguồn |
| End-to-end p50/p95/p99 theo endpoint | Không để mean đẹp che p99 xấu |
| CPU/heap/GC theo JVM | Đo chi phí bản sao local |
| Used memory/evicted keys Redis | Biết TTL/dung lượng có tạo churn |
| Stale-read và invalidation lag theo version | Đảm bảo đúng ngân sách độ mới |
| Error/timeout theo tier | Quan sát trạng thái khi một tầng không sẵn sàng |
| Cold-start/rollout warm-up QPS | Phát hiện hiệu ứng nhân số nạp theo instance |
| Chi phí vận hành hạ tầng | So giá trị tiết kiệm với công sức phát sinh |

Các metric theo Redis toàn instance có thể gộp nhiều ứng dụng; nên bổ sung thống kê tại service theo route/cache name. Không gắn từng product ID hay user ID vào nhãn metric vì cardinality có thể cực lớn.

## 17. Kiểm thử lỗi và cạnh tranh: đừng chỉ đo khi mọi tầng khỏe

### A. Nguồn thay đổi nhưng L1 chưa nhận invalidation

1. L1 A và B đều chứa sản phẩm v1.
2. Database commit v2; Redis key bị xóa và tái nạp v2.
3. Cố ý làm rơi thông điệp invalidation tới B.
4. Kiểm tra B trả gì và thời gian tối đa tới khi hội tụ theo hợp đồng.
5. Nếu cần bảo đảm cao hơn, thêm version check hoặc loại dữ liệu khỏi L1.

### B. Redis ngừng đáp ứng trong một đợt L1 miss

1. Cho nhiều key L1 hết hạn trong lúc Redis timeout.
2. Quan sát có bao nhiêu request cùng fallback DB.
3. Kiểm tra timeout, circuit breaker, bulkhead, rate limit và single-flight.
4. Xác minh không ghi lỗi Redis thành NOT_FOUND hoặc trả dữ liệu cũ vượt chính sách.

### C. Cùng key được nạp cũ sau khi ghi mới

1. Loader A đọc v1 rồi tạm dừng trước khi SET/promote.
2. Writer commit v2 và invalidation.
3. Loader B đọc v2, công bố ở L2/L1.
4. Thả A để thử ghi v1 muộn; kiểm tra đường công bố có chặn stale value không.

### D. Rollout nhiều instance cùng lúc

1. Khởi động tám JVM với L1 rỗng.
2. Cho tất cả gọi các hot keys cùng lúc.
3. Đo số load nguồn trùng trên toàn cụm, Redis QPS và p99.
4. So với baseline Redis-only và phương án warm Redis chung trước khi nạp hot subset L1.

### E. Đầy bộ nhớ và eviction

1. Nạp vài key nóng.
2. Thực hiện một lượt export đọc hàng nghìn key chỉ dùng một lần.
3. Đo evictions và L1 hit rate của hot keys sau batch.
4. Thử bypass batch hoặc admission policy khác; so sánh phục hồi.

### F. Trộn tenant, user và locale

1. Tạo cùng product ID ở hai tenant nhưng dữ liệu khác nhau.
2. Kiểm tra L1/L2 key, serializer và invalidation không trộn bản sao.
3. Thử người dùng không có quyền đọc dữ liệu; cache hit không được bỏ qua bước authorization.
4. Thử rollout đổi schema/key version để phát hiện entry không tương thích.

Các phép kiểm thử cần quan sát **kết quả cuối từ góc nhìn người dùng** và nguồn, không chỉ nhìn bộ đếm cache.

## 18. Trường hợp cụ thể: thêm Caffeine vào API catalog tám instance

Một đội vận hành API xem sản phẩm có tám instance Spring Boot, Redis chung và DB sản phẩm. Dữ liệu hot set gồm vài nghìn sản phẩm, cập nhật giá không thường xuyên nhưng phải hội tụ trong giới hạn đã thỏa thuận.

**Hiện trạng:** Redis xử lý khoảng 10.000 GET/s. p99 của API tăng vào giờ cao điểm; metric cho thấy thời gian network/deserialize từ Redis chiếm phần đáng kể. Database còn năng lực, Redis CPU/network đã gần ngưỡng an toàn.

**Phương án ban đầu:** thêm Caffeine giữ tối đa 5.000 key mỗi instance, TTL nhỏ hơn cache dùng chung, không populate L1 cho export/batch. Đường đọc là L1 → Redis → nguồn.

Các bước kiểm chứng:

1. **Đo baseline:** ghi Redis QPS, p99 API, DB QPS, GC và stale-read count theo source version.
2. **Tính ngân sách:** 5.000 key × kích thước thực và overhead × tám JVM; đánh giá khi autoscale lên 20 JVM.
3. **Chọn policy:** TTL theo ngân sách độ cũ, `maximumSize` hoặc `maximumWeight`, làm nóng vừa đủ, tránh quét.
4. **Thiết kế invalidation:** commit nguồn rồi xóa L2 và phát invalidation L1; xác định cách xử lý subscriber offline, key dẫn xuất và loader đến muộn.
5. **Bảo vệ nguồn:** local single-flight, timeout và hạn mức DB khi Redis lỗi; không tạo retry storm.
6. **Canary 10% traffic:** so p95/p99 và Redis network với baseline, kiểm tra sự khác nhau giữa instance nóng/lạnh.
7. **Failure injection:** thử Redis chậm, lost invalidation, restart hàng loạt, key/schema change và value lớn.
8. **Quyết định:** chỉ triển khai rộng nếu lợi ích Redis QPS/latency vượt chi phí RAM/GC và độ cũ vẫn ở trong hợp đồng.

**Kết luận có thể xảy ra:** L1 giảm phần lớn Redis GET và cải thiện p99. Nhưng nếu sự kiện invalidation không đáng tin và sản phẩm thay đổi liên tục, đội có thể chọn **chỉ cache dữ liệu ít biến động ở L1**, còn giá và quyền thì đọc trực tiếp tầng đủ mới. Điều này có thể tốt hơn việc ép mọi trường dữ liệu qua cùng ba tầng.

## 19. Phiếu ước lượng chi phí và điều kiện dừng

Trước khi phê duyệt thay đổi, điền một bảng có số liệu thật:

| Khoản mục | Giá trị cần đo | Điều kiện dừng/điều chỉnh |
| --- | --- | --- |
| Redis QPS baseline và dự kiến sau L1 | Theo route, peak và bình thường | Nếu Redis không là bottleneck, dừng |
| Tiết kiệm latency p95/p99 | So A/B cùng traffic | Nếu chỉ mean tốt, p99 xấu, không chấp nhận |
| Tải DB khi L2 lỗi | QPS peak và số request chờ | Nếu vượt ngân sách DB, phải có bảo vệ |
| Heap L1 toàn cụm | Byte thực × số instance + autoscale | Nếu GC/OOM tăng, giảm hot set hoặc bỏ L1 |
| Chi phí invalidation | Event/s, subscriber lag, lỗi giao nhận | Nếu độ cũ vượt SLA, không triển khai dạng hiện tại |
| Chi phí triển khai/bảo trì | Adapter, test, runbook, trực sự cố | Nếu lớn hơn lợi ích đo được, giữ đơn giản |
| Recovery/cold start | Thời gian warm và đỉnh QPS | Nếu rollout gây incident, thêm điều phối |
| Tính đúng đắn | Stale reads, phiên bản, lỗi quyền | Nếu không giữ được bất biến, bỏ cache ở decision path |

Một công thức ước lượng tài chính có thể đặt ra ở mức tổ chức:

\[
\text{Lợi ích ròng dự kiến}
=\text{chi phí nguồn/cache/latency tiết kiệm}
-\text{chi phí RAM, hạ tầng, kỹ thuật và rủi ro bổ sung}.
\]

Các vế phải được định lượng bằng **đơn vị tiền hoặc giờ công trong cùng thời hạn**, không chỉ đem số lượng GET Redis giảm đi so trực tiếp với MB bộ nhớ. Nếu chưa có dữ liệu để ước lượng, ưu tiên thử nghiệm nhỏ và chỉ mở rộng sau khi đo.

## 20. Những anti-pattern khi thêm tầng

1. **Thêm L1 rồi chỉ xóa L2 khi ghi:** các JVM khác tiếp tục trả phiên bản cũ.
2. **Tăng hit rate bằng TTL quá dài:** hiệu năng đẹp nhưng trái ngân sách độ mới.
3. **Định nghĩa L2 hit rate trên toàn bộ traffic:** sai mẫu số khi L1 đã chặn phần lớn request.
4. **Coi một cache manager ghép nhiều manager là multi-tier pipeline:** đường GET/PUT/EVICT thực tế không như mong đợi.
5. **Cache mọi key vào L1:** một lượt quét làm eviction hot set, tăng GC và memory.
6. **Lưu mọi entry trên mọi node:** bộ nhớ và cold-start tăng theo số instance.
7. **Không có timeout/fallback khi Redis lỗi:** L1 miss bị treo lâu hoặc đổ toàn bộ sang DB.
8. **Mong distributed lock tự đảm bảo freshness:** lease hết hạn và loader cũ vẫn có thể SET stale.
9. **Không phân biệt cache miss với lỗi nguồn:** biến timeout thành NOT_FOUND và giữ sai dữ liệu.
10. **Không kiểm tra quyền ở đường hit:** cache key không thay thế authorization.
11. **Đo chỉ hit rate:** bỏ qua stale reads, source QPS, request p99 và failure recovery.
12. **Công bố thành công chỉ vì cache có entry:** chưa xác minh nguồn/phiên bản hoặc tính đầy đủ.

## 21. Câu hỏi tự kiểm tra

1. Nếu Caffeine hit 70% tổng request và Redis hit 90% trong nhóm miss Caffeine, tổng tỷ lệ hit cache là bao nhiêu? Bao nhiêu request trên 10.000 lượt tới DB?
2. Tại sao không được lấy Redis hit rate 95% đo trước khi thêm L1 làm `h_2` mặc định sau khi thêm L1?
3. Một cache L1 80 MiB payload ở mỗi JVM tiêu thụ bao nhiêu payload trên 20 JVM, chưa tính overhead?
4. Vì sao TTL 20 giây ở L1 và TTL 120 giây ở L2 không đảm bảo dữ liệu mới trong tối đa 20 giây?
5. Xóa Redis sau commit có đủ để làm mọi Caffeine instance không còn dữ liệu cũ không?
6. Tại sao Redis Pub/Sub thông thường chưa đủ nếu subscriber offline mà yêu cầu invalidation phải không mất?
7. `CompositeCacheManager` của Spring có tự phối hợp đọc L1, miss thì đọc L2 rồi promote không?
8. Tại sao p99 của endpoint có thể xấu đi dù độ trễ trung bình giảm?
9. Một lượt export không có truy cập lặp nên đi qua L1 theo cách nào?
10. Nếu Redis outage và hàng trăm request cùng L1 miss, các thành phần nào bảo vệ database?
11. Những metric và kiểm thử nào cần có để quyết định thêm tầng xứng đáng?
12. Khi nào nên giữ Redis-only thay vì thêm Caffeine, dù có thể cải thiện hit rate?

## 22. Kết luận: đơn giản là một lựa chọn kiến trúc có giá trị

**Một tầng cache mới chỉ có giá trị khi lợi ích đo được vượt chi phí toàn vòng đời.** L1 có thể loại bỏ nhiều network hop tới Redis và giảm độ trễ cho hot keys; nhưng nó cũng nhân bản dữ liệu theo số JVM, tạo thêm cơ chế TTL, eviction, invalidation, bản sao cũ và đường lỗi phải kiểm soát. Thêm tầng không tự tăng tính đúng đắn hay độ mới.

Trong **DATA_CACHING**, hãy so sánh đường đọc thực tế bằng hit rate **có điều kiện**, request p95/p99, source QPS và tổng chi phí tài nguyên. Kiểm tra Caffeine, Redis và Spring Cache theo đúng semantics đang chạy; không dựa vào tên annotation hay thư viện để suy ra tính nhất quán xuyên tầng. Với quyết định quan trọng, tiếp tục dùng nguồn có thẩm quyền và thao tác nghiệp vụ nguyên tử thích hợp.

**Nếu một tầng có thể đáp ứng SLO và ngân sách độ mới với độ phức tạp thấp, giữ một tầng là lựa chọn tốt. Nếu thêm tầng tạo cải thiện rõ ràng và có kiểm soát được lỗi, hãy thêm có mục đích, triển khai từng bước và duy trì khả năng quan sát cả lợi ích lẫn rủi ro.**
