# Lựa chọn nạp lười hoặc nạp trước theo nhu cầu sử dụng

## 1. Vấn đề: cache nhanh trên hit, nhưng ai chịu chi phí của miss?

Trong chương **Tra cứu và nạp** của module **DATA_CACHING**, một trong những quyết định đầu tiên là **khi nào dữ liệu được đưa vào cache**. Hai lựa chọn phổ biến:

- **Nạp lười (lazy loading / on-demand loading):** chỉ nạp dữ liệu khi có yêu cầu cần đến mà cache chưa có bản sao dùng được.
- **Nạp trước (preloading / cache warming):** chủ động nạp các key được dự đoán sẽ cần trước khi request tương ứng xuất hiện.

Ví dụ, một API tra cứu thông tin sản phẩm mất khoảng 90 ms nếu phải đọc từ database, 5 ms nếu đọc Redis, và dưới 1 ms khi có bản sao Caffeine trong JVM (các số chỉ để minh họa, không phải cam kết hiệu năng). Khi cache chưa có sản phẩm được hỏi, **request nào chịu 90 ms đó?** Để request đầu tiên tự nạp thì đơn giản và ít công việc thừa. Nạp sản phẩm trước giờ cao điểm giúp request đầu nhanh hơn, nhưng có thể tạo ra hàng nghìn truy vấn không cần thiết.

Lựa chọn phải dựa trên **mẫu sử dụng dữ liệu, SLO độ trễ, chi phí nạp, khả năng chịu tải nguồn, yêu cầu tính đúng đắn, độ mới và dung lượng**. Module DATA_CACHING hướng tới giảm độ trễ và tải nguồn dữ liệu trong khi vẫn kiểm soát key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; Caffeine, Redis và Spring Cache là các công cụ để thực hiện quyết định ấy.

Sau bài học, bạn có thể:

1. Mô tả vòng đời hit/miss/load/refresh/evict theo từng chiến lược.
2. Chỉ ra điểm mạnh, chi phí và rủi ro của lazy loading, preloading, refresh-ahead và cách kết hợp.
3. Chọn danh sách key cần làm nóng dựa trên traffic thực tế và sức chứa của cache.
4. Thiết kế warmup có giới hạn tốc độ, xử lý lỗi, phân vùng và invalidation an toàn.
5. Áp dụng Caffeine, Redis, Spring Cache và đo hiệu quả qua cold/warm latency, tải nguồn và mức sử dụng bộ nhớ.

## 2. Phân biệt đúng các cơ chế nạp

| Cơ chế | Khi nào nạp? | Ai khởi phát? | Tình huống thích hợp |
| --- | --- | --- | --- |
| **Lazy loading / cache-aside** | Khi request gặp miss | Application code | Tập key lớn, khó dự đoán, phần lớn key ít khi được hỏi |
| **Read-through** | Khi truy cập cache gặp miss, cache/provider gọi loader | Cache abstraction | Muốn tách cách nạp khỏi đường gọi nghiệp vụ; vẫn là **nạp theo nhu cầu** |
| **Eager loading** | Khi khởi tạo hệ thống hoặc đối tượng, trước lúc cần | Quá trình khởi tạo | Tập dữ liệu nhỏ, biết trước, cần sẵn sàng ngay |
| **Preloading / cache warming** | Trước đợt truy cập dự kiến; có thể lặp theo lịch hoặc sự kiện | Job, startup hook, operator hoặc service | Key nóng dự đoán được, cần giảm cold miss |
| **Refresh-ahead** | Làm mới key đang được sử dụng trước hoặc gần lúc hết hạn | Loader/cache/job theo chính sách | Giá trị nóng, load đắt, nghiệp vụ chấp nhận hành vi refresh được thiết kế |
| **Push update / event-driven refresh** | Sau khi nguồn chân lý có thay đổi liên quan | Event hoặc hệ thống đồng bộ | Có tín hiệu cập nhật đáng tin cậy và quản lý được thứ tự phiên bản |

**Hai trục khác nhau:** *Ai điều phối lần đọc?* (application cache-aside hay read-through) và *khi nào đọc?* (on demand hay chủ động). Caffeine `LoadingCache.get` là ví dụ read-through theo nhu cầu; nó không mặc nhiên làm nóng tất cả key khi ứng dụng khởi động. Spring `@Cacheable` cũng thường chỉ tính toán trên miss, trừ khi một tác vụ chủ động gọi method.

**Preloading không đồng nghĩa mọi dữ liệu đã có sẵn từ đầu.** Phần lớn hệ thống thực tế chỉ nạp trước một tập key nóng, còn các key khác vẫn được lazy load.

## 3. Vòng đời của một key: cold, warm, expired và invalidated

~~~mermaid
stateDiagram-v2
    [*] --> Absent: Chưa có entry
    Absent --> Loading: Request miss hoặc warmup
    Loading --> Fresh: Nạp thành công, put/SET với TTL
    Loading --> Absent: Nạp thất bại, không cache lỗi ngoài ý muốn
    Fresh --> Fresh: Cache hit
    Fresh --> Absent: TTL hết hạn hoặc eviction
    Fresh --> Absent: Invalidation sau update
    Fresh --> Refreshing: Chủ động refresh nếu chính sách cho phép
    Refreshing --> Fresh: Publish bản mới hoàn chỉnh
    Refreshing --> Fresh: Giữ bản cũ nếu failure policy cho phép
~~~

Một số trạng thái cần phân biệt:

- **Cache lạnh (cold):** chưa có dữ liệu, ví dụ mới khởi động JVM hoặc sau khi key namespace thay đổi.
- **Cache ấm (warm):** tập key thường truy cập đã có bản sao đủ tươi.
- **Cache miss:** truy cập một key chưa có bản dùng được; có thể xảy ra ngay cả khi hầu hết cache đang ấm.
- **TTL expiration:** entry đã hết thời hạn sử dụng theo chính sách.
- **Eviction:** entry bị loại, có thể **trước TTL** vì giới hạn dung lượng hoặc chính sách thay thế.
- **Invalidation:** hệ thống chủ động xóa/làm mất hiệu lực bản sao vì dữ liệu nguồn đã đổi.

