# Phối hợp TTL giữa các tầng và giới hạn dữ liệu cũ

> **Chương:** Cache nhiều tầng  
> **Module:** DATA_CACHING

Một dịch vụ Spring Boot đặt **Caffeine L1** trong mỗi JVM và **Redis L2** dùng chung. L1 có TTL 2 phút, Redis có TTL 5 phút. Lập trình viên cho rằng “L1 ngắn hơn L2 nên dữ liệu chắc chắn không thể cũ quá 5 phút”. Nhưng lúc 10:04:59, L1 vừa hết hạn và lại nạp một bản từ Redis còn đúng 1 giây TTL; nếu L1 đặt mới TTL 2 phút cho bản ấy, nó có thể tiếp tục phục vụ tới gần 10:07. Một bản sao đã vượt **hạn sử dụng của L2** vẫn được giữ ở L1.

Đây là lỗi rất phổ biến trong **cache nhiều tầng**: đồng hồ thời hạn của từng entry bị nhầm với **giới hạn tuổi chung của dữ liệu**. Để phối hợp an toàn, hệ thống cần phân biệt khi nào dữ liệu được đọc/xác minh tại nguồn, khi nào L2 nhận nó, khi nào L1 sao chép, và deadline nào **không được phép bị kéo dài** chỉ vì một lần cache hit.

Bài học thuộc module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán bằng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đường đọc và đường ghi của mô hình **L1 local cache → L2 distributed cache → nguồn có thẩm quyền**.
2. Phân biệt **TTL từng tầng**, **tuổi bản sao**, **thời điểm nguồn được xác minh** và **giới hạn dữ liệu cũ**.
3. Tính thời hạn thực tế của L1 khi nạp từ L2 mà **không đặt lại hạn cứng** của dữ liệu.
4. Thiết kế metadata như `sourceVersion`, `validatedAt` và `hardDeadline` để phối hợp TTL.
5. Nhận diện lỗi với `expireAfterAccess`, Redis `GETEX`, TTL sau ghi và cache promotion.
6. Phối hợp invalidation, update sau commit, read-your-writes và chống stale repopulation trên nhiều instance.
7. Triển khai/kiểm tra một luồng đọc với Caffeine, Redis, Spring Cache và đo kết quả qua L1/L2 hit, origin QPS, p95/p99, memory, stale hit.

## 2. Kiến trúc mẫu: hai tầng cache, hai phạm vi sở hữu

~~~mermaid
flowchart LR
    U[Client] --> A[Application instance A]
    U --> B[Application instance B]
    A --> LA[Caffeine L1 của A]
    B --> LB[Caffeine L1 của B]
    LA -->|L1 miss| R[Redis L2 dùng chung]
    LB -->|L1 miss| R
    R -->|L2 miss| DB[(Database / API nguồn)]
~~~

**L1 Caffeine:** nằm trong tiến trình ứng dụng, rất nhanh, không cần round trip mạng. Nhưng mỗi JVM có tập key, TTL, eviction và bộ nhớ riêng.

**L2 Redis:** được nhiều instance truy cập, có độ trễ mạng nhưng thường rẻ hơn truy vấn database; có TTL, capacity và eviction ở cấp Redis. Redis **không tự đồng bộ** với giá trị đã được lưu tại Caffeine.

**Nguồn dữ liệu:** database hoặc API được chọn làm nguồn có thẩm quyền. Các cache là bản sao được phép tái tạo, không thay thế quy tắc commit, quyền truy cập và consistency của nguồn.

Đường đọc lý tưởng:

~~~text
GET product 42
  -> kiểm tra Caffeine L1 và freshness metadata
      -> hợp lệ: trả ngay
      -> miss/stale: tra Redis L2 và kiểm tra metadata
          -> hợp lệ: đưa vào L1 với thời hạn được CHẶN bởi hạn chung
          -> miss/stale: tải nguồn đủ mới
              -> ghi L2 và L1 theo chính sách, version, deadline
              -> trả dữ liệu
~~~

**Từ “hợp lệ” ở cả hai tầng quan trọng hơn từ “còn key”.** Một entry tồn tại trong bộ nhớ hoặc Redis chưa đủ để chứng minh nó thỏa tuổi dữ liệu, version tối thiểu của session, điều kiện tenant/quyền và ranh giới giao dịch.

## 3. TTL khác với độ cũ của dữ liệu như thế nào?

Một key có thể có nhiều mốc thời gian:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `t_source` | Thời điểm/version mà dữ liệu nguồn thực sự phản ánh; có thể là commit timestamp, snapshot watermark hoặc thời điểm nguồn được xác minh. |
| `t_load` | Thời điểm loader nhận được kết quả nguồn đủ tin cậy. |
| `t_L2_write` | Thời điểm ghi Redis L2. |
| `t_L1_fill` | Thời điểm ghi/promote giá trị vào Caffeine L1. |
| `D_L2` | TTL cấu hình cho một entry tại Redis. |
| `D_L1` | TTL cấu hình cho một entry tại Caffeine. |
| `D_fresh` | Khoảng tuổi tối đa theo một mốc được định nghĩa cho bản sao mà ứng dụng cho phép phục vụ. |
| `T_hard` | **Deadline cứng**, không được kéo dài khi chỉ copy giữa các cache. |

Ta có các khoảng thời gian **không nhất thiết bằng nhau**:

~~~text
age_since_source_validation = now - t_source_or_validation
age_of_L2_entry            = now - t_L2_write
age_of_L1_entry            = now - t_L1_fill
~~~

Ví dụ entry L1 vừa được ghi cách đây 10 giây, nhưng bản thân dữ liệu lấy từ Redis đã được xác minh tại nguồn cách đây 4 phút. **L1 entry age = 10 giây** không nói lên rằng **dữ liệu nguồn chỉ cũ 10 giây**.

### Có thể cam kết “không cũ quá N giây” tới mức nào?

Hai câu sau có mức bảo đảm khác nhau:

1. **“Không dùng snapshot quá 5 phút kể từ lúc xác minh ở nguồn”**: có thể kiểm soát bằng deadline được mang qua các tầng, giả sử thời điểm xác minh thực sự có ý nghĩa.
2. **“Không bao giờ trả dữ liệu chậm hơn cập nhật nguồn quá 5 phút”**: mạnh hơn; nếu loader đọc replica đang trễ, snapshot có thể đã cũ trước lúc nạp. Cần cơ chế đánh giá source version/replication lag, invalidation hoặc kiểm tra nguồn có thẩm quyền để chứng minh.

Một TTL 5 phút từ lúc Redis `SET` **không tự bảo đảm** bản nguồn đang mới. Với dữ liệu tài chính, quyền hoặc tồn kho giao dịch, chỉ TTL không đủ làm bằng chứng nhất quán.

## 4. Lỗi điển hình: L1 sống lâu hơn deadline của L2

