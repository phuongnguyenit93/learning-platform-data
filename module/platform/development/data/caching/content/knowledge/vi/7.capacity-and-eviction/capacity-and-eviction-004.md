# Chính sách loại bỏ mục ít được dùng thường xuyên (LFU)

## 1. LFU giải quyết vấn đề gì?

Cache giúp ứng dụng giảm độ trễ và số lần truy cập cơ sở dữ liệu, dịch vụ ngoài hoặc nguồn tính toán tốn kém. Tuy nhiên, bộ nhớ cache có giới hạn. Khi đã đạt ngưỡng dung lượng và cần nhận thêm dữ liệu, hệ thống phải quyết định **giữ mục nào, loại bỏ mục nào**.

**LFU** (*Least Frequently Used*) là chính sách ưu tiên loại bỏ mục có **tần suất sử dụng thấp nhất**, nhằm dành tài nguyên cho những mục thường xuyên được truy cập. Ví dụ, nếu sản phẩm A được đọc hàng nghìn lần mỗi ngày còn sản phẩm B chỉ được đọc một lần, LFU có xu hướng giữ A và chọn B làm ứng viên bị loại khi bộ nhớ đầy.

Bài này thuộc chương **Dung lượng và loại bỏ** của module **DATA_CACHING**. Mục tiêu của toàn module là thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; vì vậy cần hiểu cả hiệu quả của LFU lẫn giới hạn của nó. Phần cuối liên hệ đến Redis, Caffeine, Spring Cache và các phép đo vận hành.

Sau bài học, bạn cần:

1. Giải thích cách đếm tần suất và lựa chọn mục bị loại của LFU, kể cả khi nhiều mục có cùng tần suất.
2. Phân biệt **LFU**, **LRU**, **TTL/expiration** và **invalidation**.
3. Nhận ra nguy cơ giữ một mục từng rất phổ biến nhưng hiện đã lỗi thời về mức độ sử dụng; hiểu vai trò của **aging/decay**.
4. Phân biệt LFU chính xác với các chính sách xấp xỉ trong Redis và Caffeine.
5. Đánh giá LFU bằng hit rate, miss rate, tải nguồn, bộ nhớ, độ trễ và chất lượng dữ liệu.

## 2. LFU nằm ở đâu trong vòng đời một mục cache?

Một mục cache thường có **khóa**, **giá trị**, có thể có **TTL** và một số dữ liệu quản lý khác. Khi xảy ra thao tác đọc, cache tìm khóa để xác định *hit* hoặc *miss*. Một chính sách LFU có thể ghi nhận hoạt động sử dụng để đưa ra quyết định loại bỏ khi cần thêm chỗ.

```mermaid
flowchart TD
    A["Ứng dụng cần đọc khóa K"] --> B{"K có mục hợp lệ?"}
    B -->|Có: HIT| C["Trả giá trị; có thể cập nhật thống kê sử dụng"]
    B -->|Không: MISS| D["Nạp dữ liệu từ nguồn"]
    D --> E{"Có nên nhận mục mới vào cache?"}
    E -->|Không| F["Trả kết quả, không lưu"]
    E -->|Có| G{"Cache còn đủ dung lượng?"}
    G -->|Có| H["Lưu mục mới"]
    G -->|Không| I["Chọn mục để loại theo chính sách eviction"]
    I --> H
    H --> J["Trả kết quả"]
    C --> J
    F --> J
```

Trong một LFU cơ bản, bước **chọn mục để loại** sẽ ưu tiên khóa có bộ đếm sử dụng nhỏ nhất. Nhưng quyết định **có nên nhận mục mới vào cache** (*admission*) là vấn đề riêng: một số hệ thống luôn nhận mục mới và đẩy mục cũ ra; một số hệ thống so sánh độ hữu ích dự kiến của mục mới với mục đang giữ.

Cần phân biệt bốn khái niệm:

