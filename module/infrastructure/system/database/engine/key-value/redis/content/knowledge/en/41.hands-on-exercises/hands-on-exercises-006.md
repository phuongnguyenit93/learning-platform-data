# Xây cache-aside có chống stampede và negative caching

Bài thực hành xây một dịch vụ đọc sản phẩm theo mô hình cache-aside: đọc Redis trước, khi miss thì tải từ nguồn sự thật rồi ghi cache. Bạn sẽ bổ sung cơ chế phối hợp khi nhiều request cùng miss và lưu tạm kết quả “không tồn tại” để tránh lặp những truy vấn nguồn không cần thiết.

Mục tiêu không chỉ là thấy cache hit. Chương trình phải phân biệt một sản phẩm không tồn tại với lỗi database, giới hạn thời gian chờ, không để worker hết lease ghi đè kết quả của worker mới và nêu được giới hạn nhất quán với nguồn dữ liệu.

Ví dụ lấy Redis 7.2, Java 17, Jedis 5.1 và JSON làm mốc. Thực hiện trên Redis và nguồn dữ liệu thử có thể điều khiển, trong namespace riêng của bài.

## 1. Yêu cầu nghiệm thu

Dịch vụ cần đáp ứng:

1. Cache hit không gọi nguồn sản phẩm.
2. Nhiều request cùng miss một key được phối hợp để giảm các lượt tải trùng.
3. Cơ chế phối hợp có hiệu lực giữa hai instance ứng dụng trong ca không lỗi, không chỉ trong một Map cục bộ.
4. Không tồn tại hợp lệ được cache bằng một trạng thái tường minh.
5. Lỗi, timeout hoặc từ chối truy cập ở nguồn không bị cache thành “không tồn tại”.
6. Khóa nạp có thời hạn và owner token; worker cũ không xóa khóa của worker mới.
7. Worker mất quyền nạp không được publish kết quả vào cache qua đường publish đã bảo vệ.
8. Request và retry/chờ có deadline hữu hạn.
9. Có kiểm tra hành vi khi dữ liệu được tạo/cập nhật trong lúc cache còn kết quả cũ.

Bài cơ sở dùng cache có độ cũ được chấp nhận theo hợp đồng. Nó chưa hứa nhất quán tức thời giữa database và Redis hoặc chỉ có đúng một lời gọi nguồn trong mọi mô hình sự cố.

## 2. Stampede và negative caching giải quyết hai vấn đề khác nhau

### Stampede

Khi một key nóng miss hoặc hết hạn, nhiều request cùng đọc nguồn:

```text
100 request -> Redis miss cùng key
100 request -> database/API cùng tải một sản phẩm
```

Một lần hết hạn có thể gây tải nguồn cao hơn nhiều trạng thái cache đã ấm.

### Negative caching

Một ID không tồn tại có thể bị hỏi lặp lại. Nếu mỗi miss đều gọi database rồi không lưu gì, cùng một ID tiếp tục gây truy vấn vô ích.

Negative caching lưu một kết quả vắng mặt có thời hạn ngắn. Nó không thay thế rate limit cho rất nhiều ID ngẫu nhiên khác nhau và không giải quyết một nguồn dữ liệu đang lỗi.

TTL jitter giảm việc nhiều key cùng hết hạn một lúc, nhưng không tự ngăn nhiều request cùng đổ vào đúng một key vừa miss. Cần một cơ chế phối hợp bổ sung.

## 3. Chốt hợp đồng cache trước khi triển khai

Một cấu hình minh họa:

| Thuộc tính | Giá trị/hành vi của bài |
|---|---|
| Nguồn sự thật | ProductSource có thể trả có dữ liệu, không tồn tại hoặc lỗi |
| Giá trị dương | TTL ngẫu nhiên từ 60 tới 75 giây |
| Giá trị âm | TTL ngẫu nhiên từ 3 tới 5 giây |
| Fill lease | 3 giây |
| Budget nguồn | Không quá 1 giây và không vượt deadline còn lại |
| Budget request | Ví dụ 2 giây, phải khớp timeout các lớp dưới |
| Waiter | Poll có khoảng chờ/jitter và deadline, không quay vòng nóng |
| Redis lỗi | Bản cơ sở trả lỗi có phân loại; không tự gọi nguồn vô hạn |