Khi một entry bị evict, expire hay invalidate, **lần truy cập tiếp theo** với lazy loading sẽ phải nạp lại. Với preload, một job có thể nạp lại trước khi có request; tuy nhiên làm mới vô điều kiện tất cả entry vừa evict có thể gây xung đột với mục tiêu giới hạn bộ nhớ.

## 4. Nạp lười: trả chi phí khi thật sự cần dữ liệu

### 4.1. Luồng cache-aside

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant C as Cache
    participant D as Database
    U->>A: GET /products/123
    A->>C: GET key
    alt Hit
        C-->>A: Snapshot
    else Miss
        A->>D: Load product 123
        D-->>A: Product từ nguồn chân lý
        A->>C: PUT snapshot + TTL
    end
    A-->>U: Response
~~~

Pseudocode:

~~~java
ProductSnapshot findProduct(ProductKey key) {
    ProductSnapshot cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    ProductSnapshot loaded = repository.loadSnapshot(key);
    if (loaded != null) {
        cache.put(key, loaded);
    }
    return loaded;
}
~~~

Đây là logic tối giản. Nó chưa có cơ chế hợp nhất các miss đồng thời cho cùng key, phân biệt “không tồn tại” với lỗi database, hay phối hợp giữa nhiều instance. Trong code thực tế, phải xử lý các trường hợp ấy, cùng timeout và hợp đồng dữ liệu.

### 4.2. Khi nào lazy loading là mặc định phù hợp?

Phù hợp khi:

- Tổng không gian key lớn nhưng **một tỷ lệ nhỏ** được dùng ở mỗi khoảng thời gian.
- Người dùng có nhiều bộ lọc, vị trí, tenant hoặc tổ hợp tham số khó dự báo.
- Mỗi key chỉ được dùng một lần hoặc rất ít lần; nạp trước sẽ lãng phí.
- Thời gian miss vẫn đáp ứng SLO, hoặc hệ thống có thể chấp nhận một request chậm ban đầu.
- Ứng dụng cần khởi động nhanh, không thể phụ thuộc việc nạp một tập dữ liệu lớn.
- Dung lượng bộ nhớ hữu hạn; chỉ muốn cache những gì thực sự được truy cập.

**Ưu điểm:** đơn giản, ít I/O thừa, tự thích ứng với tập key thật sự được hỏi, không cần duy trì một danh sách “đáng nạp trước” quá lớn. **Nhược điểm:** request đầu tiên chịu độ trễ nguồn, cold start dễ làm p95/p99 xấu, và nhiều miss đồng thời có thể làm nghẽn database.

### 4.3. Hai lỗi dễ gặp với lazy loading

**Thứ nhất: nạp trùng trên cùng key.** Nếu 1.000 request cùng hỏi một sản phẩm vừa hết TTL, đoạn `getIfPresent` rồi `load` đơn giản có thể gửi nhiều truy vấn tương tự về database. Cần một cơ chế phối hợp nạp cùng key; `LoadingCache.get` của Caffeine có hỗ trợ hợp nhất loader trong cùng cache instance, nhưng không đồng bộ giữa các JVM.

**Thứ hai: cache luôn miss với key không tồn tại.** Nếu `/products/999999` không có dữ liệu, việc bỏ qua cache result null khiến mọi request lặp lại chạm nguồn. Có thể dùng một value phân biệt `NotFound` với TTL ngắn (*negative caching*) khi nghiệp vụ cho phép; không cache lỗi mạng/timeout như thể sản phẩm thật sự không tồn tại và không làm lộ tình trạng quyền truy cập.

## 5. Nạp trước: trả chi phí ở thời điểm được kiểm soát

### 5.1. Nạp cái gì và khi nào?

Preloading có thể xảy ra:

1. **Trước khi nhận traffic:** ở một giai đoạn startup riêng hoặc readiness gate nếu cần bảo đảm các key thiết yếu đã có.
2. **Trước một đợt traffic dự báo:** ví dụ danh sách sản phẩm của sự kiện mở bán vào 09:00 được làm nóng có giới hạn trước giờ bắt đầu.
3. **Sau khi publish dữ liệu mới:** làm nóng những key trọng yếu ở phiên bản mới trước khi chuyển route sang phiên bản đó.
4. **Theo tín hiệu truy cập:** tập key nóng thay đổi theo từng giờ, vùng hoặc tenant; warmup sử dụng heatmap từ metrics.
5. **Theo lịch hoặc trigger nghiệp vụ:** ngày mới, cập nhật bảng mã, giá theo phiên bán hoặc cấu hình cụ thể.

### 5.2. Ưu điểm

- Giảm latency của **những request đầu tiên** cho key đã dự báo chính xác.
- Giảm sự tăng đột ngột của miss trong lúc deploy hoặc ngay đầu sự kiện.
- Có thể nạp vào khung giờ ít tải, kiểm soát tốc độ và quan sát kết quả.
- Với tập cấu hình nhỏ, quan trọng, dễ kiểm tra tính sẵn sàng trước khi mở traffic.

### 5.3. Chi phí và rủi ro

- **Nạp thừa:** nhiều key được warmup nhưng không ai dùng trước lúc hết TTL/eviction.
- **Tăng tải nguồn ngay khi khởi động:** 20 instance mỗi instance nạp 2.000 key có thể phát sinh hàng chục nghìn lookup đồng thời.
- **Tốn RAM/Redis memory:** preloading chiếm chỗ của key thật sự nóng, khiến eviction tăng.
- **Khởi động lâu hoặc readiness sai:** phụ thuộc warmup khi startup có thể làm rollout chậm; nếu không có readiness gate, warmup chạy sau khi instance đã nhận traffic thì request đầu vẫn có thể miss.
- **Snapshot sớm bị stale:** preload trước khi một thay đổi được commit có thể nạp dữ liệu cũ; sau cập nhật phải xử lý invalidation/revision.
- **Sai vùng dữ liệu:** warmup thiếu tenant, locale, phân quyền hoặc key version có thể cache nhầm dữ liệu.

