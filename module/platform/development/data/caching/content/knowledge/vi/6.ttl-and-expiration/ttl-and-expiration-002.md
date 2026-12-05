# Phân biệt hết hạn sau khi ghi với hết hạn sau khi truy cập

> **Chương:** TTL và hết hạn  
> **Module:** DATA_CACHING

Một cache key được ghi lúc 10:00 và có thời hạn 5 phút. Người dùng đọc key đó mỗi 30 giây. Đến 11:00, bản sao có được trả lại không? Câu trả lời phụ thuộc vào việc hệ thống chọn **hết hạn sau khi ghi** (*expire after write*) hay **hết hạn sau khi truy cập** (*expire after access*, thường được gọi là *time to idle* — TTI). Hai chính sách có thể dùng cùng con số “5 phút”, nhưng tạo ra vòng đời và mức độ mới của dữ liệu rất khác nhau.

Bài học thuộc module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Chúng ta sẽ dùng dòng thời gian, ví dụ nghiệp vụ và cấu hình Caffeine, Redis, Spring Cache để hiểu hai chính sách, liên hệ cache key, TTL, eviction, invalidation, chống cache stampede và cách đo hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu chính xác **mốc bắt đầu đếm thời gian** và **sự kiện làm mới thời hạn** của từng chính sách.
2. Tính thời điểm hết hạn của một key theo chuỗi thao tác ghi và đọc.
3. Phân biệt **hết hạn logic**, **thu hồi vật lý**, **eviction do thiếu dung lượng** và **invalidation do nghiệp vụ**.
4. Chọn chính sách thời gian phù hợp với mức độ thay đổi dữ liệu, tần suất truy cập và giới hạn độ cũ.
5. Cấu hình Caffeine và hiểu cách mô phỏng hai ngữ nghĩa trên Redis, Spring Cache.
6. Kiểm thử và đo ảnh hưởng lên hit rate, tải nguồn, bộ nhớ, độ trễ và tính đúng đắn của dữ liệu.

## 2. Hai chiếc đồng hồ trên cùng một cache key

Mỗi mục cache thường có **key**, **value** và thông tin dùng để quyết định khi nào value không còn được phép tái sử dụng. Tuy cùng nói về “TTL 5 phút”, hai cách định thời hoạt động khác nhau:

| Thuộc tính | **Hết hạn sau khi ghi** — `expireAfterWrite` | **Hết hạn sau khi truy cập** — `expireAfterAccess` |
| --- | --- | --- |
| Thời điểm bắt đầu tính | Khi entry được tạo hoặc **giá trị được thay thế bằng lần ghi mới**. | Khi entry được tạo hoặc được **đọc/ghi truy cập hợp lệ** gần nhất. |
| Lần đọc cache hit có làm mới hạn? | **Không.** | **Có.** |
| Lần ghi cập nhật giá trị có làm mới hạn? | **Có**, theo semantics của provider. | **Có**, vì đó là một lần truy cập/ghi. |
| Key được đọc liên tục | Vẫn hết hạn sau khoảng cố định tính từ lần ghi cuối. | Có thể tồn tại rất lâu nếu khoảng cách giữa các lần truy cập luôn nhỏ hơn thời hạn. |
| Key ít được dùng | Hết hạn khi qua mốc sau ghi. | Hết hạn nếu không được truy cập đủ lâu. |
| Mục đích chính | Giới hạn thời gian giữ một bản sao **kể từ lần ghi**; tạo cơ hội nạp lại định kỳ. | Loại bỏ dữ liệu **không còn hoạt động**; ưu tiên giữ key đang được dùng. |
| Rủi ro cần quan tâm | Key nóng hết hạn làm nhiều request cùng miss. | Key nóng có thể không bao giờ tự hết hạn do đọc; dữ liệu có thể cũ nếu nguồn thay đổi mà không invalidate. |

### Công thức mốc hết hạn

Với khoảng hết hạn `D`:

~~~text
Expire after write:
    expiration_deadline = last_successful_write_time + D

Expire after access:
    expiration_deadline = last_qualifying_access_time + D
~~~

“Ghi” ở đây là thao tác tạo/thay thế **entry cache**; việc ai đó ghi vào **database** không làm đổi đồng hồ cache nếu không có cập nhật/invalidation tương ứng. Với hết hạn sau truy cập, “access” gồm những thao tác được provider xác định là truy cập hợp lệ; ví dụ Caffeine làm mới mốc khi đọc/ghi entry. Không phải mọi client Redis hay mọi cache provider tự gia hạn thời hạn khi đọc.

**Chú ý thuật ngữ:** TTL thường được dùng theo nghĩa thời gian sống tối đa của entry từ một thời điểm được xác định; TTI nhấn mạnh **thời gian không hoạt động**. Khi trao đổi thiết kế, luôn ghi rõ “TTL sau ghi” hay “TTI sau truy cập”, vì chỉ viết “TTL = 300 giây” chưa đủ mô tả hành vi.

## 3. Dòng thời gian: cùng 5 phút nhưng khác kết quả

Hai cache độc lập bắt đầu với `product:42 = version 8` lúc 10:00. Một cache dùng `expireAfterWrite(5 phút)`; cache kia dùng `expireAfterAccess(5 phút)`. Sau lúc ghi, key chỉ được đọc lúc **10:04**, và **không có yêu cầu nào khác** trước khi đánh giá ở 10:06.

| Thời điểm | Sự kiện | Sau khi ghi | Sau khi truy cập |
| --- | --- | --- | --- |
| **10:00** | Ghi `product:42` | Deadline = **10:05** | Deadline = **10:05** |
| **10:04** | Đọc key hợp lệ | **Hit**; deadline **vẫn 10:05** | **Hit**; deadline được dời sang **10:09** |
| **10:05** | Không có truy cập mới | Đã đạt giới hạn thời gian sau ghi | Vẫn còn hiệu lực vì lần đọc 10:04 |
| **10:06** | Quan sát trạng thái **trước khi thực hiện phép đọc mới** | **Đã hết hạn logic** | **Chưa hết hạn** |