| Cơ chế | Vì sao một mục không còn được dùng? | Dựa chủ yếu vào |
| --- | --- | --- |
| **LFU eviction** | Cache cần giải phóng chỗ, mục ít được dùng được chọn để loại | Tần suất truy cập ước tính/được đếm |
| **LRU eviction** | Cache cần giải phóng chỗ, mục lâu không được truy cập được chọn | Thời điểm truy cập gần nhất |
| **TTL / expiration** | Mục vượt thời hạn hợp lệ đã đặt | Thời gian và chính sách hết hạn |
| **Invalidation** | Ứng dụng chủ động loại bỏ vì biết dữ liệu nguồn đã thay đổi | Tín hiệu/cập nhật nghiệp vụ |

**LFU không bảo đảm dữ liệu mới.** Một mục có thể được đọc hàng triệu lần và có tần suất cao nhưng vẫn chứa giá trị cũ. Cần TTL, cập nhật hoặc invalidation riêng nếu nghiệp vụ yêu cầu độ mới. Mặt khác, một mục chưa hết TTL vẫn có thể bị LFU loại trước vì cache thiếu dung lượng.

## 3. LFU chọn mục bị loại như thế nào?

Để học nguyên lý, xét **LFU chính xác đơn giản** với ba quy tắc:

- Mỗi khóa mới được đưa vào cache bắt đầu với tần suất `1` (quy ước minh họa; không phải mọi sản phẩm dùng cùng giá trị khởi tạo).
- Mỗi lần đọc **hit** tăng tần suất của khóa thêm `1`; đọc miss không tăng tần suất của mục chưa tồn tại.
- Khi cache đầy và phải đưa mục mới vào, loại khóa có tần suất nhỏ nhất. Nếu hòa, loại khóa **lâu được dùng nhất** trong nhóm cùng tần suất (*LFU with LRU tie-break*).

### 3.1. Mô phỏng cache chứa tối đa ba khóa

Ký hiệu `A:3` có nghĩa mục A đang có tần suất `3`.

| Bước | Thao tác | Trạng thái sau thao tác | Quyết định |
| --- | --- | --- | --- |
| 1 | Ghi A, B, C | `A:1, B:1, C:1` | Cache vừa đủ ba mục |
| 2 | Đọc A hai lần, đều hit | `A:3, B:1, C:1` | A được ưu tiên giữ |
| 3 | Đọc B một lần, hit | `A:3, B:2, C:1` | C có tần suất thấp nhất |
| 4 | Cần ghi D | `A:3, B:2, D:1` | **Loại C**, rồi nhận D |
| 5 | Đọc D một lần, hit | `A:3, B:2, D:2` | B và D hòa tần suất |
| 6 | Cần ghi E | `A:3, D:2, E:1` | **Loại B** vì B lâu không được dùng hơn D |

Ở bước 4, LFU loại C ngay cả khi C có thể mới được ghi hơn A: thuật toán ưu tiên **số lần sử dụng**, không chỉ ưu tiên sự gần đây.

Ở bước 6, hai mục B và D đều có tần suất 2; phải công bố quy tắc xử lý hòa. Với **LRU tie-break**, B bị loại vì lần truy cập gần nhất của B xảy ra ở bước 3, còn D ở bước 5. Thuật toán LFU tổng quát **không bắt buộc** phải dùng LRU để phá hòa: một hệ thống có thể dùng thời gian tạo, ngẫu nhiên hoặc tiêu chí khác.

### 3.2. Tư duy về tần suất

Nếu `f(K)` là bộ đếm của khóa K thì LFU chính xác cơ bản chọn:

```text
victim = khóa K có f(K) nhỏ nhất trong các mục hiện có

Nếu nhiều khóa có cùng f(K):
    dùng tie-break, ví dụ khóa ít được dùng gần đây nhất
```

Việc "thường xuyên" ở đây là **trong khoảng lịch sử mà bộ đếm ghi nhận**. Nếu không đặt giới hạn hoặc không giảm tần suất cũ, bộ đếm cộng dồn từ khi mục bắt đầu được theo dõi. Khi hệ thống làm mới đếm theo thời gian, LFU dần ưu tiên các khóa được dùng nhiều **gần đây** hơn.

### 3.3. Mã giả cho một LFU chính xác

```text
get(key):
    if key not in cache:
        return MISS
    item = cache[key]
    increaseFrequencyAndUpdateTieOrder(item)
    return item.value

put(key, value):
    if key already in cache:
        updateValueAndApplyDefinedFrequencyPolicy(key, value)
        return
    if capacity == 0:
        return
    if cache is full:
        victim = leastFrequentItemUsingTieBreaker()
        remove(victim)
    insert(key, value, initialFrequency = 1)
```

