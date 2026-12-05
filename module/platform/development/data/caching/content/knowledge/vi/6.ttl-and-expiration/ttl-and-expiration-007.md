# Phân biệt thời hạn làm mới mềm với thời hạn hết hiệu lực cứng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **thời hạn làm mới mềm** (*soft TTL/refresh threshold*) và **thời hạn hết hiệu lực cứng** (*hard TTL/hard expiration*).
- Quyết định lúc nào cache có thể trả bản sao cũ trong khi tải lại nền và lúc nào bắt buộc ngừng phục vụ bản sao ấy.
- Thiết kế quy tắc cập nhật các mốc thời gian khi làm mới thành công, thất bại, bị hủy hoặc khi khóa đã hết hạn.
- Phân biệt tính năng `refreshAfterWrite` và `expireAfterWrite` của Caffeine, TTL của Redis và abstraction của Spring Cache.
- Xử lý lỗi nguồn, đồng bộ nhiều instance, cache stampede và trường hợp bất đồng bộ khiến dữ liệu cũ được nạp lại.
- Đặt giới hạn vận hành và đo được độ trễ, tải nguồn, tỷ lệ phục vụ stale và tình huống vượt ngưỡng làm mới.

## 1. Hai mốc thời gian giải quyết hai câu hỏi khác nhau

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu, nhưng giá trị lưu trong cache chỉ là bản sao. Nếu chỉ định “TTL = 5 phút”, hệ thống thường hiểu entry còn hợp lệ cho đến thời điểm hết hạn theo provider. Tuy nhiên, nhiều nghiệp vụ muốn **bắt đầu làm mới sớm hơn** để tránh cache miss chậm khi một key nóng vừa hết hạn.

Ta tách chính sách thành hai mốc:

1. **Soft expiration — thời hạn làm mới mềm:** khi đến mốc này, dữ liệu **được xem là nên làm mới**. Tùy hợp đồng nghiệp vụ, cache có thể tiếp tục trả giá trị đang có trong khi refresh chạy nền; không có nghĩa entry đã bị xóa.
2. **Hard expiration — thời hạn hết hiệu lực cứng:** khi đến mốc này, bản sao **không còn được phép phục vụ** theo hợp đồng cache. Nếu nguồn chưa trả được giá trị mới, ứng dụng phải có hành vi fallback rõ ràng, chẳng hạn đọc nguồn đồng bộ, trả lỗi hoặc ngừng tính năng phụ thuộc. Không được âm thầm kéo dài hard TTL vì refresh thất bại.

Ví dụ một entry được nạp thành công lúc 10:00:00:

| Mốc | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `loadedAt` | 10:00:00 | Thời điểm hoàn tất lần tải dữ liệu hợp lệ |
| `softExpiresAt` | 10:01:00 | Sau 60 giây, có thể kích hoạt refresh |
| `hardExpiresAt` | 10:05:00 | Sau 300 giây, ngừng phục vụ phiên bản này nếu chưa refresh thành công |

```text
10:00                         10:01                            10:05
  |-----------------------------|--------------------------------|
  | FRESH                       | SOFT-EXPIRED / STALE-ELIGIBLE  | HARD-EXPIRED
  | Đọc cache nhanh              | Có thể trả bản hiện có          | Không trả bản cũ
  |                              | và refresh ở nền                | theo hard policy
```

**Soft TTL là ngưỡng kích hoạt công việc làm mới; hard TTL là ranh giới phục vụ bản sao.** Đây là hai chính sách, không nhất thiết là hai lệnh expire vật lý. Những tên gọi “soft TTL” và “hard TTL” không phải một API chung của tất cả cache provider; ứng dụng phải định nghĩa ngữ nghĩa cụ thể của chúng.

## 2. So sánh soft TTL, hard TTL và TTL thông thường

| Tiêu chí | Soft TTL | Hard TTL | TTL một mốc thông thường |
| --- | --- | --- | --- |
| Mục đích | Bắt đầu làm mới trước khi phải ngừng phục vụ | Đặt ranh giới sử dụng bản sao cũ | Định thời điểm entry hết hiệu lực |
| Khi đến hạn | Có thể tiếp tục hit và kích hoạt refresh | Phải xem là miss/expired theo hợp đồng | Tùy provider, entry hết hạn và không còn hit |
| Nếu nguồn lỗi | Có thể trả bản cũ **chỉ khi chưa quá hard TTL** và nghiệp vụ cho phép | Không trả bản đã hết hard TTL | Miss hoặc fallback do ứng dụng quyết định |
| Tác động độ trễ | Tránh request người dùng đợi refresh nền khi nằm trong cửa sổ mềm–cứng | Có thể làm request chờ nguồn hoặc thất bại | Request sau expiry thường phải nạp lại |
| Tác động tải nguồn | Nạp chủ động, có thể tăng số lần refresh | Có thể tạo miss nếu không refresh kịp | Miss thường dồn tại thời điểm expiry |
| Cách triển khai | Metadata và refresh logic hoặc API refresh provider | TTL vật lý và/hoặc kiểm tra timestamp | TTL của Redis, Caffeine expire hoặc Spring Cache provider |