Ở 10:06, nếu phát sinh phép đọc thật: cache sau ghi sẽ **miss** và có thể nạp lại; cache sau truy cập sẽ **hit** và tiếp tục gia hạn deadline tới khoảng 10:11. Bởi vậy, một hành động “kiểm tra bằng cách đọc” cũng có thể **thay đổi trạng thái của chính ví dụ** đối với chính sách sau truy cập.

~~~text
                          10:00      10:04    10:05    10:06    10:09
                             |          |        |        |        |
Expire after write:         WRITE ------READ-----EXPIRE
                             deadline luôn 10:05 sau READ

Expire after access:        WRITE ------READ--------------- EXPIRE
                             deadline chuyển từ 10:05 sang 10:09
                             (giả định không đọc thêm sau 10:04)
~~~

### Nếu key được đọc mỗi phút thì sao?

Với `expireAfterWrite(5 phút)`, các hit ở 10:01, 10:02, 10:03, 10:04 **không làm chậm mốc 10:05**. Request sau mốc đó miss và có thể khiến entry được nạp lại.

Với `expireAfterAccess(5 phút)`, mỗi hit lại đặt một deadline mới; nếu khoảng cách giữa các lần đọc luôn dưới 5 phút, key có thể tiếp tục tồn tại qua nhiều giờ hoặc nhiều ngày. Điều này **tốt cho việc giữ key nóng trong bộ nhớ**, nhưng **không phải bảo đảm dữ liệu luôn mới so với database**.

## 4. Hai chính sách không tự phản ánh việc nguồn dữ liệu thay đổi

Giả sử chi tiết sản phẩm đã được cache lúc 10:00, nhưng database cập nhật giá lúc 10:02. Nếu không có cơ chế invalidation/update, một cache vẫn còn hiệu lực có thể tiếp tục trả giá cũ:

~~~text
10:00 Cache nhận product:42 với price=159000, version=8.
10:02 Database commit price=149000, version=9.
10:03 Client GET product:42; cache có thể trả version=8.
~~~

- **Expire after write:** bản cũ có thể được trả đến khi hết hạn sau lần ghi cuối (trừ khi invalidation/eviction xảy ra sớm).
- **Expire after access:** mỗi request đọc bản cũ có thể tiếp tục **gia hạn thời gian tồn tại của chính bản cũ**, khiến không có giới hạn độ cũ chỉ dựa trên TTI.

**Chọn timeout không thay thế quy tắc nhất quán.** Nếu nguồn thay đổi, ứng dụng cần invalidate hoặc update các key phụ thuộc ở thời điểm thích hợp, có thể kèm version/generation. Nếu tác vụ yêu cầu dữ liệu chính xác tại thời điểm giao dịch (ví dụ chốt tồn kho, thanh toán hoặc kiểm tra quyền nhạy cảm), hãy xác minh tại nguồn có thẩm quyền hoặc dùng giao thức nhất quán phù hợp; không coi một cache hit là bằng chứng dữ liệu đúng.

### Cần phân biệt “tuổi entry” với “tuổi dữ liệu”

Một entry được **ghi vào cache lúc 10:05** không nhất thiết được tạo từ dữ liệu nguồn **mới tại 10:05**. Loader có thể đọc replica trễ, dữ liệu snapshot cũ hoặc giá trị đã nằm trong hàng đợi. Vì vậy:

~~~text
entry_age = now - cache_write_time
source_data_age = now - source_version_or_business_timestamp
~~~

Hai đại lượng có thể khác nhau. `expireAfterWrite` giới hạn **entry_age kể từ lần ghi cache**, không tự bảo đảm `source_data_age` nếu đầu vào đã cũ hoặc có write race. Muốn biết độ mới nghiệp vụ, cần version/timestamp từ nguồn và chính sách cập nhật phù hợp.

## 5. Nên chọn hết hạn sau khi ghi khi nào?

**Hết hạn sau ghi** phù hợp khi bạn muốn mỗi entry có cơ hội được tái kiểm tra sau một khoảng xác định kể từ lần tạo/thay thế, bất kể được truy cập nhiều tới mức nào.

Ví dụ:

- **Giá sản phẩm trên trang hiển thị:** nếu nghiệp vụ cho phép giá tham khảo có độ trễ ngắn, TTL sau ghi kết hợp invalidation khi cập nhật có thể hạn chế cửa sổ bản sao cũ.
- **Báo cáo dashboard được đọc thường xuyên:** dù key rất nóng, hệ thống vẫn cần tính lại sau mỗi cửa sổ hiệu lực; TTL sau ghi đáp ứng mục tiêu đó.
- **Phản hồi từ API đối tác:** nếu không có tín hiệu thay đổi, nạp lại theo khoảng cố định sau ghi giúp hạn chế giữ quá lâu một snapshot.
- **Cấu hình vận hành thay đổi không thường xuyên nhưng có hạn kiểm tra lại:** tránh “đọc nhiều nên tồn tại mãi” mà không được kiểm tra lại.

**Lợi ích:** giới hạn thời gian sử dụng một entry dựa trên lần ghi cache cuối và không bị đọc liên tục kéo dài. Với hệ thống nhiều request, TTL sau ghi dễ giải thích và dễ đặt mức “kiểm tra lại sau tối đa N phút” trong trường hợp loader tái tạo dữ liệu đúng.

**Đánh đổi:** key cực nóng có thể hết hạn đúng lúc có lưu lượng cao. Khi nhiều request cùng miss, có thể phát sinh **cache stampede**: cùng key bị nạp nhiều lần trừ khi có single-flight/đồng bộ tải. Nếu rất nhiều key được ghi cùng lúc, chúng cũng có thể hết hạn cùng lúc. Có thể dùng **TTL jitter**, refresh trước hạn, warm-up có chọn lọc và giới hạn số lượt tải nguồn để giảm tải đột biến.

