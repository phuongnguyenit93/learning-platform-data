# Thiết kế tầng cache gần ứng dụng (near cache)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **near cache** là gì, khác gì với Redis cache dùng chung, CDN và bộ nhớ trong request.
- Thiết kế đường đọc **Caffeine L1 → Redis L2 → nguồn chuẩn**, làm rõ cách nạp, hết hạn, loại bỏ và vô hiệu hóa bản sao.
- Tính được lợi ích giảm độ trễ/truy cập Redis và chi phí bộ nhớ khi **mỗi instance ứng dụng giữ một tập key riêng**.
- Chọn dữ liệu phù hợp cho near cache; thiết kế cache key theo tenant, locale, quyền và các tham số ảnh hưởng kết quả.
- Phân tích giới hạn nhất quán do **L1 còn bản cũ**, **thông báo invalidation bị mất**, **race read-fill**, **replica lag** và **TTL được gia hạn sai**.
- Áp dụng Caffeine, Redis và Spring Cache đúng trách nhiệm từng tầng; biết khi nào cần service orchestration hoặc custom two-level cache.
- Xây dựng kịch bản kiểm thử, chỉ số vận hành và kế hoạch triển khai/khôi phục near cache mà không gây cache stampede.

## 1. Near cache là gì và vì sao cần thêm nó?

Trong module **DATA_CACHING**, mục tiêu dùng cache là giảm độ trễ và tải lên nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Một cache Redis dùng chung đã giúp giảm số lần truy vấn database, nhưng request API vẫn phải đi qua mạng để `GET` Redis, giải mã dữ liệu và nhận kết quả.

**Near cache** là một tầng bản sao nằm **rất gần nơi tiêu thụ dữ liệu**, thường là bộ nhớ trong chính process ứng dụng Java. Với ứng dụng dùng Spring, một cấu hình phổ biến là:

```text
                        +----------------------------+
                        |      API instance A        |
Client A --->           |  Caffeine L1 (near cache)  |
                        +-------------+--------------+
                                      |
                                      | L1 miss
                                      v
                         +------------+-----------+
                         | Redis L2 dùng chung    |
                         +------------+-----------+
                                      |
                                      | L2 miss
                                      v
                         +------------+-----------+
                         | DB / service nguồn chuẩn|
                         +------------------------+

                        +----------------------------+
                        |      API instance B        |
Client B --->           |  Caffeine L1 riêng của B   |
                        +-------------+--------------+
                                      |
                                      +----> Redis L2 chung
```

Lợi ích cơ bản là: **một hit ở L1 không cần gọi Redis qua mạng**. Nếu nhiều request trên cùng instance thường đọc lặp lại các key nhỏ, mức giảm số thao tác Redis có thể rất lớn.

Đổi lại, mỗi instance có một bản sao riêng. Redis đã có version mới **không có nghĩa Caffeine L1 của mọi instance cũng mới**. Near cache vì vậy là một lựa chọn cân bằng **độ trễ, tải Redis, dung lượng RAM và tính nhất quán**, không phải tối ưu miễn phí.

### Những tên gọi cần phân biệt

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| Near cache / L1 | RAM của ứng dụng, sát logic request | Hit rất nhanh; thường riêng theo process |
| Shared cache / L2 | Redis hoặc cache server dùng chung | Chia sẻ bản sao giữa nhiều instance |
| Source of truth | Database hoặc service sở hữu dữ liệu chuẩn | Quyết định dữ liệu nào đã commit, version và quyền |
| CDN / edge cache | Hạ tầng gần người dùng qua mạng phân phối | Cache HTTP/nội dung tĩnh; chính sách khác near cache trong process |
| Request-scoped memoization | Bộ nhớ chỉ sống trong một request/operation | Tránh tính lặp ngắn hạn; không dùng chung giữa request |

Near cache **không nhất thiết phải dùng Caffeine**, nhưng Caffeine phù hợp cho Java vì có eviction, expiration, thống kê và API thread-safe. Redis cũng không phải L2 duy nhất; quan trọng là hiểu **mỗi tầng có bản sao, giới hạn và mô hình lỗi riêng**.

## 2. Ba đường đọc phải mô tả rõ

Giả sử ứng dụng đọc thông tin mô tả sản phẩm `productId=42`:

```mermaid
flowchart TD
    R[API GET product 42] --> A[Kiểm tra quyền và tạo cache key chuẩn]
    A --> B{Caffeine L1 có entry hợp lệ?}
    B -->|Có| X[Trả ngay từ RAM ứng dụng]
    B -->|Không| C{Redis L2 có entry hợp lệ?}
    C -->|Có| D[Đưa bản hợp lệ vào L1 theo policy]
    D --> Y[Trả value]
    C -->|Không| E[Đọc nguồn chuẩn có giới hạn đồng thời]
    E --> F{Value hợp lệ và được phép cache?}
    F -->|Có| G[Ghi Redis L2 và Caffeine L1 có kiểm soát]
    F -->|Không| H[Trả theo hợp đồng, không cache sai]
    G --> Y
```

### Đường 1: L1 hit

1. Service xác thực/kiểm tra quyền theo chính sách.
2. Tạo cache key theo đúng ngữ cảnh dữ liệu.
3. Đọc `Caffeine.getIfPresent` hoặc `Cache.get`.
4. Kiểm tra hạn hiệu lực và phiên bản tối thiểu nếu nghiệp vụ yêu cầu.
5. Trả từ bộ nhớ, **không gọi Redis và database**.

Đường này giảm độ trễ nhưng cũng là nơi **dễ giấu một bản cũ**: nếu A đang có giá v12 trong RAM và Redis đã thành v13, A vẫn có thể trả v12 cho tới lúc L1 được invalidate, expire hoặc phát hiện version không đạt.

### Đường 2: L1 miss, L2 hit

1. Không tìm thấy bản hợp lệ tại L1.
2. Tra Redis L2.
3. Nếu L2 hợp lệ, trả kết quả và thường **nạp lại vào L1**.
4. Phải giữ **thời hạn hiệu lực của dữ liệu gốc**, không coi lần sao chép Redis → Caffeine là một lần đọc nguồn chuẩn thành công.

Đường này giảm tải database nhưng vẫn tốn network RTT và serialization/deserialization từ Redis.

### Đường 3: L1 miss, L2 miss

1. Tải từ database/service nguồn theo hợp đồng.
2. Kiểm tra kết quả có được phép cache, kích thước, version, tenant và hard deadline.
3. Ghi L2/L1 theo chính sách phù hợp.
4. Trả dữ liệu cho caller ngay cả khi **cache write tùy chọn** thất bại, nếu hợp đồng API cho phép.