Mã giả giúp thấy ba điểm phải xác định trong triển khai thật: **thao tác nào được tính là sử dụng**, **một lần ghi lại cùng khóa có tăng/giữ/reset bộ đếm không**, và **cách phá hòa**. Các thư viện có chính sách nội bộ riêng; không suy rằng mọi `put` đều tăng tần suất như `get`.

Một LFU chính xác có thể đạt thời gian kỳ vọng `O(1)` cho `get`, `put` và chọn mục loại bằng cách kết hợp bảng băm và các danh sách liên kết nhóm theo tần suất. Đổi lại nó cần thêm dữ liệu quản lý và công việc cập nhật mỗi lần truy cập. Triển khai đơn giản chỉ quét tất cả khóa để tìm bộ đếm nhỏ nhất có thể tốn `O(n)` khi loại một mục, không phù hợp cache lớn hoặc tải cao.

## 4. So sánh LFU và LRU: "hay dùng" khác "mới dùng"

**LRU** (*Least Recently Used*) loại mục có lần truy cập gần nhất cách hiện tại xa nhất. **LFU** loại mục có tần suất thấp nhất theo lịch sử/ước lượng. Hai chiến lược có thể chọn hai mục khác nhau trong cùng tình huống.

Giả sử cache có hai mục A và B, không xét TTL:

- A từng được đọc `1.000` lần, nhưng đã không được đọc trong 30 phút.
- B vừa được đọc 5 lần trong một phút gần nhất.
- Cache đầy và có mục C mới cần lưu.

Một LFU với bộ đếm tích lũy chưa suy giảm có xu hướng giữ A (`1.000` lớn hơn `5`), chọn B. Một LRU có xu hướng chọn A vì A lâu không được dùng. **Chiến lược nào tốt hơn phụ thuộc các lượt đọc sắp tới**: nếu A tiếp tục được dùng nhiều, LFU giữ A có lợi; nếu nhu cầu đã chuyển sang B, việc giữ A trở nên lãng phí.

| Tình huống tải | LFU có thể mạnh ở đâu? | LFU có thể yếu ở đâu? |
| --- | --- | --- |
| Tập khóa nóng ổn định, phân bố truy cập lệch | Nhận ra khóa phổ biến lâu dài và giữ chúng trước truy cập ngẫu nhiên | Cần thời gian để học tần suất ban đầu |
| Một lượt quét tuần tự qua rất nhiều khóa | Các khóa từng phổ biến có thể không bị thay thế ngay vì mục chỉ đọc một lần | Tùy cơ chế nhận mục mới và độ cũ của thống kê |
| Khóa nóng thay đổi nhanh theo giờ/sự kiện | LFU có aging/decay có thể thích nghi | LFU chỉ cộng dồn dễ giữ khóa nóng của quá khứ |
| Mỗi khóa được đọc đúng một lần | Không có nhiều thông tin tần suất để phân biệt | Overhead theo dõi tần suất có thể không mang lại lợi ích |
| Giá trị có kích thước rất chênh lệch | Có thể phối hợp giới hạn theo trọng số và chính sách phù hợp | Chỉ đếm hit bỏ qua chi phí bộ nhớ và lợi ích mỗi mục |

Không nên kết luận "LFU luôn tốt hơn LRU". Tính phù hợp phụ thuộc **hình dạng tải truy cập** và chi phí của lượt miss. Việc thêm chính sách nhận mục (*admission*) và suy giảm tần suất có thể làm kết quả khác LFU/LRU thuần túy.

## 5. Vì sao LFU cần aging hoặc decay?

### 5.1. Vấn đề "khóa hot của quá khứ"

Một khóa `news:old-event` được truy cập 50.000 lần trong ngày đầu, sau đó hầu như không ai đọc nữa. Khóa `news:new-event` mới xuất hiện, bắt đầu được đọc nhiều nhưng chưa có cơ hội tích lũy 50.000 lần. Nếu bộ đếm cũ được giữ nguyên mãi, LFU tích lũy có thể tiếp tục giữ bài cũ ngay cả khi lượng truy cập thực tế đã chuyển sang bài mới.