**Lưu ý:** một bản ghi mới do ứng dụng **ghi lại vào cache** sẽ bắt đầu một cửa sổ TTL mới. Nếu ghi lại cùng một giá trị cũ mà không thực sự kiểm tra nguồn, việc làm mới TTL có thể che giấu độ cũ. Chính sách phải gắn với độ tin cậy của dữ liệu được ghi.

## 6. Nên chọn hết hạn sau khi truy cập khi nào?

**Hết hạn sau truy cập** hữu ích khi mục tiêu chính là giữ những entry **được dùng gần đây** và giải phóng entry **không hoạt động**, ví dụ:

- **Dữ liệu ánh xạ hoặc lookup ít thay đổi:** mã vùng, bảng tra cứu nội bộ, dữ liệu dẫn xuất có giá trị ổn định trong thời gian dài.
- **Kết quả tính toán thuần túy phụ thuộc toàn bộ tham số đầu vào và phiên bản thuật toán:** nếu cùng đầu vào luôn cho cùng đầu ra, việc giữ key đang được dùng là có lợi.
- **Session hoặc trạng thái tạm thời có quy tắc hết hạn vì không hoạt động:** chính sách idle timeout phù hợp với mục tiêu “ngừng sử dụng đủ lâu thì loại bỏ”, nhưng có thể cần thêm giới hạn tồn tại tuyệt đối và biện pháp bảo mật.
- **Cache cục bộ cần giải phóng mục ít dùng:** kết hợp `expireAfterAccess` với `maximumSize` hoặc `maximumWeight` để quản lý dung lượng.

**Lợi ích:** key nóng duy trì hit rate cao; các key lạnh dần hết hạn vì không truy cập. Điều này có thể giảm tải nạp lại cho các entry hữu ích và giúp tập dữ liệu đang hoạt động được giữ lâu hơn.

**Đánh đổi quan trọng:** truy cập liên tục có thể khiến một entry **không bao giờ hết hạn do idle**, dù nguồn đã đổi. Nếu cache dữ liệu biến động, không nên chỉ dùng `expireAfterAccess` mà không có invalidation, hạn tuổi tối đa, refresh kiểm tra nguồn hoặc version.

Ví dụ một trang thông tin công khai được hàng nghìn người đọc mỗi phút và cập nhật mỗi giờ. Idle timeout 15 phút **không buộc làm mới hàng giờ**; key có thể sống qua nhiều ngày vì không lúc nào có 15 phút yên ắng.

## 7. Có thể kết hợp hai chính sách không?

Với một số provider như Caffeine, có thể áp dụng **cả `expireAfterWrite` và `expireAfterAccess`** trên cùng cache:

~~~java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(30))
    .expireAfterAccess(Duration.ofMinutes(5))
    .maximumSize(10_000)
    .build();
~~~

Entry sẽ không còn được phục vụ khi **một trong hai điều kiện hết hạn** được thỏa. Cách kết hợp thường diễn đạt:

- Hết hạn khi **không được dùng trong 5 phút**.
- Và dù được đọc liên tục, entry vẫn hết hạn **30 phút sau lần ghi/thay thế cuối cùng**.

Ví dụ: ghi 10:00, đọc 10:04, 10:08, 10:12, ... liên tục mỗi 4 phút. Idle deadline được đẩy tiếp, nhưng deadline sau ghi vẫn khoảng **10:30**. Nếu chỉ đọc lần cuối 10:04, không còn đọc, entry hết hạn theo idle lúc khoảng **10:09**, sớm hơn giới hạn sau ghi.

Đây là **giới hạn tuổi từ lần ghi cache**, chưa hẳn là giới hạn tuyệt đối từ lúc dữ liệu được tạo ở nguồn. Nếu ứng dụng refresh/put một giá trị mới, deadline sau ghi sẽ được tính lại. Để giới hạn tuổi dữ liệu nguồn, cần bổ sung metadata (timestamp/version) và cơ chế kiểm tra tương ứng.

### Với Redis thì sao?

Redis không tự kết hợp hai deadline trên mỗi key chỉ bằng một TTL thông thường. Nếu mỗi `GETEX ... EX 300` gia hạn TTL sau đọc, key nóng có thể tồn tại vô hạn vì TTL chính liên tục bị đặt lại. Để có **giới hạn tuổi tuyệt đối**, có thể:

1. Lưu `createdAt` hoặc `sourceVersion` trong value; tầng ứng dụng kiểm tra deadline cứng trước khi trả dữ liệu.
2. Dùng metadata/khóa phụ hoặc generation có thời hạn tuyệt đối, và chỉ cho gia hạn idle TTL đến khi chạm hard deadline.
3. Không dùng TTL trượt mà chọn TTL sau ghi; refresh/load lại chủ động khi cần.

Các giải pháp này phải kiểm soát **tính nguyên tử giữa đọc, kiểm tra deadline và gia hạn TTL** nếu yêu cầu mạnh, đặc biệt khi nhiều instance cùng truy cập. Chỉ thêm trường `createdAt` mà không kiểm tra nó trên đường đọc chưa giải quyết vấn đề.

## 8. Hết hạn logic khác với thu hồi vật lý

“TTL đã qua” không có nghĩa bộ nhớ được giải phóng **ngay đúng mili giây đó**. Phân biệt:

| Sự kiện | Ý nghĩa |
| --- | --- |
| **Expiration logic** | Mục không còn hợp lệ để trả như cache hit theo chính sách thời gian. |
| **Physical removal/cleanup** | Cấu trúc nội bộ thực sự thu hồi entry và bộ nhớ của nó. |
| **Eviction vì dung lượng** | Cache loại entry do đạt giới hạn số mục/bộ nhớ, có thể xảy ra **trước TTL**. |
| **Invalidation do nghiệp vụ** | Ứng dụng chủ động loại entry khi biết dữ liệu đã đổi, cũng có thể xảy ra **trước TTL**. |

Caffeine có cơ chế bảo trì liên quan thao tác cache và có thể hỗ trợ scheduler để thực hiện dọn dẹp theo thời gian. Redis kiểm tra expiration khi truy cập và chủ động dọn các key hết hạn ở nền. Vì vậy, đo bộ nhớ ngay khi deadline vừa qua có thể chưa thấy giảm tương ứng, dù lần truy cập mới đã coi key là miss.

**Cả TTL sau ghi và TTL sau truy cập đều không bảo đảm entry sẽ tồn tại tới deadline**: cache có thể eviction sớm vì thiếu bộ nhớ hoặc bị invalidation khi nguồn thay đổi.

## 9. Caffeine: cấu hình và hành vi khi đọc/ghi

### 9.1. Hết hạn sau ghi

Ví dụ Java, giả định `ProductDto` và phương thức `loadFromDatabase` đã được định nghĩa trong ứng dụng:

~~~java
Cache<Long, ProductDto> writeCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto product = writeCache.get(
    42L, this::loadFromDatabase
);

// Đọc nhiều lần không làm mới thời hạn từ lần ghi cuối.
ProductDto cached = writeCache.getIfPresent(42L);

// Một lần cập nhật giá trị cache bắt đầu mốc sau ghi mới.
writeCache.put(42L, updatedProduct);
~~~

Các thao tác `get` và `getIfPresent` nếu hit **không** gia hạn `expireAfterWrite`. Nhưng `put` có thay thế value sẽ làm mới mốc ghi theo ngữ nghĩa này.

### 9.2. Hết hạn sau truy cập

~~~java
Cache<Long, ProductDto> accessCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto first = accessCache.get(
    42L, this::loadFromDatabase
);

// Nếu entry còn hiệu lực, một lần đọc làm mới idle deadline.
ProductDto next = accessCache.getIfPresent(42L);
~~~

Đây là hai **cache độc lập để so sánh**. Không cần tạo cả hai trong cùng một dịch vụ nếu chỉ chọn một chính sách.

### 9.3. Lưu ý với null, exception và thay thế entry

- Caffeine `Cache<K,V>` không lưu mapping có value `null`. Loader trả null không tạo entry có thể dùng về sau.
- Loader ném exception không tạo entry thành công. Lần gọi tiếp theo có thể tiếp tục nạp.
- Nếu muốn cache “không tìm thấy”, dùng **sentinel không-null** cùng TTL phù hợp, tránh nhầm cache miss với not found.
- Nếu dùng `refreshAfterWrite`, cần phân biệt **refresh** và **expiration**. Refresh thường được kích hoạt khi có truy cập đủ điều kiện sau mốc refresh; nó không đồng nghĩa xóa entry tại deadline. Tùy API/cache loader, giá trị cũ có thể còn được phục vụ trong lúc refresh bất đồng bộ.
- `maximumSize` có thể làm một entry bị loại khỏi cache trước hạn thời gian. Hết hạn và giới hạn dung lượng giải quyết hai mục tiêu khác nhau.

### 9.4. Phạm vi một JVM

Cache Caffeine là **bộ nhớ cục bộ**. Hai instance cùng lưu `product:42` có đồng hồ và lịch truy cập riêng; một instance đọc key liên tục không làm mới idle deadline của instance kia. Tương tự, gọi `invalidate(42L)` tại instance A không tự động xóa entry ở instance B. Độ mới giữa các instance đòi cơ chế phát invalidation hoặc kiến trúc cache dùng chung khi nghiệp vụ cần.

## 10. Redis: GET không gia hạn TTL; GETEX có thể tạo TTL trượt

Redis áp dụng thời hạn tồn tại cho key qua lệnh như `SET ... EX`, `EXPIRE` hoặc `PEXPIRE`. Với lệnh đọc `GET` thông thường, TTL **không tự gia hạn**. Do đó, hành vi cơ bản của một string key được tạo với `SET ... EX 300` gần với **hết hạn sau lần ghi/đặt TTL**.

### 10.1. Thời hạn sau ghi bằng SET EX

~~~redis
SET tenant:acme:product:42 '{"id":42,"price":159000}' EX 300
GET tenant:acme:product:42
TTL tenant:acme:product:42
~~~

`GET` trả value nhưng không đẩy expiration deadline. Sau 300 giây kể từ `SET`, key hết hạn nếu không được đặt/gia hạn thời hạn thêm lần nào. `TTL` trả số giây còn lại: `-2` khi key không tồn tại, `-1` khi key tồn tại nhưng không có thời hạn, hoặc một giá trị đếm ngược khi có expiration. `PTTL` dùng đơn vị mili giây.

### 10.2. Thời hạn sau truy cập bằng GETEX

Từ **Redis 6.2**, lệnh `GETEX` có thể **đọc và gia hạn TTL trong cùng một lệnh**:

~~~redis
SET tenant:acme:product:42 '{"id":42,"price":159000}' EX 300

# Mỗi lần đọc thành công theo cách này, TTL lại thành 300 giây.
GETEX tenant:acme:product:42 EX 300

TTL tenant:acme:product:42
~~~

Với key hợp lệ đang tồn tại, `GETEX ... EX 300` lấy value đồng thời đặt lại thời hạn. Đó là cách triển khai một **idle timeout trượt** trong Redis. Nếu key đã mất/hết hạn, `GETEX` trả trạng thái không tồn tại và không tự tạo dữ liệu mới; ứng dụng phải tải từ nguồn và ghi lại.

So sánh:

| Lệnh đọc Redis | Có gia hạn TTL? | Hành vi |
| --- | --- | --- |
| `GET key` | **Không** | Phù hợp cho khóa có thời hạn sau ghi khi không có thao tác gia hạn khác. |
| `GETEX key EX 300` | **Có**, nếu key đang tồn tại | Phù hợp cho yêu cầu gia hạn sau mỗi lần đọc hợp lệ. |
| `GET key` rồi `EXPIRE key 300` | **Có thể**, nhưng là hai thao tác | Có race giữa đọc và gia hạn, thêm round trip; cần cân nhắc dùng `GETEX`. |

**Tác động vận hành:** `GETEX` là thao tác làm thay đổi metadata TTL; mọi lần đọc có thể thành một thao tác cập nhật expiration, làm tăng công việc máy chủ và chi phí đồng bộ/ghi log tùy cấu hình Redis. Nếu hệ thống có lượng hit cực cao, đừng mặc định TTI trên Redis có cùng chi phí như `GET`.

### 10.3. Cập nhật key ảnh hưởng TTL

~~~redis
# Bắt đầu cửa sổ TTL mới từ thao tác ghi.
SET tenant:acme:product:42 '{"id":42,"price":149000}' EX 300

# Nếu có mục tiêu giữ deadline cũ khi thay value:
SET tenant:acme:product:42 '{"id":42,"price":149000}' KEEPTTL
~~~

Theo ngữ nghĩa Redis, `SET` thay value thường **xóa TTL cũ** nếu không chỉ định option expiration như `EX`/`PX` hoặc `KEEPTTL`. `KEEPTTL` giữ lại hạn đang có; nếu key không có TTL thì không tự tạo TTL. Đây là chi tiết quan trọng khi thực hiện cập nhật cache bằng lệnh `SET` và vẫn muốn duy trì chính sách hết hạn.

### 10.4. Giới hạn khi có nhiều instance và nhiều tầng cache

Redis dùng chung giúp các instance nhìn cùng một key và deadline. Tuy nhiên, nếu có **near-cache Caffeine** ở từng instance, một lần đọc trúng Caffeine **không gọi GETEX tới Redis**, nên không tự làm mới idle TTL của Redis. Hai tầng có thể có các đồng hồ khác nhau.

Ngược lại, nếu ứng dụng gọi Redis `GETEX` trên mọi lượt đọc, key có thể luôn được giữ dù giá trị nguồn đã thay đổi. Hãy thiết kế rõ tầng nào chịu trách nhiệm về độ mới, tầng nào về thời gian không hoạt động, và cách invalidation được truyền tới các instance.

## 11. Spring Cache: TTL do cache provider quyết định

Các annotation như `@Cacheable`, `@CachePut` và `@CacheEvict` diễn đạt **khi nào dùng, ghi hoặc xóa cache**, nhưng **không định nghĩa mặc định một TTL sau ghi hay sau truy cập dùng chung cho mọi provider**.

### 11.1. Cấu hình CaffeineCacheManager sau ghi

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto findById(Long id) {
        return repository.findById(id);
    }
}
~~~

Với cấu hình này, các lần gọi `findById(42L)` qua Spring proxy sẽ đọc cache; khi hit, chúng không gia hạn deadline sau ghi của Caffeine.

### 11.2. Đổi sang sau truy cập

Nếu nghiệp vụ chỉ cần idle timeout, có thể thay một dòng cấu hình provider:

~~~java
manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofMinutes(5)));
~~~

Annotation `@Cacheable` **không thay đổi**; điều thay đổi là semantics của provider. Với Caffeine, một lần đọc trúng cache qua Spring Cache API có thể được tính là truy cập và gia hạn thời gian sống của entry theo chính sách sau truy cập.

Trong cơ chế proxy mặc định, **self-invocation** (một phương thức trong chính bean gọi `findById` trực tiếp) có thể bỏ qua interceptor, nên không phát sinh thao tác đọc cache như mong đợi. Cần xác minh đường gọi thật qua proxy.

### 11.3. Spring Data Redis

Ví dụ cấu hình TTL cho Redis thông qua Spring Data Redis:

~~~java
@Bean
RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory) {
    RedisCacheConfiguration configuration =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(configuration)
        .build();
}
~~~

`entryTtl` xác định TTL khi cache entry được ghi theo cấu hình này; **không tự suy ra rằng mỗi @Cacheable hit đều gia hạn TTL**. Nếu muốn TTI cho Redis, phải dùng API/provider và phiên bản Spring Data Redis có hỗ trợ ngữ nghĩa đó hoặc triển khai đường đọc bằng `GETEX`/cơ chế tương đương. Đồng thời kiểm tra thực tế rằng tất cả đường đọc liên quan đều gia hạn đúng hạn và không bỏ qua các tầng cache khác.

Với Spring Cache, đặt một số phút trong annotation hoặc ghi “TTL 300” trong tài liệu kỹ thuật mà không chỉ rõ `CacheManager` là không đủ để xác minh chính sách thực tế.

## 12. TTL trượt có làm mất khả năng nạp lại dữ liệu không?

Xét service lưu snapshot cấu hình nhận từ một API ngoài. Entry được nạp lúc 09:00; nguồn thay đổi lúc 09:30; người dùng đọc cache mỗi phút.

~~~text
expireAfterWrite(10 phút):
09:00 ghi -> khoảng 09:10 sẽ hết hạn nếu không ghi thêm.
Đọc lúc 09:09 không kéo deadline; lần truy cập sau 09:10 sẽ cần nạp lại.

expireAfterAccess(10 phút):
09:00 ghi -> đọc mỗi phút -> idle deadline liên tục dịch chuyển.
09:30 nguồn đổi nhưng cache vẫn có thể trả snapshot từ 09:00.
10:00 nếu người dùng vẫn đọc mỗi phút: chưa có idle timeout.
~~~