Đây là đường tốn chi phí nhất; nếu nhiều request cùng miss, phải có **single-flight, giới hạn concurrency và backpressure** để không dồn tải vào nguồn.

## 3. Lợi ích: giảm Redis QPS, không nhất thiết giảm database miss

Giả sử hệ thống nhận **20.000 request đọc/giây**. Sau khi triển khai near cache:

- **80%** request hit L1.
- Trong **20% L1 miss**, **90%** hit L2.
- **10% của phần L1 miss** tiếp tục đến nguồn.

Nếu mỗi request cần một key:

\[
\begin{aligned}
\text{Redis QPS} &\approx 20\,000 \times (1-0.80)=4\,000\\
\text{Source QPS} &\approx 20\,000 \times (1-0.80)\times(1-0.90)=400
\end{aligned}
\]

Không dùng near cache, với cùng tỷ lệ miss có điều kiện phù hợp, Redis có thể phải nhận gần **20.000 GET/giây** thay vì 4.000. Số truy vấn nguồn **không nhất thiết giảm** nếu L2 vẫn có hiệu quả tương tự. Lợi ích chính của near cache thường là **giảm RTT tới Redis, giảm Redis CPU/network và giảm độ trễ đường đọc nóng**.

### Ước lượng độ trễ trung bình, không nhầm với p99

Giả sử tổng chi phí theo từng đường là:

| Đường | Tỷ lệ tổng request | Thời gian minh họa |
| --- | ---: | ---: |
| L1 hit | 80% | 0,2 ms |
| L1 miss → L2 hit | 18% | 2 ms |
| L1 + L2 miss → nguồn | 2% | 45 ms |

\[
E[T] \approx 0.80\times0.2 + 0.18\times2 + 0.02\times45
= 1.42\ \text{ms}
\]

Đây chỉ là **trung bình trọng số minh họa**, không phải đo thực tế hoặc p99. p99 có thể nằm ở đường nguồn 45 ms hoặc cao hơn, dù trung bình thấp. Cần đo riêng **L1 hit latency, Redis RTT, source latency, p95/p99 end-to-end** và overhead GC trước khi kết luận.

## 4. Dữ liệu nào phù hợp với near cache?

Near cache có ích nhất khi **một process đọc lặp cùng key**, value nhỏ, được phép lưu trong RAM và mức stale được kiểm soát.

| Dữ liệu | Nên cân nhắc L1? | Điều kiện |
| --- | --- | --- |
| Danh mục hoặc mô tả sản phẩm phổ biến | Có | TTL, invalidation, tenant/locale đúng |
| Cấu hình ít đổi | Có | Thay đổi cấu hình phải có cơ chế phát hiện; tránh giữ policy cũ |
| Tỷ giá/giá hiển thị tham khảo | Có điều kiện | Có hạn độ mới; giá chốt giao dịch được xác minh tại nguồn |
| Feature flags không nhạy cảm | Có điều kiện | Phân biệt tác động của rollout/kill switch, chấp nhận trễ hay không |
| Kết quả tìm kiếm nhiều filter ngẫu nhiên | Thường không nhận tất cả | Cardinality cao; admission và giới hạn size |
| Bộ đếm thay đổi từng mili giây | Ít phù hợp | L1 nhiều process dễ lệch; cân nhắc yêu cầu độ mới |
| Quyền vừa bị thu hồi | Không dùng L1 cũ làm chứng cứ quyền | Kiểm tra tại hệ thống có thẩm quyền theo hợp đồng bảo mật |
| Số dư/khả năng giữ kho ở bước ghi | Không quyết định bằng L1 | Transaction/conditional update tại nguồn |
| Dữ liệu bí mật hoặc phụ thuộc từng user | Chỉ khi policy cho phép và cách ly rõ | Không dùng key chung làm lộ thông tin giữa người dùng/tenant |

Hai câu hỏi đầu tiên nên là **“Dữ liệu có được phép cache?”** và **“Nếu bản tại L1 chậm cập nhật hơn L2, hậu quả là gì?”**. Nếu không có câu trả lời rõ, không nên thêm L1 chỉ vì nó nhanh hơn Redis.

## 5. Thiết kế cache key trước khi tối ưu tầng lưu trữ

Một key L1/L2 phải đủ để phân biệt mọi yếu tố làm kết quả khác nhau. Ví dụ:

```text
productDetail:v3:t=tenant-9:locale=vi:currency=VND:id=42
```

Các thành phần có thể cần:

- **Namespace và schema version**: `productDetail:v3` giúp tránh giải mã nhầm khi đổi định dạng key/value.
- **Tenant**: dữ liệu của tenant A không được trở thành bản sao dùng cho tenant B.
- **Locale, currency, region, market**: nếu chúng ảnh hưởng nội dung/giá.
- **Role/permission scope**: khi result phụ thuộc quyền; tốt hơn là tránh cache dữ liệu tùy user không cần thiết, hoặc tách đúng scope.
- **ID và query chuẩn hóa**: canonicalize filter/sort/page nếu cùng truy vấn có nhiều cách viết.
- **Generation** khi dùng namespace versioning để vô hiệu hóa cả nhóm.

Để giảm lộ dữ liệu, **không ghi raw access token, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào key**. Key phải được mã hóa/chuẩn hóa để tránh nhập nhằng, chẳng hạn hai trường tùy ý cùng chứa dấu `:`. Có thể dùng định dạng có độ dài trường rõ ràng hoặc hash của chuỗi canonical, nhưng hash không thay thế việc đưa **đủ các tham số có ý nghĩa** vào đầu vào.

### Key L1 và L2 có bắt buộc giống chuỗi không?

Không. L1 có thể dùng `record ProductKey(tenantId,id,locale)`, L2 dùng chuỗi Redis. Điều bắt buộc là **hai biểu diễn tương ứng một-một với cùng đối tượng nghiệp vụ**, không trộn tenant/currency và dùng cùng quy tắc schema. Nếu L1 quên locale nhưng L2 có locale, L1 có thể trả nhầm bản dù Redis hoàn toàn đúng.

## 6. TTL L1 và TTL L2: không được nhân đôi tuổi dữ liệu

Ví dụ cấu hình khởi đầu:

- Caffeine L1: expire-after-write **20 giây**.
- Redis L2: TTL vật lý **120 giây**.
- Nguồn chuẩn là Catalog database.

Chỉ nhìn 20 giây và 120 giây có thể nghĩ một value sẽ không quá 120 giây tuổi. Nhưng tình huống sau phủ nhận suy luận đó:

| Thời điểm | Diễn biến |
| --- | --- |
| 10:00:00 | Nạp source v7 vào L2, đặt TTL 120 giây; nạp vào L1 |
| 10:01:59 | L1 đã hết 20 giây; request đọc Redis L2 vẫn có v7 |
| 10:01:59 | Application lại put v7 vào L1 và **bắt đầu TTL L1 20 giây mới** |
| 10:02:10 | Redis L2 đã hết TTL, nhưng L1 có thể vẫn trả v7 |

Nếu hợp đồng yêu cầu bản v7 **không được phục vụ sau 10:02:00**, cấu hình TTL hai tầng như trên **không đủ**. Đọc từ L2 không phải là tải lại từ source of truth; không nên gán lại tuổi nguồn của bản sao.

### Giải pháp: deadline nguồn gắn cùng value

Lưu metadata trong cả hai tầng:

```text
CachedEnvelope<ProductView>:
    value
    sourceVersion
    sourceLoadedAt
    hardExpiresAt
    businessValidUntil (nếu có)
    generation (nếu có)
```

Khi trả dữ liệu ở bất kỳ tầng nào, kiểm tra:

```text
validAtRead = now < hardExpiresAt
           AND now < businessValidUntil (nếu có)
           AND notKnownInvalidated
           AND sourceVersion >= requiredVersion (nếu có)
```

Redis TTL có thể được đặt không vượt **thời gian còn lại đến hard deadline**, L1 vẫn có expire policy riêng để hạn chế RAM. Nếu L1 vừa nạp value từ Redis lúc 10:01:59, đường đọc L1 ở 10:02:10 **phải thấy hard deadline 10:02:00 và từ chối**.

**Lưu ý:** `sourceLoadedAt` chỉ là thời điểm ứng dụng **nhận được snapshot từ nguồn**, không chứng minh snapshot đó đã bắt kịp tất cả commit. Nếu loader đọc replica chậm, lần tải “thành công” vẫn có thể chứa version cũ. Với yêu cầu độ mới chặt, cần sourceVersion, replica checkpoint hoặc đọc nguồn có thẩm quyền.

### Soft TTL và refresh tại L1

L1 có thể dùng refresh sớm để giảm miss, nhưng phải xác định **refresh từ đâu**:

- Refresh L1 từ Redis L2: có thể giảm local miss, nhưng nếu Redis còn bản cũ, nó **không làm dữ liệu theo kịp database**.
- Refresh L2 từ database: có thể cải thiện độ mới chung, nhưng phải kiểm soát stampede và version.
- Refresh trực tiếp L1 từ database: tăng tải nguồn khi mỗi instance tự làm mới, có thể triệt tiêu lợi ích L2.

Không gọi chung ba trường hợp là “refresh thành công” mà không cho biết **nguồn đã được kiểm tra ở tầng nào**.

## 7. Cấu hình dung lượng Caffeine theo working set thực tế

Near cache tiêu thụ **RAM của ứng dụng**, không phải RAM Redis. Nếu có 8 API instance, mỗi instance giữ **40.000 entry** trung bình 3 KiB (ước lượng gồm value + key + overhead):

\[
\text{RAM mỗi instance}
\approx 40\,000\times3\ \text{KiB}
=120\,000\ \text{KiB}
\approx117.2\ \text{MiB}
\]

Tổng gần **938 MiB** cho 8 instance chỉ theo giả định trên, **chưa tính** JVM heap khác, GC headroom, direct buffer và các overhead thực tế. Nếu có thêm autoscaling lên 20 instance, tổng bản sao local tăng, dù lượng dữ liệu nghiệp vụ duy nhất không thay đổi.

### Giới hạn số entry hoặc trọng số

```java
Cache<ProductKey, CachedProduct> near = Caffeine.newBuilder()
    .maximumSize(40_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

`maximumSize` giới hạn **số entry**, không phải byte. Nếu value chênh lệch lớn, cân nhắc `maximumWeight` với `weigher` ước lượng kích thước:

```java
Cache<ProductKey, byte[]> nearSerialized = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, byte[] value) ->
        Math.toIntExact(Math.min((long) Integer.MAX_VALUE,
                                 96L + value.length)))
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

**Giới hạn của ví dụ:** trọng số là số ước lượng, không phải số byte heap chính xác; 96 byte overhead là giả định cần đo lại. Không chỉnh sửa mảng byte đã lưu tại chỗ: trọng số không được tự tính lại khi value thay đổi. Không cấu hình `maximumSize` và `maximumWeight` cùng lúc trên một cache.

### Admission giúp tránh ô nhiễm L1

Near cache nên ưu tiên **key được đọc nhiều trên cùng instance**, không chỉ key phổ biến toàn hệ thống. Các trường hợp nên bỏ qua hoặc hạn chế:

- Export/batch job quét hàng trăm nghìn key một lần.
- Truy vấn tự do với filter và page hầu như không lặp.
- Value lớn chiếm quá nhiều heap so với lợi ích.
- Negative cache cho ID ngẫu nhiên có cardinality không giới hạn.
- Tenant gây noisy neighbor, chiếm quá nhiều L1 của instance.

Caffeine có cơ chế eviction/admission nhận thức tần suất cho cache giới hạn dung lượng, nhưng **không tự biết một response thuộc job export hoặc dữ liệu có quyền đặc biệt**. Lớp ứng dụng vẫn có thể quyết định không nạp L1 dù đọc được value từ L2.

## 8. Invalidation: thay đổi nguồn không tự xóa mọi near cache

Giả sử Product API chạy A, B, C và dùng Redis chung:

```text
Trước cập nhật:
  Database v7
  Redis L2 v7
  Caffeine A v7 | Caffeine B v7 | Caffeine C v7

Writer trên A: DB COMMIT v8
  -> xóa Redis L2
  -> xóa Caffeine A

Sau cập nhật nếu không có fan-out:
  Database v8
  Redis L2 = MISS
  Caffeine A = MISS
  Caffeine B = v7  <-- vẫn có thể trả giá trị cũ
  Caffeine C = v7  <-- vẫn có thể trả giá trị cũ
```

**Xóa Redis L2 không đủ để xóa bản sao đang ở RAM của B và C.** Nếu đường đọc ưu tiên L1, các instance đó không hỏi Redis để biết L2 đã mất key.

### Bốn cách quản lý độ mới của L1

| Chiến lược | Cơ chế | Đánh đổi |
| --- | --- | --- |
| **TTL L1 ngắn, không fan-out** | Chấp nhận stale trong ngưỡng và đợi expire | Đơn giản, nhưng không bảo đảm invalidation tức thời; cần tính hạn nguồn |
| **Thông báo invalidation** | Writer/consumer gửi event đến các instance | Cập nhật nhanh hơn nhưng phải xử lý mất event/offline |
| **Version/generation** | Đường đọc kiểm tra mốc phiên bản hoặc con trỏ thế hệ | Giảm đọc nhầm bản cũ nhưng thêm metadata RTT/độ phức tạp |
| **Bypass L1 cho đọc quan trọng** | Những endpoint có bảo đảm mạnh hơn đọc nguồn có thẩm quyền | Hy sinh lợi ích near cache ở đúng thao tác quan trọng |