Trong bài, từ **stale** được dùng theo nghĩa **đã qua soft TTL nhưng chưa hết hard TTL**. Đây là trạng thái của chính sách cache; không tự khẳng định giá trị ấy thực sự khác nguồn dữ liệu. Một value “fresh theo soft TTL” vẫn có thể đã lạc hậu ngay sau khi nguồn chuẩn commit thay đổi. Do đó soft/hard TTL **không thay thế invalidation và xác minh tính đúng đắn**.

### Bốn trạng thái cần tách riêng

```mermaid
stateDiagram-v2
    [*] --> Missing: chưa có key
    Missing --> Fresh: nạp nguồn thành công
    Fresh --> SoftExpired: now >= softExpiresAt
    SoftExpired --> Fresh: refresh thành công
    SoftExpired --> SoftExpired: refresh lỗi, còn trước hardExpiresAt
    Fresh --> HardExpired: now >= hardExpiresAt
    SoftExpired --> HardExpired: now >= hardExpiresAt
    HardExpired --> Fresh: nạp nguồn thành công
    HardExpired --> Missing: entry hết hạn hoặc bị xóa
    Fresh --> Missing: invalidation/eviction
    SoftExpired --> Missing: invalidation/eviction
```

Sơ đồ là mô hình logic. Provider có thể dọn dẹp entry vật lý muộn hơn thời điểm hard expiration; **việc entry còn chiếm RAM không có nghĩa ứng dụng được tiếp tục trả nó**.

## 3. Dòng thời gian minh họa: làm mới thành công và thất bại

Giả sử key `product:v2:42` được tải từ Catalog lúc 10:00, với soft TTL = 60 giây và hard TTL = 300 giây. Hợp đồng cho phép trang chi tiết sản phẩm dùng bản cũ một khoảng ngắn khi refresh gặp trục trặc.

| Thời điểm | Giá trị trong cache | Trạng thái | Hành động khi request tới |
| --- | --- | --- | --- |
| 10:00:30 | Bản nạp lúc 10:00 | Fresh | Trả ngay, không kích hoạt refresh |
| 10:01:10 | Bản nạp lúc 10:00 | Soft-expired, chưa hard-expired | Có thể trả bản cũ và kích hoạt một refresh nền |
| 10:01:12 | Refresh bị timeout | Vẫn soft-expired | Không đổi `loadedAt`; có thể trả stale nếu chính sách cho phép |
| 10:01:30 | Bản cũ vẫn tồn tại | Soft-expired | Thử refresh theo backoff, tránh gọi nguồn ở mọi request |
| 10:04:59 | Bản nạp lúc 10:00 | Chưa chạm hard TTL | Có thể trả stale nếu hợp đồng cho phép |
| 10:05:00 | Bản nạp lúc 10:00 | Hard-expired | Không trả bản này; yêu cầu tải mới hoặc fallback thất bại an toàn |

Nếu refresh **thành công lúc 10:01:40**, với chính sách tính hai mốc từ **lần tải thành công cuối cùng**, entry mới có soft expiration lúc 10:02:40 và hard expiration lúc 10:06:40. Nếu refresh **thất bại**, hai mốc của bản cũ **không được dịch tiến** chỉ vì vừa thử gọi nguồn.

Lưu ý có hai loại mốc:

- **Hard TTL tính từ lần nạp thành công:** giới hạn tuổi một snapshot kể từ lần nạp đó.
- **Hạn hiệu lực nghiệp vụ tuyệt đối:** ví dụ giá khuyến mãi kết thúc chính xác lúc 10:03:00 hoặc quyền truy cập bị thu hồi. Không được gia hạn hiệu lực này bằng một lần refresh; thời gian hết hạn thực tế phải tôn trọng mốc nghiệp vụ, có thể sớm hơn hard TTL.

Nếu dữ liệu được nạp từ **database read replica đang trễ**, một lần refresh thành công theo mặt kỹ thuật vẫn có thể nhận dữ liệu cũ hơn nguồn chuẩn. Do đó “hard TTL 300 giây” **không tự chứng minh dữ liệu thực tế trễ tối đa 300 giây so với nguồn**. Cần kết hợp event invalidation, version hoặc truy cập nguồn phù hợp nếu hợp đồng đòi hỏi giới hạn độ mới thực sự.

## 4. Stale-while-revalidate và stale-if-error

Hai kỹ thuật thường xuất hiện khi có soft và hard expiration:

### 4.1. Stale-while-revalidate: trả bản cũ trong khi tải mới

Sau soft expiration và trước hard expiration, request có thể nhận giá trị cache ngay, còn worker làm mới chạy ở nền:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as API
    participant C as Cache
    participant L as Refresh worker
    participant D as Nguồn dữ liệu
    U->>A: GET product 42
    A->>C: Đọc entry + mốc soft/hard
    C-->>A: Entry đã qua soft TTL, chưa hard TTL
    A-->>U: Trả bản đang lưu (nếu được phép)
    A->>L: Yêu cầu refresh, không chạy trùng
    L->>D: Đọc dữ liệu mới
    D-->>L: Version mới
    L->>C: Ghi entry mới + mốc TTL phù hợp
