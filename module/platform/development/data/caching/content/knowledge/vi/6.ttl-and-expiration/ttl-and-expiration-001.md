# Thời gian sống (TTL) và giới hạn tuổi của một mục cache

Một mục cache không nên được sử dụng mãi chỉ vì nó đã được nạp thành công. Dữ liệu tại nguồn có thể đổi, quyền truy cập có thể bị thu hồi, hoặc cấu trúc giá trị có thể không còn phù hợp với phiên bản ứng dụng. **Thời gian sống (Time to Live, TTL)** là một cơ chế đặt giới hạn thời gian sử dụng mục cache, giúp ứng dụng định kỳ quay lại nguồn dữ liệu hoặc khởi động một quá trình làm mới. TTL cũng giúp các mục ít được sử dụng dần rời khỏi cache, nhưng **TTL không tự xác minh dữ liệu còn đúng**.

Bài thuộc chương **TTL và hết hạn** của module **DATA_CACHING**. Ta sẽ xác định tuổi của mục cache, phân biệt các kiểu hết hạn, chọn ngưỡng TTL và **giới hạn tuổi cứng**, rồi triển khai với **Caffeine**, **Redis** và **Spring Cache**. Thiết kế này liên hệ trực tiếp tới cache key, eviction, invalidation, chống cache stampede, cache phân tán và đo hiệu quả vận hành. Mục tiêu là giảm độ trễ và tải nguồn trong khi kiểm soát **tính đúng đắn, độ mới và dung lượng**.

## 1. Các khái niệm nền tảng

Xét cache-aside: khi một request không tìm thấy khóa trong cache, ứng dụng đọc PostgreSQL rồi lưu kết quả để phục vụ các lần đọc sau.

| Khái niệm | Định nghĩa thực hành | Cần tránh nhầm với |
| --- | --- | --- |
| **Cache entry** | Một mục gồm khóa, giá trị và có thể có metadata như thời điểm nạp hoặc thời hạn | Bản ghi ở nguồn có thẩm quyền |
| **Entry age** | Khoảng thời gian tính từ lúc mục được ghi/được xác nhận lại theo chính sách đã chọn | Thời gian từ khi bản ghi nguồn được tạo |
| **TTL** | Khoảng thời gian mục được phép tồn tại hoặc được xem là hợp lệ theo quy tắc hết hạn cụ thể | Cam kết dữ liệu luôn mới so với nguồn |
| **Expire / expiration** | Mục qua thời hạn, không được phục vụ như cache hit hợp lệ | Eviction vì áp lực dung lượng |
| **Hard age limit / hard deadline** | Mốc cuối cùng mà sau đó **không phục vụ** giá trị cũ, kể cả khi đang refresh hoặc nguồn lỗi | Soft refresh threshold |
| **Refresh** | Tìm cách cập nhật giá trị bằng một lần nạp mới | Xóa mục đã hết hạn hoặc bảo đảm nó mới |
| **Invalidation** | Chủ động làm mất hiệu lực một hoặc nhiều mục do có thông tin thay đổi từ nguồn | Tự động hết hạn theo đồng hồ |
| **Eviction** | Loại bỏ mục vì giới hạn bộ nhớ, số mục hoặc chính sách thay thế | TTL hết hạn |

Trong một cache chỉ có TTL cố định sau ghi, có thể mô tả:

```text
writeAt     = thời điểm lưu mục cache
TTL         = 60 giây
expiresAt   = writeAt + 60 giây
entryAge(t) = t - writeAt
```

Trong điều kiện đọc/ghi cùng một tiến trình có đồng hồ đơn điệu và không cập nhật mục, cache có thể trả giá trị khi `entryAge(t) < TTL` và coi là miss từ thời điểm hết hạn. Nếu dùng chính sách khác như **expire-after-access**, mốc hết hạn được điều chỉnh theo truy cập; lúc đó không thể hiểu TTL chỉ là tuổi tính từ lần ghi ban đầu.

**Quy tắc quan trọng:** phải viết rõ **TTL bắt đầu từ sự kiện nào**, hành động nào **làm mới TTL**, và có được **phục vụ giá trị sau hạn** hay không.

## 2. TTL không đồng nghĩa với dữ liệu luôn mới

Giả sử hệ thống cache giá tham khảo:

```text
09:00:00  PostgreSQL: price=250000; Redis nạp price=250000, TTL=30s
09:00:03  PostgreSQL commit price=240000
09:00:05  GET -> Redis có price=250000, vẫn còn TTL
09:00:29  GET -> Redis có thể vẫn trả price=250000
09:00:30  Mục Redis hết hạn
09:00:31  GET -> miss; đọc nguồn và nạp price=240000
```

Ở `09:00:29`, **tuổi mục cache** gần 29 giây, còn **độ cũ của dữ liệu so với một thay đổi nguồn** gần 26 giây. Hai đại lượng này không giống nhau.

Ngược lại, một bản ghi nguồn **không hề thay đổi suốt một năm** vẫn có thể là dữ liệu chính xác nhất, dù cache vừa nạp nó 1 giây trước hay 20 giây trước. `sourceUpdatedAt` của bản ghi không nên bị diễn giải là “cache đã stale”.