Nạp trước **không tự tăng hit ratio**. Nếu chọn sai key, preloading có thể giảm hiệu quả do làm đầy cache và đẩy những key hữu ích ra sớm.

## 6. Bảng quyết định: chọn theo nhu cầu truy cập, không theo sở thích công cụ

| Tiêu chí | Nghiêng về lazy loading | Nghiêng về preloading | Cách kết hợp |
| --- | --- | --- | --- |
| **Tập key** | Rất lớn hoặc không biết trước | Nhỏ và xác định | Chỉ warm danh sách hot key |
| **Mẫu truy cập** | Phân tán, nhiều key chỉ dùng một lần | Có hot set lặp lại rõ ràng | Warm top-N, lazy phần còn lại |
| **Độ trễ miss** | Chấp nhận được trong SLO | Miss rất đắt và làm trượt SLO | Prewarm key bắt buộc, phối hợp miss các key khác |
| **Tải nguồn** | Nguồn chịu được cold miss | Có thể phân bổ warmup lúc ít tải | Budget QPS và concurrency cho cả hai đường |
| **Khả năng dự báo** | Thấp, theo lựa chọn cá nhân | Cao, theo sự kiện/lịch | Cập nhật danh sách hot bằng metrics |
| **Giới hạn bộ nhớ** | Rất chặt, chỉ giữ key thật sự dùng | Có đủ chỗ cho working set | Tính byte/key, cap top-N, TTL và eviction |
| **Độ mới dữ liệu** | Cập nhật thường xuyên, khó dự báo | Snapshot có phiên bản/ít thay đổi | Version + invalidation; chỉ preload dữ liệu được phép cache |
| **Độ ổn định startup** | Cần khởi động nhanh | Bắt buộc có dữ liệu trước traffic | Async warmup có gate cho key critical |
| **Số instance** | Mỗi instance tự nạp khi cần | Redis được warm tập trung | Prewarm L2 một lần, nạp L1 có giới hạn |

**Quy tắc chọn nhanh:** bắt đầu với lazy loading có giới hạn tải và đo lường; chỉ thêm preloading cho **các key được chứng minh là nóng, có chi phí miss lớn hoặc có yêu cầu phải sẵn sàng sớm**. Với workload gồm cả hot key và long tail, mô hình **hybrid** thường hiệu quả hơn “nạp hết” hoặc “không bao giờ nạp trước”.

### Sơ đồ lựa chọn

~~~mermaid
flowchart TD
    A["Một nhóm dữ liệu muốn cache"] --> B{"Cache được phép phục vụ<br/>theo yêu cầu đúng đắn?"}
    B -->|Không| Z["Đọc nguồn chân lý / thiết kế đồng bộ riêng"]
    B -->|Có| C{"Có tập key sẽ dùng<br/>gần như chắc chắn?"}
    C -->|Không| D["Lazy load + single-flight + giới hạn tải"]
    C -->|Có| E{"Miss đầu tiên có<br/>đắt hoặc trượt SLO?"}
    E -->|Không| D
    E -->|Có| F{"Warmup vừa budget<br/>nguồn và bộ nhớ?"}
    F -->|Không| G["Giảm số key, warm theo đợt hoặc chỉ key critical"]
    F -->|Có| H["Prewarm key nóng + lazy key còn lại"]
    G --> H
    H --> I["Đo và điều chỉnh top-N, TTL, concurrency"]
    D --> I
~~~

## 7. Định lượng chi phí trước khi nạp trước

### 7.1. Bốn biến cần ước lượng

Với một khoảng quan sát (chẳng hạn 15 phút), đặt:

- `K`: tổng số key có thể xuất hiện.
- `H`: số key dự đoán sẽ được truy cập và có thể nạp trước, với `H <= K`.
- `p_used`: tỷ lệ key trong tập warmup thật sự được truy cập trước khi hết hạn hoặc bị evict.
- `C_load`: chi phí nạp một key, đo bằng request nguồn, thời gian và CPU/I/O.

Tổng công việc nạp trước xấp xỉ `H * C_load` nếu mỗi key được nạp đúng một lần và không có cache/shared-state giúp tránh đọc nguồn. Số key được warmup nhưng không dùng khoảng `H * (1 - p_used)`. Đây là ước lượng đơn giản; thực tế còn hit từ các tầng cache, retry, invalidation, giao dịch và eviction.

Nếu một key sắp được hỏi một lần, preload chỉ **dời** lần đọc đắt về trước, chưa chắc giảm tổng số lần đọc nguồn. Lợi ích chính là tránh miss trên đường request. Nếu key được dùng nhiều lần trong TTL, **cả lazy lẫn preload** đều có thể giảm tải nguồn sau lần nạp đầu.

### 7.2. Ví dụ định lượng

Giả sử:

- Catalog có **50.000 key**, mỗi value serialize trung bình **3 KiB**.
- Trong 15 phút đầu, khoảng **300 key** sẽ xuất hiện trong phần lớn request.
- Nếu đọc trực tiếp database, mỗi key mất khoảng **80 ms** và tạo một lượt truy vấn.
- Redis chưa có dữ liệu; không có invalidation trong khoảng quan sát.

So sánh sơ bộ:

| Phương án | Lượt nạp chủ động | Lượt nạp từ request lạnh, nếu đúng dự báo | Chi phí bộ nhớ cho payload |
| --- | ---: | ---: | ---: |
| Lazy toàn bộ | 0 | Khoảng 300 unique key xuất hiện | Khoảng 300 × 3 KiB = 900 KiB sau khi đã nạp |
| Preload toàn bộ | 50.000 | 0 nếu nạp thành công và chưa bị loại | 50.000 × 3 KiB ≈ 146,5 MiB |
| Preload đúng 300 hot key | 300 | 0 cho các key đó | 900 KiB |
| Preload top 200 hot key | 200 | Còn tối đa 100 unique key từ phần không được nạp, nếu dự báo đúng | 600 KiB sau warmup, chưa tính key lazy mới |

Các con số chỉ tính **payload thô**, chưa tính metadata, index, allocator overhead, phiên bản key, nhiều bản sao JVM hoặc cách serializer lưu dữ liệu. Nếu 50.000 key không đều kích thước, phải dùng phân bố value size thực tế, đặc biệt p95/p99.

Nạp 50.000 key với tốc độ giới hạn **100 key/giây** cần ít nhất khoảng **500 giây** chỉ cho số lượt nạp (chưa kể retry và overhead). Nạp 200 key cùng giới hạn cần ít nhất khoảng 2 giây. Kết quả này giải thích vì sao **chọn đúng tập key** quan trọng hơn việc chỉ “bật preloading”.

**Lưu ý:** nếu warmup thực hiện lúc nguồn đang quá tải, dù giảm được request miss sau đó, tổng sự cố có thể nghiêm trọng hơn. Chi phí, thời gian và khả năng chịu tải phải được đo trên môi trường tương tự sản xuất.

## 8. Chọn danh sách key cần warmup

Không chỉ dựa vào “top key của tháng trước”. Tần suất truy cập có thể thay đổi theo giờ, nhóm người dùng, chương trình khuyến mãi và khu vực.

Nguồn tín hiệu hữu ích:

1. **Access metrics:** top-N theo số lượt đọc trong cùng khung giờ hoặc khoảng gần đây.
2. **Lịch nghiệp vụ:** key cho những sản phẩm, danh mục, cấu hình hoặc báo cáo sắp được quảng bá.
3. **Danh sách critical:** một số key cấu hình/lookup có chi phí miss rất cao hoặc ảnh hưởng readiness.
4. **Tín hiệu thay đổi:** event “catalog version mới đã publish” để warm riêng tập key liên quan.
5. **Phạm vi triển khai:** vùng, tenant, locale, currency, feature revision, key schema version.

Một thuật toán lựa chọn đơn giản:

~~~text
candidate_keys = recently_hot_keys
               ∪ upcoming_campaign_keys
               ∪ critical_reference_keys

for each key:
    verify authorization/scope and current key schema
    estimate expected use before expiration
    estimate load cost and serialized size
    score = expected latency benefit / estimated load and memory cost

select keys by score subject to:
    max_keys, max_bytes, max_source_QPS, max_concurrency, max_duration
~~~

Đây là thuật toán khái niệm, không phải công thức tối ưu duy nhất. Cần cập nhật khi workload đổi và đo tỷ lệ **warmed-but-never-hit**. Tránh lưu trữ hoặc prewarm dữ liệu riêng tư của người dùng chỉ vì request từng được truy cập nhiều; phân vùng quyền và yêu cầu bảo mật phải nằm trong điều kiện chọn key.

### Khi nào nên nạp toàn bộ?

Nạp toàn bộ có thể hợp lý với bảng mã quốc gia, tập cấu hình nhỏ, danh mục vùng địa lý có kích thước biết trước, hoặc một tập tham chiếu **thật sự được cần ở phần lớn request**. Dù vậy:

- Đặt giới hạn kích thước và đo bộ nhớ.
- Chọn snapshot/phiên bản dữ liệu rõ ràng, chỉ công bố khi hợp lệ.
- Xác định hệ thống có được phép khởi động mà chưa preload xong không.
- Có cách xử lý khi một key nạp lỗi, snapshot một phần hoặc nguồn dữ liệu tạm thời không truy cập được.

Đừng biến cache thành bản sao toàn bộ database chỉ vì “RAM nhanh hơn disk”. Database buffer pool, index và chiến lược truy vấn có thể đáp ứng yêu cầu mà không cần tạo một kho dữ liệu trùng lặp khó cập nhật.

## 9. Thiết kế warmup an toàn khi hệ thống có nhiều instance

### 9.1. Luồng hai tầng L1 Caffeine và L2 Redis

~~~mermaid
sequenceDiagram
    participant W as Warmup coordinator
    participant R as Redis L2
    participant D as Database
    participant A as API instance
    participant L as Caffeine L1
    W->>R: GET hot key
    alt Redis miss
        W->>D: Load snapshot
        D-->>W: Versioned snapshot
        W->>R: SET key TTL
    end
    A->>L: GET hot key
    alt L1 miss
        A->>R: GET hot key
        R-->>A: Snapshot
        A->>L: Put immutable snapshot
    end
~~~

Một kiến trúc có thể **warm Redis tập trung** và để mỗi instance lazy load Caffeine từ Redis. Như vậy tránh mọi instance cùng đọc database. Tuy nhiên, nếu nhiều instance đồng loạt warm cùng Redis key mà không có phối hợp, số lượt truy cập Redis và các lần miss về DB vẫn có thể tăng đột ngột.

**Phân biệt phạm vi:**

- **L1 Caffeine:** local JVM; warm 100 key trên một instance không làm instance khác có sẵn 100 key ấy.
- **L2 Redis:** nhiều instance nhìn thấy cùng key trên Redis; vẫn có chi phí network và serialize/deserialize cho lần L1 miss.
- **Spring Cache:** abstraction cho thao tác cache, không tự dựng hai tầng, không tự chọn key để warm và không tự bảo đảm điều phối toàn cụm.

### 9.2. Tránh “đám đông warmup”

Khi 30 pod mới được triển khai, không nên để cả 30 pod không giới hạn cùng quét toàn bộ danh sách 5.000 key rồi đọc database.