```

**Lợi ích:** request không phải chờ database ở thời điểm soft TTL; dữ liệu nóng có thể được làm mới trước khi hard TTL tới.

**Giới hạn:** người dùng vẫn có thể nhìn thấy dữ liệu cũ trong cửa sổ mềm–cứng. Tại thời điểm nguồn commit một thay đổi quan trọng, nếu cần hủy bản cũ ngay, nên phát invalidation và không chờ soft TTL.

### 4.2. Stale-if-error: dùng bản cũ khi refresh thất bại

Đây là chính sách cho phép **phục vụ dữ liệu cũ khi nguồn lỗi**, với ranh giới phải xác định rõ. Trong mô hình của bài:

```text
if refresh_failed and now < hardExpiresAt and stale_allowed:
    serve_cached_value
else:
    do_not_serve_old_value
```

Không có quy tắc rằng stale-if-error **luôn** được phép kéo dài vô hạn sau hard TTL. Một hệ thống có thể thiết kế một **ngưỡng stale-if-error riêng**, nhưng khi đó nó phải là ranh giới cứng mới được nghiệp vụ phê duyệt và đo lường. Không thể vừa cam kết “không bao giờ phục vụ bản quá 5 phút” vừa âm thầm trả bản 30 phút tuổi trong sự cố.

| Dữ liệu | Có thể cân nhắc trả stale? | Lý do |
| --- | --- | --- |
| Bài giới thiệu hoặc danh mục ít đổi | Có, trong ngưỡng đã duyệt | Tính sẵn sàng quan trọng, sai lệch ngắn ít gây hại |
| Điểm đánh giá sản phẩm | Thường có thể | Không trực tiếp quyết định giao dịch |
| Giá hiển thị | Chỉ nếu hợp đồng rõ | Giá chốt đơn vẫn phải được xác minh bởi Pricing |
| Khả năng giữ hàng | Không dùng stale để ra quyết định | Dễ oversell nếu dữ liệu hiển thị không còn đúng |
| Quyền truy cập vừa thu hồi | Thường không được phép stale theo chính sách bảo mật | Quyết định quyền cần dùng trạng thái có thẩm quyền |
| Số dư khả dụng | Không dùng stale làm căn cứ chuyển tiền | Dễ dẫn đến quyết định sai về tiền |

## 5. Thiết kế thuật toán có hai mốc độc lập

Một cách triển khai là lưu **metadata** đi kèm value:

```text
CachedEnvelope<T>:
    value              // dữ liệu để trả
    loadedAt           // lúc tải giá trị thành công
    softExpiresAt      // thời điểm nên refresh
    hardExpiresAt      // thời điểm ngừng phục vụ bản sao
    sourceVersion      // tùy chọn, giúp kiểm soát thứ tự cập nhật
```

Với yêu cầu chỉ cần một instance, pseudocode có thể là:

```text
get(key):
    now = clock.now()
    entry = cache.get(key)

    if entry == null or now >= entry.hardExpiresAt:
        # Không trả bản cũ, kể cả khi nguồn gặp lỗi.
        return loadSynchronouslyAndCache(key)

    if now < entry.softExpiresAt:
        return entry.value

    # Đã qua soft nhưng chưa tới hard.
    if policy.allowsStale(key):
        tryScheduleRefreshSingleFlight(key)
        return entry.value

    # Dữ liệu không được phép stale: chờ tải mới ở đường đồng bộ.
    return loadSynchronouslyAndCache(key)

onSuccessfulLoad(key, value, sourceVersion):
    now = clock.now()
    envelope = {
        value: value,
        sourceVersion: sourceVersion,
        loadedAt: now,
        softExpiresAt: now + softTtl,
        hardExpiresAt: min(now + hardTtl, businessValidUntil(value))
    }
    conditionalPutPreventingOlderVersion(key, envelope)

onRefreshFailure(key, error):
    recordFailureAndScheduleBackoff(key)
    # Không cập nhật loadedAt, softExpiresAt, hardExpiresAt của bản cũ.