Trong trường hợp lý tưởng gồm **một tầng cache**, TTL tính từ lần đọc **nguồn có thẩm quyền đủ mới**, không phục vụ quá hạn và không có race ghi cũ, nếu nguồn thay đổi ngay sau khi nạp thì kết quả cũ có thể tiếp tục được trả tới gần thời điểm TTL kết thúc. Vì vậy, TTL giúp đặt **một giới hạn trên thời gian tái sử dụng một kết quả đã xác nhận**, nhưng tính đúng đắn cuối cùng còn phụ thuộc nguồn, thời điểm cập nhật và cách đọc lại.

Những tình huống khiến TTL **không còn là giới hạn stale toàn hệ thống**:

- Đọc lại từ một **read replica đang trễ** sau khi cache hết hạn.
- Giá trị L1 được nạp lại từ **L2 chứa bản cũ**, làm tuổi L1 bắt đầu lại.
- Có **stale-while-revalidate**, **stale-if-error** hoặc fallback phục vụ bản cũ quá hạn.
- Một request bắt đầu trước commit ghi dữ liệu cũ vào cache **sau invalidation**.
- TTL được **gia hạn theo mỗi lượt truy cập**; khóa thường xuyên được đọc có thể không bao giờ hết hạn.

Với giá cuối cùng khi đặt hàng, hạn mức hoặc quyền truy cập nhạy cảm, TTL dù rất ngắn **không thay thế cơ chế xác minh tại đường có thẩm quyền**.

## 3. Các kiểu hết hạn và ảnh hưởng tới tuổi của mục

### 3.1. Expire-after-write: giới hạn từ lần ghi gần nhất

Mỗi lần giá trị được ghi hoặc cập nhật thành công vào cache, thời hạn bắt đầu lại:

```text
10:00:00  SET product:42, TTL=30s  -> hết hạn 10:00:30
10:00:12  GET                        -> không thay đổi hạn
10:00:20  GET                        -> không thay đổi hạn
10:00:30  GET                        -> miss vì hết hạn
```

Kiểu này đơn giản, dễ lập ngân sách tuổi và thích hợp với các cache-aside có độ mới theo thời gian. Nhưng **mỗi lần ghi lại giá trị cũ** cũng có thể đặt lại mốc TTL; vì thế cần tránh refresh từ một nguồn chưa đủ mới.

### 3.2. Expire-after-access: hết hạn khi không còn được dùng

Mục hết hạn nếu không được đọc/ghi trong một khoảng thời gian nhất định:

```text
10:00:00  PUT  -> hạn dự kiến 10:00:30
10:00:20  GET  -> hạn dịch tới 10:00:50
10:00:40  GET  -> hạn dịch tới 10:01:10
... nếu cứ GET mỗi 20s, mục có thể sống rất lâu
```

Chiến lược này hữu ích khi muốn giữ những mục được dùng thường xuyên và loại các mục nhàn rỗi. Nhưng **nó không phải giới hạn tuổi cứng**; dữ liệu có thể cũ mãi nếu chỉ dựa vào expire-after-access mà không có cơ chế kiểm tra nguồn.

### 3.3. Absolute deadline: thời điểm cố định

Thay vì chỉ có “còn 20 giây nữa”, mỗi mục mang một **thời điểm cuối cùng** đã được xác định, ví dụ:

```text
validatedAt  = 10:00:00
hardExpireAt = 10:01:00
```

Khi đi qua nhiều tầng cache, mốc `hardExpireAt` **không được kéo dài** chỉ vì một tầng trên vừa sao chép giá trị. Nếu một reader không thể xác định độ mới mà hợp đồng yêu cầu giới hạn cứng, nó phải đọc nguồn phù hợp hoặc trả lỗi có kiểm soát.

Có thể thực thi một deadline bằng TTL còn lại tại mỗi tầng, hoặc bằng metadata và kiểm tra lúc đọc. Deadline tuyệt đối trên nhiều máy yêu cầu cân nhắc **sai lệch đồng hồ**; một timestamp truyền qua mạng chỉ là dữ liệu, không thay thế việc đồng bộ thời gian và xác định nguồn phát timestamp đáng tin cậy.

### 3.4. Soft TTL và hard TTL

Một cách thiết kế mềm dẻo:

- **Soft TTL:** sau 40 giây, ứng dụng nên thử làm mới. Nếu nghiệp vụ cho phép, trong lúc refresh vẫn có thể phục vụ giá trị cũ.
- **Hard TTL:** sau 60 giây kể từ lần xác nhận nguồn phù hợp, **không được trả bản cũ nữa**; phải đợi làm mới hoặc xử lý theo chính sách lỗi.
- **Refresh thành công:** đặt lại deadline dựa trên lần xác nhận mới hợp lệ; refresh thất bại **không tự kéo dài hard TTL**.