Các cách kiểm soát:

- Có **một coordinator/job** warm key dùng chung của Redis, hoặc phân vùng key giữa worker một cách xác định.
- Nếu cần warm L1 từng instance, sử dụng batch nhỏ, ngẫu nhiên hóa thời điểm bắt đầu và giới hạn concurrency, ưu tiên lấy từ Redis đã có dữ liệu.
- Giới hạn **tốc độ truy vấn nguồn** và có backpressure; không chạy preload nếu health/tải nguồn vượt budget.
- Hợp nhất truy vấn cho **cùng key** (*single-flight*) trong phạm vi có thể; khi phối hợp đa node, thiết kế lock/lease/fencing hoặc version phù hợp để tránh deadlock và dữ liệu cũ đè dữ liệu mới.
- Đặt TTL và key version phù hợp, có timeout và retry với backoff/jitter cho lỗi tạm thời.
- Khi database hoặc Redis có sự cố, warmup không được làm cho toàn hệ thống mất khả năng phục vụ nếu chính sách cho phép chạy degraded.

**Không chỉ dùng distributed lock là đủ.** Lock có thể hết hạn trong lúc loader còn chạy; writer cũ nạp xong sau writer mới có thể ghi đè. Khi yêu cầu nhất quán chặt, cần kiểm tra revision/version ở điểm ghi cache hoặc thay đổi thiết kế đọc.

### 9.3. Readiness và startup

Hai chính sách khác nhau cần được nói rõ:

**Warmup bắt buộc:** ứng dụng chỉ được đánh dấu *ready* sau khi nạp xong một tập dữ liệu tối thiểu và kiểm tra tính hợp lệ. Phải có timeout, báo lỗi và phương án rollback; nếu warmup có thể kéo dài, giới hạn số key critical.

**Warmup tối ưu:** ứng dụng có thể *ready* rồi nạp nền có giới hạn; request cho key chưa ấm sẽ dùng lazy loading. Cách này tránh kéo dài deployment nhưng không bảo đảm request đầu tiên đạt latency warm.

Trong Spring Boot, hook sau khi ứng dụng khởi động như `ApplicationReadyEvent` **không tự tạo readiness gate trước traffic**. Nếu cần readiness phụ thuộc warmup, phải tích hợp điều kiện readiness có kiểm chứng (hoặc thực hiện warmup ở giai đoạn trước khi nhận traffic) chứ không suy đoán rằng event chạy là đồng nghĩa “mọi key đã sẵn sàng”.

## 10. Ví dụ Java với Caffeine: lazy read-through và warmup chọn lọc

Đoạn code sau minh họa Caffeine trong một service Java. Giả sử `ProductKey` là record bất biến có tenant và product ID; `ProductSnapshot` là DTO bất biến được trả từ nguồn hoặc cache L2:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.List;

record ProductKey(String tenantId, String productId) {}

final class ProductCache {
    private final LoadingCache<ProductKey, ProductSnapshot> local;

    ProductCache(ProductLoader loader) {
        this.local = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build(key -> loader.loadSnapshot(key));
    }

    ProductSnapshot get(ProductKey key) {
        return local.get(key); // lazy: nạp nếu không có entry hợp lệ
    }

    void warm(List<ProductKey> hotKeys) {
        for (ProductKey key : hotKeys) {
            // Cùng loader và cùng cache; chỉ nạp key chưa có.
            local.get(key);
        }
    }
}

interface ProductLoader {
    ProductSnapshot loadSnapshot(ProductKey key);
}
~~~

**Hành vi chính:**

- `get(key)` đọc bản local nếu có; khi miss, loader chạy và Caffeine phối hợp load cho cùng key trong **một cache instance**. Nếu loader không trả value hợp lệ hoặc lỗi, cần xác định rõ cách xử lý, không cache lỗi ngầm.
- `warm(hotKeys)` đơn giản chủ động gọi cùng đường đọc. Vì thế không cần tạo hai đường logic trả kết quả khác nhau.
- `maximumSize` và TTL là ranh giới dung lượng/độ mới; những key đã preload vẫn có thể bị evict hoặc expire.
- Đoạn `warm` đang **tuần tự** để minh họa; nếu danh sách dài, hãy chạy trong một job có max keys, max duration, concurrency limit, timeout, retry/backoff và báo cáo từng key. Không gọi trực tiếp danh sách không giới hạn trên request thread.
- Nếu `loader` tải từ Redis rồi mới DB, Caffeine là L1 của hệ hai tầng; nếu loader đọc thẳng DB, nó là cache local một tầng.

**Lưu ý kỹ thuật:** Caffeine `LoadingCache.get` không thay thế thiết kế đồng bộ giữa nhiều JVM. Khi có nhiều ứng dụng, mỗi instance có `LoadingCache` riêng.

### Refresh-ahead trong Caffeine khác preload theo lịch

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .build(key -> loader.loadSnapshot(key));
~~~

`refreshAfterWrite` làm entry **đủ điều kiện** refresh sau hai phút; nó **không tự tạo một tác vụ định kỳ làm mới mọi key**. Khi một key đủ điều kiện được truy cập, Caffeine có thể bắt đầu refresh bất đồng bộ và tiếp tục trả bản cũ trong lúc refresh. Hành vi này chỉ phù hợp khi cho phép dùng bản cũ trong khoảng refresh và đã thiết kế timeout/failure handling. Entry ít được truy cập vẫn có thể hết hạn; preload định kỳ là một chính sách khác.

Nếu nghiệp vụ không cho phép stale, không mặc nhiên bật refresh-ahead rồi coi đó là phương án bảo đảm độ mới. Có thể cần version check hoặc đọc nguồn chân lý tại điểm ra quyết định.

## 11. Với Spring Cache: warmup phải đi qua cùng đường cache thật

Một phương thức có `@Cacheable` thường chỉ nạp khi method được gọi và key miss:

~~~java
@Service
class CatalogQueryService {
    private final CatalogRepository repository;

    CatalogQueryService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSnapshots",
        key = "'v3:tenant:' + #p0 + ':product:' + #p1",
        sync = true
    )
    public ProductSnapshot find(String tenantId, String productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

Giả sử `@EnableCaching` và một `CacheManager` (Caffeine hoặc Redis) đã được cấu hình. `sync = true` yêu cầu framework/provider phối hợp các lần nạp đồng thời cho cùng key nếu provider hỗ trợ; **không phải một distributed lock chung cho mọi JVM**.

Một warmup component riêng có thể gọi method **qua Spring proxy**:

~~~java
@Component
class CatalogWarmup {
    private final CatalogQueryService query;

    CatalogWarmup(CatalogQueryService query) {
        this.query = query;
    }

    void warmSelected(List<ProductKey> keys) {
        for (ProductKey key : keys) {
            query.find(key.tenantId(), key.productId());
        }
    }
}
~~~

Trong ví dụ, `warmSelected` được gọi bởi một scheduler/coordinator đã **giới hạn số key và tốc độ**; nó không phải một startup hook tự chạy. Nếu `CatalogQueryService` tự gọi `this.find(...)` trong nội bộ cùng bean, lời gọi thường bỏ qua Spring proxy và không thực hiện interception của `@Cacheable` như kỳ vọng.

Với Redis provider, warmup từ một instance có thể giúp các instance khác dùng chung snapshot. Với Caffeine provider, lời gọi chỉ làm nóng cache của process đang chạy. Nếu muốn phối hợp Caffeine + Redis, cần thiết kế/hỗ trợ rõ luồng hai tầng, vì cấu hình hai `CacheManager` cạnh nhau không tự tạo L1/L2.

**Không preload bằng cách gọi ngẫu nhiên endpoint HTTP production từ một script ngoài** nếu không biết việc rate limit, authorization, side effect và circuit breaker. Chọn đường warmup có hợp đồng, metrics và giới hạn tải; mã hóa cache key đúng với query thực tế.

## 12. Redis: preload shared cache và tránh dữ liệu “nóng nhưng sai”

Ví dụ thao tác Redis cho một key:

~~~redis
SET catalog:v3:tenant:42:product:123 "{...serialized snapshot...}" EX 120
GET catalog:v3:tenant:42:product:123
TTL catalog:v3:tenant:42:product:123
~~~

`EX 120` cấp TTL 120 giây. Trong ứng dụng thật, dùng serializer đã định nghĩa và payload snapshot hợp lệ; ví dụ trên chỉ cho thấy vòng đời key. Redis không tự biết key nào sắp được truy cập; một tác vụ hoặc ứng dụng phải quyết định **đọc những key nào từ nguồn để điền Redis**.

Khi warm Redis:

1. Xác định key theo cùng quy tắc chuẩn hóa với đường đọc: tenant, locale, segment, schema/logic version và các biến thể ảnh hưởng dữ liệu.
2. Kiểm tra đã có entry hợp lệ hay chưa. Không đọc DB lại vô điều kiện khi Redis đã giữ bản đủ mới.
3. Dùng TTL và các metadata revision/updatedAt phù hợp; tránh publish snapshot đang đọc giữa lúc transaction chưa commit.
4. Giới hạn số key, số lần `GET`/`SET`, bytes/giây, lượng request DB và thời gian mỗi batch.
5. Khi rollout logic mới, cân nhắc namespace version mới; key cũ vẫn cần TTL/cleanup và đủ RAM trong giai đoạn chuyển đổi.
6. Theo dõi hit ratio, expiration, eviction, memory và lượng truy vấn nguồn phát sinh **do warmup** tách khỏi truy vấn do request.

Không dùng `SET` đè vô điều kiện sau một công việc nạp chậm nếu đồng thời có thể có bản mới hơn. Nếu bản ghi có revision hoặc updatedAt đáng tin cậy, có thể xác minh version trước khi publish; khi yêu cầu chặt hơn cần thao tác so sánh/cập nhật nguyên tử hoặc cơ chế phối hợp phù hợp.

### Thứ tự L1/L2 và TTL

Giả sử L1 Caffeine TTL 20 giây, L2 Redis TTL 120 giây. Nếu một instance nạp L1 từ Redis ngay trước lúc Redis hết hạn, bản L1 vừa tạo có thể tiếp tục sống sau khi L2 expire. Bởi vậy **TTL 20 giây của L1 không tự bảo đảm dữ liệu cũ tối đa 20 giây tính từ lúc nguồn được cập nhật**. Tránh cấp lại một TTL đầy đủ cho dữ liệu đã cũ nếu ứng dụng yêu cầu absolute freshness bound; có thể mang theo thời điểm hết hạn tuyệt đối hoặc revision và kiểm tra khi tái sử dụng.

## 13. Cân nhắc độ mới, tính đúng đắn và các đường cập nhật

Lazy load hay preload đều đọc một bản **snapshot** tại thời điểm nhất định. Việc cache được làm nóng không có nghĩa dữ liệu luôn mới. Trong trường hợp nguồn thay đổi thường xuyên, preload thậm chí làm entry **cũ sớm hơn** so với một lazy miss xảy ra ngay khi người dùng đến.

| Đặc tính dữ liệu | Chính sách nạp gợi ý | Điều kiện tính đúng đắn |
| --- | --- | --- |
| Asset tĩnh có content hash | Browser/CDN có thể nạp theo request, preload asset quan trọng khi cần | URL thay đổi khi nội dung thay đổi; cache key đúng |
| Bảng mã nhỏ, ít đổi | Preload một lần theo version; lazy fallback | Event/phiên bản khi cấu hình mới được publish |
| Catalog sản phẩm đọc nhiều | Warm top-N + lazy phần đuôi | TTL, invalidation, tenant/locale, revision |
| Dữ liệu cá nhân ít truy cập | Lazy với key cách ly; hoặc không cache | Quyền truy cập, privacy, tránh shared-cache response |
| Tồn kho hiển thị | Lazy/refresh có TTL ngắn khi nghiệp vụ cho phép | Quyết định trừ tồn phải xác minh nguồn chân lý |
| Số dư hoặc hạn mức giao dịch | Cân nhắc bỏ cache tại điểm quyết định | Transaction, consistency và cơ chế kiểm tra hiện thời |

### Khi database thay đổi trong lúc warmup

Một race có thể xảy ra:

1. Job warmup đọc sản phẩm ở revision 10 từ database.
2. Giao dịch khác commit revision 11; hệ thống evict key.
3. Job warmup chậm hoàn tất và đưa revision 10 vào Redis **sau lần evict**.

Kết quả: key lại tồn tại với snapshot cũ dù invalidation vừa xảy ra. Cách xử lý tùy yêu cầu gồm dùng revision để so sánh ở thời điểm publish, versioned key, event sau commit với outbox, hoặc giới hạn stale và TTL ngắn. **Evict sau commit một mình không loại bỏ mọi race.**

Tránh preload dữ liệu chưa commit. Khi nạp từ ORM, ánh xạ sang immutable DTO, tránh giữ entity/proxy đang được quản lý trong Caffeine. Nếu snapshot gồm nhiều trường phải nhất quán, cần cơ chế đọc ở nguồn tạo được snapshot hợp lệ.

### Preload và cache stampede

Warmup làm giảm một số cold miss **nếu** các key được warm thành công trước traffic. Nhưng hot key vẫn có thể miss lại vì TTL, eviction, cache outage hoặc namespace version mới. Cần một kế hoạch độc lập cho stampede:

- Single-flight/coalescing theo key trong cùng instance, phối hợp phân tán khi cần.
- TTL jitter để tránh nhiều key hết hạn cùng lúc; không làm biến thiên TTL một cách không kiểm soát khi freshness là ràng buộc chặt.
- Bounded concurrency, timeouts, bulkhead/circuit breaker và fallback phù hợp.
- Chỉ dùng *stale-while-revalidate* khi có hợp đồng chấp nhận stale.
- Negative caching có thời hạn ngắn cho kết quả “không tồn tại” được xác nhận, không đánh đồng với lỗi tạm thời.

## 14. Đo đúng hiệu quả: phân biệt cold, warm và chi phí warmup

Không chỉ đo hit ratio tổng. Một giải pháp preload có thể đạt 99% hit lúc demo nhưng tiêu tốn quá nhiều tài nguyên lúc deploy, hoặc không còn hiệu quả ở giờ cao điểm.

| Chỉ số | Cần đo thế nào? | Ý nghĩa |
| --- | --- | --- |
| **Cold-hit / warm-hit latency** (p50/p95/p99) | Phân tách request ngay sau deploy, key chưa nạp, key đã nạp | Preload có thật sự loại bỏ miss ảnh hưởng người dùng? |
| **Hit ratio theo L1/L2 và endpoint** | Tách Caffeine hit, Redis hit, DB miss | Biết lợi ích thuộc tầng nào; không cộng hit ratio sai cách |
| **DB QPS, CPU, read I/O** | Phân biệt request-driven và warmup-driven | Tìm việc dồn tải nguồn vào thời điểm warmup |
| **Preload coverage** | Số key dự đoán nóng đã warm xong / số key cần warm | Đánh giá mức hoàn thành trước sự kiện |
| **Wasted warmup rate** | Key đã warm nhưng không hit trước khi expire/evict | Tín hiệu danh sách dự đoán hoặc TTL không phù hợp |
| **Warmup duration và failure rate** | Mỗi batch, mỗi instance, mỗi nguồn | Tránh chậm deploy, không dồn retry vô hạn |
| **Key count, bytes, eviction, heap/GC** | L1 và Redis riêng | Preload có chiếm hết bộ nhớ làm key đang dùng bị đẩy ra? |
| **Stale serve / revision mismatch** | So sánh mẫu với nguồn hoặc metadata version khi thích hợp | Hit không đồng nghĩa đúng và mới |
| **Error/timeout/fallback** | Khi Redis/DB lỗi, khi có nhiều request cùng miss | Cache warming có khiến hệ thống khó phục hồi? |

### Thử nghiệm A/B hoặc canary

Một cách đánh giá:

1. Chọn một endpoint và xác định tập key; đo baseline với **lazy loading** trong nhiều chu kỳ traffic.
2. Bật **preload top-N** có giới hạn cho một số instance/canary hoặc một khoảng kiểm thử tương đương.
3. Ghi lại latency của **request đầu tiên với từng key**, p95/p99 toàn bộ, tổng QPS DB và số truy vấn do warmup.
4. Đo key đã nạp mà không ai truy cập, eviction sau warmup và time-to-ready.
5. Thử cache lạnh, đồng loạt triển khai nhiều instance, Redis tạm thời lỗi, nguồn không truy cập được, cập nhật dữ liệu giữa chừng.
6. Chỉ tăng top-N hoặc tần suất warmup khi lợi ích latency rõ ràng mà vẫn giữ budget nguồn, bộ nhớ và freshness.

Nếu thêm preloading mà p99 không cải thiện, đừng vội tăng thêm key. Kiểm tra liệu p99 đang đến từ downstream khác, request cá nhân hóa không thể dùng chung cache, hoặc chính CPU/GC/network Redis gây chậm.

## 15. Ba tình huống thiết kế hoàn chỉnh

### Tình huống A: tra cứu danh mục ít biến động

Ứng dụng có một bảng cấu hình khoảng 80 entry, mọi request xử lý đơn hàng đều cần đọc ít nhất vài entry.

**Phương án:** nạp toàn bộ **snapshot bất biến, có version** trước khi phục vụ traffic nếu đây là dependency bắt buộc. Caffeine có thể đủ nếu mỗi instance cần bảng nhỏ; Redis không bắt buộc chỉ vì dữ liệu là cache. Nếu cấu hình thay đổi, publish version mới và thay thế toàn bộ snapshot ở ranh giới nhất quán phù hợp. Giới hạn startup/rollback rõ ràng.

**Vì sao:** working set nhỏ, rất dễ dự báo, đa số entry sẽ được dùng, nạp trước tránh request đầu đắt. Nếu nguồn không truy cập được, quy định chính xác có được chạy với snapshot đã xác minh trước đó hay không.

### Tình huống B: catalog 1 triệu sản phẩm, 500 sản phẩm cực nóng

**Phương án:** một job warm Redis với top 500 key công khai theo tenant/locale phổ biến, giới hạn tốc độ đọc DB; các pod lazy load Caffeine từ Redis, tất cả key khác lazy load. Đo warmup hit coverage, wasted warmup và eviction; thêm invalidation sau cập nhật catalog.

**Vì sao:** preload 1 triệu key tốn bộ nhớ và làm tắc nguồn. Warm top 500 đẩy chi phí của những cold miss có khả năng cao ra khỏi đường người dùng.

### Tình huống C: API tìm kiếm tùy biến theo hàng chục bộ lọc

**Phương án:** dùng lazy loading hoặc bỏ cache những truy vấn có cardinality rất cao; chuẩn hóa key và chỉ cache truy vấn thực sự lặp lại. Nếu dashboard có một số bộ lọc mặc định ổn định và là truy vấn nóng, có thể warm riêng những bộ lọc đó.

**Vì sao:** không thể dự báo mọi tổ hợp query; nạp toàn bộ sẽ lãng phí. Với query chứa quyền hoặc dữ liệu cá nhân, phải phân vùng cache đúng hoặc không dùng cache chia sẻ.

## 16. Bài thực hành: chọn chiến lược nạp cho một hệ thống thương mại

Giả sử dịch vụ Spring Boot có:

- **Caffeine L1** trong mỗi API instance: `maximumSize=20_000`, TTL dự kiến 30 giây.
- **Redis L2** dùng chung: TTL dự kiến 180 giây.
- **Database** là nguồn chân lý; truy vấn chi tiết sản phẩm mất khoảng 60–120 ms.
- 12 instance API; tổng 100.000 sản phẩm, trong đó khoảng 250 sản phẩm tạo 70% lượt xem trong khung giờ 12:00–13:00.
- Mỗi ngày có một lần deploy gần giờ cao điểm, một số sản phẩm thay đổi giá ngay trước 12:00.

**Nhiệm vụ:**

1. Phân loại các key thành **hot set**, **long tail** và **key cần tính nhất quán mạnh**. Xác định nhóm nào nạp lười, nhóm nào nạp trước và nhóm nào không dùng cache ở điểm quyết định.
2. Vẽ luồng request L1 → L2 → DB; đánh dấu ai chịu miss, ai tạo snapshot, điểm đặt TTL và invalidation.
3. Thiết kế một warmup job nạp top 250 vào Redis trước giờ cao điểm, với **max keys, QPS, concurrency, timeout và retry budget** có thể cấu hình.
4. Cho phép mỗi API instance dùng lazy load từ Redis để tránh 12 instance đọc DB trùng. Chỉ nạp trước L1 nếu đo được nhu cầu thực tế và có giới hạn tải.
5. Xử lý trường hợp sản phẩm được cập nhật trong lúc warmup: dùng revision, versioned key hoặc kiểm tra version để giá cũ không ghi đè bản mới.
6. Đề xuất cách tránh stampede nếu Redis xóa 250 key đúng 12:00.
7. So sánh p95/p99 và QPS DB trước/sau, gồm cả chi phí warmup, wasted keys, bộ nhớ, eviction và độ mới sau cập nhật.

### Gợi ý kiểm tra thiết kế

Giả sử Redis đã warm đủ 250 key nhưng sau deploy mỗi Caffeine vẫn lạnh: **lần đầu ở mỗi instance vẫn miss L1** nhưng có thể hit L2, vì vậy giảm độ trễ về DB không đồng nghĩa loại bỏ mọi độ trễ mạng. Nếu tất cả 12 instance warm L1 cùng lúc, Redis có thể nhận một đợt GET lớn; cần kiểm tra mức tải phù hợp.

Nếu một sản phẩm được cập nhật giá trong database sau khi Redis được warm nhưng trước lúc 12:00, cần **invalidation/versioning**. Chỉ nói “đã preload xong” không chứng minh dữ liệu đủ mới.

### Câu hỏi tự kiểm tra

1. Vì sao lazy loading thường phù hợp hơn khi không gian key rất lớn nhưng phần lớn key chỉ được hỏi một lần?
2. Vì sao preload toàn bộ key đôi khi làm **giảm** hit ratio thay vì tăng?
3. `refreshAfterWrite` của Caffeine có tự chạy định kỳ để làm mới mọi key ngay cả khi không ai đọc không?
4. Warm Redis từ một pod có đồng thời warm Caffeine của mọi pod không? Spring Cache có tự tạo cache hai tầng không?
5. Warmup trước khi database commit có thể gây lỗi gì? TTL có loại bỏ hoàn toàn race giữa warmup và invalidation không?
6. Những metric nào cho biết preload top 200 đáng giữ hơn preload top 2.000?

**Tiêu chí hoàn thành:** bạn có thể giải thích **khi nào ai chịu chi phí nạp**, lựa chọn tập key warmup với giới hạn tải và bộ nhớ rõ ràng, thiết kế fallback và invalidation an toàn, rồi kiểm chứng bằng latency phân vị, QPS nguồn, hit ratio từng tầng, tỷ lệ warmup thừa và độ mới dữ liệu. Đó là nền tảng để dùng **Caffeine, Redis và Spring Cache** hiệu quả trong module **DATA_CACHING**.
