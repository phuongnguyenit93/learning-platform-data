# Thiết kế đường đọc khi từng tầng trúng hoặc trượt

> **Chương:** Cache nhiều tầng  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Xây dựng đường đọc có thứ tự từ cache gần ứng dụng đến cache dùng chung và nguồn có thẩm quyền; quyết định chính xác lúc nào trả dữ liệu, nạp ngược, hết hạn, bỏ qua tầng lỗi hoặc kiểm tra lại phiên bản.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả luồng **L1 hit**, **L1 miss → L2 hit**, và **L1 miss → L2 miss → nguồn** trong kiến trúc Caffeine–Redis–database.
2. Phân biệt cache miss, entry hết hạn, entry cũ về nghiệp vụ, negative hit, lỗi cache và lỗi nguồn.
3. Thiết kế quy tắc **populate/backfill** để đưa dữ liệu từ tầng dưới lên tầng trên mà không cấp lại tuổi hợp lệ sai cách.
4. Kiểm soát race giữa load, cập nhật DB, invalidation, refresh và nhiều instance; xác định nơi cần revision hoặc generation.
5. Tính hit rate theo xác suất có điều kiện, ước lượng độ trễ và tải nguồn thực tế, không cộng các tỷ lệ hit sai mẫu.
6. Áp dụng Caffeine, Redis và Spring Cache phù hợp với semantics provider; kiểm thử nhiều tầng và đưa ra SLO về latency, nguồn tải, bộ nhớ và độ mới.

## 1. Vì sao cần cache nhiều tầng?

Một cache duy nhất thường không tối ưu đồng thời cho mọi mục tiêu. Cache **trong JVM** cho lookup nhanh, không đi qua mạng nhưng bộ nhớ và trạng thái chỉ thuộc một instance. Cache **dùng chung** như Redis cho phép nhiều instance tái sử dụng cùng giá trị nhưng phải trả chi phí network, serialization và một tài nguyên tập trung. Database/upstream thường chậm hơn song là nơi có thẩm quyền quyết định dữ liệu đúng.

Mô hình ví dụ:

```text
             API request
                 |
                 v
        +------------------+
        | Caffeine L1      |  (local JVM, rất nhanh)
        +------------------+
             | MISS
             v
        +------------------+
        | Redis L2         |  (chia sẻ nhiều replica)
        +------------------+
             | MISS
             v
        +------------------+
        | DB / upstream    |  (nguồn có thẩm quyền)
        +------------------+

Đường nạp lại:
DB -> Redis L2 -> Caffeine L1 -> response
```

Các luồng thực tế có thể khác mô hình ba tầng này, nhưng một nguyên tắc không thay đổi: **mỗi tầng chỉ là bản sao theo hợp đồng**, không tự chứng minh giá trị mới nhất so với nguồn.

### Điều một kiến trúc tốt phải làm

- Trả nhanh khi tìm được giá trị **đủ điều kiện** ở tầng gần.
- Chỉ chuyển xuống tầng sau khi tầng trước thật sự không dùng được.
- Không đánh đồng miss với lỗi kết nối hoặc lỗi nghiệp vụ.
- Khi nạp được dữ liệu từ tầng dưới, quyết định có nên lưu ở tầng trên và sống được bao lâu.
- Bảo vệ nguồn khỏi nhiều request cùng miss và tránh ghi đè bằng bản cũ.
- Đảm bảo invalidation, TTL và quan sát vận hành bao phủ **tất cả** tầng.

## 2. Năm trạng thái cần phân biệt trước khi viết if/else

Đừng thiết kế theo nhị phân “có value” và “value == null”. Một lookup có thể có các kết quả khác nhau:

| Trạng thái | Ý nghĩa | Hành động thường phù hợp |
| --- | --- | --- |
| **VALID_HIT** | Có entry và đáp ứng key, schema, phiên bản, freshness của request | Trả giá trị, có thể kích hoạt refresh nền |
| **MISS** | Không có entry theo key, đã expired/evict hoặc chưa từng nạp | Chuyển tầng dưới |
| **STALE_OR_INCOMPATIBLE** | Có entry nhưng không đủ mới, sai generation/schema, thấp hơn min revision | Không trả như fresh; invalidate/skip, chuyển tầng |
| **NEGATIVE_HIT** | Entry hợp lệ khẳng định dữ liệu không tồn tại theo phạm vi/key | Trả kết quả không tồn tại nếu được phép và chưa lỗi thời |
| **ERROR / UNKNOWN** | Timeout, lỗi network, deserialize, permission hoặc trạng thái không chắc chắn | Xử lý theo chính sách lỗi, không đồng nhất với miss |

**Miss** là kết quả bình thường của cache; **error** là sự cố của tầng truy cập. Nếu Redis timeout, tùy hợp đồng, có thể bỏ qua Redis để đọc nguồn có giới hạn; không nên luôn biểu diễn timeout bằng `null` rồi khởi động hàng nghìn truy vấn DB không kiểm soát.

**Negative hit** là dữ liệu được cache có chủ đích, ví dụ `NOT_FOUND`. Nó phải khác với việc code nhận `null` do Redis không có key. Nếu không, ứng dụng có thể truy vấn DB liên tục cho cùng một ID không tồn tại hoặc trả 404 khi lỗi hạ tầng.

## 3. Sơ đồ quyết định toàn bộ đường đọc

```mermaid
flowchart TD
    A["Request: key + yêu cầu độ mới"] --> B["Tra Caffeine L1"]
    B --> C{"L1 có entry hợp lệ?"}
    C -- "Có" --> D["Trả L1, đo hit"]
    C -- "Không" --> E["Tra Redis L2"]
    E --> F{"L2 có entry hợp lệ?"}
    F -- "Có" --> G["Xét admission và TTL còn lại"]
    G --> H["Có thể populate L1"]
    H --> I["Trả L2"]
    F -- "Không" --> J["Xin budget nạp nguồn"]
    J --> K{"Được phép load?"}
    K -- "Không" --> L["Fallback hợp lệ / lỗi nhanh"]
    K -- "Có" --> M["Đọc DB / upstream"]
    M --> N{"Nguồn trả dữ liệu hợp lệ?"}
    N -- "Có" --> O["Publish phiên bản an toàn vào L2, L1"]
    O --> P["Trả kết quả nguồn"]
    N -- "Không tồn tại" --> Q["Negative cache nếu được phép"]
    Q --> R["Trả NOT_FOUND"]
    N -- "Lỗi" --> L
```

Đây là **sơ đồ happy path có nhánh lỗi cơ bản**, chưa thể hiện đầy đủ concurrency hoặc yêu cầu consistency mạnh. Khi triển khai, phải kiểm tra phiên bản/authorization trên từng hit và bảo vệ các thao tác populate đang bay.

Nguyên tắc vận hành: **trả kết quả từ tầng gần nhất đáp ứng yêu cầu**, không phải từ tầng đầu tiên đơn thuần trả non-null.

## 4. Trường hợp A: L1 hit hợp lệ

Giả sử request cần sản phẩm theo `tenantId=t42, productId=p17, locale=vi-VN`. Caffeine ở instance hiện tại có entry phù hợp, còn TTL cục bộ và revision thỏa `minimumRevision` nếu request có yêu cầu này.

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    Client->>API: GET product(t42,p17,vi-VN)
    API->>L1: getIfPresent(key)
    L1-->>API: VALID_HIT revision 31
    API-->>Client: Product revision 31