```mermaid
flowchart TD
    A[Đọc mục cache] --> B{Đã quá hard deadline?}
    B -->|Có| F[Không phục vụ bản cũ; đọc nguồn hoặc trả lỗi]
    B -->|Không| C{Đã quá soft TTL?}
    C -->|Chưa| D[Trả cache hit]
    C -->|Rồi| E[Khởi động refresh có kiểm soát]
    E --> G[Chỉ phục vụ stale nếu hợp đồng còn cho phép]
```

Đây là **chính sách ứng dụng**, không phải tên tính năng đồng nhất ở mọi sản phẩm. Ví dụ, `refreshAfterWrite` của Caffeine và expiration của Redis không tự tạo cùng một hợp đồng soft/hard TTL nếu không phối hợp rõ ràng.

## 4. Chọn TTL từ yêu cầu nghiệp vụ

Không có TTL “đúng cho mọi loại dữ liệu”. Đầu tiên cần hỏi:

1. **Một thay đổi ở nguồn có thể chậm xuất hiện bao lâu?** Mô tả sản phẩm và trạng thái thanh toán có mức chấp nhận khác nhau.
2. **Mục được đọc bao nhiêu lần và có giá trị khi tái sử dụng không?** TTL quá ngắn có thể làm hit rate thấp; quá dài có thể giữ dữ liệu cũ.
3. **Nguồn có thể chịu bao nhiêu cache miss?** Lưu lượng đột biến hoặc nhiều khóa hết hạn đồng thời có thể quá tải nguồn.
4. **Có invalidation đáng tin cậy không?** TTL có thể là đường dự phòng khi sự kiện mất hoặc tới muộn.
5. **Có nhiều lớp cache hoặc replica không?** Phải tính độ trễ của **toàn bộ đường đọc**.
6. **Khi nguồn lỗi, có được phục vụ stale không?** Nếu được, giới hạn cuối cùng là gì, có hiển thị thời điểm dữ liệu không?

### Ma trận lựa chọn minh họa

Đây là **giả định phục vụ bài tập**, không phải giá trị mặc định hay cam kết kỹ thuật cho mọi sản phẩm:

| Trường hợp | TTL để bắt đầu thử nghiệm | Điều kiện nghiệp vụ phải xác minh |
| --- | --- | --- |
| Nội dung mô tả sản phẩm hiếm khi đổi | 5–15 phút | Có cơ chế xóa khi sửa nội dung, có chấp nhận stale trong khoảng này không? |
| Giá tham khảo ở danh sách | 15–30 giây | Giá thực chốt tại nơi có thẩm quyền; độ trễ invalidation có đạt yêu cầu không? |
| Danh mục cấu hình công khai | Vài phút đến vài giờ | Có cần dừng chức năng khẩn cấp hay thay đổi tức thời không? |
| Kết quả `NOT_FOUND` cho tài nguyên mới được tạo thường xuyên | 2–10 giây | Tránh che khuất bản ghi vừa tạo; cần xóa negative entry khi create |
| Dashboard tổng hợp | 1–15 phút | Có hiển thị mốc “dữ liệu đến...” và phân biệt báo cáo tham khảo với đối soát không? |
| Quyền truy cập hoặc giới hạn giao dịch | Không suy ra an toàn từ một TTL đơn lẻ | Đường quyết định phải kiểm tra bằng cơ chế có thẩm quyền theo yêu cầu thu hồi/quy tắc nghiệp vụ |

### Lập ngân sách theo toàn đường đọc

Giả sử chủ sản phẩm yêu cầu: “Sau commit, giá tham khảo phải xuất hiện ở đường đọc trong **tối đa 30 giây**.”

Một cách lập ngân sách danh nghĩa:

```text
Thời gian chờ mục cache được kiểm tra lại:     <= 20 giây
Đọc nguồn / nạp lại với timeout đã cưỡng chế:  <= 5 giây
Lan truyền, queue và dao động:                <= 5 giây
-------------------------------------------------------
Ngân sách thiết kế:                             30 giây
```

Các số trên chỉ có ý nghĩa nếu từng giới hạn **được thực thi**, và phản hồi sau hạn không được trả giá trị cũ. Không cộng bừa các con số này nếu các bước chạy song song hoặc cơ chế retry không bị chặn; cần mô hình thực tế và kiểm thử các đường lỗi.

Nếu yêu cầu chỉ là **SLO xác suất** (“99% thay đổi được phản ánh trong 30 giây”), điều đó khác với **giới hạn cứng** (“không lượt đọc nào sau 30 giây được thấy bản cũ”). Đo P99 không thể thay cho kiểm tra hard deadline tại thời điểm đọc.

## 5. TTL liên quan gì tới invalidation và eviction?

TTL, invalidation và eviction giải quyết ba vấn đề khác nhau:

| Cơ chế | Kích hoạt | Tác động |
| --- | --- | --- |
| **TTL expiration** | Thời gian của mục đã hết theo chính sách | Không phục vụ mục như hit còn hạn; có thể loại khỏi cache |
| **Invalidation** | Hệ thống biết dữ liệu nguồn hoặc phụ thuộc đã thay đổi | Xóa/đánh dấu hết hiệu lực ngay, không đợi TTL |
| **Eviction** | Số mục, dung lượng hoặc chiến lược thay thế vượt ngưỡng | Loại mục để kiểm soát tài nguyên, kể cả khi TTL vẫn còn |