Hiện tượng này thường gọi là **cache pollution do lịch sử truy cập**: bộ nhớ bị chiếm bởi những mục từng phổ biến nhưng hiện không còn đáng ưu tiên.

### 5.2. Các cách làm tần suất phản ánh nhu cầu gần đây

| Phương án | Ý tưởng | Giới hạn |
| --- | --- | --- |
| **Decay / aging** | Theo thời gian, giảm trọng số của tần suất cũ | Cần chọn tốc độ giảm phù hợp nhịp thay đổi của tải |
| **Đếm theo cửa sổ thời gian** | Chỉ xét hoạt động trong một khoảng quan sát gần đây | Có thêm chi phí bộ nhớ, làm tròn/cắt cửa sổ |
| **Sketch tần suất xấp xỉ** | Dùng cấu trúc gọn để ước lượng độ phổ biến | Có sai số, va chạm và phụ thuộc chính sách làm mới |
| **Kết hợp recency với frequency** | Cân bằng "mới truy cập" và "được dùng nhiều" | Chính sách phức tạp hơn LFU thuần |

Ví dụ suy giảm định kỳ theo một quy tắc đơn giản:

```text
Tần suất cũ:
  A = 1.000, B = 80, C = 10

Sau một lần giảm một nửa (ví dụ):
  A = 500, B = 40, C = 5

Nếu tiếp tục giảm nhiều chu kỳ trong khi B được truy cập thêm:
  B có thể vượt A, phản ánh nhu cầu mới
```

Đây là minh họa **logic aging**, không phải thuật toán cụ thể của Caffeine hay Redis. Chiến lược decay phải được kiểm tra với tải thật: giảm quá chậm gây bám lịch sử; giảm quá nhanh làm lợi thế của khóa phổ biến bị quên sớm.

Một bộ đếm không cần tăng vô hạn. Trong cache triển khai thực tế, số đếm có thể là **xấp xỉ**, được bão hòa tại ngưỡng nhất định hoặc được điều chỉnh theo thời gian. Vì vậy, không được đọc chỉ số tần suất nội bộ như "số lần truy cập chính xác kể từ khi ứng dụng chạy" nếu tài liệu công nghệ không bảo đảm điều đó.

## 6. LFU, TTL, cập nhật và dung lượng tác động lẫn nhau thế nào?

Chính sách LFU chỉ quyết định thứ tự ưu tiên khi phải **loại mục do sức chứa**. Nó không tự giải quyết các vấn đề sau:

1. **Mục hết TTL:** mục đã hết hạn không nên tiếp tục được trả như hit hợp lệ chỉ vì có tần suất cao; mục cũ có thể bị loại hoặc nạp lại theo loader.
2. **Dữ liệu nguồn thay đổi:** cần cập nhật cache hoặc invalidation; dữ liệu sai vẫn có thể rất phổ biến.
3. **Giá trị lớn:** một mục chiếm 40 MiB có thể gây áp lực hơn nhiều mục nhỏ. Giới hạn theo số mục và giới hạn theo trọng số/bộ nhớ là hai cách quản lý khác nhau.
4. **Cache miss đồng thời:** khi khóa hot bị loại hoặc hết hạn, nhiều yêu cầu có thể đồng thời truy vấn nguồn (*cache stampede*). LFU không tự ngăn stampede; cân nhắc single-flight, loader đồng bộ theo khóa, refresh hợp lý hoặc chính sách TTL.
5. **Nhiều nhóm người dùng:** tần suất toàn cục có thể thiên về tenant có nhiều yêu cầu; nếu cần công bằng, cân nhắc quota hoặc phân vùng cache.

### Ghi lại cùng khóa có thay tần suất không?

Giả sử cache lưu `product:42 → V1`, rồi ứng dụng cập nhật thành `V2`. Có ít nhất ba quyết định hợp lệ tùy nghiệp vụ:

- **Giữ tần suất** vì đây vẫn là cùng khóa logic và lượng truy cập trước đó còn phản ánh độ phổ biến.
- **Đặt lại tần suất** vì giá trị mới thay đổi đặc tính, chi phí tải hoặc giá trị sử dụng.
- **Dùng chính sách riêng của provider** vì thuật toán kết hợp tần suất ước tính với giai đoạn thử nhận mục.

Không có một quy tắc LFU chung nào yêu cầu mọi provider phải làm giống nhau. Khi thay TTL hoặc cập nhật giá trị, cần phân biệt **mốc hết hạn** với **thống kê truy cập dùng cho eviction**.

### Chỉ số "tần suất trên mỗi byte"

Nếu tối ưu dựa trên bộ nhớ, trực giác muốn giữ mục có nhiều hit so với chi phí chứa:

```text
benefit_per_byte ≈ estimated_saved_source_cost / estimated_bytes
```

Tuy nhiên, đây chỉ là một **tiêu chí phân tích lợi ích**. LFU đơn giản không nhất thiết dùng công thức này để chọn mục. Có thể cần thuật toán cân nhắc kích thước, chi phí nạp và độ phổ biến nếu các mục không đồng đều.

## 7. Redis: LFU gần đúng theo cấu hình eviction

Redis có các chính sách eviction dựa trên LFU, thường gặp:

- **`allkeys-lfu`:** khi cần loại để đáp ứng giới hạn bộ nhớ, các khóa nói chung có thể trở thành ứng viên, kể cả khóa không có TTL.
- **`volatile-lfu`:** chỉ xét nhóm khóa có đặt expiry; nếu không có đủ khóa thuộc nhóm này, một số thao tác ghi có thể không giải phóng được chỗ và gặp lỗi bộ nhớ.

Ví dụ cấu hình minh họa trong `redis.conf` cho một **Redis cache chuyên dụng**, với kích thước được điều chỉnh theo môi trường:

```conf
maxmemory 256mb
maxmemory-policy allkeys-lfu
maxmemory-samples 5

# Các tham số điều chỉnh hành vi LFU:
# lfu-log-factor 10
# lfu-decay-time 1
```

Các tham số được chú thích ở đây chỉ là gợi ý về tên cấu hình cần hiểu, không yêu cầu áp dụng giá trị cụ thể. `maxmemory` đặt giới hạn chính sách bộ nhớ, `maxmemory-policy` chọn quy tắc eviction và `maxmemory-samples` ảnh hưởng số lượng ứng viên Redis xem xét trong quá trình loại mục.

**Redis LFU không phải bộ đếm hit chính xác toàn lịch sử.** Redis dùng bộ đếm tần suất xấp xỉ với cơ chế tăng xác suất/logarithmic và suy giảm theo thời gian. Eviction sử dụng **lấy mẫu các ứng viên**, vì thế mục bị loại không nhất thiết là khóa ít được đọc nhất trong toàn bộ Redis theo một phép so sánh tuyệt đối.

Một vài lệnh quan sát có thể dùng trên môi trường thử nghiệm:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples

INFO memory
INFO stats

# Khi đã bật một chính sách LFU và khóa tồn tại:
OBJECT FREQ product:SKU-42
```

`OBJECT FREQ` phản ánh **counter LFU nội bộ xấp xỉ**, không phải tổng số lần `GET` chính xác. `INFO stats` có các chỉ số như `keyspace_hits`, `keyspace_misses` và `evicted_keys` để quan sát cache; cần tính chênh lệch giữa các mốc theo cùng khoảng đo. Khi muốn so sánh tần suất giữa các khóa, nhớ rằng counter có decay và ứng viên eviction được lấy mẫu.

**Lưu ý về dữ liệu:** Khi dùng `allkeys-lfu`, một khóa có thể bị loại ngay cả khi không đặt TTL. Redis cache dưới áp lực bộ nhớ không nên là nơi duy nhất lưu dữ liệu nghiệp vụ cần bền vững. Việc Redis hỗ trợ RDB/AOF không biến một chính sách eviction thành bảo đảm không mất dữ liệu của nguồn sự thật.

### Khi nào nên cân nhắc allkeys-lfu thay cho volatile-lfu?

Nếu toàn bộ instance Redis chỉ dùng làm cache có thể tái tạo, `allkeys-lfu` giúp chính sách lựa chọn trên toàn bộ không gian khóa. Nếu chung instance có cả khóa mang TTL và khóa không TTL, `volatile-lfu` chỉ loại nhóm có TTL nhưng cũng có thể dẫn tới tình trạng không có đủ ứng viên. Thiết kế an toàn hơn thường là **tách dữ liệu bền vững và dữ liệu cache** theo vai trò/instance, rồi cấu hình eviction đúng phạm vi.

## 8. Caffeine: W-TinyLFU không giống LFU thuần

Caffeine là thư viện cache trong tiến trình Java. Khi cấu hình giới hạn sức chứa, Caffeine sử dụng một chính sách quản lý/nhận mục hiện đại dựa trên **Window TinyLFU** (*W-TinyLFU*), kết hợp ước lượng tần suất và thông tin về sự gần đây, thay vì giữ bộ đếm LFU chính xác cho mọi khóa và luôn chọn khóa có tổng hit nhỏ nhất.

Ví dụ đơn giản:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, String> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

productCache.put("product:SKU-42", "Bàn phím cơ");
String value = productCache.getIfPresent("product:SKU-42");

System.out.println(productCache.stats());
```