```

**Ưu điểm:**

- Không cần round trip Redis và không truy vấn DB.
- Tránh serialize/deserialize qua mạng đối với object đã nằm trong heap.
- Có thể tối ưu p50 latency của các hot request.

**Điều phải nhớ:** Redis có thể đã cập nhật revision 32 trong khi Caffeine vẫn giữ 31. L1 hit **không chứng minh** toàn hệ thống chưa có revision mới.

Do đó quy tắc `VALID_HIT` phải được định nghĩa theo dữ liệu: có thể chấp nhận stale vài giây cho danh mục; với read-your-writes phải kiểm tra revision tối thiểu; với quyết định đặt hàng cần xác minh nguồn phù hợp.

### Có nên kiểm tra Redis mỗi lần L1 hit?

Nếu mọi L1 hit đều phải gọi Redis để so current version, lợi ích tránh network của L1 sẽ giảm. Nhưng với dữ liệu cần freshness chặt, việc xác minh là có thể cần thiết. Hãy chọn theo hợp đồng nghiệp vụ, ví dụ:

- L1 chỉ cho dữ liệu ít rủi ro, có TTL ngắn và invalidation đáng tin.
- Dữ liệu cần phiên bản tối thiểu mang theo revision token trong request/session.
- Một số thao tác bypass L1/L2 và xác minh nguồn ở điểm quyết định.

Không có phương án miễn phí đạt đồng thời “không bao giờ liên hệ tầng dưới” và “luôn biết được mọi thay đổi mới nhất ở tầng dưới”.

## 5. Trường hợp B: L1 miss nhưng L2 hit hợp lệ

Caffeine có thể miss vì chưa từng nạp, TTL hết, eviction, hoặc instance mới khởi động. Redis vẫn có payload hợp lệ.

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    Client->>API: GET key K
    API->>L1: lookup(K)
    L1-->>API: MISS
    API->>L2: GET K
    L2-->>API: VALID_HIT revision 31 + thời hạn
    API->>L1: Có thể nạp K với TTL còn lại
    API-->>Client: Giá trị revision 31
```

**Ưu điểm:** không cần gọi DB; nhiều instance có thể chia sẻ dữ liệu L2 dù L1 cục bộ chưa nóng.

**Các quyết định thực sự cần làm rõ:**

1. **Có nên populate L1?** Nếu key hiếm khi lặp lại, việc giữ bản sao L1 có thể không đáng memory. Có thể dùng admission policy và Caffeine maximumSize/maximumWeight.
2. **L1 được giữ bao lâu?** Không nên vô điều kiện cấp toàn bộ TTL mới khi L2 sắp hết hạn.
3. **Payload có tương thích?** Kiểm tra serializer/schemaVersion, tenant, projectionVersion.
4. **Value có quá lớn?** Đọc L2 vẫn hợp lệ nhưng có thể không muốn giữ object lớn ở heap.
5. **L2 hit có đáp ứng minimumRevision?** Một entry tồn tại với revision 29 không hợp lệ cho caller vừa ghi revision 31.
6. **Có cache âm?** Nếu L2 lưu NOT_FOUND, L1 có thể cache negative entry với TTL thường ngắn hơn và đúng phạm vi.

Với cache nhiều tầng, **populate lên tầng trên là một quyết định riêng**, không bắt buộc mỗi L2 hit phải tạo L1 entry.

## 6. Trường hợp C: L1 và L2 đều miss, phải đọc nguồn

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API instance
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as DB
    Client->>API: GET key K
    API->>L1: lookup(K)
    L1-->>API: MISS
    API->>L2: lookup(K)
    L2-->>API: MISS
    API->>DB: Load K có deadline
    DB-->>API: Snapshot revision 31
    API->>L2: Publish K nếu revision hợp lệ
    API->>L1: Populate nếu còn đủ điều kiện
    API-->>Client: Snapshot revision 31
```

Trong mô hình này, khi hai tầng miss cần **một lần đọc nguồn thực sự**. Nhưng nếu 100 request cùng miss K, hoặc 10.000 key khác nhau đều miss, có thể có nhiều loader đồng thời. Đường đọc phải được bảo vệ bằng single-flight và ngân sách tổng tải.

### Trật tự populate: L2 trước rồi L1?

Trong một triển khai tuần tự, có thể nạp **L2 trước L1** để các replica khác sớm tái sử dụng; nhưng không có quy tắc đơn giản nào giúp hai cache trở thành một transaction nguyên tử.

- Nếu DB đã trả snapshot đúng mà Redis put thất bại, có thể trả kết quả từ DB theo hợp đồng nhưng phải ghi nhận cache publication failure.
- Nếu L2 publish thành công rồi L1 put thất bại, request vẫn có thể trả snapshot, còn request kế tiếp sẽ miss L1 nhưng hit L2.
- Nếu writer khác vừa commit revision mới hơn, cả L2 và L1 đều phải **không bị ghi lùi** do loader cũ hoàn tất muộn.
- Nếu request hủy khi đang populate, không nên để tác vụ shared-load bị hủy sai hoặc còn chạy không giới hạn.

**Đừng hy sinh tính đúng đắn để buộc cache phải được populate thành công.** Cache là bản sao; database/upstream có thẩm quyền quyết định dữ liệu.

## 7. Cache miss ở nguồn không phải lúc nào cũng “không tồn tại”

Nguồn cũng có nhiều kết quả:

| Kết quả từ DB/upstream | Xử lý đường đọc |
| --- | --- |
| Có snapshot đủ mới | Trả snapshot; xem xét nạp L2 và L1 có version guard |
| Xác nhận không tồn tại | Trả NOT_FOUND; có thể negative cache trong TTL phù hợp |
| Dữ liệu chưa đủ revision do read replica lag | Không publish như fresh; đọc nguồn đủ thẩm quyền hoặc chờ theo deadline |
| Timeout hoặc network error | Không cache như NOT_FOUND; áp retry/fallback giới hạn |
| Permission denied | Trả lỗi quyền theo request; không dùng cache âm toàn cục không phân quyền |
| Result quá lớn/không đáng cache | Có thể trả trực tiếp mà không populate |
| Dữ liệu có schema không tương thích | Không put payload sai; kiểm tra version hoặc lỗi theo hợp đồng |

Một `null` từ repository không nên dùng chung cho các tình huống “không tìm thấy”, “không có quyền” và “DB lỗi”. Tầng điều phối đọc cần loại kết quả có ý nghĩa nghiệp vụ, không chỉ một phép so null.

## 8. Biến thể: có thể bỏ qua một tầng khi không phù hợp

Một kiến trúc không bắt buộc request nào cũng đi qua tất cả tầng. Ví dụ:

- Key có payload rất lớn không đưa vào Caffeine L1, nhưng có thể giữ ở Redis L2.
- Kết quả cá nhân hóa nhạy cảm cần đọc nguồn hoặc dùng cache với key/authorization scope chặt.
- Trong sự cố Redis, một số request có thể đọc DB có giới hạn thay vì chờ L2.
- Với read-your-writes, nếu L1 hoặc L2 không đạt min revision, có thể bỏ qua cache để đọc primary DB.
- Request đã gần hết deadline có thể trả fallback hợp lệ hoặc lỗi nhanh thay vì khởi động thêm một load dài.

Tuy nhiên, **bỏ qua Redis khi lỗi không đồng nghĩa cứ đẩy toàn bộ traffic xuống DB**. Nếu Redis trước đó chặn 95% request, fallback không điều tiết có thể biến Redis outage thành database outage.

### Fail-open hay fail-closed?

Quyết định theo nghiệp vụ:

- **Fail-open cho hiển thị ít rủi ro:** có thể dùng snapshot stale trong một giới hạn được công bố.
- **Fail-closed với quyền truy cập/giá chốt:** khi không xác minh được độ mới/quyền, không trả một bản cũ như dữ liệu hợp lệ; có thể trả lỗi tạm.
- **Bounded fallback:** cho một lượng nhỏ request đi DB, còn lại shed hoặc dùng giá trị thay thế thật sự hợp lệ.

## 9. TTL qua nhiều tầng: lỗi “gia hạn bản cũ”

Một rủi ro trọng yếu là mỗi tầng tự tính TTL từ thời điểm **nạp vào tầng đó**.

```text
t=0s    Redis L2 lưu product revision 10, TTL 10s
t=1s    DB commit revision 11; invalidation bị mất
t=9s    L1 miss, Redis vẫn hit revision 10
        L1 lưu revision 10 với TTL mới 10s