Vì vậy, **TTI không phù hợp làm chính sách độ mới duy nhất** cho dữ liệu biến động. Các lựa chọn:

1. **Cộng hạn sau ghi và hạn sau truy cập:** Caffeine cho phép phối hợp; entry sẽ hết hạn bởi điều kiện đến trước.
2. **Invalidation theo sự kiện thay đổi nguồn:** xóa/update key sau commit hoặc qua sự kiện bền vững; cần tính các race đọc–ghi.
3. **Refresh có kiểm soát:** làm mới nền, coalesce theo key, tránh nhiều request cùng tải; không được nhầm refresh với expiration.
4. **Version/timestamp:** kiểm tra mốc nguồn đủ mới trên đường đọc hoặc ở lịch xác thực đã định nghĩa.
5. **Điều kiện nghiệp vụ quan trọng:** đọc nguồn trực tiếp tại thời điểm quyết định, nếu bản sao không đáp ứng consistency cần thiết.

**Hạn sau ghi cũng không giải quyết mọi trường hợp**: nếu loader lấy snapshot cũ hoặc ghi lại giá trị cũ, thời hạn chỉ bắt đầu từ lần ghi cache. Đảm bảo tính đúng đắn đòi kiểm soát nguồn dữ liệu và thứ tự cập nhật.

## 13. Các tác động lên hit rate, dung lượng và cache stampede

### 13.1. Hit rate và chi phí nạp lại

Giả sử dịch vụ nhận 200 lần đọc/giây, trong đó 80% hit khi dùng TTL sau ghi. Chi phí tra cache trung bình 1 ms, nạp nguồn 50 ms, ghi cache sau miss 2 ms. Trong mô hình đơn giản, giả định mỗi miss dẫn tới một lần nạp và bỏ qua contention:

~~~text
Q = 200 request/giây
h = 0,80

Origin loads/s  ≈ 200 × (1 − 0,80) = 40
Mean latency    ≈ 1 + (1 − 0,80) × (50 + 2)
                ≈ 11,4 ms
~~~

Giả sử chuyển sang TTI giúp hit rate tăng lên 95% trên **cùng workload**, ta có:

~~~text
Origin loads/s  ≈ 200 × (1 − 0,95) = 10
Mean latency    ≈ 1 + (1 − 0,95) × (50 + 2)
                ≈ 3,6 ms
~~~

Những con số chỉ là **ví dụ định lượng**, không khẳng định TTI luôn cải thiện như vậy. Chi phí có thể tăng vì làm mới TTL trong Redis, giữ nhiều entry trong bộ nhớ hoặc phục vụ dữ liệu không đủ mới. Cũng không được tính p95/p99 bằng cách áp dụng trực tiếp công thức trung bình; phải đo phân phối độ trễ thực tế.

### 13.2. Áp lực bộ nhớ

- TTL sau ghi giúp các key cũ đủ lâu từ lần ghi cuối hết hạn, kể cả key vẫn được đọc liên tục.
- TTI giữ key nóng và giải phóng key không được dùng, có thể cải thiện tính hữu dụng của bộ nhớ đối với workload lệch hot/cold.
- TTI có thể giữ quá nhiều entry khi tập key đang hoạt động lớn. Cần giới hạn `maximumSize`, `maximumWeight` hoặc ngân sách bộ nhớ Redis.
- **Eviction** có thể xảy ra trước thời hạn trong cả hai mô hình; thời hạn dài không phải cam kết entry được giữ đến deadline.

Chọn TTI chỉ vì hit rate cao mà không đo memory/eviction có thể làm key cũ chiếm chỗ, đẩy mất các key khác và giảm lợi ích ròng.

### 13.3. Hết hạn đồng loạt và stampede

Với TTL sau ghi, nhiều entry được tạo lúc khởi động có thể hết hạn cùng thời điểm. Với TTI, nhiều entry có chuỗi truy cập giống nhau cũng có thể hết hạn theo nhóm khi lưu lượng dừng. Khi một hot key hết hạn, các request cùng miss có thể nạp cùng lúc.

Biện pháp tương ứng:

- **Single-flight theo key**: một request nạp, các request khác chờ cùng kết quả trong phạm vi tiến trình/cache provider.
- **Giới hạn đồng thời và backpressure**: bảo vệ nguồn khi nhiều key khác nhau cùng miss.
- **TTL jitter**: phân tán deadline của các key khi nghiệp vụ cho phép.
- **Làm mới trước hạn/refresh**: tránh dồn tải vào đường request đang chờ.
- **Cache kết quả không tìm thấy có kiểm soát**: giảm query lặp cho key absent, nhưng phải dùng TTL phù hợp và không cache timeout như absent.

Không biện pháp nào tự thay thế invalidation đúng thời điểm khi dữ liệu nguồn đổi.

## 14. Chọn chính sách bằng ngữ nghĩa nghiệp vụ

| Nhóm dữ liệu | Nhu cầu chủ đạo | Phương án khởi đầu để thử | Điều phải bổ sung/kiểm tra |
| --- | --- | --- | --- |
| Dashboard cập nhật định kỳ, được mở liên tục | Phải tái kiểm tra theo khoảng thời gian | **Sau ghi** | TTL theo độ mới cho phép; refresh và gộp tải khi hết hạn. |
| Lookup bảng mã ổn định, dữ liệu ít đổi | Giữ key hay dùng, loại key lạnh | **Sau truy cập** | Invalidation khi cấu hình đổi; capacity và giới hạn tuổi nếu cần. |
| Trang chi tiết sản phẩm có giá thay đổi | Vừa cần tốc độ vừa cần hạn độ cũ | **Sau ghi**, có thể kết hợp idle | Invalidation sau commit và xử lý race/load. |
| Session hết hạn khi người dùng ngừng hoạt động | Idle timeout là yêu cầu nghiệp vụ | **Sau truy cập** | Có thể cần thêm hạn tồn tại tuyệt đối, logout/revocation và chính sách bảo mật. |
| Báo cáo lịch sử đã chốt, giá trị không đổi | Tái sử dụng lâu, ít phải làm mới | Có thể dùng **idle expiration** hoặc TTL dài | Key theo phiên bản/đầu vào, giới hạn bộ nhớ. |
| Quyền truy cập/tồn kho cần xác minh đúng tại thời điểm quyết định | Tính đúng đắn nghiêm ngặt | **Không dùng TTL làm bảo đảm duy nhất** | Nguồn có thẩm quyền hoặc cơ chế consistency phù hợp. |