Ví dụ, Redis có thể **evict** một key còn 25 giây TTL khi memory vượt giới hạn. Một lượt đọc sau đó phải xử lý **cache miss** bằng cách nạp lại nguồn; không thể suy ra nguồn đã xóa bản ghi. Ngược lại, một giá trị có TTL chưa hết vẫn có thể sai ngay sau khi người quản trị sửa bản ghi nguồn, nên cần invalidation phù hợp.

### TTL không thay thế invalidation theo sự kiện

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant C as Redis
    participant R as Reader
    W->>DB: UPDATE + COMMIT phiên bản mới
    W->>C: Invalidate key sau commit
    R->>C: GET -> miss
    R->>DB: SELECT bản mới
    DB-->>R: Trả bản mới
    R->>C: Cache lại với TTL
```

Trong thực tế cần xử lý kênh invalidation lỗi, sự kiện lặp hoặc sai thứ tự, và **stale fill**: một lượt đọc cũ bắt đầu trước commit có thể ghi bản cũ trở lại **sau** khi invalidation hoàn tất. Nếu nghiệp vụ cần đảm bảo mạnh, phải dùng version/generation, điều kiện ghi nguyên tử hoặc đọc từ nguồn có thẩm quyền; chỉ `DEL` một lần và đặt TTL không loại bỏ được mọi race.

### TTL âm thường phải ngắn hơn

Kết quả `NOT_FOUND` có thể mất hiệu lực ngay sau khi bản ghi mới được tạo. Vì thế, negative caching thường dùng TTL ngắn, có dấu âm tường minh và invalidation sau `CREATE`. Tuy nhiên, `404` do thiếu quyền, timeout hoặc lỗi nguồn không được tự động diễn giải là “không tồn tại”.

## 6. Redis: lệnh TTL và ngữ nghĩa hết hạn

Redis cho phép đặt thời hạn theo giây, mili giây hoặc một mốc thời gian tuyệt đối. Ví dụ:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"price\":250000}" EX 60
TTL catalog:prod:product:v2:t:tenant-A:id:p-42
PTTL catalog:prod:product:v2:t:tenant-A:id:p-42
```

- `EX 60` đặt thời hạn **60 giây** cho key vừa ghi.
- `PX 1500` đặt thời hạn **1.500 mili giây**.
- `EXAT` và `PXAT` đặt thời điểm hết hạn tuyệt đối bằng Unix timestamp theo giây hoặc mili giây.
- `TTL key` trả số giây còn lại; `PTTL key` trả mili giây còn lại.
- `TTL` hoặc `PTTL` trả **-1** nếu key tồn tại nhưng không có thời hạn và **-2** nếu key không tồn tại.
- `EXPIRE key 60` đặt hoặc thay TTL của key hiện có; `PERSIST key` gỡ thời hạn để key không tự hết hạn do TTL.
- `GET` thông thường **không tự gia hạn TTL**.

Cẩn thận khi cập nhật một giá trị:

```redis
SET my:key "value-v1" EX 30
SET my:key "value-v2"
TTL my:key
```

Một lệnh `SET` mới **mặc định loại bỏ thời hạn trước đó**, trừ khi có tùy chọn giữ hạn phù hợp như `KEEPTTL`. Đoạn lệnh trên thường dẫn tới `TTL = -1`. Nếu ứng dụng dựa vào TTL để giới hạn tuổi mà một nhánh ghi quên `EX/PX`, mục có thể tồn tại vô thời hạn về mặt expiration. Nên đặt TTL trong cùng thao tác ghi để tránh khoảng lỗi giữa `SET` và `EXPIRE`:

```redis
SET my:key "value-v2" EX 30
```

**Redis xử lý key hết hạn bằng cơ chế truy cập thụ động và quét chủ động.** Một key đã quá hạn có thể chưa được dọn khỏi bộ nhớ vật lý ngay lập tức, nhưng khi được truy cập bình thường, Redis kiểm tra hạn và không trả nó như một giá trị hợp lệ. Do đó **bộ nhớ chưa giảm tức thì không chứng minh TTL không hoạt động**. Cần phân biệt key hết hạn, key bị eviction và key không có TTL.

### Những cấu hình cần kiểm tra

- Có giới hạn `maxmemory` và chính sách `maxmemory-policy` nào? Những khóa còn hạn có thể bị eviction.
- Có một số key mất TTL do lệnh ghi lại hoặc do serializer/writer khác không?
- TTL là thời hạn của **key vật lý trên Redis**, còn cache name và prefix của Spring Cache có thể thay đổi tên key.
- Khi Redis không sẵn sàng, ứng dụng sẽ đọc nguồn, phục vụ stale có giới hạn hay trả lỗi?
- Nếu nhiều dịch vụ cùng dùng Redis, TTL và key namespace có được quản lý nhất quán theo hợp đồng không?

Đừng dùng việc nhìn thấy một key trên Redis như bằng chứng rằng ứng dụng sẽ luôn lấy được nó: TTL, eviction, quyền truy cập và lỗi mạng đều có thể khiến đường đọc trở thành miss.