t=10s   L2 hết hạn revision 10
t=18s   L1 vẫn có thể trả revision 10
t=19s   L1 mới hết hạn
```

Cả L1 và L2 đều đặt TTL 10 giây, nhưng bản cũ có thể được phục vụ gần **18 giây sau DB commit**.

### Quy tắc giới hạn theo remaining TTL

Nếu hai tầng đang dùng TTL để giới hạn tuổi bản sao, một cách giảm rủi ro là:

\[
TTL_{L1,\text{effective}}
\leq
\min(TTL_{L1,\max},\ TTL_{L2,\text{remaining}}-\delta)
\]

Trong đó `δ` là biên an toàn cho network, scheduling và sự thay đổi trạng thái trong lúc lấy TTL.

Khi `TTL_L2_remaining - δ <= 0`, không populate L1 từ giá trị đó. Nếu `PTTL` của Redis trả `-1` (key có mặt nhưng không có expiry) hoặc `-2` (không tồn tại), phải xử lý như trạng thái riêng, không chuyển thẳng thành TTL âm/dương.

**Giới hạn:** nếu lấy Redis `GET` và `PTTL` bằng hai lệnh riêng, giá trị và TTL có thể thay đổi giữa hai lệnh. Một yêu cầu chặt hơn cần lấy metadata và value nhất quán bằng một API/script phù hợp, đồng thời có version để kiểm chứng.

**Quan trọng hơn:** remaining TTL của Redis không chứng minh DB chưa đổi. Giới hạn stale **tính từ source commit** cần thêm invalidation/version/read validation. Truyền TTL chỉ ngăn việc cấp lại tuổi cache một cách vô ý.

## 10. Thời gian tuyệt đối, clock skew và deadline

Một số hệ thống đưa metadata:

```json
{
  "tenantId": "t42",
  "entityId": "p17",
  "revision": 31,
  "projectionVersion": "product-detail-v3",
  "sourceUpdatedAt": "2026-12-05T01:00:00Z",
  "expiresAt": "2026-12-05T01:00:30Z",
  "payload": {
    "name": "Bàn làm việc"
  }
}
```

`expiresAt` là mốc lịch, cần dùng `Instant`/UTC và một nguồn thời gian có kiểm soát. Nếu ứng dụng A nhanh hơn Redis 8 giây, tự tính deadline bằng App A rồi so với đồng hồ Redis có thể khiến hạn tồn tại sai dự kiến.

Với TTL tương đối, ưu tiên API Redis `EX/PX` theo thời lượng và Caffeine ticker monotonic cho elapsed time. Với deadline tuyệt đối nhiều tầng, phải xác định **nơi có thẩm quyền cấp mốc**, sai số clock và cách xử lý khi không tin được đồng hồ.

Không dùng `System.nanoTime()` từ JVM A rồi gửi sang JVM B làm Unix timestamp. Nó phù hợp đo khoảng thời gian trong ngữ cảnh cục bộ, không có gốc thời gian dùng chung.

## 11. Chiến lược populate và admission để kiểm soát dung lượng

Một đường đọc nhiều tầng không nhất thiết sao chép tất cả giá trị lên tất cả tầng. Nên xem các thuộc tính:

| Thuộc tính | Ảnh hưởng tới quyết định lưu L1/L2 |
| --- | --- |
| Tần suất truy cập lại | Hot key có lợi ích từ L1 lớn hơn key đọc một lần |
| Kích thước object trong heap | Object graph có thể lớn hơn JSON serialized |
| Serialization/network cost | Redis hit vẫn mất round trip và deserialize |
| TTL/độ mới | TTL quá ngắn có thể không đáng đưa vào L1 |
| Tính nhạy cảm | Có cần thêm ràng buộc tenant, user, permission? |
| Chi phí DB/upstream | Load đắt khiến giữ L2/L1 có ích hơn |
| Áp lực bộ nhớ | Eviction/admission có thể ưu tiên key tái sử dụng |
| Cardinality key | Filter/user-specific query dễ tạo key độc nhất rất nhiều |

**Caffeine** có maximumSize/maximumWeight và eviction/admission; **Redis** có maxmemory policy và TTL. Hai nơi không dùng chung một ngân sách. Nạp L2 hit vào L1 khi object đã gần hết TTL có thể gây churn nhiều hơn lợi ích.

Khi source load trả một payload lớn không được phép cache, request vẫn có thể trả payload trực tiếp. Không buộc lưu cache chỉ để báo “đã hoàn tất đường đọc”.

## 12. Negative caching trong kiến trúc nhiều tầng

Nếu DB xác nhận sản phẩm không tồn tại, ứng dụng có thể lưu một **sentinel** `NOT_FOUND` trong L2 và L1 để tránh truy vấn lặp.

```text
GET product(t42,p99)
  -> L1 MISS
  -> L2 MISS
  -> DB: thật sự không tồn tại
  -> cache NOT_FOUND với TTL ngắn và scope đúng
  -> trả 404