Ở đây:

- `maximumSize(10_000)` giới hạn số lượng mục theo chính sách sức chứa; không bảo đảm tồn tại chính xác 10.000 mục trong mọi thời điểm.
- Caffeine thu thập thông tin truy cập để ra quyết định quản lý mục. `recordStats()` bật thống kê hit/miss/eviction phục vụ quan sát, **không phải công tắc bật LFU**.
- Khi cache đầy, quyết định giữ/nhận mục mới phụ thuộc chính sách nội bộ. Không thể dùng bảng LFU chính xác ở mục 3 để dự đoán chắc chắn khóa nào Caffeine sẽ loại.
- Muốn kiểm soát TTL, có thể bổ sung `expireAfterWrite` hoặc `expireAfterAccess`; các cấu hình này giải quyết expiration, không phải tiêu chí chọn nạn nhân theo tần suất.

Nếu dung lượng giữa các mục khác nhau đáng kể, Caffeine còn hỗ trợ giới hạn theo trọng số:

```java
Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(50_000_000)
    .weigher((String key, byte[] value) -> value.length)
    .recordStats()
    .build();
```

Ví dụ coi trọng số là số byte nội dung của `value` và giới hạn khoảng 50 triệu đơn vị trọng số. **Đó không phải phép đo chính xác tổng RAM của JVM**: overhead đối tượng, khóa, cấu trúc cache và thay đổi đối tượng sau khi chèn không nhất thiết được tính. Cần tránh giữ một mảng byte rồi chỉnh sửa kích thước/nội dung theo cách làm trọng số trở nên sai lệch; lựa chọn giá trị bất biến hoặc tạo bản mới là an toàn hơn.

Với Caffeine, hãy đánh giá **hit rate, hit/miss trong các giai đoạn tải thay đổi và khả năng thích nghi** thay vì khẳng định là đang chạy LFU thuần.

## 9. Spring Cache: chú thích không chọn LFU