Giả định Redis chứa bản sản phẩm từ 10:00 với TTL 5 phút:

~~~text
10:00:00  L2 SET product:42, deadline L2 = 10:05:00.
10:04:59  L1 miss, đọc L2 HIT còn 1 giây.
10:04:59  L1 PUT product:42 với TTL 120 giây mới.
10:05:00  L2 hết hạn.
10:06:30  L1 vẫn HIT, trả bản copy từ L2 lúc 10:04:59.
10:06:59  L1 mới hết hạn nếu không có thay đổi khác.
~~~

Khi L1 có deadline riêng bằng `t_L1_fill + 120 giây`, nó có thể vượt qua `T_hard = 10:05:00` của bản L2.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    C->>L1: GET lúc 10:04:59
    L1-->>C: MISS
    L1->>L2: GET product:42
    L2-->>L1: HIT, L2 TTL còn 1 giây
    Note over L1: Sai: đặt TTL 120 giây mới cho dữ liệu cũ
    L1-->>C: Trả value
    Note over L2: L2 hết hạn lúc 10:05:00
    C->>L1: GET lúc 10:06:30
    L1-->>C: HIT bản cũ dù hạn L2 đã qua
~~~

**Chỉ đặt `TTL_L1 <= TTL_L2` trong cấu hình là chưa đủ.** Hai entry được tạo ở **các thời điểm khác nhau**, nên deadline thực tế có thể đảo ngược. Cần ràng buộc theo **thời gian còn lại** hoặc **hạn cứng của giá trị nguồn**, không chỉ so sánh hai con số cấu hình.

## 5. Nguyên tắc phối hợp: không gia hạn tuổi dữ liệu khi chuyển tầng

Nếu L2 có một deadline chung cho bản sao là `T_hard`, khi promote lên L1 ở thời điểm `now`, thời hạn được phép giữ phải bị chặn:

\[
D_{\mathrm{L1,eff}}
= \max\!\left(0,\min(D_{\mathrm{L1,config}}, T_{\mathrm{hard}}-now)\right)
\]

Nếu còn deadline của L2 `T_L2` và hạn độ mới theo nguồn `T_fresh`, lấy mốc sớm nhất:

\[
T_{\mathrm{allowed}}
= \min(T_{\mathrm{L2}}, T_{\mathrm{fresh}})
\]

\[
D_{\mathrm{L1,eff}}
= \max\!\left(0,\min(D_{\mathrm{L1,config}},
T_{\mathrm{allowed}}-now-\delta)\right)
\]

Trong đó `δ` là **biên an toàn** tùy môi trường để tính lệch đồng hồ, độ trễ mạng/serialization và sai số quan sát deadline. Nếu thời gian còn lại `<= 0`, **không ghi value vào L1 như entry hợp lệ**.

### Ví dụ tính toán

~~~text
L2 hardDeadline = 10:05:00.
L1 config TTL  = 120 giây.
L1 fill lúc    = 10:04:30.
Safety margin  = 2 giây.

remaining hard TTL tại fill = 30 giây.
L1 effective TTL = min(120, 30 - 2) = 28 giây.

L1 phải hết hạn không muộn hơn khoảng 10:04:58.
~~~

Đây là một cách **bảo thủ**. Nếu chọn biên an toàn lớn, hit rate có thể giảm một chút nhưng rủi ro giữ value quá hạn giảm. Cấu hình thực tế cần được đo thay vì dùng cố định một con số cho mọi topology.

### Nên lấy deadline ở đâu?

- Nếu Redis L2 quản lý deadline của bản sao, có thể lấy **remaining TTL** khi promote và chặn L1. Nhưng đọc value và hỏi `PTTL` qua **hai lệnh riêng** có race nếu key bị thay hoặc TTL thay đổi ở giữa.
- Nếu payload mang **`hardDeadline` do loader/source xác định**, cả L1 và L2 có thể kiểm tra cùng mốc. Việc promote không được **tạo deadline mới**.
- Nếu Redis dùng **TTL trượt** (`GETEX`), TTL còn lại không thể đại diện cho giới hạn tuổi tuyệt đối của dữ liệu; cần một **source freshness deadline riêng**.

Một entry có thể hết hạn/eviction **trước** deadline chung. Giới hạn tuổi tối đa không phải cam kết dữ liệu chắc chắn nằm trong cache đến thời điểm đó.

## 6. Lưu metadata cùng giá trị để tránh đặt lại tuổi

Ví dụ envelope chung giữa L1 và L2:

~~~json
{
  "schemaVersion": 2,
  "sourceVersion": 18,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "kind": "FOUND",
  "payload": {
    "id": 42,
    "price": 149000,
    "currency": "VND"
  }
}
~~~

**`validatedAt`:** mốc mà dữ liệu được lấy hoặc xác minh theo một nguồn/snapshot đã được xác định. Nó **không đương nhiên là thời điểm bản ghi cuối cùng thay đổi**.

**`sourceVersion`:** phiên bản trong miền so sánh được, giúp từ chối bản thấp hơn khi user cần read-your-writes hoặc tránh cache write lùi. Không được so version của hai aggregate khác nhau chỉ vì cùng số nguyên.

**`hardDeadline`:** thời điểm cuối cùng cho phép dùng chính snapshot này theo chính sách tuổi. Khi copy L2 → L1, **giữ nguyên** trường này.

**`schemaVersion`:** đảm bảo serializer và ý nghĩa value tương thích với phiên bản ứng dụng. Nếu đổi schema, nên dùng key namespace mới và/hoặc kiểm tra envelope.

**`kind`:** phân biệt `FOUND` với `ABSENT` hoặc giá trị rỗng hợp lệ. Không dùng timeout để tạo `ABSENT` giả.

### Những quy tắc bắt buộc

1. TTL storage của Redis và Caffeine có thể ngắn hơn `hardDeadline`.
2. Nếu một entry đã quá `hardDeadline`, **không trả như dữ liệu tươi** ngay cả khi backend còn lưu nó.
3. L2 hit không được làm mới `validatedAt` hay `hardDeadline` nếu không thực sự xác minh lại nguồn.
4. Nếu loader **thực sự tái đọc/tái xác minh** nguồn, có thể phát envelope mới với deadline mới theo freshness contract.
5. Không tính deadline chỉ dựa vào “lúc API serialization hoàn tất” nếu giá trị nguồn có thể đến từ replica trễ hoặc snapshot cũ.
6. Với yêu cầu cứng xuyên nhiều máy, phải tính clock skew; đồng hồ hệ thống không hoàn toàn đồng bộ chỉ bằng giả định.

## 7. TTL theo từng tầng: một chính sách khởi đầu

Một phương án thường gặp:

| Tầng | Mục tiêu | Chính sách ví dụ | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Caffeine **L1** mỗi JVM | Giảm network hop tới Redis | TTL sau ghi tối đa 20–30 giây; hạn số mục/weight | Không vượt envelope hardDeadline; invalidate khi nhận event |
| Redis **L2** dùng chung | Giảm query database/API, chia sẻ cache | TTL tối đa 5 phút, có jitter nếu nhiều key warm cùng lúc | Không kéo dài source freshness deadline khi Redis hit |
| Database / nguồn | Đảm bảo correctness | Commit/version/replica watermark | Lựa chọn nguồn phù hợp với read-your-writes và transaction |

Các khoảng 30 giây/5 phút **chỉ là ví dụ**, không phải mặc định production. Nhu cầu nhất quán có thể buộc L1 TTL ngắn hơn, hoặc cho phép TTL dài hơn nếu có version/invalidation đáng tin.

**Không nên tự động lấy TTL L1 bằng TTL L2 mỗi khi L2 hit.** L1 có thể chỉ cần 20 giây để giảm network nhưng vẫn dùng chung hardDeadline 5 phút. Mỗi lượt fill L1 tạo **lease cục bộ mới bị chặn**; nó không cấp **tuổi nguồn mới**.

### Trường hợp nào L1 TTL có thể dài hơn TTL L2?

Nếu hệ thống **cố ý** cho phép L1 giữ bản dự phòng lâu hơn để phục vụ stale-if-error hoặc nếu L2 là tầng tạm thời bị eviction sớm, cấu hình có thể khác. Nhưng phải công khai **hợp đồng độ cũ**, kiểm tra hardDeadline/staleGrace và bảo đảm không gọi nhầm bản stale là fresh. Đừng đồng nhất “L2 key không còn” với “mọi L1 đều phải miss” trừ khi đó là rule được thiết kế.

## 8. Bài toán khó hơn: L2 cũng liên tục được gia hạn

Nếu Redis sử dụng:

~~~redis
GETEX tenant:acme:product:42 EX 300
~~~

thì mỗi lượt đọc key đang tồn tại có thể đưa **Redis TTL về 300 giây**, tạo **time-to-idle/sliding expiration**. Trong hệ thống nhiều request, key nóng có thể **không bao giờ hết hạn vì idle**.

Khi L1 promote từ L2:

~~~text
10:00  Loader xác minh source version 18 và ghi L2.
10:04  L2 GETEX trả version 18, gia hạn TTL thêm 5 phút.
10:08  L2 GETEX lại, gia hạn TTL thêm 5 phút.
11:00  L2 vẫn có thể giữ version 18 vì liên tục được đọc.
~~~

Nếu database đã đổi version 19 lúc 10:10 nhưng không có invalidation, cache có thể phục vụ bản 18 rất lâu. **PTTL của Redis lúc 11:00 có thể gần 300 giây**, nhưng điều này **không chứng minh** value còn mới.

Để phối hợp TTI và freshness:

~~~text
Redis idle TTL:                300 giây (có thể reset khi access)
Envelope source hardDeadline:  10:05:00 (không reset khi access)

L1/L2 chỉ coi entry là FRESH khi now < hardDeadline.
Khi hardDeadline qua, phải nạp/xác minh nguồn hoặc theo fallback explicit.
~~~

Với Caffeine `expireAfterAccess` cũng tương tự: các hit có thể liên tục gia hạn idle lifetime. Nếu yêu cầu dữ liệu được tái kiểm tra sau tối đa N giây, cần **expireAfterWrite** phối hợp hoặc hardDeadline và kiểm tra version; chỉ idle TTL không đủ.

## 9. Redis L2: ghi value và TTL đúng cách

Ví dụ một entry chứa envelope đã được tính từ kết quả nguồn:

~~~redis
# JSON trong value có sourceVersion, validatedAt, hardDeadline.
# TTL 300 giây là storage TTL tối đa ví dụ.
SET product:v2:tenant:acme:id:42 \
  '{"schemaVersion":2,"sourceVersion":18,"hardDeadline":"2026-12-05T10:05:00Z","kind":"FOUND","payload":{"id":42,"price":149000}}' EX 300

GET product:v2:tenant:acme:id:42
PTTL product:v2:tenant:acme:id:42
~~~

Ký hiệu xuống dòng `\\` trong đoạn minh họa nhằm dễ đọc; một lệnh Redis CLI thật có thể viết trên một dòng. Khi `SET` có `EX`, giá trị và deadline Redis được đặt trong **cùng thao tác**. Nếu ghi `SET key value` không kèm expiration hoặc `KEEPTTL`, Redis thường xóa TTL cũ; điều này dễ biến entry thành không hết hạn.

### Đọc GET rồi PTTL không phải snapshot nguyên tử

~~~text
Reader GET key -> nhận version 18.
Writer SET key version 19 EX 300.
Reader PTTL key -> TTL của version 19.
Reader ghép "value version 18" với TTL version 19.
~~~

Một pair `GET` rồi `PTTL` **không đảm bảo** hai dữ liệu nói về cùng một entry dưới concurrency. Nếu cần lấy value và TTL cùng snapshot, có thể thiết kế Redis Lua/script hoặc protocol phù hợp để đọc chúng nguyên tử trong cùng server, nhưng vẫn phải biết **TTL đó có phải freshness deadline hay chỉ storage TTL**.

Phương án đơn giản về mặt ngữ nghĩa là lưu `hardDeadline` **trong chính envelope**, giúp value và metadata tuổi được lấy cùng nhau bằng một `GET`. Dù vậy, clock skew và stale write/invalidation vẫn cần xử lý.

### Khi L2 miss

Redis miss có thể do TTL hết, eviction vì `maxmemory`, invalidation, lỗi cache, key schema mới hoặc chưa từng nạp. **Miss không đồng nghĩa nguồn đã thay đổi**; loader vẫn phải chọn nguồn, xử lý quyền, loại kết quả, timeout và bản snapshot phù hợp. Nếu Redis unavailable, cần fallback/điều tiết tải thay vì coi mọi exception là một cache miss không giới hạn.

## 10. Caffeine L1: expiry theo deadline của envelope

Một cách ngăn L1 giữ quá hạn cứng là cấu hình thời hạn mỗi entry bằng `Expiry<K,V>`. Ví dụ Java (giả định các kiểu DTO/record đã khai báo):

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.time.Instant;

record CacheEnvelope<T>(
    T payload,
    long sourceVersion,
    Instant hardDeadline
) {}

final class LocalProductCache {
    private static final long LOCAL_CAP_NANOS =
        Duration.ofSeconds(30).toNanos();

    private static long lifetime(CacheEnvelope<?> value) {
        long remaining = Math.max(0L,
            Duration.between(Instant.now(), value.hardDeadline()).toNanos());
        return Math.min(LOCAL_CAP_NANOS, remaining);
    }