```

Thuật toán trên là **mô hình thiết kế**, không phải đoạn code Java hoàn chỉnh. Trong production cần xử lý một số điểm quan trọng:

- **Một refresh tại một thời điểm theo key** (*single-flight*) để tránh mỗi request cùng phát một truy vấn nguồn.
- **Refresh có giới hạn thời gian:** timeout và cancellation để một tác vụ bị treo không khóa key mãi.
- **Backoff khi lỗi:** một key đã qua soft TTL có thể nhận hàng nghìn request/giây; không được khởi tạo hàng nghìn refresh khi nguồn đang lỗi.
- **Bảo vệ phiên bản:** một refresh chậm có thể đọc v1 trước khi writer commit v2 rồi ghi v1 trở lại **sau** invalidation. Kiểm tra phiên bản bằng thao tác có điều kiện và mốc tin cậy, hoặc dùng điều phối phù hợp với bảo đảm nghiệp vụ.
- **Không đồng nhất “không tìm thấy” với “nguồn lỗi”:** negative caching cần chính sách riêng, thường có TTL ngắn hơn và phải được invalidation khi đối tượng xuất hiện.
- **Đồng hồ và thời hạn:** timestamp tuyệt đối lấy từ nhiều máy có thể bị clock skew; một hệ thống phân tán phải lựa chọn nguồn thời gian/định nghĩa mốc cho nhất quán.

## 6. Soft TTL và hard TTL tác động đến tải nguồn thế nào?

Soft TTL quá ngắn khiến dữ liệu nóng bị refresh thường xuyên dù nội dung ít thay đổi. Hard TTL quá ngắn khiến nguồn phải chịu nhiều lần tải đồng bộ; hard TTL quá dài tăng cửa sổ có thể phục vụ bản sao cũ khi refresh liên tục lỗi.

Giả sử hệ thống có **12.000 key nóng** được truy cập liên tục, soft TTL = 120 giây và các lần refresh hoàn thành đủ nhanh. Nếu mỗi key phải refresh trung bình một lần mỗi 120 giây, tốc độ tải lại nền lý tưởng xấp xỉ:

\[
\frac{12\,000}{120} = 100\ \text{lượt refresh/giây}
\]

Đây là **ước lượng để thiết kế năng lực nguồn**, không phải dự báo chính xác: lịch truy cập, thời gian tải, TTL jitter, cache eviction, request ít lặp lại và thời điểm refresh thành công sẽ làm lưu lượng thay đổi. Khi triển khai ban đầu hoặc sau một đợt invalidation lớn, các key có thể đồng loạt kích hoạt refresh và tạo đỉnh tải cao hơn trung bình.

### Điều chỉnh hai mốc theo workload

| Trường hợp | Điều chỉnh để thử | Đổi lại |
| --- | --- | --- |
| Key rất nóng, đọc nhiều | Soft TTL ngắn vừa phải và background refresh | Tốn thêm tải nền để giảm miss trên đường đọc |
| Nguồn tốn chi phí hoặc dễ nghẽn | Soft TTL dài hơn, admission và refresh có giới hạn | Dữ liệu có thể cũ lâu hơn nếu không có invalidation |
| Dữ liệu đổi hiếm khi | Hard TTL dài hơn khi nghiệp vụ cho phép, event invalidation khi có sửa | Giảm miss nhưng cần giám sát sự kiện |
| Nhiều key được tạo cùng một lúc | **TTL jitter** để phân tán điểm refresh/hết hạn | Cần xác định đúng giới hạn cứng theo từng key |
| Nguồn thường bị lỗi ngắn | Tách backoff khỏi hard TTL; cho phép stale có giới hạn | Tăng tính sẵn sàng nhưng phải đo tỷ lệ stale |
| Quyết định quan trọng, không chấp nhận cũ | Đọc/kiểm tra tại nguồn có thẩm quyền, không áp dụng stale policy | Tăng chi phí hoặc độ trễ của thao tác |

Với jitter, nên làm lệch mốc **refresh mềm** và/hoặc chọn hard expiration trong **ngân sách cho phép**, thay vì thêm jitter dương làm vượt trần tuổi cứng mà nghiệp vụ đã cam kết.

## 7. Caffeine: refreshAfterWrite khác expireAfterWrite

Caffeine là cache trong RAM của JVM. Hai API liên quan trực tiếp:

- **`refreshAfterWrite(duration)`:** entry đủ điều kiện refresh khi đã qua ngưỡng kể từ lần ghi gần nhất. Việc refresh thường được kích hoạt **khi entry được truy cập**, không tự động quét và làm mới mọi key chỉ vì đồng hồ đã tới hạn. Khi có refresh đang chạy, cache có thể trả value hiện tại.
- **`expireAfterWrite(duration)`:** entry không còn hợp lệ theo chính sách expiration khi đủ thời gian từ lần ghi gần nhất; request sau đó phải xử lý như miss/tải lại. Đây là một ranh giới khác với refresh eligibility.

Ví dụ sử dụng `LoadingCache`:

```java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<Long, ProductView> cache = Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(5))
    .maximumSize(50_000)
    .recordStats()
    .build(new CacheLoader<Long, ProductView>() {
        @Override
        public ProductView load(Long id) {
            // Lấy giá trị từ nguồn được chỉ định.
            return productRepository.loadOne(id);
        }
    });