Spring Cache cung cấp lớp trừu tượng để khai báo phương thức có cache. Ví dụ:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku")
public ProductDto findProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "productDetails", key = "#sku")
public void invalidateProduct(String sku) {
    // Giả định việc cập nhật nguồn đã được xử lý phù hợp.
}
```

`@Cacheable` xác định vị trí tra cache và khóa, còn `@CacheEvict` yêu cầu loại mục chủ động. Cơ chế **LFU, LRU, W-TinyLFU, TTL hoặc giới hạn bộ nhớ** thực tế được quyết định bởi `CacheManager`, provider và cấu hình đằng sau. Không có quy tắc chung rằng thêm `@Cacheable` sẽ bật LFU.

Nếu Spring Cache dùng Redis, cần kiểm tra eviction policy của instance Redis. Nếu dùng Caffeine, cần kiểm tra cấu hình `maximumSize` hoặc `maximumWeight` và thuật toán nội bộ của Caffeine. Hai ứng dụng dùng cùng annotation có thể có hành vi loại mục khác nhau vì provider và điều kiện vận hành khác nhau.

Ngoài ra, cần gọi phương thức qua cơ chế Spring Cache đã cấu hình; các trường hợp gọi nội bộ bỏ qua interceptor/proxy có thể khiến kỳ vọng hit/miss không khớp. Cần phân biệt `@CacheEvict` do nghiệp vụ yêu cầu với eviction tự động do thiếu dung lượng.

## 10. Đo LFU: nhiều hit hơn có phải luôn tốt hơn?

**Hit rate** cho biết tỷ lệ lượt tra cứu được đáp ứng từ cache:

```text
hit_rate  = hits / (hits + misses) * 100%
miss_rate = misses / (hits + misses) * 100%
```

Trong cùng một cửa sổ đo, nếu có 8.500 hit và 1.500 miss, hit rate là `85%`. Tuy nhiên, cache đạt 85% hit chưa chắc tốt hơn cache 82% hit nếu những lần miss còn lại có chi phí rất đắt, giá trị cache lớn, hoặc dữ liệu bị lỗi thời.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `hits` / `misses` và tỷ lệ hit theo nhóm khóa | LFU đang giữ những loại dữ liệu nào? |
| `evictions` theo thời gian | Mức độ áp lực bộ nhớ ra sao? |
| `cache_size`, `used_memory` và giới hạn dung lượng | Có đang chạm trần liên tục không? |
| `source_qps` và thời gian tải nguồn | Giảm tải database/API được bao nhiêu? |
| p50/p95/p99 độ trễ API | Thời gian phản hồi thực sự thay đổi thế nào? |
| Chi phí cập nhật metadata/CPU | Theo dõi tần suất có gây overhead không? |
| Tỷ lệ hit sau khi nhu cầu chuyển từ khóa A sang B | Chính sách có giữ "khóa hot của quá khứ" quá lâu không? |
| Số lần trả dữ liệu cũ vượt ngưỡng | LFU có vô tình giữ giá trị lỗi thời mà thiếu invalidation không? |

### Thử nghiệm với hai pha tải

Có thể dựng một thử nghiệm nhỏ:

1. **Pha 1:** 80% lượt đọc tập trung vào nhóm A; 20% trải ra nhóm B.
2. **Pha 2:** đảo lại, 80% đọc nhóm B; nhóm A chỉ còn ít yêu cầu.
3. Cố định dung lượng cache, kích thước dữ liệu và mô hình miss; so sánh LRU, LFU không aging và LFU có decay/admission.
4. Ghi các chỉ số theo từng pha, đặc biệt **khoảng thời gian thích nghi sau chuyển pha**.

Ví dụ số liệu *giả định để phân tích*, không phải benchmark công nghệ:

| Chính sách | Hit rate pha 1 | Hit rate 5 phút đầu pha 2 | Điều cần quan sát |
| --- | ---: | ---: | --- |
| LRU | 89% | 80% | Có thích nghi nhanh khi nhóm hot đổi không? |
| LFU chỉ tích lũy | 92% | 60% | Có giữ khóa A quá lâu vì lịch sử không? |
| LFU có decay/admission | 91% | 84% | Có cân bằng phổ biến dài hạn và thay đổi mới không? |

Các số liệu chỉ để minh họa cơ chế đánh đổi. Không có kết luận cố định rằng LFU có decay luôn đạt 84% hit hoặc luôn thắng LRU. Tải thực tế, số lượng khóa, chu kỳ decay, chi phí miss, kích thước mục và thuật toán cụ thể có thể đảo thứ hạng.

**Đánh giá đúng đắn:** LFU không làm thay TTL hoặc invalidation. Nếu hit rate tăng nhưng số lượt đọc dữ liệu cũ cũng tăng, cần xem lại thời hạn hết hiệu lực hoặc cơ chế cập nhật nguồn; không nên dùng hit rate làm tiêu chí duy nhất.

## 11. Các lỗi triển khai và vận hành thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đồng nhất LFU với LRU | Dự đoán sai mục bị loại | Xác định tiêu chí tần suất, recency và tie-break thực tế |
| Dùng bộ đếm tích lũy mãi mãi | Khóa nóng cũ chiếm cache | Cân nhắc aging, cửa sổ thời gian hoặc admission thích nghi |
| Đếm mọi lần miss như một lần hit của khóa đang cache | Thống kê bị hiểu sai | Định nghĩa rõ sự kiện nào thay đổi tần suất |
| Giữ quá nhiều metadata tần suất | Tốn bộ nhớ/CPU để tiết kiệm cache | So sánh lợi ích với overhead; cân nhắc thuật toán gần đúng |
| Không giới hạn số mục/dung lượng | Có thể vượt ngân sách bộ nhớ | Cấu hình giới hạn và giám sát eviction/memory |
| Chỉ dùng LFU, bỏ qua TTL/invalidation | Trả dữ liệu cũ dù hit cao | Thiết kế riêng độ mới và đồng bộ với nguồn |
| Dùng Redis `volatile-lfu` nhưng gần như không có khóa có TTL | Không có đủ ứng viên để giải phóng bộ nhớ | Kiểm tra nhóm khóa eligible và chính sách instance |
| Tưởng `recordStats()` của Caffeine bật LFU | Hiểu sai chính sách thật | Phân biệt thu thập thống kê với quản lý sức chứa |
| Đưa dữ liệu quan trọng duy nhất vào cache có eviction | Có thể mất dữ liệu nghiệp vụ | Lưu ở nguồn bền vững, coi cache là dữ liệu có thể tái tạo |
| Chỉ benchmark khi tập khóa hot đứng yên | Không thấy nhược điểm của LFU khi nhu cầu đổi | Kiểm tra nhiều pha tải và thêm tình huống lỗi/eviction |

## 12. Bài tập tự kiểm tra

**Bài 1.** Cache có sức chứa ba mục, lần lượt được truy cập `A` 12 lần, `B` 5 lần và `C` 2 lần. Khi cần thêm `D`, LFU cơ bản sẽ chọn mục nào? Giả sử các mục đều hợp lệ và không có điều kiện khác.

**Bài 2.** Cache có `A:4`, `B:4`, `C:6`. B được truy cập gần đây hơn A. Với LFU và LRU tie-break, mục nào bị loại?

**Bài 3.** Một trang tin từng phổ biến cả tuần trước nhưng gần đây ít được đọc; một trang mới vừa tăng lượt xem mạnh. Vì sao LFU cộng dồn có thể giữ trang cũ lâu? Nêu một cách cải thiện.

**Bài 4.** Một khóa có tần suất cao nhưng đã hết TTL. LFU có nên tiếp tục trả giá trị đó chỉ vì được đọc nhiều?

**Bài 5.** Chuyển Redis từ `allkeys-lfu` sang `volatile-lfu` sẽ thay đổi tập ứng viên eviction như thế nào?

**Bài 6.** Một phương thức dùng `@Cacheable` và backend Caffeine có `maximumSize`. Có thể mô tả chính xác chính sách đó là LFU thuần dựa trên tổng số lần truy cập không?

**Đáp án gợi ý:**

1. **C**, do có tần suất `2` thấp nhất.
2. **A**, vì A và B cùng tần suất `4` nhưng A ít được dùng gần đây hơn.
3. Bộ đếm cũ vẫn lớn dù nhu cầu đã đổi; có thể dùng decay/aging, cửa sổ tần suất hoặc admission thích nghi.
4. **Không**. Hết hạn và eviction là hai chính sách khác nhau; dữ liệu hết hạn không trở nên mới chỉ vì từng phổ biến.
5. `volatile-lfu` chỉ có thể chọn những khóa có expiry, còn `allkeys-lfu` xét các khóa nói chung; cần để ý trường hợp thiếu ứng viên.
6. **Không**. Chính sách giới hạn của Caffeine dựa trên W-TinyLFU và các yếu tố như recency/admission; không phải một bộ đếm LFU thuần cho từng khóa.

Khi chọn LFU trong **DATA_CACHING**, hãy coi nó là một cách **ưu tiên tài nguyên theo độ phổ biến**, không phải cơ chế đảm bảo dữ liệu đúng hoặc luôn mới. Quyết định cuối cùng cần dựa vào hình dạng truy cập, khả năng thích nghi khi nhóm khóa nóng thay đổi, giới hạn dung lượng, chi phí miss và kết quả đo thực tế.