```

Cần thiết kế các trường:

- Identity: tenant, entity ID, locale và các phần khác ảnh hưởng tính tồn tại.
- Kind: `PRESENT` hoặc `NOT_FOUND`, không dùng null mơ hồ.
- Revision/generation nếu có thể, tránh 404 lỗi thời khi entity vừa được tạo.
- TTL ngắn phù hợp và có invalidation khi CREATE.
- Phân biệt 404 thật với timeout, 403 hoặc lỗi upstream.

**Rủi ro nhiều tầng:** sau khi CREATE, Redis negative entry có thể đã được xóa nhưng Caffeine L1 tại một replica vẫn giữ NOT_FOUND. Khi đó user vẫn thấy 404. Cần xử lý invalidation đến từng L1 hoặc kiểm tra version phù hợp.

Không cache chung kết quả “forbidden” nếu quyết định phụ thuộc người dùng, role hoặc trạng thái quyền. Cache không thay thế authorization.

## 13. Một request có thể miss nhiều lần vì concurrency

Giả sử K chưa có ở cả L1 và L2. Trong 100 ms, 1.000 request của một instance cùng tra K:

```text
Request 1: L1 MISS -> L2 MISS -> DB LOAD K
Request 2: L1 MISS -> L2 MISS -> DB LOAD K
...
Request 1000: L1 MISS -> L2 MISS -> DB LOAD K
```

Đây là **cache stampede theo key**. Thiết kế tốt nên gom các yêu cầu cùng key thành một công việc trong **một instance**:

```java
// Minh họa API Caffeine ở mức một JVM.
ProductDto value = localCache.get(
    productKey,
    key -> loadThroughRedisThenDb(key)
);
```

Caffeine `Cache.get(key, mappingFunction)` có cơ chế phối hợp computation cùng key trong cache local theo semantics provider. Nhưng:

- Nếu có 20 instance, mỗi instance vẫn có thể tạo một load cho K.
- Một mapping function blocking giữ đường thực thi; cần có timeout/bounded concurrency ở DB client.
- Mapping có thể ném lỗi hoặc trả null; phải quy định không cache lỗi như NOT_FOUND.
- 10.000 **key khác nhau** cùng miss vẫn tạo 10.000 load nếu không giới hạn tổng nguồn.

Để chống **cache avalanche**, cần thêm global/per-tenant load budget, bounded queue, rate limit và load shedding. Distributed lock theo key đôi khi có ích nhưng phải có lease/fencing, retry và cơ chế đọc lại; nó không tạo giới hạn QPS tổng.

## 14. Tránh hai instance nạp trùng và ghi sai thứ tự

Khi L2 miss, cả instance A và B có thể gọi DB cùng một key. Không phải lúc nào cần một distributed lock:

- Nếu nguồn rẻ, tần suất trùng thấp, chi phí lock có thể vượt lợi ích.
- Nếu key cực nóng và source đắt, cần coalescing phân tán hoặc warm-up chủ động.
- Nếu response nguồn có revision, **atomic version-aware publish** có thể ngăn bản cũ ghi đè bản mới ngay cả khi vẫn có vài load trùng.

**Ví dụ race:**

```mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant DB as DB
    participant L2 as Redis
    A->>DB: Load revision 20
    B->>DB: Load revision 21
    DB-->>B: Revision 21
    B->>L2: Put revision 21
    DB-->>A: Revision 20 (đến muộn)
    A->>L2: Put revision 20
    Note over L2: Nếu put mù, cache lùi từ 21 về 20
```

Không dùng `GET revision → IF → SET` từ client như một phép kiểm tra nguyên tử. Cần thao tác conditional trong provider phù hợp và một revision tăng đơn điệu của nguồn.

**Khi cache entry bị evict/expire:** kiểm tra version chỉ dựa vào entry hiện tại có thể không đủ. Một loader cũ có thể ghi vào slot trống; nếu yêu cầu nhất quán mạnh, phải có generation/min revision đáng tin hoặc kiểm tra nguồn ở điểm quyết định.

## 15. Cập nhật nguồn và invalidation qua các tầng

Đường đọc không thể tách rời đường ghi. Giả sử DB commit revision 22 và cần loại các bản revision 21:

```text
Write service
  -> DB COMMIT revision 22
  -> phát sự kiện PRODUCT_CHANGED(revision 22)
  -> invalidate/update Redis L2
  -> gửi invalidation/version tới từng Caffeine L1
```

**Các rủi ro:**

1. DB commit thành công nhưng publish event/Redis invalidation lỗi.
2. Redis L2 đã được sửa nhưng một JVM offline bỏ lỡ event nên L1 vẫn giữ 21.
3. Event cũ đến sau event mới, xóa nhầm bản mới hoặc ghi lùi revision.
4. Loader bắt đầu đọc 21 trước commit, hoàn tất sau invalidation rồi nạp lại 21 vào L1/L2.
5. Update phụ thuộc nhiều key dẫn xuất như danh sách, search result, aggregate.
6. Namespace thay version khiến key cũ còn sống trong L1 hoặc Redis dù reader đã chuyển key mới.

**Giải pháp thường kết hợp:** outbox ghi event cùng DB transaction, consumer idempotent, revision/generation fencing, resync L1, TTL như tuyến phòng vệ, và đường đọc có thể bypass khi không chứng minh đủ độ mới.

Không mô tả `@Transactional` + `@CacheEvict` hoặc “gửi Pub/Sub” như một cơ chế nguyên tử hai nơi. Phải xác minh mốc DB commit, thời điểm event đến từng tầng và phản ứng khi mất event.

## 16. Read-your-writes và monotonic reads

Hai request liên tiếp của cùng người dùng có thể đi qua hai instance khác nhau:

```text
PUT profile -> DB commit revision 35
GET profile -> API A, L1 revision 34
GET profile -> API B, L1 revision 35
GET profile -> API A, L1 revision 34
```

Tất cả L1 có thể **hit đúng TTL** nhưng người dùng nhìn thấy kết quả quay lùi.

### Cách thiết kế đường đọc cho những yêu cầu này

Một API có thể trả token revision tối thiểu sau khi ghi:

```json
{
  "status": "committed",
  "resourceId": "p17",
  "revision": 35
}
```

Lượt đọc kế tiếp mang `minimumRevision=35`. Khi đó:

- L1 revision 34: **không trả**, đi tiếp L2.
- L2 revision 35 hoặc mới hơn: có thể trả nếu thỏa các điều kiện khác.
- L2 revision 34: **không trả**, đọc nguồn có thẩm quyền hoặc đợi replica bắt kịp trong deadline.
- DB read replica revision 34: không coi là đủ; chọn primary hoặc cơ chế đọc phiên bản phù hợp.
- Nếu không có đường nào chứng minh revision tối thiểu: trả lỗi/timeout theo hợp đồng, không âm thầm hạ minimumRevision.

**Giới hạn:** revision 35 đủ để bảo vệ read-your-writes của client đó, nhưng không tự chứng minh rằng toàn hệ thống chưa có revision 36. Nếu yêu cầu latest/linearizable phải dùng cơ chế mạnh hơn.

## 17. Cơ chế refresh và stale trong từng tầng

Refresh-after-write trên Caffeine có thể nạp lại entry khi đạt ngưỡng và được truy cập, trong khi Redis vẫn có TTL của riêng nó. Một số thiết kế còn cho phép stale-while-revalidate.

Phải phân biệt:

| Mốc | Ý nghĩa |
| --- | --- |
| **Refresh threshold** | Entry đủ điều kiện để khởi động một load mới |
| **Expiry** | Entry không còn được dùng như fresh theo cache policy |
| **Stale grace** | Khoảng cho phép trả bản cũ khi refresh hoặc nguồn đang lỗi |
| **Maximum source staleness** | Giới hạn nghiệp vụ kể từ khi nguồn commit phiên bản mới |
| **Revision floor** | Phiên bản thấp nhất request được phép nhận |

L1 có thể tiếp tục trả bản cũ trong lúc refresh, tùy provider/policy. Điều đó có thể hữu ích cho trang danh mục nhưng không tự an toàn cho quyền truy cập hoặc chốt đơn.

**Tránh vòng lặp kéo dài stale:** L1 refresh từ L2 nhưng L2 vẫn có bản cũ; sau mỗi lần refresh, L1 lại reset toàn bộ TTL. Nếu không có source revision hoặc deadline từ giá trị gốc, bản cũ có thể tồn tại lâu hơn nhiều so với mỗi TTL riêng lẻ.

Với dữ liệu yêu cầu chính xác mạnh, nên ưu tiên authoritative read/version validation thay vì “refresh càng thường xuyên càng đúng”.

## 18. Sự cố của từng tầng: xác định fallback thay vì dùng catch-all

| Tình huống | Phản ứng khả thi | Điều cần tránh |
| --- | --- | --- |
| L1 timeout/lỗi object local | Bỏ qua L1; tra Redis hoặc nguồn | Dừng toàn hệ thống chỉ vì cache cục bộ trục trặc |
| L1 chứa schema cũ | Không deserialize/trả như hợp lệ; invalidate/bypass | Bỏ qua version và phục vụ DTO sai |
| Redis miss bình thường | Đọc nguồn trong budget | Log thành lỗi hạ tầng |
| Redis timeout/unavailable | Circuit breaker và bounded DB fallback, có thể dùng L1 còn hợp lệ | Chuyển toàn bộ traffic thẳng DB không giới hạn |
| Redis hit nhưng revision quá thấp | Skip/invalidate có kiểm soát, đọc nguồn đủ mới | Trả vì “Redis hit” |
| DB timeout khi cả hai tầng miss | Stale chỉ nếu nghiệp vụ cho phép; fallback hoặc lỗi | Cache lỗi DB thành NOT_FOUND |
| DB read replica lag | Đọc primary hoặc đợi đạt revision tối thiểu | Populate L1/L2 bằng bản cũ như bản mới |
| Entry lớn vượt L1 admission | Trả L2 hit, không lưu L1 | Buộc giữ object quá lớn trong heap |
| Cache put lỗi sau source load | Vẫn có thể trả snapshot đã load nếu hợp đồng cho phép | Diễn giải “cache put lỗi” thành “DB read thất bại” |
| Một L1 không nhận invalidation | Resync/generation check/bypass theo độ mới | Tin rằng Redis update đồng nghĩa mọi JVM mới |

**Bảo vệ nguồn:** cần giới hạn số DB calls **trên toàn cluster**, không chỉ local semaphore. Nếu có 16 replica và mỗi replica cho 50 fallback query đồng thời, nguồn có thể nhận tới 800 query cùng lúc.

Retry với jitter/backoff và deadline, không tiếp tục retry khi request đã hết hạn. Stale fallback phải có whitelist nhóm dữ liệu, tuổi và revision được phép; dữ liệu permission hoặc thanh toán nên fail closed khi không chắc.

## 19. Caffeine L1: cách khai báo dung lượng và tuổi entry

Ví dụ cấu hình Caffeine cơ bản:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, CacheEnvelope<ProductView>> l1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
```