Đây là giá trị thực hành để dễ quan sát, không phải cấu hình chung cho production.

TTL entry được tính từ lúc publish. Giới hạn độ cũ nghiệp vụ còn phụ thuộc race giữa load và cập nhật nguồn; không tự suy ra một entry TTL năm giây đồng nghĩa mọi thay đổi database luôn được thấy trong đúng năm giây.

Kiểm tra quyền người dùng cuối trước khi trả dữ liệu theo mô hình bảo mật của dịch vụ. Nếu kết quả khác theo tenant, locale hoặc phạm vi hiển thị, key và hợp đồng phải phân biệt những yếu tố đó.

## 4. Tách key dữ liệu khỏi key phối hợp

Ví dụ:

```text
cache:{tenant-42|product-815}:value:v1
cache:{tenant-42|product-815}:fill-lock:v1
```

Key dữ liệu chứa envelope JSON. Key fill-lock chứa một token ngẫu nhiên cho từng lượt nạp.

Cùng hash tag giúp hai key ở cùng slot, phục vụ script publish/unlock có nhiều key trong Redis Cluster. Key builder phải chuẩn hóa hoặc giới hạn tenant/product ID để đầu vào không phá delimiter hoặc hash tag.

Không ghi tạm ABSENT vào key dữ liệu để báo đang load. Waiter có thể hiểu nhầm sản phẩm không tồn tại trong khi nguồn chưa trả lời.

Không đưa password, token truy cập hoặc dữ liệu bí mật vào tên key. Namespace và version phải được quản lý cùng serializer.

## 5. Dùng envelope cho kết quả dương và âm

Ví dụ dữ liệu dương:

```json
{
  "schemaVersion": 1,
  "state": "FOUND",
  "product": {
    "id": "815",
    "displayName": "Compact keyboard",
    "version": 7
  }
}
```

Ví dụ dữ liệu âm:

```json
{
  "schemaVersion": 1,
  "state": "ABSENT",
  "product": null
}
```

Reader phải validate:

- Phiên bản được hỗ trợ.
- State thuộc tập được định nghĩa.
- FOUND có product hợp lệ và đúng phạm vi ID/tenant.
- ABSENT không mang một payload mâu thuẫn.

Key không tồn tại là cache miss. Key tồn tại với ABSENT là negative hit. JSON không giải mã được là lỗi dữ liệu cache, không mặc nhiên là một sản phẩm không tồn tại.

Có thể biểu diễn Java:

```java
public record ProductView(String id, String displayName, long version) {
}

public record CacheEntry(
        int schemaVersion,
        String state,
        ProductView product) {

    public static CacheEntry found(ProductView product) {
        return new CacheEntry(1, "FOUND", product);
    }

    public static CacheEntry absent() {
        return new CacheEntry(1, "ABSENT", null);
    }
}
```

ObjectMapper/serializer phải được cấu hình rõ. Generic type hoặc tên class không tự tạo một hợp đồng JSON tương thích giữa các phiên bản.

## 6. Thuật toán tổng thể

```text
Đọc cache
    nếu FOUND: trả product
    nếu ABSENT: trả kết quả không tồn tại
    nếu miss:
        thử lấy fill-lock với token riêng và lease hữu hạn

Nếu không lấy được lock:
    chờ ngắn có jitter trong deadline
    đọc cache lại
    tiếp tục theo giới hạn

Nếu lấy được lock:
    đọc cache lại
    nếu đã có entry: dùng entry đó
    nếu vẫn miss:
        tải nguồn trong budget và giới hạn concurrency
        tạo FOUND hoặc ABSENT từ kết quả hợp lệ
        publish nếu vẫn giữ đúng token
        trả kết quả theo trạng thái publish
    dọn lock bằng compare-and-delete trong đường cleanup
```

Double-check sau khi lấy lock là cần thiết: request khác có thể vừa publish giữa lần miss đầu và lúc bạn lấy được lease.