Đây là **gợi ý ban đầu**, không phải công thức áp dụng cho mọi hệ thống. Đầu tiên phải xác định giới hạn độ cũ chấp nhận được, sau đó đánh giá tần suất thay đổi, tần suất truy cập lại, chi phí nạp và dung lượng. Nếu chọn TTL trượt, ghi rõ điều kiện nào buộc key phải làm mới khi nguồn biến đổi.

## 15. Kiểm thử bằng đồng hồ có thể kiểm soát

Kiểm thử expiration dùng `Thread.sleep` dài thường chậm và dễ không ổn định vì ảnh hưởng lập lịch. Với Caffeine có thể cấu hình một `Ticker` có thể điều khiển trong test; sau đó tiến thời gian giả lập và kiểm tra kết quả:

~~~java
// Minh họa cấu hình test; fakeTicker là ticker do test kiểm soát.
Cache<Long, String> cache = Caffeine.newBuilder()
    .ticker(fakeTicker::read)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

cache.put(42L, "v8");                   // t = 0
fakeTicker.advance(Duration.ofMinutes(4));
assertEquals("v8", cache.getIfPresent(42L));
fakeTicker.advance(Duration.ofMinutes(2));
assertNull(cache.getIfPresent(42L));    // t = 6 phút; đã hết sau ghi
~~~

`fakeTicker` trong đoạn mã là một test fixture giả định có `read()` và `advance(Duration)`, không phải biến có sẵn của Java. Với test `expireAfterAccess`, sau khi tiến 4 phút và đọc hit, tiến thêm 2 phút sẽ **vẫn hit**, vì thời gian idle mới 2 phút; chỉ khi tiếp tục không truy cập thêm hơn 5 phút mới miss. Khi viết assertion, cần bảo đảm **thứ tự đọc thật** chính xác, bởi phép đọc của test cũng gia hạn TTI.

### Ma trận kiểm thử

| Kịch bản | Sau ghi (`D = 5 phút`) | Sau truy cập (`D = 5 phút`) |
| --- | --- | --- |
| Ghi `t=0`, không truy cập, đọc `t=6` | Miss | Miss |
| Ghi `t=0`, đọc hit `t=4`, đọc `t=6` | Miss | Hit, vì mốc idle được dời ở t=4 |
| Ghi `t=0`, thay value ở `t=4`, đọc `t=6` | Hit; mốc ghi được đổi ở t=4 | Hit; mốc truy cập được đổi ở t=4 |
| Ghi `t=0`, hit mỗi 1 phút đến `t=20` | Ít nhất một lần hết hạn và nạp lại nếu loader hoạt động | Có thể luôn hit nếu không có eviction/invalidation |
| Ghi `t=0`, invalidate `t=2`, đọc `t=3` | Miss | Miss |
| Cache đầy và entry bị eviction tại `t=2` | Có thể miss ở t=3 dù TTL chưa hết | Có thể miss ở t=3 dù idle timeout chưa hết |

Khi cần thử Redis, có thể dùng `TTL`/`PTTL` và các lệnh `GET`/`GETEX` với key riêng trong môi trường tích hợp. Vì Redis dựa trên thời gian thực của máy chủ, test integration cần chấp nhận sai số và tránh assertion quá chính xác trên từng mili giây; test đơn vị về chính sách thời gian nên dùng đồng hồ giả khi có thể.

## 16. Đo hiệu quả vận hành trước và sau khi đổi chính sách

Thay `expireAfterWrite` bằng `expireAfterAccess` có thể tăng hit rate, nhưng **không tự chứng minh cải thiện tổng thể**. Thu thập số liệu trước/sau ở workload có cùng đặc điểm lưu lượng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Hit/miss rate theo cache** | Key có được tái sử dụng nhiều hơn hay không? |
| **Load count và load latency** | Bao nhiêu lượt tái tạo nguồn đã tránh được? |
| **Origin QPS, DB CPU/I/O, external calls** | Tải hệ thống nguồn thay đổi ra sao? |
| **p50/p95/p99 API latency** | Độ trễ người dùng cải thiện hay suy giảm? |
| **Số entry, kích thước bộ nhớ, eviction rate** | TTI giữ key nóng có làm cache quá đầy? |
| **Tuổi dữ liệu và stale-result incidents** | Có đáp ứng giới hạn độ mới/tính đúng đắn? |
| **Lượt gia hạn TTL Redis, Redis latency/network** | TTI bằng `GETEX` có tăng chi phí máy chủ và mạng? |
| **Expiration và load burst theo thời gian** | Có spike khi nhiều key cùng hết hạn không? |
| **Invalidation delay, refresh failure** | Có nhận diện và làm mới khi nguồn thay đổi? |

Đặc biệt nên theo dõi **phân phối khoảng cách giữa hai lần đọc cùng key**. Nếu nhiều key được truy cập lại sau 1 phút nhưng không đổi trong hàng giờ, TTI có thể đáng thử. Nếu dữ liệu nguồn đổi mỗi 10 phút và key được đọc mỗi giây, TTI **không có cơ chế làm mới theo nguồn** có thể sai dù hit rate gần 100%.