Các kiểu `ProductKey`, `ProductView` và `CacheEnvelope` do ứng dụng định nghĩa.

**Ý nghĩa thực tế:**

- Chỉ một JVM giữ `l1`. Instance khác có cache riêng.
- `maximumSize` giới hạn số entry theo chính sách provider, không phải tổng byte heap chính xác.
- `expireAfterWrite` tính tuổi từ lần ghi/update ở L1. Nếu populate L1 từ Redis đang gần hết hạn thì 20 giây có thể **kéo dài tuổi bản gốc**.
- `recordStats` giúp xem local hit/miss, nhưng không tự gắn mọi request với L2/source.
- Eviction trước TTL là hành vi bình thường khi capacity bị áp lực.

Nếu cần TTL còn lại **theo từng entry**, thay vì `expireAfterWrite` cố định phải dùng cache builder với expiry phù hợp hoặc một adapter thực hiện policy trên envelope. Không nên vừa cấu hình fixed L1 TTL vừa khẳng định code tự truyền nguyên vẹn remaining TTL từ Redis.

## 20. Redis L2: key, expiry và serialization

Giả sử L2 lưu một envelope JSON/binary với revision:

```text
Key: product:keyfmt-v3:t42:p17:vi-VN

Value:
{
  "revision": 31,
  "projectionVersion": "product-detail-v3",
  "name": "Bàn làm việc"
}
```

Lệnh Redis minh họa:

```redis
SET product:keyfmt-v3:t42:p17:vi-VN "serialized-envelope" PX 60000
PTTL product:keyfmt-v3:t42:p17:vi-VN
```

- `PX 60000` đặt expiry tương đối 60.000 mili giây.
- `PTTL` trả thời gian còn lại theo mili giây tại lúc Redis thực hiện lệnh.
- `-1`: key tồn tại nhưng không có expiry; `-2`: key không tồn tại.
- Redis có thể evict key trước TTL tùy `maxmemory-policy` và mức dùng bộ nhớ.
- Redis replica/read routing có thể có độ trễ; không mặc định mọi replica Redis đã nhận bản mới ngay vì primary xác nhận thao tác.

### Kiểm soát định dạng key

Key phải chứa đủ biến ảnh hưởng kết quả, ví dụ tenant, locale, projectionVersion, rulesVersion hoặc quyền truy cập khi thực sự cần. Tránh chia sẻ một entry giữa tenant hoặc user không được phép.

Một key có thể có dạng:

```text
product:{schemaVersion}:{tenantId}:{productId}:{locale}
```

Đặt key giống nhau trong mọi tầng **không đủ** nếu serializer hoặc nội dung value schema khác nhau giữa L1 và L2. Envelope cần version rõ để không deserialize nhầm sau rolling deployment.

## 21. Java: tổ chức read coordinator riêng biệt

Ví dụ dưới đây diễn đạt rõ luồng **L1 → L2 → DB** và các điểm cần bảo vệ. Các interface `SourceRepository`, `RedisEnvelopeStore`, `LocalEnvelopeStore`, `FreshnessPolicy` và kiểu kết quả do ứng dụng định nghĩa; đoạn mã là **pseudocode Java có cấu trúc**, không phải project biên dịch độc lập.

```java
public final class ProductReadCoordinator {
    private final LocalEnvelopeStore l1;
    private final RedisEnvelopeStore l2;
    private final SourceRepository source;
    private final FreshnessPolicy policy;
    private final LoadBudget loadBudget;

    public ReadResult read(ProductKey key, long minimumRevision) {
        // Authorization phải được xử lý theo caller trước/ở read path;
        // không trông chờ việc key "có tenant" thay thế kiểm tra quyền.

        CacheEnvelope local = l1.find(key);
        if (policy.accept(local, key, minimumRevision)) {
            return ReadResult.fromL1(local.value());
        }

        RemoteLookup remote;
        try {
            remote = l2.findWithLifetime(key);
        } catch (CacheTransportException failure) {
            remote = RemoteLookup.unavailable();
        }

        if (remote.isHit()
                && policy.accept(remote.envelope(), key, minimumRevision)) {
            // Adapter chỉ populate khi còn đủ TTL/admission.
            // Không đặt lại nguyên một TTL mới bất chấp tuổi ở L2.
            l1.putIfEligibleAndNotOlder(
                key, remote.envelope(), remote.remainingTtl());
            return ReadResult.fromL2(remote.envelope().value());
        }

        // Phải có single-flight theo key bao quanh đường này,
        // đồng thời LoadBudget bảo vệ nhiều key miss cùng lúc.
        try (LoadPermit permit = loadBudget.tryAcquireOrThrow()) {
            SourceSnapshot snapshot =
                source.loadAtLeastRevision(key, minimumRevision);

            if (snapshot.isNotFound()) {
                // Chỉ negative-cache khi "không tồn tại" được xác minh.
                l2.putNegativeIfAllowed(key, snapshot);
                l1.putNegativeIfAllowed(key, snapshot);
                return ReadResult.notFound();
            }

            CacheEnvelope fresh = CacheEnvelope.from(snapshot);
            l2.publishIfNotOlder(key, fresh);
            l1.publishIfNotOlder(key, fresh);
            return ReadResult.fromSource(fresh.value());
        }
    }
}
```