Không giữ một Jedis mượn từ pool trong toàn bộ lúc gọi database hoặc ngủ chờ. Mỗi thao tác Redis nên có phạm vi tài nguyên ngắn trừ khi thật sự cần trạng thái theo connection.

## 7. Lấy lock bằng một lệnh có NX và thời hạn

Với Jedis:

```java
import java.util.UUID;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

String token = UUID.randomUUID().toString();
boolean acquired;
try (Jedis jedis = pool.getResource()) {
    String reply = jedis.set(
            lockKey,
            token,
            SetParams.setParams().nx().px(3000));
    acquired = "OK".equals(reply);
}
```

NX và PX phải nằm trong cùng thao tác phù hợp. Nếu SETNX rồi mới EXPIRE bằng hai lệnh, tiến trình có thể chết sau khi tạo lock mà chưa gắn hạn.

Token phải riêng cho mỗi lượt sở hữu. Tên instance cố định không đủ để phân biệt các thế hệ lease của cùng instance.

Lease không tự dừng một loader bị pause rồi tỉnh lại. Sau khi lock hết hạn, một loader mới có thể lấy quyền trong khi loader cũ vẫn đang làm việc. Vì vậy, publish và unlock phải kiểm tra token ở phía Redis.

## 8. Publish chỉ khi vẫn là owner

Script nhận:

```text
KEYS[1]: fill-lock
KEYS[2]: data key
ARGV[1]: owner token
ARGV[2]: JSON đã encode/validate
ARGV[3]: TTL dữ liệu theo mili giây
```

```lua
local ttl = tonumber(ARGV[3])
if ttl == nil
    or ttl < 1
    or ttl > 120000
    or ttl ~= math.floor(ttl) then
    return redis.error_reply('INVALID_CACHE_TTL')
end

if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0
end

redis.call('SET', KEYS[2], ARGV[2],
           'PX', string.format('%.0f', ttl))
redis.call('DEL', KEYS[1])
return 1
```

Trả 1 nghĩa là script đã đi qua nhánh publish theo hợp đồng; trả 0 nghĩa token không còn phù hợp và worker không được ghi dữ liệu qua nhánh này.

Giới hạn TTL hai phút là ràng buộc fixture để phát hiện giá trị sai, không phải giới hạn Redis. Payload vẫn phải được Java kiểm tra schema và kích thước trước khi gọi.

Script thực hiện nguyên tử đối với các client khác trong phạm vi Redis, nhưng không có rollback tổng quát cho mọi lỗi runtime. Credential, kiểu key và quyền lệnh cần được kiểm thử. Nó cũng không bao trùm một transaction database bên ngoài.

## 9. Unlock bằng compare-and-delete

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Không dùng DEL lock vô điều kiện trong `finally`.

Tình huống cần tránh:

```text
A lấy token A
A bị pause tới khi lease hết hạn
B lấy token B
A tỉnh lại và DEL lock
B mất khóa dù B đang là owner hợp lệ
```

Compare-and-delete ngăn A xóa token B. Publish thành công đã xóa lock của A, nên cleanup sau đó có thể trả 0 bình thường.

Nếu cleanup Redis lỗi, cần ghi metric/log phù hợp và dựa vào lease hữu hạn cho khả năng khôi phục, không che mất lỗi chính của nguồn bằng một ngoại lệ cleanup không được quản lý. Không vì cleanup lỗi mà tự coi dữ liệu là ABSENT.

## 10. Khung service Java cần triển khai

Một khung logic, dùng các helper do bài thực hành định nghĩa:

```java
Optional<ProductView> find(ProductKey key, Deadline deadline) {
    while (deadline.hasTimeLeft()) {
        Optional<CacheEntry> cached = entries.readAndValidate(key);
        if (cached.isPresent()) {
            return decodeLookupResult(cached.get());
        }

        String token = UUID.randomUUID().toString();
        if (!locks.tryAcquire(key.lockKey(), token, leaseMillis)) {
            waits.pauseWithinDeadlineWithJitter(deadline);
            continue;
        }

        try {
            cached = entries.readAndValidate(key);
            if (cached.isPresent()) {
                return decodeLookupResult(cached.get());
            }

            Optional<ProductView> loaded = source.findWithinBudget(
                    key.tenant(), key.productId(),
                    deadline.remainingCappedAt(sourceBudget));

            CacheEntry entry = loaded
                    .map(CacheEntry::found)
                    .orElseGet(CacheEntry::absent);
            String json = codec.encodeAndValidate(entry);
            long ttlMillis = ttlPolicy.choose(entry);

            boolean published = locks.publishIfOwner(
                    key, token, json, ttlMillis);
            if (published) {
                return loaded;
            }
            // Mất lease: đọc lại theo deadline, không publish muộn.
        } finally {
            locks.releaseIfOwnerWithObservedCleanup(key.lockKey(), token);
        }
    }
    throw new CacheLoadDeadlineExceededException();
}
```

Đây là mã khung, không phải các API Redis/Spring có sẵn. Người học cần hiện thực các helper và định nghĩa lỗi, budget, metric, serializer cùng vòng đời pool.

`findWithinBudget` phải thật sự áp dụng timeout và giới hạn tải ở nguồn, không chỉ nhận một Duration rồi bỏ qua. Timeout ở caller không chắc hủy ngay công việc bên dưới.

Với service đồng bộ, chờ waiter hữu hạn có thể giữ thread theo mô hình đã chọn. Không bê một Thread.sleep vào event loop của luồng reactive. Bản reactive phải nối publisher và trì hoãn theo API không chặn phù hợp.

## 11. Negative caching chỉ từ kết quả vắng mặt hợp lệ

Bảng chính sách:

| Kết quả nguồn | Ghi cache? |
|---|---|
| Có ProductView hợp lệ | FOUND với TTL dương |
| Nguồn trả không tồn tại theo hợp đồng | ABSENT với TTL âm ngắn |
| Database timeout | Không ghi ABSENT |
| HTTP 5xx hoặc mất kết nối | Không ghi ABSENT |
| Lỗi xác thực/phân quyền nguồn | Không tự đổi thành không tồn tại |
| Payload nguồn sai schema | Báo lỗi theo chính sách, không giả làm vắng mặt |

Nhiều request cho một ID thật sự không tồn tại sẽ được negative hit trong vài giây. Nhưng nhiều ID ngẫu nhiên khác nhau vẫn có thể tạo nhiều miss và nhiều lock khác nhau. Cần hạn mức, validation ID hoặc bảo vệ nguồn theo toàn dịch vụ nếu đó là pattern thực tế.

Nếu kết quả không tồn tại phụ thuộc người xem, key và thiết kế bảo mật phải phù hợp. Một negative entry chung không được làm lộ hoặc che dữ liệu giữa các phạm vi người dùng khác nhau ngoài ý định.

## 12. Chống stampede không có nghĩa chỉ một loader trong mọi lỗi

Trong ca không lỗi và loader hoàn tất trong lease, một key miss có thể chỉ cần một lượt gọi nguồn trong khi các waiter dùng kết quả được publish.

Nếu A bị pause quá lease, B có thể lấy quyền và gọi nguồn. Hai lời gọi nguồn có thể chồng lấn. Token giúp hạn chế việc publish/unlock sai thế hệ, không tự hủy công việc cũ hoặc chứng minh chỉ có một tác dụng phụ ngoài Redis.

Nếu source là thao tác đọc đắt, giới hạn tổng concurrency vẫn cần thiết. Nếu source còn có tác dụng phụ, cần idempotency và ranh giới nghiệp vụ riêng.

Lease nên có dư địa so với thời gian tải/encode/publish hợp lệ, nhưng không chọn quá dài đến mức một loader chết làm mọi request chờ ngoài SLO. Test phải có cả trạng thái bình thường và mất lease.

## 13. Cập nhật nguồn và invalidation còn có race

Khi sản phẩm được cập nhật hoặc tạo mới, một lựa chọn là evict entry sau khi transaction nguồn commit. Điều này giúp lần đọc kế tiếp tải lại, bao gồm xóa negative entry khi ID vừa được tạo.

Nhưng có một race:

```text
A đang load dữ liệu cũ hoặc kết quả không tồn tại
B commit dữ liệu mới và evict cache
A publish kết quả đã đọc trước đó
```

A vẫn có thể giữ đúng fill token nên script publish không tự ngăn race với database. Token chỉ điều phối các loader theo lock đó; nó không phải version của nguồn sự thật.

Bài cơ sở phải nêu rõ độ cũ được chấp nhận. Bài nâng cao có thể dùng version/generation, quy trình invalidation có thứ tự và đối soát bền vững. Khi đó phải kiểm tra cả ranh giới commit database và phát invalidation; không tuyên bố mọi race biến mất chỉ vì thêm một số version vào JSON.

Một entry âm có TTL tối đa năm giây từ lúc ghi vẫn có thể được nạp sau một cập nhật nguồn trong race trên. Đánh giá mức cũ nghiệp vụ cần bao gồm cả cửa sổ load và chính sách invalidation.

## 14. Thực hành A: cache hit và miss bình thường

Chuẩn bị ProductSource kiểm soát được, có bộ đếm số lần truy vấn và dữ liệu cố định.

1. Chọn một product key fixture mới.
2. Nguồn có ProductView version 1.
3. Gọi service một lần, xác minh trả đúng view và số lần nguồn bằng 1.
4. Gọi thêm nhiều lần trước TTL, số lần nguồn không tăng.
5. Đọc Redis để xác minh JSON FOUND, TTL và lock đã được giải phóng theo trạng thái cuối.

Không dùng nguồn mock tự trả cache hit thay Redis ở bài tích hợp. Cần dùng client, serializer và script thật để kiểm tra đường lưu trữ.

## 15. Thực hành B: nhiều request cùng miss trên hai instance

Dựng hai service instance có tài nguyên Java riêng nhưng cùng Redis và cùng nguồn fixture.

Quy trình:

1. Bảo đảm key dữ liệu và lock của lượt thử chưa có.
2. Dùng cổng bắt đầu để phát một tập request hữu hạn, ví dụ 50 request trên mỗi instance.
3. Làm nguồn chậm một khoảng được kiểm soát nhưng nhỏ hơn budget/lease.
4. Chờ tất cả request theo deadline.
5. Kiểm tra dữ liệu đúng, không có hàng đợi vô hạn và số lượt nguồn phù hợp với ca không lỗi.

Trong fixture không lỗi, không hết lease và mọi waiter đủ deadline, mục tiêu có thể là một lượt load nguồn cho key. Ghi rõ những điều kiện đó khi đánh giá số đếm.

Một ConcurrentHashMap single-flight trong một instance không tự chứng minh điều phối giữa hai instance. Nó có thể là lớp tối ưu bổ sung để giảm poll Redis cục bộ, nhưng không thay thế test nhiều tiến trình logic.

## 16. Thực hành C: negative caching và tạo mới

Với một ID không tồn tại:

1. Gọi lần đầu, nguồn trả vắng mặt hợp lệ.
2. Xác minh JSON ABSENT và TTL ngắn.
3. Gọi lại nhiều lần trong TTL, không gọi nguồn lặp theo hợp đồng.
4. Chờ có deadline tới khi entry hết hạn rồi xác minh có thể tải nguồn lại.

Sau đó thử tạo sản phẩm:

```text
đã có ABSENT
commit sản phẩm mới ở nguồn
evict key dữ liệu theo quy trình
đọc lại -> có thể thấy FOUND mới khi không có race load/update
```

Thêm một ca chủ động điều phối race ở phần trước để làm lộ giới hạn của phiên bản cơ sở. Không chỉ kiểm tra thứ tự thuận lợi rồi kết luận tạo mới luôn được thấy tức thì.

## 17. Thực hành D: lỗi nguồn không làm nhiễm negative cache

Cho nguồn lần lượt:

- Timeout.
- Lỗi kết nối.
- Lỗi nghiệp vụ không phải “không tồn tại”.
- Payload không hợp lệ.

Với mỗi ca, xác minh:

1. Service không trả một kết quả không tồn tại giả.
2. Key dữ liệu không chứa ABSENT do lỗi đó.
3. Lock được dọn theo token hoặc hết hạn theo deadline đã chọn.
4. Lỗi được quan sát đúng nhóm.
5. Retry sau khi nguồn phục hồi có thể tạo FOUND hợp lệ.

Không dùng `catch (Exception) { return Optional.empty(); }` cho adapter nguồn. Nó làm negative cache giữ lỗi hệ thống dưới dạng dữ liệu nghiệp vụ.

## 18. Thực hành E: owner cũ mất lease

Dùng một điểm điều phối fixture giữa bước load và publish:

```text
A lấy token A, load xong rồi bị pause
lease A hết hạn
B lấy token B, load và publish version mới
A tiếp tục publish bằng token A
```

Kỳ vọng:

- Publish của A không được ghi đè dữ liệu qua script đã bảo vệ.
- Cleanup của A không xóa lock thuộc token B nếu B vẫn đang giữ.
- Dữ liệu B đã publish còn đúng theo trạng thái fixture.
- A đọc lại hoặc kết thúc theo deadline; không quay vòng vô hạn.

Đây là kiểm tra publish/unlock theo thế hệ lease. Nó không phải bằng chứng nguồn chỉ được gọi một lần trong mọi pause hoặc failover.

## 19. Thực hành F: Redis lỗi và kết quả chưa rõ

Làm lỗi ở các điểm riêng:

| Điểm lỗi | Điều cần kiểm tra |
|---|---|
| GET cache | Không tự fallback vô hạn làm sập nguồn |
| SET lock | Không coi timeout là chắc chắn chưa có lock |
| Publish | Có thể cần đọc lại/đối soát vì phản hồi mất sau khi ghi |
| Unlock | Không xóa token khác, lỗi cleanup có metric |
| Mất connection sau source load | Request có deadline và không biến lỗi thành ABSENT |

Bản cơ sở có thể trả lỗi phân loại khi Redis không khả dụng. Nếu thêm fallback trực tiếp nguồn, phải có giới hạn concurrency/rate và chính sách rõ. Một Redis outage không nên tự chuyển toàn bộ lưu lượng của mọi key sang database mà không có bảo vệ.

Các thao tác lock/publish dùng script hoặc điều kiện có ý nghĩa riêng. Không retry cả workflow bằng một vòng lặp bắt mọi exception rồi gọi nguồn lại vô hạn.

## 20. Metric và bảng nghiệm thu

Theo dõi:

- Positive hit, negative hit và miss.
- Lock acquired, lock contended và mất quyền publish.
- Số caller chờ, thời gian chờ và deadline exceeded.
- Source calls, thời gian nguồn và loại kết quả.
- Lỗi cache decode, publish và cleanup.
- Concurrency toàn nguồn, không chỉ số loader của một key.

Metric label cần có giới hạn; key/operation ID cụ thể phù hợp với log/trace đã lọc dữ liệu nhạy cảm.

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Cache-aside đúng | Hit không gọi nguồn, miss tạo envelope đúng |
| Chống stampede theo phạm vi | Ca hai instance không lỗi có số load nguồn được giới hạn như thiết kế |
| Negative đúng nghĩa | Chỉ vắng mặt hợp lệ tạo ABSENT |
| TTL rõ | Dương/âm theo khoảng đã chọn, không có entry âm tồn tại vô hạn |
| Quyền lease an toàn | Token cũ không publish hoặc xóa lock mới |
| Tài nguyên hữu hạn | Wait, source và pool có deadline/giới hạn |
| Failure được phân loại | Timeout, lỗi nguồn và lỗi decode không bị giả làm không tồn tại |
| Nhất quán được nêu đúng | Có test tạo mới/update và giải thích race chưa loại bỏ |
| Cleanup đúng phạm vi | Chỉ dọn key fixture được sở hữu, không xóa namespace dùng chung |

Cache-aside có phối hợp nạp và negative caching giúp bảo vệ nguồn khi miss lặp hoặc đột biến. Giá trị của bài thực hành nằm ở việc giữ rõ từng trạng thái, deadline và ranh giới nhất quán, để tối ưu tải không biến thành trả sai dữ liệu hoặc che lỗi hệ thống.