Không gắn từng cache key, ID người dùng hay tenant ID biến thiên rất lớn vào metric label; cardinality cao và thông tin nhạy cảm sẽ gây tốn tài nguyên và rủi ro dữ liệu. Tổng hợp theo tên cache, nhóm nghiệp vụ và loại kết quả.

## 17. Các lỗi thiết kế dễ gặp

1. **Gọi cả hai chính sách là “TTL 5 phút”:** không ghi rõ TTL sau ghi hay sau truy cập khiến người vận hành hiểu sai deadline.
2. **Cho rằng mọi lượt đọc đều gia hạn TTL:** Redis `GET` thông thường không gia hạn; `GETEX` mới có thể triển khai sliding TTL.
3. **Cho rằng TTL sau truy cập tự giới hạn độ cũ:** key nóng có thể không hết hạn vì được đọc liên tục.
4. **Dùng `SET` Redis mà quên TTL:** `SET` không kèm expiration có thể xóa TTL cũ; key trở thành không có hạn.
5. **Nhầm expiration với dọn bộ nhớ ngay lập tức:** TTL logic và physical cleanup có thể không cùng thời điểm.
6. **Cho rằng key còn TTL thì không thể mất:** eviction hoặc invalidation có thể loại key trước hạn.
7. **Không phối hợp nhiều tầng cache:** hit Caffeine không tự làm mới TTL Redis bên dưới.
8. **Không xử lý đồng loạt miss:** hot key hết hạn có thể kéo theo hàng trăm yêu cầu tải trùng.
9. **Nhầm độ tuổi entry với độ tuổi dữ liệu nguồn:** ghi bản snapshot cũ vào cache không biến nó thành dữ liệu mới.
10. **Không kiểm tra transaction/invalidation:** cập nhật nguồn không thay đổi đồng hồ cache cho tới khi có thao tác cache tương ứng.

## 18. Tình huống thực hành

### Bài 1 — Tính deadline

Một entry được ghi lúc 08:00 với thời hạn 10 phút. Có lượt đọc lúc 08:06 và 08:09. Không có ghi mới. Hỏi deadline theo hai chính sách?

**Gợi ý:** sau ghi là **08:10**; sau truy cập được dời tới **08:19** sau lần đọc 08:09. Giả định mọi lượt đọc trước deadline đều hit và không có tác động khác.

### Bài 2 — Key nóng và dữ liệu cũ

Cache thời hạn sau truy cập 15 phút; key được đọc mỗi 20 giây. Nguồn thay đổi lúc 09:30. Đến 11:00, vì sao cache vẫn có thể giữ bản từ 09:00?

**Gợi ý:** không có khoảng idle đủ 15 phút, nên TTI không buộc nạp lại. Cần invalidation, hạn tuổi theo ghi hoặc kiểm tra version/refresh.

### Bài 3 — Redis có TTL nhưng bị mất

Ban đầu ứng dụng chạy `SET key value EX 300`. Sau cập nhật, developer gọi `SET key newValue`. `TTL key` trả `-1`. Đây là lỗi gì và sửa thế nào?

**Gợi ý:** lần `SET` mới đã bỏ expiration cũ; dùng `SET ... EX 300` để khởi động TTL mới hoặc `KEEPTTL` nếu cố ý giữ deadline trước đó.

### Bài 4 — So sánh hai cách đọc Redis

Bạn muốn session hết hạn sau 30 phút không hoạt động. Dùng `GET` để đọc session có đủ không?

**Gợi ý:** không, `GET` không gia hạn TTL. Có thể dùng `GETEX key EX 1800` nếu Redis/client hỗ trợ, đồng thời xác định hạn tồn tại tuyệt đối và chính sách revoke/logout.

### Bài 5 — Cache nhiều instance

Ba instance dùng Caffeine `expireAfterAccess(5 phút)`. Key trên instance A được đọc mỗi phút, còn B không được đọc trong 7 phút. Điều gì xảy ra?

**Gợi ý:** deadline idle là **riêng của từng instance**. Entry A có thể vẫn hợp lệ, B có thể đã hết hạn; cần chính sách chia sẻ/invalidation nếu độ mới liên instance quan trọng.

### Bài 6 — Chọn chính sách

Một báo cáo được đọc mỗi giây, được database cập nhật mỗi 30 phút và người dùng chỉ chấp nhận dữ liệu trễ tối đa 5 phút. Nên dùng duy nhất `expireAfterAccess(5 phút)` không?

**Gợi ý:** không. Các hit liên tục gia hạn deadline và có thể giữ bản cũ quá 5 phút. Cần TTL sau ghi/refresh theo tuổi dữ liệu và invalidation khi báo cáo thay đổi; thời hạn chính xác phải tính từ cách nguồn xuất bản dữ liệu.

## Tổng kết

**Hết hạn sau khi ghi** đếm thời gian từ **lần tạo hoặc thay thế giá trị cache gần nhất**; đọc nhiều không gia hạn. **Hết hạn sau khi truy cập** đếm thời gian từ **lần truy cập hợp lệ gần nhất**; key nóng có thể được giữ rất lâu, còn key lạnh sẽ hết hạn khi không hoạt động. Hai chính sách đều có giá trị: sau ghi giúp đặt một cửa sổ tái kiểm tra bản sao, sau truy cập giúp duy trì các key đang được dùng. Có thể kết hợp cả hai với Caffeine hoặc thiết kế giới hạn tuổi cứng bên cạnh TTL trượt khi dùng Redis. Độ mới và tính đúng đắn vẫn cần invalidation/update, version, kiểm soát race và đọc nguồn có thẩm quyền ở những bước quan trọng. Hãy kiểm chứng lựa chọn qua **hit/miss, tải nguồn, p95/p99, dung lượng, chi phí gia hạn TTL và độ cũ thực tế của dữ liệu**.