    final Cache<String, CacheEnvelope<ProductDto>> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfter(
                new Expiry<String, CacheEnvelope<ProductDto>>() {
                    @Override
                    public long expireAfterCreate(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime) {
                        return lifetime(value);
                    }

                    @Override
                    public long expireAfterUpdate(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime,
                            long currentDuration) {
                        return lifetime(value);
                    }

                    @Override
                    public long expireAfterRead(
                            String key,
                            CacheEnvelope<ProductDto> value,
                            long currentTime,
                            long currentDuration) {
                        // Đọc không làm mới hạn cứng hay TTL cục bộ.
                        return currentDuration;
                    }
                })
            .recordStats()
            .build();
}
~~~

### Giải thích

- Mỗi lần **tạo hoặc thay** entry, TTL L1 được chọn là **min(30 giây, thời gian còn tới hardDeadline)**.
- `expireAfterRead` trả lại `currentDuration` để hit **không gia hạn** thời hạn.
- Entry đã quá hardDeadline nhận thời hạn bằng 0 và không nên được dùng như fresh.
- `maximumSize` chỉ giới hạn số mapping; nếu payload kích thước khác nhau nhiều, cân nhắc `maximumWeight`/`weigher` và đo heap thật.

**Giới hạn của mẫu code:** `Instant.now()` trên JVM và timestamp trong envelope phải dùng quy ước đồng hồ nhất quán; nếu giờ máy lệch, ước lượng thời gian còn lại có thể sai. Khi yêu cầu bảo đảm mạnh xuyên nhiều host, dùng safety margin, đồng hồ đã đồng bộ và/hoặc kiểm tra version trên đường đọc. Đoạn mẫu cũng chỉ định TTL, không tự bảo vệ khỏi writer cũ ghi đè writer mới hay lỗi serialization.

Với TTL theo thời gian thực, `Duration.toNanos()` có thể overflow nếu deadline phi thực tế quá xa; chính sách production nên giới hạn thời hạn tối đa, validate metadata và không chấp nhận hardDeadline tùy ý từ client.

## 11. Đọc nhiều tầng có kiểm tra tuổi và version

Một read service có thể dùng **cùng predicate** để kiểm tra tính phù hợp của entry ở cả L1 và L2:

~~~java
boolean acceptable(
        CacheEnvelope<ProductDto> entry,
        long minimumVersion,
        Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline());
}
~~~

`minimumVersion` có thể bằng 0 khi request không có mốc read-your-writes, hoặc là version đã commit của cùng một aggregate; **không dùng version so sánh giữa các miền dữ liệu khác nhau**.

Luồng pseudocode:

~~~java
ProductDto read(String key, long minimumVersion) {
    CacheEnvelope<ProductDto> local = l1.getIfPresent(key);
    if (acceptable(local, minimumVersion, clock.instant())) {
        metrics.l1Hit();
        return local.payload();
    }

    if (local != null) l1.invalidate(key);

    CacheEnvelope<ProductDto> shared = l2.getEnvelope(key);
    if (acceptable(shared, minimumVersion, clock.instant())) {
        metrics.l2Hit();
        // L1 được giới hạn bằng cùng hardDeadline của shared.
        l1.put(key, shared);
        return shared.payload();
    }

    metrics.originLoad();
    CacheEnvelope<ProductDto> fresh =
        source.loadWithVersionAndDeadline(key, minimumVersion);

    if (!acceptable(fresh, minimumVersion, clock.instant())) {
        throw new ConsistencyUnavailableException("Insufficient freshness");
    }

    // Phải có guard version/generation nếu có writer/loader cạnh tranh.
    l2.putIfVersionAllows(key, fresh);
    l1.put(key, fresh);
    return fresh.payload();
}
~~~

Đây là **pseudocode kiến trúc**, không phải toàn bộ class có thể biên dịch độc lập: `l2`, `source`, `clock`, `metrics`, các exception và cơ chế `putIfVersionAllows` do ứng dụng triển khai. Khi dữ liệu có yêu cầu quyền riêng, cần kiểm tra authorization cho từng caller **trước khi trả cache hit**, và key phải phân tách tenant/currency/filter/permission context phù hợp.

### Có hai điều kiện độc lập

1. **Tuổi/metadata:** entry chưa vượt `hardDeadline` và đạt `minimumVersion`.
2. **Khả năng ghi cache an toàn:** không để loader cũ ghi lùi vào Redis/L1 nếu có commit hoặc invalidation xen giữa.

Đạt điều kiện 1 tại lúc đọc source **không đồng nghĩa** việc cache write muộn sau đó luôn an toàn. Cần generation/fencing hoặc compare-and-set/version-aware publication khi các thao tác cạnh tranh.

## 12. Spring Cache: annotation không tự phối hợp TTL xuyên L1/L2

Spring Cache cung cấp `@Cacheable`, `@CachePut`, `@CacheEvict` và các API `CacheManager`. Nhưng **hai CacheManager riêng** không tự tạo một hợp đồng nhất quán TTL giữa chúng:

~~~text
@Cacheable("products")
    |
    +--> CaffeineCacheManager?
    +--> RedisCacheManager?
~~~

Lựa chọn cache manager/provider quyết định vị trí entry, TTL và semantics. Cấu hình:

~~~java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30));

RedisCacheConfiguration.defaultCacheConfig()
    .entryTtl(Duration.ofMinutes(5));
~~~

**chỉ tạo hai thời hạn cấu hình**. Nó **không tự động** bảo đảm một entry được copy từ Redis lên Caffeine không vượt hardDeadline của bản Redis. Đặc biệt, `@Cacheable` không tự lưu `validatedAt` hoặc `sourceVersion`.

### Cần một component chịu trách nhiệm cho thứ tự tra cứu

Có thể tổ chức:

~~~text
Controller
    -> ProductReadService
         -> CachePolicy / FreshnessValidator
         -> Caffeine L1
         -> Redis L2
         -> ProductRepository / source
~~~

Hoặc tự cài một **Composite Cache** phù hợp Spring Cache API, nhưng phải xử lý rõ:

- Thứ tự `get`, `put`, `evict`, `clear` trên hai tầng.
- TTL khác nhau và envelope chứa deadline/version.
- `sync=true` nếu cần coalesce load theo key, phạm vi JVM hay toàn cụm.
- Hành vi khi L1 có bản cũ, L2 mới, hoặc L2 bị lỗi.
- Cache-aside miss, null/negative cache và update sau commit.

Không nên cho nhiều tầng **cùng một cache name** mà không định nghĩa logic tra cứu; `CompositeCacheManager` thiên về việc chọn manager cung cấp cache, không mặc nhiên thực hiện mô hình “L1 miss → L2 → source” cùng một hợp đồng TTL.

### Spring Data Redis và TTI

`entryTtl(Duration)` thường diễn tả thời hạn từ lúc entry được ghi, còn semantics time-to-idle có thể cần cấu hình/API riêng theo version. Nếu dùng read path gia hạn Redis TTL, **hardDeadline trong envelope vẫn phải được xác minh**. Không coi việc một request Spring Cache hit là bằng chứng rằng nguồn chưa thay đổi.