### Những gì ví dụ chưa tự bảo đảm

1. `l1.find`, `l2.findWithLifetime` và `policy.accept` phải phân biệt MISS, STALE, NEGATIVE_HIT, ERROR; mã lược bỏ các nhánh đó để dễ theo luồng. Không áp dụng nguyên xi cho API production.
2. `loadBudget` phải có timeout, giới hạn QPS/concurrency **theo toàn hệ thống** hoặc giới hạn local được tính theo số replica, và cách báo lỗi/fallback khi hết permit.
3. `source.loadAtLeastRevision` là giao diện **ứng dụng tự thiết kế**. Repository thường không mặc định có khả năng đảm bảo minimum revision, nhất là khi đọc read replica.
4. `publishIfNotOlder` phải dùng một cơ chế nguyên tử/có hàng rào phù hợp và xử lý trường hợp cache trống. Chỉ kiểm revision tại client không đủ.
5. `putIfEligibleAndNotOlder` phải tôn trọng TTL còn lại, schema, capacity và revision; với Caffeine fixed expiry cần điều chỉnh cấu trúc cho hỗ trợ TTL per entry.
6. Nếu L2 publish lỗi sau khi DB read thành công, phải có chính sách response và metric riêng; ví dụ này chưa thể hiện catch/repair.
7. Negative-cache phải có TTL, generation và authorization semantics riêng; không cache các loại lỗi thành NOT_FOUND.
8. Các đường load trùng nên được phối hợp per-key tại nơi gọi read coordinator; không giả định DB/client tự gom giúp.

**Mục đích của read coordinator:** đưa các quyết định tầng, freshness, lỗi và telemetry về một chỗ có thể kiểm thử. Một chuỗi nhiều annotation không tự làm rõ hết chính sách này.

## 22. Spring Cache: CompositeCacheManager không tự tạo L1 → L2

Một điểm rất dễ nhầm: dùng `CompositeCacheManager` với CaffeineCacheManager và RedisCacheManager **không tự có nghĩa** mỗi lần `@Cacheable` sẽ tra Caffeine rồi Redis rồi DB.

Về bản chất, composite manager chọn một `Cache` do các manager con cung cấp cho tên cache; nó không mặc định thực hiện logic **miss ở L1 thì đi L2 và populate ngược**. Thứ tự chọn manager không tương đương thứ tự lookup từng tầng.

Để dùng đường đọc nhiều tầng thực sự, có thể chọn:

1. **Service facade/read coordinator** gọi L1, L2 và repository theo quy tắc rõ ràng.
2. **Một custom `Cache` implementation** có semantics L1/L2, kết hợp với Spring Cache, có test cho mọi nhánh hit/miss/error.
3. **Một thư viện/provider multi-level** đã chứng minh cách phối hợp expiry, invalidation, concurrency và failure; vẫn phải kiểm tra contract thực tế.

### Annotation sync=true không thay cho điều phối phân tán