Có thể kết hợp: **TTL L1 ngắn làm lưới an toàn**, outbox/CDC giữ sự kiện bền, consumer lan truyền invalidation, version check ở đường có yêu cầu mới hơn.

### Không xóa trước khi database commit

Nếu writer xóa L1/L2 **trước** database commit, một reader có thể miss rồi tải lại dữ liệu cũ trước commit; sau đó writer commit mới, khiến bản cũ vẫn nằm cache. Thông thường nên **commit nguồn trước rồi invalidate**.

Tuy nhiên commit → evict vẫn có cửa sổ trễ và race, vì database và Redis/Caffeine **không cùng một transaction**. Với yêu cầu phục hồi khi process chết sau commit, transactional outbox hoặc CDC có thể giữ ý định cập nhật. Callback `AFTER_COMMIT` trong process giúp thời điểm nhưng **không tự bền qua crash**.

## 9. Pub/sub, durable event và giới hạn đồng bộ nhiều instance

Một giải pháp hay được cân nhắc là gửi event:

```json
{
  "eventId": "evt-42",
  "type": "ProductChanged",
  "tenantId": "tenant-9",
  "productId": 42,
  "sourceVersion": 18,
  "schemaVersion": 1
}
```

Consumer tại mỗi instance xóa key L1 có liên quan. Nhưng phải phân biệt **có tín hiệu** với **mọi instance thực sự đã nhận và áp dụng**.

### Pub/sub không lưu bền

Nếu instance B offline lúc event được phát qua kênh pub/sub không bền, B có thể **bỏ lỡ event**. Khi B khởi động lại, cache local thường rỗng; nhưng nếu có cache local được khôi phục, hoặc instance chỉ mất kết nối tới bus trong khi vẫn trả request, nó có thể tiếp tục dùng bản cũ.

Ngoài ra, một subscriber vẫn sống nhưng bị chậm/đứt kết nối cũng có thể mất tín hiệu theo ngữ nghĩa kênh. Không được tuyên bố “pub/sub đảm bảo tất cả L1 luôn đúng”.

### Durable event và đối soát

Khi cần tính tin cậy cao hơn:

1. Writer cập nhật database và ghi **outbox cùng transaction**.
2. Publisher đưa event lên broker/stream có khả năng replay theo cấu hình.
3. Consumer nhận, invalidation các key trong phạm vi nó phụ trách.
4. Có retry/backoff, idempotency, offset/checkpoint và metric backlog.
5. Khi instance mới kết nối hoặc sau sự cố, nó đối soát **version/generation hiện hành** trước khi coi cache local là tin cậy.

Durable delivery cũng không tạo **atomicity giữa commit DB và L1 của mọi instance**. Nó làm việc hội tụ đáng tin hơn, nhưng vẫn có độ trễ và cần trả lời: event ACK xác nhận đã xóa Redis, đã gửi thông báo hay đã xóa từng L1?

### Redis client-side caching và tracking

Một số Redis client/protocol hỗ trợ cơ chế **theo dõi key và gửi invalidation cho cache phía client**. Có thể cân nhắc thay vì tự xây pub/sub cho các key được Redis quan sát. Tuy nhiên phải xác minh client library, chế độ kết nối, khả năng subscribe/invalidation, reconnect và failover của triển khai cụ thể. Một tín hiệu Redis khi **Redis key thay đổi** không tự biết rằng **database đã commit** mà ứng dụng chưa xóa/ghi Redis.

## 10. Race read-fill: bản cũ có thể quay lại sau evict

Một tình huống quan trọng với near cache:

| Thời điểm | Reader R ở B | Writer W ở A |
| --- | --- | --- |
| T1 | L1 miss, L2 miss | — |
| T2 | Đọc database được v7 | — |
| T3 | Bị pause trước khi put | Commit v8 |
| T4 | — | Invalidate Redis và phát event L1 |
| T5 | B nhận event, xóa L1 key | — |
| T6 | R tiếp tục **put v7 vào L1** | — |
| T7 | Request mới ở B hit v7 | — |

Đây là **stale refill race**. Kể cả event invalidation đã đến đúng instance, một reader chậm vẫn có thể đưa bản cũ trở lại **sau khi xử lý event**.

```mermaid
sequenceDiagram
    participant R as Reader B
    participant D as Database
    participant W as Writer A
    participant C as Caffeine L1 B
    participant L as Redis L2
    R->>D: Load product v7
    D-->>R: v7
    Note over R: Pause trước khi ghi cache
    W->>D: COMMIT v8
    W->>L: DEL key
    W->>C: Invalidation event v8
    C-->>W: Key đã xóa
    R->>C: put v7 sau event
    Note over C: Version cũ tái xuất hiện nếu thiếu guard
```

### Vì sao chỉ so với value đang có trong L1 chưa đủ?

Sau khi invalidator xóa key, L1 **trống**. Một phép “nếu cache trống thì put” sẽ cho phép R nạp v7. Ngay cả quy tắc “không ghi version thấp hơn value hiện tại” cũng vô dụng nếu không còn value để so.

Các hướng bảo vệ theo mức yêu cầu:

- **Version floor / tombstone:** giữ mốc `minAcceptableVersion=8` ở nơi có độ bền và thời hạn phù hợp; R chỉ được put version ≥8.
- **Namespace generation:** event thay generation từ g41 → g42; R đã đọc g41 chỉ put dưới key g41, request mới tra g42.
- **CAS với mốc tin cậy:** thao tác so version/generation và ghi phải nguyên tử tại cache nhận ghi, hoặc có điều phối đủ mạnh.
- **Nguồn đọc đủ mới:** nếu R đang đọc replica còn v7 sau khi primary commit v8, phải đợi replica bắt kịp hoặc chọn nguồn khác nếu hợp đồng yêu cầu.
- **Không dùng near cache ở quyết định mạnh:** thao tác thanh toán, quyền truy cập, tồn kho cần nguồn có thẩm quyền khi bảo đảm cache không đáp ứng được.

**Một Redis distributed lock với TTL không tự giải quyết lỗi này:** worker giữ lock cũ có thể bị pause quá lease rồi tiếp tục `SET`/`put`. Fencing/source version cần được kiểm tra **ở nơi ghi**.