ProductView product = cache.get(42L);
```

**Ý nghĩa và giới hạn của ví dụ:**

1. Với `LoadingCache`, khi một entry đủ điều kiện refresh, lần truy cập tiếp theo có thể khởi động quá trình làm mới bất đồng bộ; giá trị hiện tại có thể được trả trong lúc tác vụ đang chạy.
2. Khi việc reload thành công, value mới được ghi và mốc thời gian theo chính sách provider được cập nhật; khi refresh thất bại, entry cũ có thể vẫn được giữ cho đến khi hết hạn.
3. `expireAfterWrite` giúp giới hạn thời gian tính từ lần ghi của entry; nhưng **không tạo bảo đảm về tuổi của dữ liệu so với database** nếu nguồn đọc đang trễ hoặc có race với invalidation.
4. Một entry không được truy cập sau soft threshold sẽ **không tự được refresh chỉ vì đã đủ thời gian**. Nếu cần refresh nền theo lịch không phụ thuộc truy cập, phải có cơ chế riêng và ngân sách tải.
5. Nếu hệ thống có nhiều instance, mỗi Caffeine cache local có thể giữ version khác nhau. Invalidation ở một process không tự lan sang các process khác.

Với yêu cầu **hard deadline tuyệt đối** hoặc ràng buộc stale chặt, hãy đánh giá lại bằng timestamp nghiệp vụ trong value, kiểm tra điều kiện tại đường đọc và thử với đồng hồ kiểm thử; không suy ra toàn bộ bảo đảm chỉ từ hai dòng cấu hình. TTL provider phục vụ chính sách expiration, còn thứ tự ghi, version và quyền đọc vẫn thuộc trách nhiệm thiết kế ứng dụng.

### Sai lầm thường gặp: expireAfterAccess thay cho hard TTL

`expireAfterAccess(5 phút)` gia hạn hạn sử dụng sau mỗi lần truy cập. Một key nóng được đọc liên tục có thể tồn tại rất lâu nếu không bị eviction hoặc invalidation. Vì vậy **expire-after-access không phải giới hạn tuổi cứng kể từ lần tải thành công**. Nếu hợp đồng quy định bản sao tối đa 5 phút tuổi, phải dùng cơ chế phù hợp với tuổi entry, không dùng riêng TTL trượt theo access.

## 8. Redis: TTL vật lý và metadata làm mới mềm

Redis có cơ chế expiration theo key, chẳng hạn `SET ... EX ...`, `SET ... PX ...`, `EXPIRE` hoặc `PEXPIRE`. TTL Redis thông thường phù hợp làm **hard expiration**: khi key hết hạn, Redis không nên trả value đó như một cache hit bình thường.

Redis **không tự biết** soft TTL của dữ liệu nghiệp vụ. Có thể lưu mốc mềm trong value (JSON, MessagePack hoặc dạng mã hóa khác) và dùng TTL Redis làm thời hạn cứng.

Ví dụ một value:

```json
{
  "value": {
    "id": 42,
    "name": "Áo khoác",
    "price": 125000
  },
  "sourceVersion": 18,
  "loadedAtEpochMs": 1760000000000,
  "softExpiresAtEpochMs": 1760000060000,
  "hardExpiresAtEpochMs": 1760000300000
}
```

Sau khi tải thành công, ứng dụng có thể ghi value vào Redis cùng TTL **300 giây**:

```redis
SET product:v2:42 "<serialized-envelope>" EX 300
```

Lúc đọc:

1. `GET` trả không có key: coi là miss và nạp nguồn theo chính sách.
2. `GET` trả envelope: kiểm tra `hardExpiresAtEpochMs`; nếu đã quá mốc thì **không trả bản cũ**, dù key vật lý vẫn tồn tại do sai lệch đồng hồ hoặc trục trặc cấu hình.
3. Nếu chưa qua hard, kiểm tra `softExpiresAtEpochMs`: trước soft thì trả ngay; sau soft thì chỉ trả stale nếu nghiệp vụ cho phép và điều phối một refresh.
4. Khi refresh thành công, cập nhật envelope và TTL Redis của **bản mới**; khi refresh thất bại, không chạy `EXPIRE` hoặc `SET` để vô tình kéo dài hạn của bản cũ.

Đoạn lệnh trên minh họa cú pháp; thực tế ứng dụng thường dùng Redis client và serialization. Nếu TTL vật lý tính bằng thời gian tương đối, cần tính đến khoảng trễ từ lúc nguồn trả kết quả đến khi Redis thực sự nhận lệnh. Đối với yêu cầu deadline chính xác, có thể chọn expiration tuyệt đối được Redis hỗ trợ và quy ước thời gian nhất quán; luôn tính clock skew và thời gian truyền. Không được kỳ vọng metadata và TTL vật lý khớp tuyệt đối đến từng mili giây trên mọi máy nếu chưa thiết kế cơ chế đồng bộ thời gian.

### Redis nhiều instance và refresh cạnh tranh

Giả sử ba instance cùng đọc key đã qua soft TTL. Nếu cả ba cùng refresh và ghi `SET`, có thể tạo ba truy vấn nguồn và mất thứ tự phiên bản. Các lựa chọn:

- **Single-flight local:** giảm trùng trong một process nhưng chưa đủ giữa các instance.
- **Khóa refresh phân tán có TTL:** giới hạn số instance nạp lại; cần giải quyết lock timeout, mất kết nối và tác vụ cũ chạy sau khi khóa hết hạn.
- **Version/fencing token và ghi có điều kiện:** bảo vệ một worker chậm ghi đè dữ liệu mới hơn, dựa trên mốc phiên bản đáng tin cậy.
- **Backoff và jitter:** giảm đồng loạt refresh khi nguồn lỗi hoặc key cùng soft-expire.

**Không dùng một lệnh `SET` mù** để ghi value refresh mới nếu có thể đã xảy ra invalidation/version tăng trong lúc tải. Lệnh `SET` nguyên tử cho **một lần ghi Redis**, nhưng không đảm bảo dữ liệu được tính ở phía application vẫn còn là phiên bản hợp lệ. Phải chọn cách phối hợp với sự kiện cập nhật từ nguồn.

## 9. Spring Cache: TTL do cache provider quyết định

Spring Cache abstraction giúp sử dụng `@Cacheable`, `@CacheEvict` và `@CachePut`. Một method đọc đơn giản:

```java
@Cacheable(cacheNames = "productDetail",
           key = "#tenantId + ':' + #productId")