## 7. Caffeine: expire-after-write, expire-after-access và refresh

Caffeine là cache trong tiến trình JVM, thường có độ trễ truy cập thấp. Ví dụ giới hạn số mục và TTL tính từ lần ghi:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

Cache<UUID, ProductView> productCache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();
```

Một mục được ghi vào cache có thể bị coi là hết hạn sau 60 giây dù liên tục được đọc. Đổi sang `expireAfterAccess(Duration.ofSeconds(60))` nếu mục cần hết hạn sau 60 giây **không có truy cập**, nhưng phải hiểu **không có giới hạn tuổi từ lần xác nhận nguồn** nếu chỉ dùng cơ chế này.

### TTL khác nhau cho từng mục

Caffeine hỗ trợ interface `Expiry<K,V>` để định nghĩa thời gian hết hạn theo giá trị. Ví dụ ý tưởng: giá trị `FOUND` có TTL 60 giây, dấu `NOT_FOUND` chỉ 5 giây.

```java
Expiry<String, LookupResult> expiry = new Expiry<>() {
    @Override
    public long expireAfterCreate(String key, LookupResult value, long now) {
        return TimeUnit.SECONDS.toNanos(value.isFound() ? 60 : 5);
    }

    @Override
    public long expireAfterUpdate(String key, LookupResult value,
                                  long now, long currentDuration) {
        return TimeUnit.SECONDS.toNanos(value.isFound() ? 60 : 5);
    }

    @Override
    public long expireAfterRead(String key, LookupResult value,
                                long now, long currentDuration) {
        return currentDuration; // Không gia hạn trên mỗi lượt đọc.
    }
};
```

Đây là **đoạn minh họa**, cần import `Expiry`, `TimeUnit` và định nghĩa `LookupResult` trong dự án. Chính sách TTL theo entry giúp chọn tuổi theo ngữ nghĩa, nhưng mọi kết quả phải được kiểm tra độ mới và lỗi theo hợp đồng nghiệp vụ.

### Refresh-after-write không phải expiration

Caffeine có `refreshAfterWrite` cho các cache có loader thích hợp. Sau ngưỡng refresh, một truy cập có thể kích hoạt nạp lại **bất đồng bộ** và thường vẫn nhận **giá trị cũ trong khi refresh chạy**. Điều này khác với `expireAfterWrite`, nơi mục quá hạn không được phục vụ như hit thông thường.

```java
LoadingCache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(40))
    .expireAfterWrite(Duration.ofSeconds(60))
    .build(key -> authoritativeProductReader.load(key));
```

Phác thảo trên minh họa **soft refresh ở 40 giây**, expiration ở 60 giây. Việc đáp ứng **hard deadline thực sự** còn phải tính trường hợp refresh chạy chậm, lỗi, reader đọc từ replica stale và các lớp cache khác. `refreshAfterWrite` không bảo đảm giá trị được làm mới đúng ở giây 40: refresh thường được kích hoạt bởi truy cập sau ngưỡng và có thể hoàn tất muộn.

**Caffeine cục bộ không tự chia sẻ thời điểm hết hạn hoặc invalidation giữa các instance.** Một instance khác có thể giữ bản dữ liệu riêng tới TTL của nó; cần đồng bộ invalidation hoặc chấp nhận mô hình nhất quán đã định nghĩa.

## 8. Spring Cache: TTL thuộc về provider

`@Cacheable` của Spring giúp gắn cache với phương thức nhưng **không có tham số TTL chuẩn trực tiếp trên annotation**. TTL do `CacheManager`/provider cụ thể quản lý.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    // Phân quyền phải được thực hiện trước lời gọi vào reader này.
    @Cacheable(
        cacheNames = "productCardV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductCard::from)
            .orElse(null);
    }
}
```

Ví dụ trên cần import, constructor và định nghĩa `ProductRepository`, `ProductCard` trong dự án. Key gồm `tenantId` và `productId` để ngăn lẫn dữ liệu giữa tenant; phương thức phải được gọi qua Spring proxy để `@Cacheable` có hiệu lực. Trong trường hợp cache hit, phần thân phương thức **không chạy**, nên phân quyền theo actor phải được đảm bảo ở lớp luôn được gọi trước reader.

Với Spring Data Redis, có thể cấu hình TTL cho cache `productCardV2` bằng `RedisCacheConfiguration`:

```java
RedisCacheConfiguration productConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(60))
        .disableCachingNullValues();

// Ví dụ cấu hình cho RedisCacheManager khi xây dựng cache region:
// .withInitialCacheConfigurations(Map.of("productCardV2", productConfig))
```

Với `CaffeineCacheManager`, có thể cấu hình builder có `expireAfterWrite`. Cấu hình cụ thể tùy phiên bản Spring và cách dựng `CacheManager`; cần kiểm tra TTL thật của provider, không giả định mọi cache đều có TTL từ annotation.

Cũng cần phân biệt:

- `@Cacheable`: đọc cache và tính/nạp khi miss.
- `@CachePut`: thực thi phương thức rồi lưu kết quả; có thể làm **đặt lại TTL** cho key.
- `@CacheEvict`: làm mất hiệu lực; không phải refresh và không tự bảo đảm thứ tự với commit giao dịch.

Nếu cập nhật dữ liệu nguồn, phải xác định thời điểm invalidation **sau commit**, tránh ghi lại giá trị cũ và xử lý race, chứ không chỉ dựa vào TTL dài ngắn.

## 9. Nhiều tầng cache: giới hạn tuổi không tự lan theo

Một đường đọc thường gặp:

```text
Ứng dụng -> Caffeine L1 (expire-after-write 15s)
         -> Redis L2 (TTL 20s)
         -> PostgreSQL
```

Tình huống:

```text
T=0s   L1 và L2 có cùng phiên bản đã xác nhận từ nguồn
T=1s   PostgreSQL commit phiên bản mới
T=15s  L1 hết hạn, đọc lại bản cũ từ Redis L2 (còn TTL)
        L1 ghi bản đó và bắt đầu TTL 15s mới
T=20s  L2 hết hạn
T=29s  L1 vẫn có thể trả bản cũ vừa nạp ở T=15
T=30s  L1 mới hết hạn
```

**Giới hạn từ nguồn không phải `min(15s, 20s)`.** Mỗi tầng có thể gia hạn tuổi cục bộ khi sao chép bản cũ từ tầng khác.

### Một chiến lược bảo toàn hard age