## 11. L1/L2 coherence khác đọc không quay lùi theo session

Khi A trả version 18, B vẫn có L1 version 17. Một người dùng gửi request tiếp theo qua B có thể thấy **version giảm**. Nếu ứng dụng hứa **monotonic reads**, chỉ cấu hình TTL ngắn hoặc pub/sub best-effort chưa đủ.

Một thiết kế có thể mang `minimumVersion=18` của resource theo phiên:

```text
readProduct(session S, key K, minVersion=18):
    local = caffeine.get(K)
    if local != null && local.version >= 18 && local.valid:
        return local
    shared = redis.get(K)
    if shared != null && shared.version >= 18 && shared.valid:
        maybeFillNear(shared)
        return shared
    return readSourceAtLeastVersion(K, 18)
```

**Điều kiện cần:** phiên bản phải có thứ tự đáng tin cậy trong đúng phạm vi đối tượng; nếu nguồn replica chưa đạt version yêu cầu, phải chờ có giới hạn, đọc primary hoặc trả lỗi theo hợp đồng. L1 hit version 17 dù chưa hết TTL vẫn không đạt floor=18.

Read-your-writes là hợp đồng riêng: sau khi chính người dùng commit v18, phiên đọc sau phải thấy ít nhất v18. Còn với dữ liệu **không được phép stale trong quyết định nghiệp vụ**, cần kiểm tra tại nguồn có bảo đảm phù hợp. Near cache không tự mang tính linearizable chỉ vì được nạp từ Redis.

## 12. Ví dụ Java/Spring: Caffeine L1 phía trước Redis L2

Một cách dễ kiểm soát đường đọc là dùng **service orchestration tường minh**. Ví dụ sau chủ động:

- Tra Caffeine L1 trước.
- Nếu miss hoặc đã quá `hardExpiresAt`, tra Redis L2.
- Nếu L2 còn hợp lệ, nạp sang L1; nếu không, đọc source.
- Khi tải source thành công, đưa bản có **deadline gốc** vào hai tầng theo khả năng.

### Cấu trúc dữ liệu và cache L1

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record ProductKey(String tenantId, long productId, String locale) {}

record CachedProduct(
    ProductView value,
    long sourceVersion,
    Instant hardExpiresAt
) {}