public ProductView getProduct(String tenantId, long productId) {
    return productRepository.load(tenantId, productId);
}
```

Annotation `@Cacheable` **không khai báo trực tiếp hai mốc mềm/cứng**. Nó ủy nhiệm việc lấy/ghi value cho `CacheManager`. Có thể cấu hình expiration theo provider; nếu cần soft refresh và stale logic phức tạp, phải thiết kế loader/wrapper hoặc một lớp orchestration riêng.

| Tình huống | Cách tiếp cận trong Spring |
| --- | --- |
| Chỉ cần một TTL | Cấu hình TTL của RedisCacheManager hoặc expire policy của Caffeine |
| Dùng Caffeine và muốn refresh theo ngưỡng | Xem `LoadingCache.refreshAfterWrite` qua cấu hình/cache adapter thích hợp; xác minh cách provider nhận loader |
| Muốn hai mốc cùng hợp đồng stale riêng | Lưu envelope có metadata và xử lý logic đọc/refresh ở service, hoặc custom cache abstraction |
| Nhiều loại dữ liệu có mức stale khác nhau | Tách cache name/policy theo nhóm dữ liệu |
| Nguồn cập nhật | Xóa key liên quan sau commit hoặc qua sự kiện bền; không chỉ trông vào TTL |

Ví dụ Redis Cache Manager thường cho phép đặt TTL riêng theo cache name, nhưng TTL một mốc đó **không tự tạo stale-while-revalidate**. Với Spring Cache dùng Caffeine, nếu chỉ cung cấp `Caffeine` thông thường mà không cấu hình một `CacheLoader`, đừng mặc định có luồng reload toàn bộ theo cách bạn mong muốn. Cần kiểm tra các cấu hình và hành vi thật trong hệ thống.

## 10. Invalidation luôn có quyền ưu tiên hơn lịch refresh

Hãy phân biệt hai sự kiện:

- **Đến soft TTL:** cache khuyên nên làm mới vì đã đủ lâu.
- **Nguồn chuẩn thay đổi:** cache cần **vô hiệu hóa** theo hợp đồng để không tiếp tục phục vụ một giá trị không còn hợp lệ.

Giả sử một request bắt đầu refresh giá sản phẩm lúc 10:00:59, đọc được `version=7`. Lúc 10:01:00 Pricing commit `version=8` và phát invalidation. Consumer xóa cache thành công. Đến 10:01:02, request refresh cũ lại ghi `version=7` vào cache. Nếu chỉ dùng hai mốc TTL mà không bảo vệ race, cache vừa có một entry **mới theo thời gian nạp**, nhưng **cũ so với nguồn chuẩn**.

```text
R: get miss / begin refresh v7 ------- put v7 (trễ)
W:                     commit v8 -- invalidate
Thời gian: -------------------------------> 
```

Để giảm rủi ro:

1. Gắn version tăng đơn điệu vào record nguồn và entry cache khi nghiệp vụ cần.
2. Phối hợp invalidation với luồng refresh bằng **mốc phiên bản tối thiểu**, generation token hoặc cơ chế ghi có điều kiện an toàn với cạnh tranh.
3. Trên các quyết định quan trọng (giá chốt đơn, tồn kho đặt giữ, quyền truy cập), đọc hoặc xác nhận dữ liệu ở hệ thống có thẩm quyền, không chỉ kiểm tra timestamp cache.
4. Khi đọc database replica, cân nhắc replica lag vì một “refresh thành công” có thể trả dữ liệu từ trước commit.

Chỉ thêm field `version` vào value **không đủ** nếu cache trống: worker có bản v7 vẫn có thể điền một key trống sau khi event v8 xóa key. Muốn cấm ghi lùi phải có mốc phiên bản đáng tin cậy hoặc phối hợp mạnh hơn, không chỉ so version với value đang có trong key.

## 11. Cache stampede, prefetch và thời gian làm mới

Soft refresh thường giúp giảm cache stampede ngay tại hard expiration, nhưng có thể **chuyển đỉnh tải từ mốc hard sang mốc soft** nếu làm không cẩn thận.

Ví dụ một chương trình vừa khởi tạo 100.000 key cùng lúc:

- Sau 60 giây, tất cả key đồng loạt qua soft TTL.
- Nếu mỗi request nhìn thấy “đã qua soft” đều khởi tạo một refresh, database có thể nhận bão truy vấn.
- Nếu refresh nền bị lỗi, hệ thống cứ thử lại trên từng request; khi hard TTL đến, các request chuyển thành miss đồng loạt, khiến nguồn càng quá tải.

Phương án bảo vệ:

- **Single-flight:** nhiều request trên cùng key dùng chung một tác vụ refresh.
- **Giới hạn số refresh đồng thời:** đặt semaphore/queue, timeout và backpressure.
- **Jitter mềm:** phân tán thời điểm đủ điều kiện refresh theo key hoặc nhóm dữ liệu.
- **Retry với exponential backoff:** không reset hạn của bản cũ khi refresh thất bại; theo dõi `nextRetryAt` riêng.
- **Refresh-ahead có chọn lọc:** chỉ chủ động refresh key thật sự nóng; không nạp các key lạnh vô ích.
- **Chỉ sử dụng stale khi hợp đồng cho phép:** nếu phải dừng phục vụ tại hard expiration, hard phải được thực thi bất kể nguồn đang lỗi.

Trong hệ thống nhiều tầng `Caffeine L1 → Redis L2 → database`, cần chỉ rõ soft/hard TTL tại **từng tầng**. Nếu L1 cho phép giữ bản cũ quá lâu, Redis L2 đã refresh cũng không đảm bảo API đọc thấy dữ liệu mới. Invalidation tới mọi tầng và quy tắc version vẫn quan trọng hơn việc chọn những con số TTL thuận mắt.

## 12. Hành vi khi nguồn không sẵn sàng

Hai mốc giúp ta diễn đạt hợp đồng fallback rõ hơn:

| Trạng thái cache | Nguồn hoạt động | Nguồn lỗi | Hành vi đề xuất nếu nghiệp vụ cho phép stale trước hard |
| --- | --- | --- | --- |
| Fresh, chưa soft | Có | Lỗi | Trả cache như bình thường; không bắt buộc truy cập nguồn |
| Sau soft, trước hard | Có | Lỗi | Trả bản hiện tại; refresh nền hoặc retry có backoff |
| Sau hard | Có | Lỗi | Tải đồng bộ nếu có thể; nếu không thì trả lỗi/fallback đã được phê duyệt, **không trả bản quá hard** |
| Key bị invalidation do nguồn đổi | Có | Lỗi | Không dùng bản đã bị tuyên bố không hợp lệ để quyết định quan trọng |
| Key chưa từng nạp | Có | Lỗi | Đọc nguồn hoặc trả lỗi; không có stale hợp lệ để dùng |

Trong trường hợp nghiệp vụ **không chấp nhận stale**, ngay cả entry qua soft nhưng chưa hard cũng không nên được trả vô điều kiện. Khi đó soft là thời điểm cảnh báo cần tải lại, còn đường đọc phải tuân theo chính sách mới hơn, chẳng hạn chờ refresh hoặc kiểm tra nguồn.

Một số hệ thống đặt thêm **fallback cấp ứng dụng** để hiển thị nội dung dự phòng tĩnh khi mọi đường dữ liệu đều lỗi. Đó là một trạng thái nghiệp vụ riêng, không nên âm thầm gắn mác “cache hit hợp lệ” cho dữ liệu hết hard TTL.

## 13. Đo đúng tác dụng của hai mốc

Hit ratio cao chưa nói lên dữ liệu đúng hoặc mức stale chấp nhận được. Cần đo cả **giá trị phục vụ**, **tác vụ refresh** và **tải nguồn**:

| Metric | Ý nghĩa | Khi bất thường cần kiểm tra |
| --- | --- | --- |
| `fresh_hit_ratio` | Tỷ lệ request trả entry chưa qua soft TTL | TTL mềm có quá ngắn hoặc key quá phân tán? |
| `stale_serve_ratio` | Tỷ lệ request trả entry đã qua soft nhưng chưa hard | Refresh có chậm hoặc liên tục lỗi? |
| `refresh_attempts/successes/failures` | Số lần thử, thành công, thất bại | Có retry bão hoặc lỗi nguồn không? |
| `refresh_latency_p95/p99` | Thời gian làm mới nền | Có đủ thời gian từ soft đến hard để hoàn tất? |
| `refresh_inflight`, `refresh_queue_age` | Số tác vụ đang chạy và tuổi hàng đợi | Có bị nghẽn tại refresh worker? |
| `hard_expiry_miss_rate` | Số request tới khi entry đã hết hard | Soft refresh có kịp trước hard? |
| `source_load_qps`, `db_latency_p95/p99` | Tải và độ trễ của nguồn | Refresh có đang làm tăng chi phí quá mức? |
| `cache_evictions`, `memory_used` | Tác động đến dung lượng | Entry bị đuổi trước soft TTL khiến refresh không có lợi? |
| `commit_to_invalidation_lag` | Trễ cập nhật nguồn → xóa bản sao | Event có bị tắc hoặc mất? |
| `version_mismatch_rate` | Tỷ lệ mẫu cache có version cũ so với nguồn | TTL không bao phủ được cập nhật hoặc refresh đọc replica trễ? |

Để đo **tuổi entry**, có thể ghi `loadedAt` từ lần tải thành công. Để đo **độ cũ so với nguồn chuẩn**, cần version/timestamp commit đáng tin cậy hoặc đối soát có lấy mẫu, vì entry 5 giây tuổi vẫn có thể chứa version cũ. Khi thu thập metric, tránh dùng toàn bộ cache key hoặc productId làm nhãn để không bùng nổ cardinality của hệ thống giám sát.

### SLO minh họa

Một dịch vụ nội dung có thể định nghĩa:

- 99% các lượt đọc từ cache có độ trễ dưới một ngưỡng đã đo.
- 99% lần refresh nền hoàn thành trong khoảng thời gian đủ trước hard expiration.
- Không trả entry sau `hardExpiresAt` trong đường đọc được kiểm soát.
- Sau một sự kiện cập nhật nguồn, độ trễ invalidation nằm trong ngưỡng thỏa thuận theo p95/p99.

Các ngưỡng số phải được chọn từ yêu cầu thật và **kiểm thử lỗi**. Đặc biệt, “không trả entry sau hardExpiresAt” là bảo đảm về tuổi bản sao; nó chưa chứng minh hệ thống không trả dữ liệu lệch nguồn trước hard.

## 14. Bài tập thực hành

Một Product API dùng Redis để cache thông tin chi tiết sản phẩm; nguồn chuẩn là Catalog database. Hệ thống cấu hình **soft TTL 90 giây**, **hard TTL 600 giây**, cho phép stale trước hard khi Catalog lỗi. Mỗi sản phẩm có một `sourceVersion`. Một vài API đọc từ database replica trễ tới 20 giây.

**Yêu cầu:**

1. Entry được nạp thành công lúc **08:00:00**. Cho biết trạng thái và hành vi hợp lệ nếu request tới lúc 08:01:00, 08:02:00, 08:09:59 và 08:10:00 mà chưa có lần refresh thành công nào khác.
2. Lần refresh bắt đầu lúc 08:02:00 nhưng timeout; có được dịch mốc hard tới 08:12:00 không? Giải thích.
3. Nếu refresh thành công lúc 08:03:00 theo chính sách tính mốc từ lần nạp thành công cuối, hãy tính `softExpiresAt` và `hardExpiresAt` mới.
4. Nếu Catalog đổi tên sản phẩm tại 08:03:15, nhưng cache vừa refresh ở 08:03:00, khi nào nên invalidation? Có đủ an toàn nếu chỉ đợi soft TTL không?
5. Khi database replica bị trễ và trả về version thấp hơn bản cache đã nhìn thấy, làm thế nào để tránh làm mới lùi version?
6. Thiết kế giới hạn refresh concurrent, backoff và TTL jitter để tránh nhiều key nóng cùng nạp lại.
7. Chọn metric đo **stale serve ratio**, **hard expiry misses**, **refresh failures** và **độ trễ thực từ commit đến invalidation**.

**Gợi ý định lượng:** với bản nạp 08:00:00, soft expiry = **08:01:30** và hard expiry = **08:10:00**. Lúc 08:01:00 còn fresh; 08:02:00 và 08:09:59 đã qua soft nhưng chưa hard; lúc 08:10:00 không được phục vụ bản cũ. Refresh thất bại **không đặt lại mốc**. Nếu refresh thành công 08:03:00 thì soft expiry = **08:04:30**, hard expiry = **08:13:00**, trừ khi hạn nghiệp vụ yêu cầu ngắn hơn.

## 15. Checklist thiết kế và kiểm thử

- [ ] Đã định nghĩa rõ soft TTL là **ngưỡng refresh**, hard TTL là **giới hạn phục vụ bản sao**.
- [ ] Đã thống nhất loại dữ liệu nào được phép trả stale trong cửa sổ mềm–cứng.
- [ ] Mốc soft và hard dựa trên **lần tải thành công**, không dựa trên lần thử lỗi hoặc mỗi lần truy cập.
- [ ] Hard expiration tôn trọng cả thời hạn hiệu lực nghiệp vụ tuyệt đối nếu có.
- [ ] Nguồn lỗi sau hard TTL có hành vi rõ; không gia hạn bản cũ âm thầm.
- [ ] Đã phân biệt Caffeine `refreshAfterWrite`, `expireAfterWrite` và `expireAfterAccess`.
- [ ] Với Redis, có metadata soft expiry và TTL vật lý hard expiry; đường đọc vẫn kiểm tra deadline khi cần.
- [ ] Với Spring Cache, đã xác định provider và chỗ thực hiện stale/refresh logic.
- [ ] Đã có single-flight, timeout, backoff, concurrency limit và jitter để chống stampede.
- [ ] Refresh không ghi đè value mới hơn sau commit/invalidation; có version hoặc cơ chế phối hợp thích hợp.
- [ ] Đã tính tới cache local nhiều instance, Redis nhiều node và đọc từ replica bị trễ.
- [ ] Đã đo fresh hit, stale serve, hard expiry misses, refresh latency/errors, nguồn QPS, memory và độ mới thực tế.
- [ ] Đã thử clock skew, đồng thời đọc/ghi, refresh lỗi liên tục, restart và cache provider mất kết nối.

## Kết luận

**Thời hạn làm mới mềm** cho biết *khi nào nên chủ động tìm dữ liệu mới* để giảm miss và giữ độ trễ thấp; **thời hạn hết hiệu lực cứng** cho biết *đến lúc nào không được dùng bản sao cũ nữa*. Kết hợp hai mốc giúp áp dụng stale-while-revalidate và stale-if-error có giới hạn, nhưng không tự đem lại nhất quán với nguồn dữ liệu. Thiết kế đúng cần thêm invalidation sau thay đổi nguồn, bảo vệ race, chống cache stampede, giới hạn dung lượng và quan sát độ mới thực tế. Với Caffeine, Redis và Spring Cache, điều quan trọng là kiểm chứng được hành vi tại hai mốc và trong lúc lỗi, chứ không chỉ khai báo một con số TTL.