Ví dụ:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale",
    sync = true
)
public ProductDto getProduct(
        String tenantId, String productId, String locale) {
    return repository.loadProduct(tenantId, productId, locale);
}
```

`sync=true` yêu cầu đồng bộ nạp theo khả năng `Cache` đang dùng, nhưng không tự tạo distributed lock, global DB budget hoặc L1→L2 lookup khi cache adapter không hỗ trợ.

Ngoài ra, proxy-based caching có thể không kích hoạt ở self-invocation như `this.getProduct(...)`. Hãy kiểm thử theo bean/config thực tế, bao gồm CacheManager, serializer, cache name/prefix, TTL và method invocation.

## 23. Tính hit rate theo điều kiện, không cộng trực tiếp

Đặt:

- `h1`: xác suất request **L1 hit hợp lệ**.
- `h2`: xác suất **L2 hit hợp lệ với điều kiện L1 đã miss**.
- Giả sử request đều đi theo tuyến L1→L2→DB khi không có bypass/error.

Khi đó:

\[
P(\text{L1 hit})=h_1
\]

\[
P(\text{L2 hit})=(1-h_1)h_2
\]

\[
P(\text{source load})=(1-h_1)(1-h_2)
\]

Ví dụ:

- 80% request hợp lệ được trả từ L1.
- Trong 20% request miss L1, có 75% hit Redis L2.

Ta có:

\[
P(\text{L1 hit})=0{,}8
\]

\[
P(\text{L2 hit})=0{,}2\times0{,}75=0{,}15
\]

\[
P(\text{DB load})=0{,}2\times0{,}25=0{,}05
\]

Vậy **5% request** phải đi tới DB trong mô hình lý tưởng này, không phải 20% hay 25%. Tổng hit cache end-to-end là 95%.

**Đừng cộng 80% + 75% = 155%.** Tỷ lệ L2 hit 75% trong ví dụ dùng mẫu **chỉ các lookup L2 sau L1 miss**, không phải toàn bộ request.

### Độ trễ trung bình minh họa

Giả sử latency **toàn tuyến tương ứng**:

- L1 hit: 0,3 ms.
- L1 miss + L2 hit: 3 ms.
- L1 miss + L2 miss + DB: 45 ms.

\[
E[T]\approx
0{,}80\times0{,}3
+0{,}15\times3
+0{,}05\times45
=2{,}94\ \text{ms}
\]

Đây là mean giả định, không phải p95/p99; timeout, queue, network variance, deserialize, lock contention và source miss có thể ảnh hưởng tail latency mạnh hơn. Khi L1 miss, chi phí L1 lookup cũng nằm trong con số latency của đường L2/DB ở ví dụ, tránh cộng hai lần.

### Tải nguồn dưới cao điểm

Nếu API có 12.000 request/s và 5% đi DB:

\[
Q_{\text{DB}}\approx12.000\times0{,}05=600/s
\]

Nếu Redis L2 mất kết nối trong khi L1 vẫn hit 80%, có thể còn khoảng 2.400 request/s cần fallback, tùy hotness và freshness. Nên có load shedding/budget nguồn chứ không mặc định DB chịu được lượng này.

## 24. Quan sát hit/miss theo từng tầng và end-to-end

Một dashboard nhiều tầng cần phân biệt **đếm lần lookup** và **đếm request**:

| Metric | Ý nghĩa |
| --- | --- |
| `requests_total` | Tổng request đi qua read coordinator |
| `l1_valid_hits_total` | Request dừng tại L1 với giá trị hợp lệ |
| `l1_misses_total` | Request chuyển tầng vì L1 thiếu entry |
| `l1_rejected_stale_total` | L1 có value nhưng không đủ revision/freshness |
| `l2_lookups_total` | Số lookup thật tới Redis |
| `l2_valid_hits_total` | Số request dừng tại L2 |
| `l2_misses_total` | Redis không có entry sử dụng được |
| `l2_errors_total` | Timeout/transport/serialization error, khác miss |
| `source_load_started_total` | Số công việc load nguồn thực sự bắt đầu |
| `source_load_deduplicated_total` | Số request cùng key được gom lại |
| `cache_fill_l1/l2_success_total` | Số lần populate thành công theo từng tầng |
| `cache_fill_rejected_revision_total` | Bản cũ bị từ chối do revision/generation |
| `cache_negative_hit_total` | Số request được đáp bằng negative entry |
| `cache_stale_served_total` | Số lần trả bản cũ khi so với nguồn theo phép đo hợp lệ |
| `cache_stale_age_seconds` | Độ stale từ source commit nếu đo được tin cậy |
| `cache_l1_l2_revision_gap` | Chênh lệch revision giữa tầng theo những key được kiểm tra |
| `redis_latency / db_latency / api_p95_p99` | Độ trễ từng thành phần và toàn request |
| `cache_memory / eviction_total` | Dung lượng và áp lực eviction của từng tầng |

### Điều kiện thống kê quan trọng

- `L1 hit rate = L1 valid hits / requests eligible for L1`.
- `L2 conditional hit rate = L2 valid hits / L2 lookups`.
- `End-to-end cache hit rate = (L1 valid hits + L2 valid hits) / total eligible requests`.
- Các request bypass cache hoặc error cần báo riêng để không làm méo mẫu.
- Không dùng raw key, tenantId/userId hoặc payload nhạy cảm làm metric label có cardinality cao.

Trong tracing, gắn một mã như `cache.outcome=L1_HIT/L2_HIT/SOURCE/NEGATIVE/ERROR` và revision có kiểm soát (không ghi payload nhạy cảm). Nếu thấy DB QPS tăng, metric tầng giúp chỉ ra đó là do L1 hết TTL, Redis eviction, namespace cold hay Redis outage.

## 25. Kiểm thử từng đường đi và race

| Kịch bản | Trạng thái chuẩn bị | Kỳ vọng |
| --- | --- | --- |
| L1 hit hợp lệ | L1 rev 30, L2 rev 30 | Trả L1, không gọi Redis/DB |
| L1 miss, L2 hit | L1 trống, Redis rev 30 | Trả Redis, populate L1 nếu đủ TTL/admission |
| Miss cả hai | L1/L2 trống, DB rev 30 | Đọc DB một lần theo phạm vi coalescing; populate phù hợp |
| L1 stale, L2 mới | L1 rev 29, L2 rev 30, minRevision 30 | Bỏ qua L1, trả L2 |
| L1 mới, L2 cũ | L1 rev 30, L2 rev 29 | Không ghi lùi L1 từ Redis; đường đọc theo policy |
| L2 còn 100 ms TTL | L1 miss; Redis có key gần expire | Không cấp L1 TTL đầy đủ làm kéo dài bản cũ |
| Redis trả PTTL -1/-2 | L1 miss | Phân biệt key không TTL và key không tồn tại |
| L2 timeout | Redis unreachable | Fallback có giới hạn, không coi timeout là NOT_FOUND |
| DB lỗi | Cả hai miss, DB unavailable | Không cache lỗi thành negative; trả fallback/lỗi đúng |
| DB không có entity | Cả hai miss, nguồn 404 thật | Negative cache có scope/TTL và invalidation CREATE |
| CREATE sau negative hit | L1/L2 đang NOT_FOUND | Cơ chế invalidation/version giúp không giữ 404 quá hạn |
| Hai load cùng key | 100 request trong một JVM | Single-flight chỉ tạo số load theo hợp đồng provider |
| Nhiều key khác nhau miss | 10.000 key cùng lúc | Global/per-tenant budget bảo vệ DB |
| Hai instance nạp trùng | A/B miss cùng key L2 | Không ghi lùi revision dù hoàn tất đảo thứ tự |
| Writer commit giữa load | Load rev 30, commit rev 31 rồi load 30 hoàn tất | Không publish stale trái hợp đồng |
| Mất invalidation ở L1 | Redis đã mới, một JVM vẫn rev cũ | Resync/bypass/freshness contract bảo đảm |
| Read replica lag | DB primary rev 31, replica rev 30 | Không trả rev 30 khi minRevision=31 |
| Rollout đổi schema | Một instance keyfmt-v2, instance khác v3 | Không deserialize nhầm/gây cross-version pollution |
| Redis eviction sớm | L2 key bị evict trước TTL | Miss bình thường; nguồn load đúng và không quá tải |
| Cache publication lỗi | DB read thành công, L2 put fail | Response và metric đúng, không biến DB success thành 404 |

**Test timing:** dùng ticker giả cho Caffeine, fault injection timeout cho Redis, latch/barrier để điều khiển thứ tự loader và writer, cùng integration test nhiều replica. Đừng chỉ viết một unit test của `getIfPresent` rồi suy ra toàn bộ đường nhiều tầng đúng.

### Trường hợp quyền và tenant

Tạo hai tenant có cùng productId nhưng payload khác nhau, rồi truy cập chéo qua nhiều instance. Nếu một key thiếu tenant hoặc decoder bỏ qua scope, cache có thể trả dữ liệu của tenant khác dù hit rate rất cao. Kiểm thử correctness cần ưu tiên lỗi này.

## 26. Thiết kế ví dụ: API sản phẩm đa tenant

Một dịch vụ có:

- 12 replica Spring Boot.
- Caffeine L1 giới hạn 20.000 entry mỗi JVM.
- Redis L2 có TTL 60 giây và eviction policy theo capacity.
- PostgreSQL là nguồn dữ liệu có thẩm quyền.
- Hot products chiếm 80% lượt đọc; phần lớn key long-tail ít được dùng lại.
- Yêu cầu: trang chi tiết sản phẩm được phép stale ngắn theo hợp đồng; giá khi chốt đơn phải xác minh nguồn.
- Mỗi request đọc có thể mang `minimumRevision` sau khi client vừa ghi.

### Phương án khởi đầu

**L1 hit:** chỉ trả khi key/tenant/projection đúng, entry còn hạn và đạt minimumRevision. Nếu không, không xem là valid hit.

**L1 miss, L2 hit:** đọc envelope Redis; kiểm tra revision, schema và TTL còn lại; populate L1 chỉ nếu đáng giữ và không kéo dài vòng đời L2 không có lý do. Với entry lớn, trả Redis nhưng bỏ qua L1.

**Miss cả hai:** dùng single-flight theo key và load budget toàn cluster; đọc từ nguồn đáp ứng minimumRevision; put Redis có version guard và populate L1 có kiểm soát; nếu nguồn xác nhận không tồn tại, áp negative caching riêng.

**Source update:** DB commit revision mới và phát event/outbox; invalidate Redis cùng các L1, xử lý event trùng/sai thứ tự và resync instance lỡ thông báo. Không dựa vào TTL 60 giây làm cam kết nhất quán.

**Lỗi Redis:** request L1 hit có thể vẫn phục vụ nếu hợp lệ; những request cần L2 hoặc DB đi qua circuit breaker và global source limit. Nếu không có dữ liệu/nguồn hợp lệ, trả lỗi rõ thay vì đẩy mọi traffic xuống DB.

**Metric:** đo outcome theo L1/L2/source, conditional hit rate, tail latency, DB QPS, revision mismatch, l1-to-l2 TTL gap, eviction, stale age và error/fallback.

### Quyết định riêng cho trang chi tiết và chốt đơn

| Luồng | Có thể dùng cache? | Bằng chứng cần trước khi trả |
| --- | --- | --- |
| GET product detail | Có nếu cho phép một mức stale | Tenant/schema/revision/expiry và giới hạn độ mới |
| GET sau khi cập nhật | Có với min revision hoặc bypass | Ít nhất revision đã commit |
| POST confirm order | Không dùng cache hit làm quyết định cuối | Giá/tồn kho/rule từ nguồn hoặc snapshot có thẩm quyền theo giao dịch |

Thiết kế này giữ cache là công cụ tối ưu đọc, không thay thế ràng buộc nghiệp vụ.

## 27. Bài thực hành: phân tích đường đọc và ngân sách tải

Một API có các thông số **giả định**:

- 10.000 request/giây.
- L1 hit hợp lệ 70% trên tổng request.
- Trong các request miss L1, Redis L2 hit hợp lệ 80%.
- Thời gian end-to-end từng đường: L1 hit 0,4 ms; L2 hit sau L1 miss 4 ms; nguồn sau hai miss 60 ms.
- Một Redis outage kéo dài 2 phút; DB chỉ chịu an toàn 1.500 request đọc/giây.
- Dữ liệu trong L1 có TTL 15 giây, L2 TTL 60 giây.
- Một source update có thể xảy ra sau khi L2 vừa nạp, và invalidation đến chậm.

### Câu hỏi

1. Bao nhiêu phần trăm request được phục vụ từ L2 và bao nhiêu phần trăm phải đọc nguồn ở trạng thái bình thường?
2. Tải DB lý thuyết bình thường là bao nhiêu query/s?
3. Độ trễ mean theo mô hình ba đường là bao nhiêu? Vì sao nó không quyết định được p99?
4. Khi Redis outage, nếu tỷ lệ L1 hit vẫn là 70%, bao nhiêu request/giây cần fallback? Vì sao không được cho toàn bộ số đó gọi DB?
5. L1 miss ở giây thứ 59 và lấy entry gần hết TTL L2, nếu tự cấp TTL L1 15 giây có rủi ro gì?
6. Nếu L1 rev 12, Redis rev 13 và request yêu cầu `minimumRevision=13`, đường đọc phải xử lý thế nào?
7. Nếu cả hai tầng miss đồng thời cho 10.000 key khác nhau, single-flight theo key có đủ không?
8. Khi DB trả “không tồn tại” thật, negative-cache ở những tầng nào và phải invalidation ra sao khi CREATE?
9. Những metric và test nào chứng minh đường đọc không đưa revision cũ quay lại sau writer commit?

### Gợi ý đối chiếu

**Câu 1 — Xác suất theo điều kiện:**

\[
P(\text{L2 hit})=(1-0{,}70)\times0{,}80=0{,}24
\]

\[
P(\text{source})=0{,}30\times0{,}20=0{,}06
\]

Vậy **24%** request được trả từ L2 và **6%** cần đọc nguồn; 70% dừng tại L1.

**Câu 2 — Tải nguồn:**

\[
10.000\times0{,}06=600\ \text{query/s}
\]

**Câu 3 — Latency mean:**

\[
0{,}70\times0{,}4
+0{,}24\times4
+0{,}06\times60
=4{,}84\ \text{ms}
\]

Mean giả định không cho biết p99, vì queue, timeout, GC và tải nguồn thay đổi có thể làm phần đuôi rất dài.

**Câu 4 — Redis outage:** khoảng 30% × 10.000 = **3.000 request/s** không còn đường L2. Nếu toàn bộ đi DB, vượt ngân sách 1.500/s. Cần bounded fallback, load shedding, stale có điều kiện hoặc lỗi nhanh. Tỷ lệ L1 hit cũng có thể giảm theo thời gian nếu Redis không phục hồi.

**Câu 5 — TTL nhiều tầng:** giá trị L2 gần hết hạn có thể được kéo dài thêm 15 giây tại L1. Phải truyền remaining TTL/deadline phù hợp và kết hợp version/invalidation cho stale tính từ source commit.

**Câu 6 — Revision:** không trả rev 12 ở L1; kiểm tra Redis rev 13, đáp ứng min revision nên có thể trả nếu còn các điều kiện hợp lệ khác. L1 chỉ được populate bằng bản rev 13 theo policy.

**Câu 7 — Nhiều key:** single-flight không giới hạn tổng số key khác nhau. Cần cluster load/QPS budget, queue hữu hạn, quota tenant và retry có kiểm soát.

**Câu 8 — Negative cache:** có thể lưu ở L2 và L1 với TTL ngắn đúng scope. Khi CREATE, invalidate cả các tầng hoặc dùng generation/revision để không tiếp tục trả 404.

**Câu 9 — Kiểm thử:** race giữa DB commit và in-flight load, sự kiện invalidation mất, two-writer reordering, Redis timeout, L2 eviction và read replica lag; đo revision mismatch, stale served, L1/L2 hit/miss và DB QPS.

## 28. Checklist nghiệm thu đường đọc cache nhiều tầng

- [ ] Có sơ đồ rõ tầng L1, L2, nguồn và vị trí từng instance.
- [ ] Đã định nghĩa VALID_HIT, MISS, STALE, NEGATIVE_HIT, ERROR theo từng provider.
- [ ] L1 hit không mặc định đồng nghĩa dữ liệu mới nhất; có freshness policy riêng.
- [ ] L1 miss → L2 hit có quy tắc populate, admission, schema, version và TTL còn lại.
- [ ] Cả hai miss → nguồn có single-flight, timeout, global/per-tenant budget và đường lỗi.
- [ ] Cache transport error không bị nhầm thành cache miss hay NOT_FOUND.
- [ ] Negative caching có scope, TTL, invalidation CREATE/DELETE và xử lý quyền.
- [ ] Mọi đường load/refresh/repair/write đều bảo vệ revision/generation khi cần.
- [ ] Có thiết kế chống cache stampede cùng key và avalanche nhiều key.
- [ ] Redis outage không tự chuyển toàn bộ traffic xuống DB không giới hạn.
- [ ] Các tầng không cấp lại TTL theo cách kéo dài stale quá hợp đồng.
- [ ] L1 nhiều replica có event invalidation/resync hoặc cơ chế xác minh phù hợp.
- [ ] Có kế hoạch read-your-writes, monotonic read và authoritative read cho thao tác nhạy cảm.
- [ ] Spring Cache/CompositeCacheManager được kiểm thử đúng semantics, không suy từ thứ tự manager.
- [ ] Caffeine heap/capacity và Redis maxmemory/eviction được đo riêng từng nơi.
- [ ] Đã xác định nguồn đọc có thể là read replica và kiểm tra replica lag.
- [ ] Có metrics L1/L2 conditional hit rate, source load, publication errors, stale, eviction, latency.
- [ ] Đã test đầy đủ ba đường, các nhánh lỗi, nhiều replica, timeout và race.
- [ ] Đã phân biệt kết quả từ cache với quyết định transaction có thẩm quyền.

## Kết luận

**Đường đọc cache nhiều tầng không chỉ là chuỗi `get L1 → get L2 → query DB`.** Mỗi bước phải kiểm tra giá trị có đủ điều kiện dùng hay không, có được phép nạp ngược tầng trên, thời hạn nào được giữ và phải làm gì khi một tầng lỗi hoặc nguồn vừa thay đổi.

Với Caffeine L1, Redis L2 và nguồn database, cách thiết kế vững là **trả từ tầng gần nhất có giá trị hợp lệ; chỉ xuống tầng tiếp theo khi cần; populate có kiểm soát; chống nạp trùng và ghi lùi; kết hợp invalidation/version cùng TTL; đo hit/miss theo từng tầng và toàn tuyến**. Những quy tắc đó giúp DATA_CACHING giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới, dung lượng và khả năng phục hồi.