## 13. TTL và invalidation: hai lớp bảo đảm khác nhau

Giả sử sản phẩm 42 được cache tại 10:00 với hardDeadline 10:05, nhưng database commit giá mới lúc 10:02.

~~~text
10:00  L1 và L2 giữ product version 18.
10:02  Database commit product version 19.
10:02+ Sự kiện invalidation được phát sau commit.
10:02+ Redis xóa/generation đổi.
10:02+ Các JVM Caffeine cần xóa hoặc nhận version mới.
~~~

**TTL chỉ quy định thời gian có thể dùng bản sao kể từ một mốc**, không báo cho cache rằng nguồn đã đổi lúc 10:02. Nếu chỉ dựa vào TTL, các request trước hardDeadline vẫn có thể đọc version 18.

Một chính sách đầy đủ có thể gồm:

1. **Invalidation/update sau commit** khi biết nguồn thay đổi.
2. **TTL/hardDeadline** để giới hạn thời gian giữ bản trong trường hợp event trễ/mất (theo freshness contract).
3. **Version barrier** cho read-your-writes hoặc yêu cầu không đọc lùi.
4. **Nguồn đọc đủ mới** khi cache miss, tránh nạp bản cũ từ replica trễ.
5. **Kiểm soát race của loader** khi có nhiều request đồng thời.

Nếu nghiệp vụ yêu cầu mọi user đọc mới **ngay sau commit**, sự kiện bất đồng bộ và TTL không thể tự cam kết điều đó. Cần giao thức nhất quán/đường đọc tại nguồn phù hợp, hoặc contract chấp nhận khoảng trễ.

## 14. Invalidation trên L1 của nhiều instance

Một thay đổi được xử lý trên Redis L2 **không tự làm mất** giá trị trong các JVM khác:

~~~text
Instance A Caffeine: product:42 version 18
Instance B Caffeine: product:42 version 18
Redis L2:          product:42 version 18

Writer commit version 19.
DEL Redis L2 thành công.

Instance A/B Caffeine vẫn còn version 18 nếu không có thêm cơ chế.
~~~

Các lựa chọn phối hợp:

| Cơ chế | Phạm vi | Hạn chế chính |
| --- | --- | --- |
| TTL L1 ngắn | Tất cả instance theo thời gian của riêng mình | Chỉ tạo **giới hạn thời gian từ lần fill**, không xóa tức thì lúc commit |
| Pub/Sub invalidation | Đẩy event xóa local entry tới instance đang chạy | Subscriber rớt mạng có thể **mất message**, cần giải pháp missed event |
| Durable event / outbox / CDC | Có lưu vết, replay/retry theo nguồn | Có độ trễ xử lý; cần ordering/idempotency |
| Group generation trong key | Đổi namespace sau update | Mỗi instance phải biết generation đủ mới; key cũ còn tới TTL/eviction |
| Version check trên read | Từ chối entry thấp hơn mốc yêu cầu | Cần mốc version đáng tin, có thể tốn thêm kiểm tra |

**Không thể bảo đảm RYW chỉ bằng cách đặt “L1 TTL 10 giây”.** Người dùng vẫn có thể đọc bản cũ trong 10 giây sau khi ghi thành công. Nếu hợp đồng yêu cầu đọc mới ngay, dùng session minimum version và bypass cache chưa đủ mới.

## 15. Race: loader cũ quay lại sau khi L2 đã được làm mới

Một lỗi khác xảy ra dù mỗi tầng đều có TTL đúng:

~~~text
T1  Reader A L1+L2 MISS; bắt đầu đọc DB version 18.
T2  Writer B commit DB version 19.
T3  B invalidate Redis và phát event xóa L1.
T4  Reader C đọc nguồn mới và ghi L2 version 19.
T5  Reader A tải chậm hoàn tất và ghi L2 version 18.
T6  L1 khác lại promote version 18 nhưng có TTL hợp lệ.
~~~

Giới hạn TTL **không ngăn stale overwrite**. Một phiên bản cũ có thể được ghi vào cache rất muộn, rồi nhận một cửa sổ TTL **mới**, che giấu sự lỗi của thứ tự công bố.

### Các giải pháp phòng vệ

- **Generation/fencing:** loader đọc generation `g` trước khi tải; khi event đổi `g→g+1`, kết quả `g` không được công bố dưới key thế hệ mới.
- **Version-aware write:** không ghi đè version mới hơn bằng version thấp hơn; kiểm tra–ghi phải **nguyên tử trong store** khi cần bảo đảm.
- **Idempotent invalidation:** event có thể lặp hoặc đến trễ, không làm ghi lùi value mới.
- **Single-flight theo key:** giảm tải trùng khi miss, nhưng **không tự bảo đảm freshness**.
- **Primary/replica watermark:** nguồn vừa đọc phải có version/snapshot đủ mới; nếu không, cache miss lại nạp stale.

Để bảo vệ Redis, một lệnh `GET` rồi `SET` kiểm tra version ở client **không đủ nguyên tử** khi có writer khác xen giữa. Có thể dùng script Redis với format value/version được kiểm soát, hoặc thiết kế key generation để giảm race.

## 16. Trường hợp L2 không có entry nhưng L1 vẫn còn

L2 có thể mất entry do:

- TTL hết hạn.
- Eviction do `maxmemory`.
- Invalidation vì cập nhật nguồn.
- Chuyển namespace/schema version.
- Redis restart/failover hoặc sự cố dữ liệu.

Không phải mọi nguyên nhân đều có cùng nghĩa với L1. Ví dụ:

| Lý do L2 mất key | L1 có được tiếp tục trả value không? |
| --- | --- |
| **L2 TTL hết vì hard freshness deadline** | **Không** sau deadline cứng của cùng snapshot. |
| **L2 eviction chỉ vì thiếu dung lượng** | Có thể, nếu L1 value vẫn hợp lệ theo hardDeadline/version/quyền. |
| **L2 invalidation do DB update** | Không nên trả version cũ khi contract yêu cầu đã thấy update. |
| **L2 đổi schema namespace** | Không dùng value schema không tương thích cho đường đọc mới. |
| **L2 unavailable nhưng L1 còn fresh** | Có thể tiếp tục hit L1 nếu freshness/consistency vẫn được đáp ứng. |

**Điểm chính:** L2 không phải lúc nào cũng là “nguồn sự thật” cho sự hợp lệ của L1. Cần biết **lý do** và hợp đồng tuổi/version. Một L2 eviction vì memory không nhất thiết chứng minh L1 value stale; ngược lại, một L2 DEL vì DB update là tín hiệu quan trọng cần truyền tới L1.

## 17. Stale-while-revalidate và stale-if-error phải có hạn rõ

Một số hệ thống chấp nhận trả bản hơi cũ để giảm độ trễ hoặc chống lỗi nguồn:

**Stale-while-revalidate:** khi qua *soft deadline*, có thể trả giá trị tạm thời trong lúc một tác vụ nền kiểm tra/refresh. **Stale-if-error:** khi nguồn lỗi, có thể trả bản trước đó trong **khoảng grace đã định nghĩa**.

~~~text
validatedAt          = 10:00
softRefreshAt        = 10:03
hardFreshDeadline    = 10:05
staleGraceDeadline   = 10:06 (chỉ khi policy cho phép)

10:00..10:03: FRESH
10:03..10:05: có thể trigger refresh; vẫn phục vụ theo policy
10:05..10:06: STALE, chỉ trả trong chế độ fallback công khai
sau 10:06: không phục vụ bản này dù nguồn lỗi
~~~

Đây là **ví dụ**. Nếu hợp đồng chỉ cho phép dữ liệu cũ tối đa 5 phút, thì **không được** tự đặt stale grace tới 10:06 rồi vẫn gọi đó là “đáp ứng 5 phút”. Các tuyến đọc quyền, tồn kho chốt đơn, số dư/giá giao dịch có thể **không được phép stale**.

### Giữ bản cũ ở đâu?

Một cache tự xóa value khi hết TTL có thể **không còn dữ liệu để fallback**. Muốn stale-while-revalidate, hệ thống có thể dùng:

- Storage TTL dài hơn soft TTL nhưng **đường đọc tự kiểm tra freshness state**.
- Hai bản: fresh cache và stale fallback có deadline riêng, budget riêng.
- Cơ chế refresh của provider giữ old value có kiểm soát, nếu phù hợp semantics.

Tuyệt đối không dùng Redis `GETEX` hoặc Caffeine `expireAfterAccess` để gia hạn bản stale vô hạn mà không kiểm tra deadline cứng/stale grace.

## 18. TTL cho negative cache và kết quả rỗng

Cache nhiều tầng không chỉ chứa `FOUND`. Những kết quả sau có ngữ nghĩa khác nhau:

~~~text
FOUND(product)       -> nguồn xác nhận có product.
ABSENT(product)      -> nguồn xác nhận không tìm thấy.
EMPTY(searchResult)  -> query thành công nhưng không có phần tử.
ERROR(timeout)       -> không xác nhận được trạng thái nguồn.
~~~

**ABSENT** thường cần TTL ngắn hơn để tránh giữ 404 sau khi sản phẩm được tạo; **EMPTY** cũng cần chính sách tùy khả năng thay đổi membership; **ERROR** không được lặng lẽ biến thành ABSENT.

Ví dụ:

~~~text
L2 negative TTL = 30 giây kể từ lúc nguồn xác nhận ABSENT.
L1 negative TTL cap = 5 giây.
L1 nhận ABSENT từ L2 lúc L2 chỉ còn 2 giây.

Nếu muốn hard deadline không quá 30 giây:
  L1 TTL hiệu lực <= 2 giây (trừ biên an toàn).
~~~

Nếu ứng dụng tạo sản phẩm thành công ở giây thứ 10, phải invalidate negative entry ở cả tầng liên quan theo contract; không thể chờ 30 giây nếu read-your-writes yêu cầu người vừa tạo thấy sản phẩm.

Một response `404` không nhất thiết có ý nghĩa cacheable nếu đó là lỗi permission masking hoặc phụ thuộc user. Key và policy phải phân tách đúng tenant, quyền và scope.

## 19. Capacity và eviction ảnh hưởng cách chọn TTL

Tầng L1 thường có ngân sách heap nghiêm ngặt; tầng L2 dùng RAM Redis theo instance/cluster. Một TTL dài **không bảo đảm** entry sẽ được giữ tới deadline nếu cache đầy:

| Tầng | Giới hạn phổ biến | Hệ quả |
| --- | --- | --- |
| Caffeine L1 | `maximumSize` hoặc `maximumWeight` | Entry bị loại sớm, giảm hit L1 nhưng không nhất thiết tăng DB QPS nếu L2 hit |
| Redis L2 | `maxmemory` + `maxmemory-policy` | L2 miss tăng, có thể đẩy source QPS lên cao |
| Nhiều JVM Caffeine | Mỗi instance một budget riêng | Tổng footprint gần bằng tổng các cache local; warm-up lặp |

Đặt TTL L1 ngắn quá có thể khiến Redis QPS tăng; đặt dài quá có thể làm invalidation fan-out khó hơn và tăng độ cũ. Đặt TTL Redis dài có thể cải thiện hit L2 nhưng tăng RAM và stale risk nếu thiếu invalidation/version. Đặt TTL ngắn ở cả hai tầng có thể tạo cache churn mà chưa chắc giúp correctness.

Đừng tối ưu dựa riêng vào hit rate. Cần đo **origin loads**, memory/eviction, stale incidents, chi phí Redis request và p95/p99 end-to-end.

## 20. Tính toán lợi ích và tải theo từng tầng

Giả sử:

~~~text
Tổng read QPS:                 Q = 1.000 / giây
L1 hit rate trên mọi request: h1 = 90%
L2 hit rate trên request MISS L1: h2 = 80%
~~~

Khi đó:

\[
\mathrm{L2\ read\ QPS} = Q(1-h_1)
= 1{,}000\times 0.10 = 100
\]

\[
\mathrm{Origin\ load\ QPS}
= Q(1-h_1)(1-h_2)
= 1{,}000\times 0.10\times 0.20 = 20
\]

Với các giả định đơn giản về độ trễ:

~~~text
L1 lookup: 0,5 ms cho mọi request.
Redis lookup: thêm 3 ms khi L1 miss.
Origin load: thêm 50 ms khi cả L1 và L2 miss.
~~~

Thời gian trung bình xấp xỉ:

\[
E[L]\approx 0.5 + (1-0.9)\times 3
+ (1-0.9)(1-0.8)\times 50
= 1.8\ \mathrm{ms}
\]

Đây là **mô hình minh họa**, bỏ qua serialization, queue, fan-out, timeout, ghi cache và concurrency. Không thể suy p95/p99 bằng cùng phép tính trung bình.

### Đổi TTL tác động tới các tỷ lệ như thế nào?

- TTL L1 ngắn hơn có thể **giảm h1**, làm Redis QPS tăng.
- TTL L2 ngắn hơn hoặc bị eviction nhiều làm **giảm h2**, khiến origin load tăng.
- TTL L1 dài hơn có thể tăng **h1**, nhưng nếu thiếu version/invalidation sẽ tăng rủi ro stale.
- TTL L2 dài hơn có thể tăng **h2**, nhưng origin data freshness vẫn cần hard deadline và invalidation.

**Điều kiện quan trọng:** `h2` là tỷ lệ hit **có điều kiện trên tập request đã miss L1**. Không được dùng hit rate L2 tính trên một tập request khác rồi nhân trực tiếp mà không chuẩn hóa định nghĩa.