Kèm metadata về **lần xác nhận nguồn** trong giá trị:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 147,
  "validatedAt": "2026-12-05T02:00:00Z",
  "hardExpiresAt": "2026-12-05T02:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo"
  }
}
```

Khi L1 nạp từ L2, nó không được tự đặt `hardExpiresAt = now + 60s`. Nếu hard deadline chỉ còn 7 giây, giới hạn sử dụng của L1 cũng phải **không quá 7 giây** (sau khi tính sai lệch thời gian và thời gian truyền).

Nếu dùng một đồng hồ đơn điệu để đo TTL trong cùng JVM, không gửi trực tiếp giá trị của đồng hồ đó sang instance khác để so sánh. Khi trao đổi metadata qua mạng, có thể dùng timestamp theo đồng hồ được quản lý, hoặc truyền thời hạn còn lại/tuổi đã đo với biên an toàn và xử lý sai lệch đồng hồ. Cần xác định rõ `validatedAt` thực sự đại diện cho **đọc nguồn có thẩm quyền**, không phải một lần tải lại từ cache L2.

**Quan trọng:** một mốc lần đọc nguồn không chứng minh nguồn chưa đổi sau mốc đó. Nó chỉ giúp kiểm soát **tuổi của lần xác nhận**. Nếu cần biết đã có phiên bản mới, phải bổ sung invalidation, revision check hoặc đường đọc đủ nhất quán.

## 10. TTL và tải nguồn khi nhiều mục hết hạn đồng thời

TTL quá ngắn không chỉ làm giảm hit rate. Nếu một số lượng lớn key được ghi vào cùng thời điểm và đều có cùng hạn, chúng có thể hết hạn đồng loạt:

```text
12:00:00  50.000 sản phẩm được prewarm với TTL 60s
12:01:00  Nhiều key hết hạn cùng lúc
12:01:01  Nhiều request miss -> cùng truy vấn PostgreSQL
```

Đây là một nguyên nhân phổ biến của **cache stampede/thundering herd**. Các biện pháp:

1. **Jitter TTL:** nếu giới hạn nghiệp vụ là 60 giây, phân tán TTL chẳng hạn ngẫu nhiên **50–60 giây**, tránh vượt mốc cứng 60 giây.
2. **Single-flight/coalescing theo key:** một tiến trình gom các request đồng thời cho một key thành một lần load.
3. **Giới hạn tải nguồn:** semaphore, rate limit, timeout, backoff và queue có giới hạn.
4. **Refresh sớm có kiểm soát:** chủ động làm mới key nóng trước lúc hết hạn, nhưng không phục vụ quá hard deadline.
5. **Phân tầng và prewarm chọn lọc:** làm nóng dữ liệu thực sự phổ biến thay vì toàn bộ tập key.
6. **Distributed coordination khi cần:** khóa phân tán phải có timeout, cơ chế tránh writer cũ và phương án fallback; không mặc định khóa là giải pháp hoàn chỉnh.

Caffeine có thể hợp nhất việc nạp cùng key trong một instance nếu dùng một loader thích hợp, nhưng không hợp nhất các miss giữa các instance khác nhau. Redis là cache chia sẻ nhưng **không tự bảo đảm chỉ một ứng dụng chạy truy vấn nguồn** khi key hết hạn; đồng bộ ở tầng ứng dụng vẫn có thể cần thiết.

### Chọn TTL quá dài cũng có chi phí

TTL dài giữ dữ liệu lâu hơn, có thể tăng memory footprint và thời gian phục vụ bản cũ nếu invalidation lỗi. Nhưng nó **không bảo đảm một mục sẽ tồn tại đủ TTL**: eviction có thể loại key sớm vì áp lực dung lượng. TTL vì vậy phải được thiết kế cùng kích thước cache, cardinality của key, chính sách eviction và dung lượng dự phòng.

## 11. Xử lý khi nguồn hoặc cache gặp lỗi

Khi Redis lỗi, cache miss hoặc một mục đã vượt hard deadline, hệ thống phải có **chính sách lỗi theo loại dữ liệu**:

| Dữ liệu / hành động | Khi không đọc lại nguồn được | Điều cần bảo vệ |
| --- | --- | --- |
| Nội dung bài viết hoặc mô tả không quan trọng | Có thể dùng bản cũ có giới hạn và hiển thị thông tin “cập nhật lần cuối” nếu nghiệp vụ cho phép | Không phục vụ stale quá giới hạn đã đồng ý |
| Dashboard tham khảo | Có thể trả snapshot cũ có timestamp | Không trình bày như số liệu thời gian thực |
| Giá cuối khi chốt đơn | Từ chối/xử lý lại khi không thể xác minh | Không quyết định giá bằng bản cache có thể cũ |
| Quyền truy cập nhạy cảm | Theo chính sách fail-closed thích hợp | Không cho phép thao tác chỉ vì cached permission còn tồn tại |
| Tồn kho dùng để giữ chỗ | Xác minh/giữ tại nguồn có thẩm quyền hoặc trả lỗi | Không bán vượt tồn kho do dữ liệu cache stale |

**Stale-while-revalidate** và **stale-if-error** có thể cải thiện khả dụng và độ trễ cho dữ liệu ít rủi ro; nhưng chúng là **ngoại lệ đối với chính sách hết hạn** và cần soft/hard deadline riêng. Đừng để một nhánh xử lý exception âm thầm trả giá trị đã quá hạn vô thời hạn.

Phân biệt hai câu hỏi: “**Có thể phục vụ bản cũ không?**” là quyết định nghiệp vụ; “**Có còn dữ liệu trong RAM hoặc Redis không?**” chỉ là trạng thái kỹ thuật.

## 12. Đo lường TTL và hiệu quả vận hành

Cấu hình `TTL=60s` không đủ để chứng minh hệ thống đạt mục tiêu. Cần quan sát cả **hiệu quả tăng tốc, tải nguồn, dung lượng và độ mới**:

| Chỉ số | Câu hỏi nó trả lời |
| --- | --- |
| Cache hit/miss rate theo vùng cache | TTL đang cho phép tái sử dụng bao nhiêu lượt đọc? |
| Miss theo nguyên nhân: absent, expired, evicted, decode error | Những lần đọc nguồn đến từ TTL hay áp lực RAM? |
| Tuổi mục tại thời điểm hit (age histogram) | Ứng dụng đang phục vụ mục thường già tới mức nào? |
| Refresh success/failure và thời gian refresh | Ngưỡng soft refresh có hiệu quả không? |
| Stale response count và tuổi bản stale | Có lượt đọc nào vượt soft TTL hoặc hard deadline không? |
| Event-to-visible lag, stale-read sampling | Sau thay đổi nguồn, bao lâu người dùng thấy phiên bản mới? |
| p95/p99 latency của GET và QPS nguồn | TTL quá ngắn có tạo miss storm hoặc tăng độ trễ không? |
| Bộ nhớ, số key, eviction, Redis expired keys | Dung lượng có kiểm soát được không? |
| Invalidation lag/failure | TTL có đang phải gánh mọi thay đổi vì cơ chế xóa lỗi không? |
| Clock skew hoặc age metadata bất thường | Deadline giữa các node có đang được diễn giải đúng không? |

Không nên gắn hàng triệu `tenantId` hoặc `userId` làm label metric có cardinality cao. Hãy nhóm theo loại cache và nhóm endpoint; khi điều tra key cụ thể, dùng log/tracing có quyền truy cập phù hợp và tránh lưu dữ liệu nhạy cảm.

### Một phép thử so sánh TTL

Giả sử cùng tập request ổn định, thử TTL 15, 30 và 60 giây:

| TTL thử nghiệm | Kỳ vọng | Rủi ro cần đo |
| --- | --- | --- |
| **15 giây** | Thường ít dùng bản cache có tuổi lớn | Nhiều miss, tải nguồn tăng |
| **30 giây** | Cân bằng ban đầu giữa hit rate và age | Có đáp ứng độ mới nghiệp vụ hay không? |
| **60 giây** | Có thể tăng hit rate, giảm số lần tải lại | Bản stale có thể tồn tại lâu hơn khi invalidation không hoạt động |

Đây chỉ là **giả thuyết cần đo**, không có bảo đảm hit rate tăng tuyến tính theo TTL hoặc một mức TTL luôn tối ưu. Tập truy cập, chính sách eviction, số key và tần suất thay đổi dữ liệu quyết định kết quả thực.

## 13. Các ca kiểm chứng quan trọng

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cache hit liên tục với expire-after-write | TTL không bị kéo dài bởi mỗi GET |
| Cache hit liên tục với expire-after-access | Deadline dịch theo truy cập như thiết kế; không dùng làm hard age nếu không có giới hạn thêm |
| Redis SET ghi lại một key đang có TTL | Key mới vẫn có TTL có chủ đích, tránh vô tình trở thành không hết hạn |
| Key vừa quá TTL | Đường đọc xử lý miss/refresh theo chính sách; không hiểu là nguồn đã xóa dữ liệu |
| Key còn TTL nhưng bị eviction | Ứng dụng tải lại bình thường; không giả định key luôn tồn tại đủ TTL |
| Nguồn thay đổi khi key còn hạn | Invalidation hoặc freshness deadline khiến đường đọc thấy bản mới trong mức cho phép |
| Reader cũ fill cache sau khi writer invalidation | Độ cũ không vượt hợp đồng; dùng revision/fencing nếu cần |
| Cache L1 nạp bản cũ từ L2 | Không reset hard age theo thời gian mới tại L1 |
| Read replica chậm sau khi TTL hết | Không tự coi bản vừa nạp là mới nhất nếu nguồn vẫn stale |
| Refresh lỗi ngay trước hard deadline | Không phục vụ stale vô hạn; fallback/trả lỗi đúng nghiệp vụ |
| Nhiều key hết hạn đồng loạt | Rate limit, jitter và coalescing giữ QPS nguồn trong ngưỡng |
| Thay đổi cache schema hoặc key namespace | Dữ liệu version cũ không được giải mã theo schema mới một cách sai |
| Cùng ID trong hai tenant | TTL và key của tenant A không làm lẫn dữ liệu tenant B |
| Server có độ lệch đồng hồ | Metadata age/deadline không bị diễn giải thành giá trị âm hoặc gia hạn vô hạn |

Một số lỗi chỉ lộ khi **đẩy nhanh đồng hồ thử nghiệm hoặc kiểm soát thời gian bằng ticker**, khi chủ động gây race giữa read-fill và invalidation, hoặc khi cố ý cho Redis/nguồn lỗi vào thời điểm hết hạn. Đừng chỉ thử một lượt `PUT` rồi `GET`.

## 14. Bài tập áp dụng: một hệ thống catalog nhiều tầng

Một hệ thống có đường đọc:

```text
Client -> API -> Caffeine L1 -> Redis L2 -> PostgreSQL primary
```

Dữ liệu giá tham khảo được phép phản ánh thay đổi chậm tối đa **30 giây**. Hệ thống đang đặt:

- Caffeine `expireAfterAccess(20s)`.
- Redis `SET EX 30`.
- Không có invalidation theo sự kiện.
- Khi Redis timeout, API có thể phục vụ bản cũ trong Caffeine.
- Một số yêu cầu đọc đi tới read replica PostgreSQL, có lúc chậm tới 8 giây.

Hãy phân tích:

1. Vì sao `expireAfterAccess(20s)` có thể giữ giá cũ lâu hơn 30 giây khi endpoint được gọi liên tục?
2. Nếu thay L1 thành `expireAfterWrite(10s)`, vì sao việc nạp lại từ Redis L2 vẫn có thể kéo dài tuổi kết quả so với nguồn?
3. Tính những đoạn độ trễ nào ngoài TTL của Redis khi nguồn đọc là replica?
4. Cơ chế nào cần thêm để đảm bảo một **hard freshness deadline** 30 giây, kể cả khi Redis hoặc PostgreSQL lỗi?
5. Nếu 500 khóa phổ biến cùng hết hạn một giây, cách nào giúp tránh đẩy quá nhiều lượt đọc tới PostgreSQL?
6. Những metrics nào chứng minh hệ thống giảm tải mà vẫn đáp ứng yêu cầu giá tham khảo?

**Gợi ý:** cần giới hạn tuổi **từ lần xác nhận nguồn đủ mới**, không cho các tầng gia hạn deadline; kết hợp invalidation sau commit, đường đọc phù hợp với consistency và chính sách fail khi không xác minh được. Nếu thực sự không thể đáp ứng giới hạn cứng trong sự cố, ứng dụng phải **không trả bản cũ như dữ liệu bảo đảm còn hợp lệ**. TTL chỉ là một phần của thiết kế đó.

## Kết luận

TTL đặt giới hạn thời gian cho **một mục cache theo chính sách hết hạn đã chọn**; nó **không tự bảo đảm dữ liệu giống nguồn tại thời điểm đọc**. Expire-after-write giúp giới hạn tuổi kể từ lần ghi, expire-after-access phục vụ mục tiêu loại dữ liệu không dùng tới, refresh-after-write hỗ trợ cập nhật nhưng không thay hard deadline. Khi thiết kế thực tế, cần xác định sự kiện bắt đầu TTL, cách gia hạn, giới hạn tuổi cứng, invalidation, tác động cache nhiều tầng, lỗi và độ trễ nguồn. Chọn và đo TTL cùng hit/miss rate, latency, eviction, tải nguồn và **thời gian nhìn thấy phiên bản mới** để cache vừa nhanh vừa đúng với mức độ mới nghiệp vụ chấp nhận.