@Configuration
class NearCacheConfig {
    @Bean
    Cache<ProductKey, CachedProduct> productNearCache() {
        return Caffeine.newBuilder()
            .maximumSize(40_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();
    }
}
```

### Đường đọc ba tầng

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductReadService {
    private final Cache<ProductKey, CachedProduct> near;
    private final RedisTemplate<String, CachedProduct> shared;
    private final ProductRepository source;
    private final ProductAccessPolicy access;
    private final Clock clock;

    public ProductReadService(
            Cache<ProductKey, CachedProduct> productNearCache,
            RedisTemplate<String, CachedProduct> shared,
            ProductRepository source,
            ProductAccessPolicy access,
            Clock clock) {
        this.near = productNearCache;
        this.shared = shared;
        this.source = source;
        this.access = access;
        this.clock = clock;
    }

    public ProductView get(ProductKey key, UserContext user) {
        access.requireCanRead(user, key);

        CachedProduct local = near.getIfPresent(key);
        if (usable(local)) {
            return local.value();
        }
        if (local != null) {
            // Chỉ xóa đúng object cũ; không xóa bản mới do thread khác put.
            near.asMap().remove(key, local);
        }

        String redisKey = toRedisKey(key);
        CachedProduct remote = shared.opsForValue().get(redisKey);
        if (usable(remote)) {
            near.put(key, remote);
            return remote.value();
        }

        // Repository trả snapshot đã được validate và đặt hardExpiresAt
        // theo lần đọc thành công + business deadline phù hợp.
        CachedProduct loaded = source.loadForCache(key);
        if (!usable(loaded)) {
            throw new IllegalStateException("Source snapshot not cacheable");
        }

        Duration remaining =
            Duration.between(clock.instant(), loaded.hardExpiresAt());
        if (!remaining.isNegative() && !remaining.isZero()) {
            // Cache write là bước tối ưu; lỗi cache phải có policy riêng.
            shared.opsForValue().set(redisKey, loaded, remaining);
            near.put(key, loaded);
        }
        return loaded.value();
    }

    private boolean usable(CachedProduct p) {
        return p != null
            && clock.instant().isBefore(p.hardExpiresAt());
    }

    private String toRedisKey(ProductKey key) {
        // Giả định tenantId và locale là token đã kiểm tra/chuẩn hóa.
        return "product:v3:t:" + key.tenantId()
            + ":locale:" + key.locale()
            + ":id:" + key.productId();
    }
}
```

**Phạm vi ví dụ:** `ProductView`, `ProductRepository`, `ProductAccessPolicy` và `UserContext` là thành phần giả định. `RedisTemplate` cần được cấu hình serializer/deserializer tương thích với `CachedProduct`; ví dụ không cung cấp toàn bộ bean, imports và infrastructure để chạy độc lập. `source.loadForCache` phải đưa deadline đúng theo nguồn và policy; các điều kiện business validity/required version chưa được triển khai trong `usable`.

Mã trên minh họa **đường đi và giới hạn tuổi bản sao**; **chưa phải thiết kế nhất quán production**. Nó còn thiếu:

1. **Single-flight cho cold miss:** hai request cùng miss có thể gọi nguồn đồng thời. Với Caffeine có thể xem `near.get(key, loader)` hoặc coordinator theo key, nhưng phải xử lý race invalidation khi loader đang chạy.
2. **SourceVersion/generation guard:** một loader cũ có thể nạp lại v7 sau khi event v8 invalidation; `near.put` và Redis `SET` trong ví dụ chưa chống ghi lùi.
3. **L2 lỗi hoặc network timeout:** cần cache-failure policy, circuit breaker/backoff và giới hạn fallback tới source; không phải mọi endpoint đều được trả stale.
4. **Redis value stale vật lý:** không xóa L2 vô điều kiện sau một GET value cũ, vì một writer khác có thể vừa đặt bản mới; dùng conditional cleanup nếu cần.
5. **Phân biệt quyền truy cập:** `requireCanRead` phải là một quyết định đáng tin theo yêu cầu nghiệp vụ; không cache/đưa dữ liệu bí mật dùng chung nếu quyền phụ thuộc từng user.
6. **Memory admission:** không phải mọi loaded value đều đáng đặt vào L1; nên có hạn kích thước và loại workload.
7. **Nguồn replica trễ:** snapshot có `hardExpiresAt` mới không chứng minh sourceVersion mới; cần mốc version tối thiểu khi hợp đồng quy định.

### Vì sao không chỉ gắn hai `@Cacheable`?

Spring Cache `@Cacheable` bình thường chọn một cache thông qua `CacheResolver`/`CacheManager`. Dùng `CompositeCacheManager` chủ yếu là cách tìm cache manager phù hợp với **tên cache**, không tự biến chúng thành một chuỗi **đọc L1 → L2 → nguồn, ghi cả hai, invalidate đồng bộ**.

Để có near cache thật sự, cần **service orchestration**, một custom two-level cache adapter hoặc giải pháp client near-cache có hành vi được tài liệu và test xác nhận. Phải kiểm tra rõ:

- Thứ tự get và fallback.
- Ghi vào tầng nào khi hit/miss.
- Khả năng dọn key ở từng tầng.
- TTL nguồn và local.
- Cách xử lý Redis lỗi, nhiều instance và race.

Một `@Cacheable` trông gọn không thay thế thiết kế tính nhất quán xuyên hai tầng.

## 13. Caffeine refreshAfterWrite và near-cache refill

Với `LoadingCache` có loader thích hợp, Caffeine hỗ trợ:

- `refreshAfterWrite`: khi entry đủ tuổi, lần truy cập có thể kích hoạt refresh bất đồng bộ; thường vẫn trả bản đang có khi refresh chạy.
- `expireAfterWrite`: entry đến hạn sẽ không còn được coi là hit theo expiration.
- `maximumSize`/`maximumWeight`: giới hạn ngân sách và policy eviction.

Nhưng **refresh L1 bằng cách đọc Redis** có thể chỉ sao chép lại snapshot cũ, trong khi **refresh L1 bằng cách đọc database** trên mỗi instance lại gây nhiều request nguồn. Nếu muốn Caffeine refresh chỉ phục vụ mục tiêu **giảm local miss**, ghi rõ đó là L1 refresh; nếu muốn đảm bảo freshness so với nguồn, phải thiết kế version/TTL/invalidation phù hợp.

Không nên dùng `expireAfterAccess` làm giới hạn tuổi dữ liệu từ lần đọc nguồn. Mỗi hit L1 có thể kéo dài thời gian entry nằm trong cache, nên **deadline nguồn phải được kiểm tra riêng** khi nghiệp vụ có hard age cap.

## 14. Cache stampede, hot key và áp lực Redis

Near cache giúp giảm số GET trên Redis, nhưng có hai điểm dễ gây dồn tải:

### 14.1. Nhiều instance cùng lạnh

Sau một lần deploy/scale-out, tất cả L1 đều rỗng. Nếu Redis L2 cũng đang miss hoặc bị invalidation diện rộng, hàng chục instance có thể cùng nạp một key từ nguồn.

Biện pháp:

- **Local single-flight** cho các thread trong cùng JVM.
- **Distributed coalescing/lease có hạn** nếu cần giảm trùng giữa instance.
- **Bounded concurrency** ở đường load nguồn và retry có backoff/jitter.
- **TTL jitter** để phân tán thời điểm expire/refresh, không vượt hard deadline nghiệp vụ.
- **Warm-up có chọn lọc** cho key nóng; tránh nạp tất cả key sau deploy.

Redis lease chỉ giúp giảm chồng lấn; khi khóa hết hạn, worker cũ vẫn có thể ghi kết quả stale. Phải kết hợp version/CAS/generation tại nơi nhận ghi nếu tính đúng đòi hỏi.

### 14.2. Hot key làm L2 quá tải dù L1 có tồn tại

Nếu một key rất nóng nhưng liên tục bị eviction khỏi L1 do cache quá nhỏ hoặc value quá lớn, Redis vẫn phải nhận nhiều request. Cần đo **L1 hit ratio cho hot set**, kích thước key/value và GC, chứ không chỉ đánh giá hit ratio tổng. Khi dùng Redis Cluster, một hot key vẫn có thể tập trung vào một shard; near cache có thể giúp giảm áp lực ấy nhưng không tự bảo vệ phân bố key/tenant ở L2.

## 15. Near cache khi Redis hoặc nguồn bị lỗi

Một trong những lợi ích phụ của L1 là có thể tiếp tục phục vụ **entry còn hợp lệ** khi Redis tạm chậm hoặc không kết nối được. Nhưng đường fallback phải minh bạch:

| Tình trạng | L1 | Redis L2 | Nguồn | Hành vi cần cân nhắc |
| --- | --- | --- | --- | --- |
| Bình thường | Hit hợp lệ | Không cần gọi | Không cần gọi | Trả L1 nhanh |
| Redis timeout | Hit hợp lệ | Lỗi | — | Có thể trả L1 nếu quyền và hard deadline cho phép |
| Redis timeout | Miss | Lỗi | Hoạt động | Đọc nguồn có giới hạn, cache/write tùy chọn |
| Redis timeout | Miss | Lỗi | Lỗi | Trả lỗi/fallback đã được phê duyệt; không giả có cache |
| L1 stale sau invalidation | Hit vật lý nhưng không hợp lệ | Có thể có v mới | Có thể có v mới | Từ chối L1; đọc tầng đủ mới theo hợp đồng |
| Cả L1/L2 hard-expired | Có entry cũ trong RAM | Có thể đã bị expire | Lỗi | Không trả bản quá hard chỉ vì nguồn lỗi |

**Fail-open hay fail-closed là quyết định nghiệp vụ**, không phải mặc định của thư viện. Một catalog có thể cho phép stale hữu hạn, trong khi quyền truy cập, giá chốt đơn và số dư không được lấy bản cũ làm căn cứ.

Khi Redis mất kết nối, **không cho tất cả request L1 miss đổ thẳng vào database vô giới hạn**. Cần circuit breaker, semaphore/bulkhead, queue có giới hạn, deadline và chính sách retry. Nếu có nhiều API instance, mức tải fallback tổng là tổng từ tất cả instance.

## 16. Quan sát: phải biết hit tại tầng nào

**Một hit ở L1**, **một hit ở L2** và **một lần đọc nguồn** có chi phí khác nhau. Metric gộp `cache_hit_ratio` đôi khi che mất vấn đề.

| Metric | Cần đo | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `l1_hit_ratio`, `l1_miss_ratio` | Tỷ lệ request có bản hợp lệ tại near cache | L1 quá nhỏ, TTL ngắn, workload ít lặp |
| `l2_hit_ratio_given_l1_miss` | Tỷ lệ Redis hit trên lượt L1 miss | TTL/eviction Redis, invalidation, key cardinality |
| `origin_load_rate` | Lượt đọc nguồn sau khi cả hai tầng miss | Stampede hoặc TTL/invalidation bất thường |
| `l1_get_latency_p50/p95/p99` | Chi phí RAM/serialization và contention | GC, lock, object lớn |
| `redis_get_latency_p50/p95/p99` | Network RTT và Redis processing | Redis nóng, shard quá tải, mạng bất ổn |
| `origin_latency_p95/p99` | Chi phí khi cả hai tầng miss | DB/query/search service nghẽn |
| `l1_eviction_count`, `l1_estimated_weight` | Churn và heap pressure của near cache | Dung lượng, admission hoặc value size chưa phù hợp |
| `redis_memory_used`, `redis_evicted_keys` | Dung lượng tầng L2 | Sức chứa và policy eviction |
| `jvm_heap_used`, `gc_pause_p99` | Tác động RAM L1 lên ứng dụng | Near cache đang làm chậm request |
| `invalidation_lag_l1/l2` | Commit nguồn đến lúc từng tầng ngừng trả bản cũ | Fan-out/outbox/consumer chậm |
| `version_mismatch_rate` | Tỷ lệ mẫu L1/L2 có version thấp hơn nguồn | Race/replica lag/lost event |
| `cache_refill_concurrency`, `coalesced_requests` | Số load nguồn đồng thời và hiệu quả single-flight | Bão miss sau deploy |
| `fallback_source_qps`, `redis_error_rate` | Khi Redis lỗi hệ thống có đẩy tải sang DB không | Cần circuit breaker hoặc hạn nguồn |

**Định nghĩa hit ratio rõ ràng:** L1 hit ratio = số request được L1 phục vụ hợp lệ / số request đủ điều kiện xét L1. L2 hit ratio có thể tính **trên L1 miss**; nếu báo cùng tên nhưng mẫu số khác, so sánh sai sẽ dẫn tới tối ưu sai.

Một key còn trong Caffeine nhưng bị **version floor/hard deadline từ chối** không nên được tính là *valid L1 hit*. Tách *physical present* khỏi *served hit*. Nếu chỉ tăng hit ratio bằng cách kéo TTL L1 dài hơn mà source-version mismatch tăng, hệ thống chưa thực sự cải thiện.

Không gắn từng cache key, productId hoặc sessionId đầy đủ thành label metric: cardinality có thể bùng nổ. Dùng cache name, instance, vùng/shard, bucket kích thước và nhóm tenant hợp lý; log/trace lấy mẫu khi điều tra.

## 17. Kiểm thử bằng timeline có điều khiển

Để chứng minh near cache vừa nhanh vừa không phục vụ sai, cần **fault injection, fake clock và các điểm chặn đồng thời**:

| Test | Cách dựng | Kết quả cần xác nhận |
| --- | --- | --- |
| **L1 hit** | Warm A, đọc lại key trên A | Không phát sinh Redis GET/DB read |
| **L1 miss → L2 hit** | Xóa L1 A, giữ L2 hợp lệ | Trả L2 và nạp L1 đúng key/deadline |
| **Cold miss** | Xóa cả L1/L2 | Chỉ tải nguồn trong giới hạn concurrency |
| **Hết hard deadline** | L2 nạp lúc T0, L1 được nạp lại từ L2 gần T0+TTL | Không phục vụ bản đã quá tuổi nguồn |
| **DB commit/invalidation** | A/B/C có L1 v7, DB commit v8 | Đo lúc từng instance ngừng trả v7 |
| **Instance B offline** | B mất event, sau đó reconnect | B đối soát/version hoặc hết hạn theo hợp đồng |
| **Read-fill race** | R load v7, W commit v8 và evict, R put v7 | Guard ngăn v7 trở lại khi bị cấm |
| **Replica lag** | Redis miss, replica v7, primary v8 | Không đánh dấu v7 là đủ mới khi yêu cầu v8 |
| **Redis timeout** | L1 A hit, B L1 miss | A trả hợp lệ; B fallback giới hạn thay vì bão DB |
| **Scale-out** | Tăng 4 lên 20 instance | Tổng heap L1, warm-up và Redis QPS vẫn trong ngân sách |
| **Cache stampede** | 2.000 request cùng miss một key | Single-flight/coordinator giảm load lặp |
| **Eviction pressure** | Đẩy nhiều key lạnh, value lớn | L1 vẫn giữ hot set tương đối tốt; không OOM |
| **Tenant isolation** | Tenant A/B cùng ID nhưng nội dung khác | Không trả nhầm value do key thiếu tenant |
| **Permission revoke** | Cache còn value, quyền đã bị thu hồi | Không dùng L1 cũ để bypass quyền |
| **Redis L2 mới, L1 cũ** | B có L1 v7, Redis đã v8 | Hành vi phù hợp consistency contract |
| **Restart/rolling deploy** | Reset L1 từng pod, thay schema | Không giải mã sai, không đổ tải nguồn quá mức |

### Test hard deadline tránh gia hạn sai

```text
Given:
    Redis L2 entry sourceVersion=7, sourceLoadedAt=10:00:00
    hardExpiresAt=10:02:00
    Caffeine L1 expireAfterWrite=20s
When:
    At 10:01:59, L1 miss -> L2 hit v7 -> put L1
    At 10:02:10, request gets same key
Then:
    L1 must reject v7 because hardExpiresAt passed
    L1 TTL from 10:01:59 does not extend source freshness
    Request follows source-read / approved fallback contract
```

Đây là một test quan trọng vì không thể phát hiện lỗi chỉ bằng cách kiểm tra “TTL L1 ngắn hơn TTL Redis”.

## 18. Kế hoạch triển khai near cache từng bước

Một rollout an toàn nên tách bước tăng hiệu năng khỏi bước mở rộng bảo đảm consistency:

1. **Đo baseline:** Redis QPS/RTT, DB QPS, p95/p99 API, heap/GC, tần suất cập nhật và tỷ lệ hot key.
2. **Chọn namespace dễ kiểm soát:** ví dụ mô tả sản phẩm ít thay đổi; không bắt đầu từ quyền truy cập hoặc số dư.
3. **Định nghĩa key/envelope:** schema version, tenant/locale, source version, hard deadline, TTL L1/L2 và phạm vi invalidation.
4. **Triển khai L1 có hạn mức nhỏ:** Caffeine `maximumSize`/`maximumWeight`, expire policy, admission và thống kê.
5. **Định nghĩa đường fallback:** L1 hit/miss, Redis lỗi, source lỗi; retry và backpressure có giới hạn.
6. **Bổ sung invalidation/đối soát:** xác định nguồn commit, outbox/pub-sub/event, version/generation và xử lý reconnect.
7. **Canary theo instance/traffic:** so latency, Redis GET/QPS, DB QPS, GC, stale/version mismatch và lỗi.
8. **Tăng dung lượng dần:** chỉ tăng L1 nếu số liệu chứng minh lợi ích trên mỗi MiB và GC không xấu đi.
9. **Chuẩn bị tắt near cache:** feature flag/bypass L1 có thể bật khi có lỗi nhất quán mà không cần tắt Redis L2.
10. **Diễn tập failover:** mất Redis, mất event, process restart, cache warm-up và read-fill race trước khi mở rộng.

Khi vô hiệu hóa L1 khẩn cấp, số GET Redis sẽ tăng. Do đó **kế hoạch rollback phải tính Redis đủ năng lực nhận lại tải trước đây** và giới hạn fallback tới database nếu Redis cũng gặp sự cố.

## 19. Bài tập thực hành: Product API bốn instance

Một Product API chạy **4 instance Spring**, mỗi instance dùng Caffeine L1, Redis L2 dùng chung. Người dùng thường đọc nhóm 30.000 sản phẩm nóng; Redis giữ thông tin mô tả với TTL 180 giây. Mỗi L1 có `maximumSize=20.000` và `expireAfterWrite=30 giây`. Database Catalog là nguồn chuẩn, version tăng sau mỗi commit. Một replica đôi khi trễ 10 giây.

Trong giờ cao điểm:

- API nhận **12.000 lượt đọc/giây**.
- L1 valid hit ratio = **75%**.
- Trên phần L1 miss, Redis valid hit ratio = **92%**.
- Một đợt thay đổi Catalog có thể cập nhật 10.000 sản phẩm trong thời gian ngắn.

**Yêu cầu:**

1. Vẽ luồng **Caffeine A/B/C/D → Redis → Catalog**, phân biệt ba đường L1 hit, L2 hit, source miss.
2. Ước lượng Redis GET QPS: `12.000 × 25% = 3.000` GET/giây; ước lượng source load QPS: `3.000 × 8% = 240` lần/giây trước cache-stampede và các overhead khác.
3. Nếu value trung bình 2 KiB/entry và tính thêm 1 KiB key/object overhead mỗi entry, ước lượng RAM cho **20.000 entry ở mỗi L1** và cả 4 instance.
4. Chứng minh bằng timeline vì sao L1 30 giây + Redis 180 giây vẫn có thể trả một value **quá 180 giây tuổi** nếu nạp lại L1 ngay trước khi Redis hết TTL.
5. Đề xuất envelope có `sourceVersion`, `sourceLoadedAt`, `hardExpiresAt` và generation nếu cần.
6. Khi Catalog commit v9 của sản phẩm 42, Redis bị evict nhưng Caffeine B còn v8, hãy mô tả hai cách khiến B ngừng trả v8 theo mức nhất quán yêu cầu.
7. Nếu Redis pub/sub event đến lúc B offline, B phục hồi thế nào? Vì sao pub/sub không đủ để chứng minh mọi instance đã nhận?
8. Nếu reader trên C tải v8 từ replica rồi put sau khi writer commit v9/invalidate, cần guard nào để tránh stale refill?
9. Cho 2.000 request đồng thời miss sản phẩm 42, hãy đề xuất local single-flight, giới hạn truy vấn toàn cụm và cách tránh worker giữ lease cũ ghi lùi.
10. Xây dựng ít nhất tám metric theo tầng: L1 hit, L2 hit có điều kiện, Redis RTT, source QPS/p99, JVM heap/GC, invalidation lag, version mismatch và cache eviction.
11. Lập phương án canary và rollback: nếu gần như mọi L1 bị tắt, Redis cần chịu tải thế nào?

**Gợi ý tính RAM:** với giả định 3 KiB/entry, một L1 đầy 20.000 entry chiếm `60.000 KiB ≈ 58,6 MiB`; bốn instance khoảng `234,4 MiB` trước headroom và overhead khác. Việc 4 instance có cache riêng có thể làm trùng rất nhiều key; giảm Redis GET không đồng nghĩa giảm tổng bộ nhớ.

## 20. Checklist thiết kế

- [ ] Near cache được xác định rõ là L1 gần ứng dụng; Redis hoặc nguồn chia sẻ là tầng sau.
- [ ] Đã đo baseline và chứng minh workload có key đọc lặp đủ để near cache có lợi.
- [ ] L1 key chứa đầy đủ tenant, locale, currency, quyền và tham số làm đổi kết quả.
- [ ] L1/L2 dùng cùng ngữ nghĩa key, schema/value và version, dù biểu diễn vật lý khác nhau.
- [ ] Có `hardExpiresAt` gắn với lần tải nguồn thành công, không gia hạn tuổi nguồn khi sao chép L2 → L1.
- [ ] L1 có giới hạn size/weight, eviction và admission; heap/GC headroom được đo theo từng instance.
- [ ] Invalidation sau commit bao phủ Redis L2 và mọi Caffeine L1 theo hợp đồng.
- [ ] Đã thiết kế mất event, offline/reconnect, retry và đối soát version/generation khi cần.
- [ ] Có guard cho stale read-fill sau invalidation, version floor và read replica lag.
- [ ] Những quyết định không cho stale không phụ thuộc near cache như nguồn có thẩm quyền.
- [ ] Spring Cache `@Cacheable`/`CompositeCacheManager` không bị nhầm là đã tạo two-level cache tự đồng bộ.
- [ ] Có single-flight, bounded concurrency, TTL jitter, circuit breaker và fallback an toàn khi cache mất.
- [ ] Đã quan sát L1 hit, L2 conditional hit, Redis latency/QPS, source QPS, p95/p99, heap/GC, eviction và staleness.
- [ ] Có test hard deadline, rollback/commit, event bị mất, race, nhiều instance, failover và cold-start.
- [ ] Có công tắc bypass L1, kế hoạch canary và ngân sách Redis khi phải rollback near cache.

## Kết luận

**Near cache đặt một tầng bản sao ngay trong ứng dụng** để giảm RTT và tải lên Redis, đặc biệt hiệu quả khi mỗi instance đọc lặp lại những key nhỏ và nóng. Nhưng mỗi Caffeine L1 cũng mang theo **bộ nhớ, TTL, eviction, tính mới và rủi ro invalidation riêng**. Một thiết kế tốt phải giữ deadline gốc xuyên L1/L2, phân biệt hit thật với dữ liệu quá hạn, bảo vệ việc refill khi nguồn thay đổi, điều phối invalidate nhiều instance và giới hạn tải khi cache lạnh. Với Caffeine, Redis và Spring Cache, lợi ích cuối cùng cần được chứng minh bằng **độ trễ, Redis/source QPS, version mismatch, dung lượng và GC**, chứ không chỉ bằng hit ratio cao.