## 21. Kiểm thử TTL nhiều tầng theo dòng thời gian

Không nên chỉ test “set key → sleep vài giây → get”. Cần kiểm thử **promote khi L2 sắp hết hạn**, thay đổi nguồn, multi-instance và lỗi cache. Có thể dùng fake ticker/clock trong unit test cho logic TTL, và test Redis thật riêng cho TTL thực tế.

### Ma trận kiểm thử quan trọng

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| L2 còn 1 giây TTL, L1 cap 30 giây | L1 không phục vụ bản này thêm đủ 30 giây vượt hard deadline |
| L1 entry vừa được fill nhưng envelope đã quá hardDeadline | Không trả như fresh, bất kể L1 TTL cấu hình |
| L2 dùng `GETEX` gia hạn idle TTL, hardDeadline đã hết | Không dùng bản cũ chỉ vì PTTL còn lớn |
| L1 `expireAfterAccess` được hit liên tục | Không vượt hardDeadline nếu nghiệp vụ buộc tái xác minh |
| L2 eviction vì RAM nhưng L1 còn fresh | L1 có thể tiếp tục dùng theo policy; không coi L2 eviction là sự kiện nguồn đổi |
| DB commit version 19, Redis `DEL`, L1 instance B còn 18 | Không trả 18 cho read yêu cầu minVersion 19 |
| Loader cũ ghi version 18 sau writer 19 | Không ghi lùi bản mới hơn nếu có version-aware write/fencing |
| L2 miss, loader đọc replica version 18 sau commit 19 | Không trả 18 cho read yêu cầu version 19 |
| Redis read lỗi, L1 còn đủ mới | Có thể trả L1 theo contract; tránh biến Redis exception thành miss vô hạn |
| Redis write lỗi sau load nguồn thành công | Tách lỗi cache population khỏi lỗi nguồn; policy trả dữ liệu rõ |
| Source trả `ABSENT`, sau đó INSERT record | Negative entries bị invalidate/kiểm tra version đúng |
| TTL sau ghi và TTL sau truy cập kết hợp | Xác minh idle timeout không kéo dài tuổi tuyệt đối |
| Nhiều key warm đồng loạt | Jitter/refresh/single-flight giúp hạn chế dồn tải sau expiration |
| L1/L2 cùng có key nhưng khác cache schema | Không deserialize hoặc trả nhầm payload version |
| Tenant A/B cùng product ID | Key và quyền cô lập; không chia sẻ nội dung chéo tenant |

### Test edge case: promote một giây trước deadline

~~~text
Given:
  L2 envelope hardDeadline = t=300s.
  L1 TTL cap = 30s.
  L1 hiện không có key.
When:
  tại t=299s, L1 promote envelope từ Redis.
Then:
  ở t=299.5s entry có thể vẫn FRESH.
  ở t=300s entry không còn hợp lệ theo hardDeadline.
  ở t=310s tuyệt đối không được trả envelope cũ như FRESH.
~~~

Đây là test bắt được lỗi **reset TTL khi promote** mà một test đọc cache thông thường dễ bỏ sót.

### Test concurrency sau invalidation

~~~text
T1  Reader A bắt đầu nguồn version 18, giữ kết quả bằng latch.
T2  Writer B commit version 19.
T3  B invalidate/bump generation.
T4  Reader C nạp version 19 vào L2 và L1.
T5  Thả A cho ghi version 18.
Assert:
  bản 19 không bị ghi đè bởi 18,
  request minVersion=19 không trả 18,
  TTL của 18 không được đặt mới để che lấp dữ liệu cũ.
~~~

Test trên **cùng JVM** chưa đủ khi production có nhiều instance; test integration phải bao phủ đường phát/nhận invalidation và cache local của node khác.

## 22. Quan sát vận hành và cảnh báo

| Chỉ số | Ý nghĩa |
| --- | --- |
| `l1_hit_total` / `l1_miss_total` | L1 có giảm network hop như kỳ vọng? |
| `l2_hit_total` / `l2_miss_total` trên L1 miss | Redis có giảm origin load không? |
| `origin_load_total` / latency/error | Nguồn chịu bao nhiêu tải sau hai tầng? |
| `cache_entry_age_seconds` | Tuổi entry tại từng tầng, không nhầm với tuổi snapshot |
| `source_snapshot_age_seconds` | Tuổi kể từ mốc nguồn được xác minh/snapshot, nếu metadata đáng tin |
| `hard_deadline_reject_total` | Bao nhiêu bản có key nhưng không thể phục vụ do quá tuổi |
| `version_barrier_reject_total` | Bao nhiêu entry không đạt minVersion của read |
| `ttl_clamp_total` / duration | Bao nhiêu lần L1 TTL bị chặn bởi deadline chung |
| `commit_to_invalidation_lag` | Event sau commit đến L2/L1 trễ bao lâu |
| `l1_invalidation_received_total` | Node nào có thể bỏ lỡ sự kiện |
| Redis `used_memory`, `evicted_keys` | Áp lực dung lượng và eviction L2 |
| Caffeine estimated size/weight và heap/GC | Áp lực bộ nhớ L1 mỗi instance |
| API read p50/p95/p99, stale incidents | Cân bằng latency và tính đúng đắn |
| `singleflight_join_total`, retry/circuit status | Khi L1/L2 cùng miss, có dồn tải không? |

Đặc biệt nên quan sát **độ trễ giữa source commit và mọi tầng cache ngừng phục vụ bản cũ**, không chỉ thời gian `DEL` tại Redis. `DEL` thành công không nói lên rằng Caffeine trên các instance khác đã xử lý.

Không gắn cache key, user ID hoặc tenant ID cardinality cao làm label metric. Có thể tổng hợp theo nhóm cache, service, region, kết quả và loại nguyên nhân stale; log điều tra phải tôn trọng yêu cầu bảo mật.

## 23. Tình huống thực hành

### Bài A — Hai TTL khác nhau

Redis L2 ghi value lúc 09:00 với TTL 5 phút. Caffeine L1 có TTL 2 phút. L1 miss lúc 09:04:50, rồi lấy value từ Redis. Nếu L1 đặt mới TTL 2 phút cho value, dữ liệu có thể được trả tới lúc nào? Nên xử lý thế nào?

**Gợi ý:** L1 có thể tiếp tục hit tới khoảng **09:06:50**, vượt deadline L2 09:05. Phải chặn theo **thời gian còn lại/hardDeadline**; nếu có margin an toàn, hết hạn L1 trước 09:05.

### Bài B — Redis gia hạn TTL khi đọc

Redis sử dụng `GETEX key EX 300` trên mọi L1 miss. Một key nóng không khi nào idle đủ 300 giây. Vì sao `PTTL key=290` không chứng minh dữ liệu đủ mới?

**Gợi ý:** PTTL phản ánh **idle/storage TTL vừa được gia hạn**, không phải tuổi từ lần source validation. Cần `hardDeadline`/version/invalidation riêng.

### Bài C — TTL L1 ngắn có đảm bảo RYW?

L1 TTL 10 giây, L2 TTL 300 giây. Người dùng vừa cập nhật giá, DB commit version 19; instance khác vẫn giữ L1 version 18. Có thể dùng riêng TTL 10 giây để bảo đảm người dùng đọc thấy dữ liệu vừa ghi ngay không?

**Gợi ý:** không. Có thể trả stale trong 10 giây. Dùng minVersion, invalidation đồng bộ hoặc đọc nguồn đủ mới theo contract.

### Bài D — L2 bị eviction

Redis loại key vì đạt `maxmemory`; L1 vẫn còn bản trong hardDeadline và source chưa có tín hiệu đổi. L1 bắt buộc xóa ngay chỉ vì L2 không còn key không?

**Gợi ý:** không nhất thiết. Redis eviction phản ánh pressure, không chứng minh nguồn thay đổi. Chính sách có thể cho L1 tiếp tục hit nếu value hợp lệ.

### Bài E — Stale repopulation

Loader A đã đọc version 18, writer B commit version 19 và invalidate, sau đó A ghi version 18 vào Redis. TTL L1 20 giây, L2 300 giây có giải quyết lỗi không?

**Gợi ý:** không. TTL chỉ đặt thời gian tồn tại cho bản đã ghi. Cần version-aware CAS/generation/fencing và nguồn đọc đủ mới.

### Bài F — Tính QPS

Hệ thống có 2.000 read/giây, L1 hit rate 85%, L2 conditional hit rate 90% trong số lần miss L1. Bỏ qua retry, mỗi miss cả hai tầng sinh một source load. Redis read QPS và source QPS xấp xỉ bao nhiêu?

**Gợi ý:** Redis ≈ `2000 × 0,15 = 300` read/s; nguồn ≈ `300 × 0,10 = 30` load/s. Khi đổi TTL, hai hit rate có thể thay đổi đồng thời.

### Bài G — Query tổng hợp

Trang tìm kiếm có `sourceVersion=19` vì tất cả row đang trả đều có version 19, nhưng một sản phẩm mới vừa được INSERT chưa xuất hiện trong danh sách. Có đủ bằng chứng query đạt watermark 19 không?

**Gợi ý:** không. Version của những row có mặt **không chứng minh query membership, sort, pagination** đã áp dụng toàn bộ thay đổi. Cần snapshot/query watermark hoặc generation của nhóm dữ liệu.

### Bài H — Stale-if-error

Ứng dụng hứa không bao giờ phục vụ snapshot quá 5 phút, nhưng khi Redis/DB lỗi lại cho phép stale-if-error thêm 2 phút. Có thể tuyên bố vẫn giữ SLO “không cũ quá 5 phút” không?

**Gợi ý:** không. Grace 2 phút làm giới hạn thực thành 7 phút từ mốc đã chọn; phải đổi contract hoặc không trả stale sau 5 phút.

## 24. Checklist thiết kế production

- [ ] Từng tầng được xác định rõ: L1 Caffeine/JVM, L2 Redis/cluster, nguồn có thẩm quyền và phạm vi chia sẻ.
- [ ] Phân biệt TTL entry, TTL idle, source validation time, source version và hard freshness deadline.
- [ ] Khi promote L2 → L1, không **reset tuổi nguồn**; TTL L1 bị chặn bởi deadline hợp lệ còn lại.
- [ ] Nếu có Redis `GETEX`/Caffeine `expireAfterAccess`, có hard deadline riêng khi dữ liệu cần tái xác minh.
- [ ] Metadata tuổi/version được lưu **cùng value** hoặc đọc bằng giao thức nhất quán; tránh race GET + PTTL.
- [ ] Có chính sách safety margin/clock skew và xử lý deadline đã qua.
- [ ] Không đồng nhất TTL L2 với độ mới nghiệp vụ nếu nguồn có replica lag hoặc snapshot cũ.
- [ ] Có invalidation/update đúng **sau commit**, xét các key dẫn xuất, query membership và mọi tầng cache.
- [ ] Tất cả JVM nhận được event hoặc có TTL/version/reconciliation để xử lý missed notification.
- [ ] Read-your-writes dùng minVersion/nguồn đọc đủ mới, không chỉ trông vào TTL ngắn.
- [ ] Có cách ngăn stale loader ghi lùi kết quả sau invalidation: generation, version-aware write hoặc fencing.
- [ ] Phân loại FOUND/ABSENT/EMPTY/ERROR; dùng negative TTL phù hợp và invalidation khi tạo đối tượng.
- [ ] Có capacity/eviction theo từng tầng; không coi TTL là cam kết entry sẽ luôn tồn tại.
- [ ] Warm-up, TTL jitter, single-flight và backpressure hạn chế miss hàng loạt.
- [ ] Stale-while-revalidate/stale-if-error có soft/hard/grace deadlines và contract công khai.
- [ ] Spring Cache manager/composite layer có semantics rõ, được kiểm thử với success/failure, multi-instance và transaction.
- [ ] Test promote sát hardDeadline, Redis TTL trượt, replica lag và concurrent update.
- [ ] Đo hit L1/L2 riêng, origin QPS, p95/p99, expiry clamp, stale reject, invalidation lag, memory/eviction.

## Tổng kết

**Phối hợp TTL giữa các tầng** không thể chỉ là đặt “Caffeine L1 30 giây, Redis L2 5 phút”. Khi cùng snapshot đi từ nguồn → Redis → Caffeine ở **những thời điểm khác nhau**, mỗi lần `put` có thể vô tình **cấp thêm tuổi** cho dữ liệu cũ. Cách thiết kế chắc chắn hơn là mang **sourceVersion/validatedAt/hardDeadline** cùng value và bắt mọi tầng **không vượt cùng hạn cứng**; TTL L1 khi promote phải bị chặn bởi **thời gian hợp lệ còn lại**, không reset toàn bộ thời hạn. Với Redis TTL trượt hay Caffeine hết hạn sau truy cập, hard deadline càng quan trọng vì key nóng có thể tồn tại vô hạn theo idle timeout.

Giới hạn tuổi từ lần xác minh nguồn vẫn **khác** cam kết dữ liệu luôn đồng bộ tức thời với database. Để xử lý cập nhật nguồn, hệ thống còn cần **invalidation sau commit, version barrier, chống stale repopulation, nguồn đọc đủ mới và phát sự kiện tới mọi instance**. Chọn TTL cùng capacity/eviction, warm-up, single-flight và stale fallback theo mức nhất quán chấp nhận được; đánh giá bằng **độ mới thực tế, số stale read, Redis/origin QPS, p95/p99 và bộ nhớ của từng tầng**, không chỉ hit rate.
