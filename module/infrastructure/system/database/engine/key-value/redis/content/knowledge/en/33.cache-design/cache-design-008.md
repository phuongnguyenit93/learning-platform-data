# Cache avalanche và rải thời hạn dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao một đợt hết hạn cache hàng loạt có thể làm quá tải database, dù Redis vẫn hoạt động bình thường.
- Phân biệt cache avalanche với cache stampede ở một khóa nóng và cache penetration khi truy vấn dữ liệu không tồn tại.
- Thiết kế thời hạn sống (TTL) có độ lệch ngẫu nhiên (*TTL jitter*), đồng thời xác định giới hạn độ cũ dữ liệu và chi phí bộ nhớ.
- Áp dụng TTL jitter khi ghi Redis từ Java; phối hợp với cơ chế giới hạn tải, đồng bộ việc nạp lại cache và phương án suy giảm dịch vụ.
- Kiểm chứng hiệu quả bằng số liệu cache miss, lưu lượng database, độ trễ và thử nghiệm tải.

## 1. Cache avalanche là gì?

**Cache avalanche** (sụp đổ cache theo dây chuyền) là tình huống rất nhiều yêu cầu vốn được Redis phục vụ đồng loạt chuyển sang hệ thống phía sau. Nếu database hoặc dịch vụ nguồn không đủ năng lực xử lý, hàng đợi truy vấn, thời gian phản hồi và số lỗi có thể tăng đột ngột; sự cố tiếp tục lan sang các API phụ thuộc.

Hai nguyên nhân thường gặp:

1. **Nhiều khóa hết hạn gần cùng thời điểm.** Ví dụ một tác vụ nạp 100.000 sản phẩm vào Redis lúc 12:00 với cùng `TTL = 1.800 giây`. Khoảng 12:30, các khóa lần lượt không còn hợp lệ. Những truy cập đầu tiên tới nhiều sản phẩm phải đọc lại database trong cùng một khoảng thời gian ngắn.
2. **Redis tạm thời không sẵn sàng.** Mất kết nối, lỗi cụm, sự cố mạng hoặc áp lực bộ nhớ khiến rất nhiều request cùng rơi về nguồn dữ liệu. Trường hợp này xảy ra ngay cả khi TTL của các khóa đã được rải đều.

```mermaid
flowchart TD
    A[Người dùng gửi nhiều yêu cầu] --> B{Redis phục vụ được?}
    B -->|Có cache hit| C[Trả kết quả nhanh]
    B -->|Miss hàng loạt hoặc Redis lỗi| D[Nhiều yêu cầu tới nguồn dữ liệu]
    D --> E{Nguồn dữ liệu đủ năng lực?}
    E -->|Có| F[Nạp cache trở lại có kiểm soát]
    E -->|Không| G[Tăng độ trễ, timeout, lỗi dây chuyền]
```

Giả sử API nhận 8.000 request/giây, thông thường 95% được cache trả lời nên database chỉ nhận một phần nhỏ lưu lượng. Nếu gần như toàn bộ các khóa cần thiết cùng hết hạn, database có thể bất ngờ phải xử lý phần lớn 8.000 request/giây. Những con số này chỉ là ví dụ: tải thực tế phụ thuộc phân bố độ phổ biến của khóa, cách gộp yêu cầu trùng nhau và lượng truy cập từng thời điểm.

### Phân biệt ba hiện tượng thường bị nhầm

| Hiện tượng | Dấu hiệu chính | Hướng xử lý trọng tâm |
|---|---|---|
| **Cache avalanche** | Nhiều khóa miss cùng lúc hoặc cả lớp Redis không khả dụng | Rải TTL, làm nóng cache theo đợt, giới hạn tải, bảo vệ nguồn dữ liệu |
| **Cache stampede / hot-key breakdown** | Rất nhiều request cùng miss **một khóa nóng** sau khi khóa đó hết hạn | Gộp việc tái tạo theo khóa (*singleflight*), khóa phân tán, phục vụ dữ liệu cũ có điều kiện |
| **Cache penetration** | Liên tục truy vấn các khóa không tồn tại ở cả cache lẫn nguồn | Negative caching, xác thực đầu vào, bộ lọc thành viên nếu phù hợp |

Một sự cố avalanche có thể chứa nhiều đợt stampede nhỏ: cùng lúc hàng nghìn khóa hết hạn, trong đó một số khóa nóng bị rất nhiều request tranh nhau nạp lại.

## 2. TTL trong Redis và nguồn gốc của việc hết hạn đồng loạt

TTL quy định thời gian tồn tại của khóa. Với Redis, có thể đặt giá trị kèm thời hạn ngay trong lệnh `SET`:

```redis
SET product:v1:42 sample-json EX 1800
TTL product:v1:42
PTTL product:v1:42
```

- `EX 1800`: thời hạn 1.800 giây, tương đương 30 phút.
- `TTL`: số giây còn lại; `PTTL`: số mili giây còn lại.
- `TTL` trả `-2` khi khóa không tồn tại, `-1` khi khóa tồn tại nhưng không có thời hạn hết hạn.

Redis kiểm tra hết hạn khi khóa được truy cập và chủ động loại bỏ khóa hết hạn trong nền. Do đó **không nên giả định mọi khóa bị xóa vật lý đúng cùng một mili giây**. Tuy vậy, từ góc nhìn ứng dụng, những khóa đã quá TTL không còn là cache hit hợp lệ; hiện tượng miss đồng loạt vẫn có thể xảy ra.

Những cách vận hành vô tình tạo ra TTL đồng bộ gồm:

- Nạp hàng chục nghìn khóa bằng một batch lúc khởi động, tất cả dùng `EX 1800`.
- Chạy một tác vụ làm mới toàn bộ danh mục vào đầu mỗi giờ.
- Triển khai nhiều instance cùng lúc, mỗi instance tái tạo cùng nhóm cache và đặt TTL giống nhau.
- Làm rỗng một vùng cache rồi nạp lại đồng loạt, khiến các khóa mới có cùng mốc hết hạn trong tương lai.

**Lưu ý về thao tác ghi:** `SET` ghi đè giá trị mà không chỉ định thời hạn thường xóa TTL hiện có (trừ khi dùng tùy chọn giữ TTL tương ứng). Nếu ứng dụng ghi mới bằng `SET` rồi gọi `EXPIRE` riêng, khoảng trống giữa hai lệnh có thể để lại khóa không có TTL khi có lỗi giữa chừng. Hãy ưu tiên thao tác ghi giá trị **kèm TTL trong một lệnh**.

## 3. Rải thời hạn dữ liệu bằng TTL jitter

Ý tưởng: thay vì mọi khóa có cùng thời hạn `T_base`, thêm một độ lệch được chọn riêng cho từng lần ghi hoặc từng khóa.

Với cách **chỉ cộng jitter**:

\[
T_i = T_{base} + U(0, \Delta)
\]

Trong đó `T_i` là TTL của khóa thứ `i`, `T_base` là TTL cơ sở, `Δ` là khoảng rải tối đa và `U(0, Δ)` là giá trị ngẫu nhiên phân bố đều trong khoảng từ `0` đến `Δ`.

Ví dụ, sản phẩm được cache **ít nhất 30 phút, tối đa 40 phút**:

```text
TTL cơ sở       = 1.800 giây
Jitter tối đa   =   600 giây
TTL thực tế     = 1.800 + random(0..600) giây
                 = 30 đến 40 phút
```

Nếu 120.000 khóa cùng được nạp tại một thời điểm, với jitter phân bố tương đối đều trong 600 giây, số khóa *đến mốc hết hạn* trung bình lý thuyết xấp xỉ `120.000 / 600 = 200 khóa/giây` trong vùng rải, thay vì tập trung quanh một mốc. **Đây không phải dự báo 200 truy vấn database/giây**: một khóa có thể không được truy cập, hoặc bị truy cập hàng nghìn lần; việc nạp lại có thể được gộp và tải còn chịu ảnh hưởng của từng khóa nóng.

Có hai biến thể phổ biến:

| Chính sách | Khoảng TTL | Điểm mạnh và đánh đổi |
|---|---|---|
| `T_base + random(0, Δ)` | Từ `T_base` đến `T_base + Δ` | Không rút ngắn thời gian cache tối thiểu; dữ liệu có thể cũ hơn giới hạn `T_base` ban đầu |
| `T_base + random(-Δ, +Δ)` | Từ `T_base - Δ` đến `T_base + Δ` | Rải quanh TTL mục tiêu; có khóa hết hạn sớm hơn, nên phải bảo đảm `T_base > Δ` |

Chọn biến thể theo giới hạn độ mới và tỷ lệ cache hit mong muốn. Nếu nghiệp vụ yêu cầu dữ liệu không được cũ quá 30 phút, cấu hình `30 + random(0..10) phút` **không đáp ứng ràng buộc đó**; khi đó phải giảm TTL cơ sở, giới hạn jitter hoặc chủ động vô hiệu hóa cache khi dữ liệu thay đổi.

### Chọn biên độ jitter hợp lý

Không có tỷ lệ phần trăm áp dụng đúng cho mọi hệ thống. Một phương án khởi đầu là rải trong khoảng vài phần trăm đến vài chục phần trăm TTL cơ sở, sau đó điều chỉnh dựa trên quan sát:

1. **Độ mới được phép:** TTL lớn nhất phải phù hợp với nghiệp vụ. Nếu sản phẩm đổi giá cần cập nhật ngay, phải có invalidation theo sự kiện thay đổi giá; chỉ dựa vào TTL là không đủ.
2. **Khả năng chịu tải của nguồn:** biên độ rải đủ rộng để số lần nạp lại trong một khoảng ngắn không vượt ngân sách database, ngay cả khi nhiều khóa nóng cùng hết hạn.
3. **Phân bố lưu lượng:** rải đều số khóa không bảo đảm rải đều số request; phân tích riêng top hot keys.
4. **Chi phí bộ nhớ:** TTL dài thêm có thể giữ nhiều đối tượng trong Redis lâu hơn, làm tăng mức sử dụng RAM và nguy cơ eviction khi bộ nhớ đạt giới hạn.

Jitter giải quyết tốt vấn đề **TTL bị đồng bộ**. Nó không ngăn sự cố khi Redis mất kết nối hoàn toàn, cũng không thay thế các cơ chế chống nhiều request đồng thời tái tạo một khóa.

## 4. Ví dụ triển khai trong Java với Redis

Giả sử dịch vụ Java dùng Spring Data Redis để lưu JSON sản phẩm. Mỗi lần ghi một sản phẩm mới vào cache, ứng dụng chọn TTL từ 30 đến 40 phút và truyền trực tiếp TTL vào thao tác `set`:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCacheWriter {
    private static final long BASE_TTL_SECONDS = Duration.ofMinutes(30).getSeconds();
    private static final long JITTER_SECONDS = Duration.ofMinutes(10).getSeconds();

    private final StringRedisTemplate redis;

    public ProductCacheWriter(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public void putProduct(String productId, String productJson) {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(productJson, "productJson");

        // nextLong(bound) trả số nguyên trong [0, bound).
        long jitter = ThreadLocalRandom.current().nextLong(JITTER_SECONDS + 1);
        long ttlSeconds = BASE_TTL_SECONDS + jitter;

        String key = "product:v1:" + productId;
        redis.opsForValue().set(key, productJson, Duration.ofSeconds(ttlSeconds));
    }
}
```

Ví dụ này dùng `StringRedisTemplate` để minh họa riêng chính sách TTL; chuỗi `productJson` cần được chuẩn hóa và serialize bởi tầng ứng dụng. Việc đặt giá trị và thời hạn cùng một thao tác giúp tránh lỗi ghi dữ liệu thành khóa không hết hạn nếu chương trình dừng giữa `SET` và `EXPIRE`.

Sau khi ghi một số khóa, có thể quan sát TTL thực tế:

```redis
TTL product:v1:42
TTL product:v1:43
TTL product:v1:44
```

Các kết quả sẽ khác nhau tùy thời điểm ghi và jitter; không kỳ vọng TTL trả về đúng bằng cấu hình ban đầu vì đồng hồ đang đếm ngược. Trong ứng dụng thật, cần đặt giới hạn TTL ở một cấu hình tập trung, có kiểm thử để tránh nhầm đơn vị giây và mili giây.

**Tách TTL theo nhóm dữ liệu:** khóa hot, dữ liệu cần độ mới cao, kết quả không tồn tại (*negative cache*) và dữ liệu ít thay đổi có thể cần chính sách TTL khác nhau. Tránh cho tất cả dùng chung một giá trị chỉ vì cùng được lưu trong Redis.

## 5. Bảo vệ hệ thống khi vẫn xuất hiện cache miss diện rộng

Rải TTL là một lớp phòng ngừa. Một thiết kế chịu lỗi tốt cần xử lý cả tình huống nhiều khóa đã hết hạn, dữ liệu được yêu cầu lần đầu, Redis không hoạt động hoặc database đã chậm.

### 5.1. Gộp việc nạp lại của một khóa

Khi nhiều request cùng miss `product:v1:42`, chỉ một request nên chịu trách nhiệm đọc nguồn và tái tạo cache trong một thời điểm; những request còn lại chờ có giới hạn, thử đọc lại hoặc nhận dữ liệu cũ nếu chính sách cho phép.

```text
GET cache:key
  ├─ HIT  -> trả kết quả
  └─ MISS -> thử giành quyền nạp lại theo cache:key
              ├─ Có quyền: kiểm tra cache lần nữa -> đọc DB -> SET kèm TTL jitter
              └─ Không có quyền: chờ ngắn có giới hạn -> đọc lại cache
                                  -> quá hạn thì trả lỗi/suy giảm có kiểm soát
```

Trong một JVM có thể dùng cơ chế *singleflight* theo khóa. Với nhiều instance, có thể dùng khóa phân tán Redis theo mẫu `SET lock:key token NX PX 5000` khi Redis đang khỏe. Cần đặt thời gian khóa phù hợp, kiểm tra lại cache sau khi giành khóa và **chỉ giải phóng khóa nếu token còn khớp** (thao tác so sánh rồi xóa phải nguyên tử, ví dụ bằng Lua). Nếu thao tác tải có thể kéo dài quá thời gian giữ khóa, phải giải quyết việc gia hạn/phiên bản để tránh hai tác nhân cùng ghi dữ liệu cũ. Khi Redis không thể truy cập, khóa dựa trên chính Redis không thể bảo vệ database; lúc đó cần giới hạn tải tại ứng dụng hoặc gateway.

### 5.2. Làm nóng cache theo đợt

Trước một đợt truy cập lớn hoặc ngay sau khi khởi động dịch vụ, có thể chủ động nạp trước nhóm khóa được truy cập nhiều nhất. Hãy chia batch nhỏ, có giới hạn tốc độ và áp dụng TTL jitter cho từng khóa. Nạp trước 100.000 khóa cùng một giây với TTL cố định chỉ chuyển avalanche sang thời điểm hết hạn tiếp theo.

Ưu tiên khóa có nhu cầu thực tế (ví dụ 1.000 sản phẩm được xem nhiều nhất), giám sát mức dùng bộ nhớ và dừng hoặc giảm tốc nếu database tiến gần giới hạn. Làm nóng toàn bộ cache sau khi Redis phục hồi cũng phải được kiểm soát lưu lượng.

### 5.3. Phục vụ dữ liệu cũ có điều kiện

Với dữ liệu cho phép chậm cập nhật, có thể dùng **stale-while-revalidate**: phân biệt hạn *fresh* và hạn *stale*, trả bản cũ trong cửa sổ ngắn đồng thời cho một tác nhân tải mới trong nền. Chẳng hạn, nội dung giới thiệu sản phẩm có thể chấp nhận chậm cập nhật vài phút; trạng thái cấp quyền, tồn kho cần chốt ngay hoặc giá giao dịch thì phải tuân theo quy tắc nhất quán riêng.

TTL cứng của Redis cần dài hơn hạn *fresh* nếu ứng dụng muốn còn bản cũ để phục vụ. Sau khi khóa đã bị Redis xóa vì hết TTL, không thể tự lấy lại bản stale từ khóa đó. Nên lưu metadata về hạn fresh bên trong giá trị hoặc thiết kế hai tầng cache, với thời gian stale tối đa rõ ràng.

### 5.4. Giới hạn tải và suy giảm dịch vụ

Khi cache miss tăng mạnh hoặc Redis ngừng hoạt động, hệ thống có thể:

- Dùng *rate limiting*, hàng đợi hữu hạn và giới hạn số truy vấn DB đang thực thi để chặn quá tải lan truyền.
- Dùng timeout và *circuit breaker* để tránh tích tụ kết nối chờ vô hạn; việc mở circuit phải có phương án phản hồi phù hợp nghiệp vụ.
- Với dữ liệu thích hợp, tạm dùng cache cục bộ L1 có dung lượng, TTL và quy tắc vô hiệu hóa rõ ràng; các instance có thể thấy các phiên bản khác nhau.
- Trả kết quả suy giảm (ví dụ ẩn đề xuất sản phẩm không thiết yếu) hoặc lỗi có kiểm soát khi không thể bảo đảm dữ liệu đúng, thay vì bắn tất cả request xuống database.

**Không nên** cho toàn bộ request tự động bỏ qua Redis để truy cập database vô hạn khi Redis lỗi: đó là con đường trực tiếp biến sự cố cache thành sự cố nguồn dữ liệu.

## 6. Thiết kế chính sách cho một tình huống thực tế

Xét API đọc danh mục sản phẩm với các giả định:

| Thành phần | Quyết định minh họa | Lý do |
|---|---|---|
| Khóa Redis | `product:v1:{id}` | Dễ phân nhóm và thay đổi schema cache có kiểm soát |
| TTL cơ sở | 30 phút | Giảm số lượt đọc database cho thông tin ít thay đổi |
| Jitter | Cộng ngẫu nhiên 0–10 phút | Phân tán thời điểm hết hạn nếu sản phẩm được nạp cùng đợt |
| Dữ liệu thay đổi cần cập nhật | Vô hiệu hóa hoặc cập nhật khóa khi nhận sự kiện sửa sản phẩm | Tránh phải chờ hết TTL mới thấy thay đổi quan trọng |
| Khóa rất nóng | Gộp nạp lại theo khóa | Chặn nhiều request cùng tái tạo một bản ghi |
| Sau restart/cache rỗng | Làm nóng top sản phẩm với tốc độ hữu hạn | Tránh gây đỉnh tải ngay sau triển khai |
| Redis không sẵn sàng | Giới hạn truy vấn nguồn; giảm chức năng không thiết yếu | Bảo vệ database khi jitter không còn tác dụng |

Nếu có luồng tính giá thanh toán theo thời gian thực, hãy tách luồng đó khỏi cache danh mục có TTL 30–40 phút. Không được mặc định dùng giá từ cache có độ trễ tối đa 40 phút cho một giao dịch yêu cầu giá mới nhất.

## 7. Đo lường và kiểm chứng hiệu quả

Các chỉ số cần xem cùng nhau, theo từng dịch vụ và theo cửa sổ thời gian ngắn:

| Nhóm đo | Chỉ số | Cách đọc tín hiệu |
|---|---|---|
| Cache | Cache hit/miss theo API và theo nhóm khóa, hot-key miss | Miss tăng đột ngột nhiều nhóm khóa gợi ý avalanche; chỉ một khóa nóng gợi ý stampede |
| Redis | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Đếm tích lũy; phải tính chênh lệch theo thời gian. `evicted_keys` tăng chỉ ra áp lực bộ nhớ, không đồng nghĩa hết TTL |
| Database | QPS, số kết nối bận, thời gian chờ, CPU, p95/p99 truy vấn | Kiểm tra nguồn có bị dồn tải khi cache miss tăng |
| Ứng dụng | p95/p99 latency, timeout, tỉ lệ lỗi, số yêu cầu đang chờ tái tạo | Đánh giá tác động thực tế lên người dùng và hiệu quả giới hạn tải |
| Bộ nhớ | Redis `used_memory`, mức eviction | Phát hiện jitter quá dài giữ dữ liệu thừa hoặc gây thay thế khóa |

Có thể quan sát nhanh trên Redis CLI:

```redis
INFO stats
INFO memory
TTL product:v1:42
```

Tỉ lệ hit tổng quát trong một khoảng có thể tính bằng `Δkeyspace_hits / (Δkeyspace_hits + Δkeyspace_misses)` khi mẫu số khác 0. Vì đây là số liệu toàn Redis và có thể chịu ảnh hưởng các lệnh của nhiều ứng dụng, **hãy đo thêm hit/miss ở tầng service** để biết endpoint nào đang gặp vấn đề. `expired_keys` không nói trực tiếp số request đã miss; không dùng số khóa hết hạn để suy ra QPS database.

### Bài thử nghiệm tải gợi ý

1. **Mốc đối chứng:** nạp một tập khóa thử với TTL cố định, phát lưu lượng đọc có phân bố hot/cold giống thực tế; ghi lại hit/miss, database QPS và độ trễ quanh thời điểm TTL hết hạn.
2. **Có jitter:** lặp lại với cùng tập khóa, lượng truy cập, tài nguyên và TTL cơ sở cộng jitter. So sánh **đỉnh** miss/giây, QPS database và p99 thay vì chỉ so sánh trung bình cả giờ.
3. **Có bảo vệ:** thêm singleflight cho khóa nóng, giới hạn số request nạp lại đồng thời và làm nóng cache theo batch; kiểm tra tải database có nằm trong ngân sách hay không.
4. **Giả lập Redis không sẵn sàng trong môi trường thử nghiệm:** xác nhận hệ thống trả kết quả suy giảm/lỗi có kiểm soát, timeout hữu hạn và không làm cạn pool kết nối database.
5. **Kiểm tra độ mới:** thay đổi dữ liệu nguồn trước hạn TTL tối đa; đo thời gian dữ liệu mới xuất hiện và xác nhận cơ chế invalidation cho dữ liệu nhạy cảm với độ cũ.

Tiêu chí đạt phải được định trước theo năng lực hệ thống: chẳng hạn database QPS dưới ngưỡng đã đo kiểm, p99 API trong SLO, không có đỉnh timeout kéo dài và không làm tăng eviction ngoài dự kiến. Không khẳng định chỉ riêng jitter bảo đảm những mục tiêu đó.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gán một TTL cố định cho toàn bộ dữ liệu được nạp theo batch | Các khóa hết hạn gần nhau | Thêm jitter theo khóa và chia nhỏ lịch nạp |
| Chọn biên độ jitter quá nhỏ so với tốc độ nạp và khối lượng truy cập | Đỉnh miss vẫn tập trung | Đo phân bố miss và tăng vùng rải trong giới hạn độ mới |
| Chọn TTL tối đa quá lớn | Dữ liệu cũ và tăng chi phí RAM | Dùng ràng buộc độ mới để chọn TTL, invalidation nếu cần |
| Ghi `SET` không kèm TTL sau khi cache đã được tạo | Khóa có thể tồn tại vô thời hạn | Đặt giá trị kèm expiration trong cùng thao tác, giám sát TTL `-1` bất thường |
| Gia hạn TTL mỗi lần đọc mà không chủ đích | Khóa nóng có thể không hết hạn, làm lệch yêu cầu cập nhật | Phân biệt TTL cố định với *sliding expiration*; chọn rõ chính sách |
| Chỉ triển khai jitter rồi để miss đọc DB tự do | Stampede và sự cố Redis vẫn làm quá tải DB | Gộp nạp lại, rate limit, timeout, circuit breaker |
| Bật trả dữ liệu stale cho mọi endpoint | Có thể đưa ra dữ liệu không còn hợp lệ | Phân loại theo rủi ro và áp dụng giới hạn stale riêng |
| Nạp lại toàn bộ cache tức thời sau sự cố | Tạo đỉnh truy vấn nguồn và đỉnh bộ nhớ | Làm nóng theo ưu tiên, từng batch có giới hạn lưu lượng |

## 9. Câu hỏi tự kiểm tra

**1. Đã thêm jitter 0–10 phút vào TTL 30 phút, vì sao database vẫn có thể quá tải?**

Vì Redis có thể ngừng phục vụ, quá nhiều khóa nóng có thể miss cùng lúc, hoặc số request trên mỗi khóa lớn hơn khả năng tái tạo. Jitter phân tán thời điểm hết hạn của khóa; cần thêm gộp nạp lại và giới hạn truy vấn nguồn.

**2. Một khóa tồn tại trong Redis nhưng `TTL` trả `-1`. Có ý nghĩa gì?**

Khóa đang không có expiration. Cần kiểm tra thao tác ghi có bỏ TTL hoặc vô tình ghi đè bằng `SET` không kèm hạn; một khóa không hết hạn có thể gây sai lệch độ mới và tăng sử dụng RAM.

**3. Có nên chọn `TTL = 60 phút + random(0..30 phút)` cho dữ liệu phải mới trong vòng 60 phút?**

Không. TTL thực tế có thể lên tới 90 phút. Phải bảo đảm TTL tối đa phù hợp giới hạn độ mới hoặc có cơ chế cập nhật/vô hiệu hóa khi nguồn đổi, đồng thời kiểm tra các ràng buộc nhất quán nghiệp vụ.

## Ghi nhớ khi áp dụng

Thiết kế cache Redis cần đồng thời trả lời ba câu hỏi: **khóa hết hạn khi nào**, **ai được nạp lại khóa khi nhiều request cùng miss**, và **dịch vụ làm gì nếu Redis hoặc nguồn dữ liệu đang gặp sự cố**. TTL jitter xử lý câu hỏi đầu bằng cách phá sự đồng bộ của thời điểm hết hạn; các cơ chế gộp nạp, làm nóng có kiểm soát, giới hạn tải và xử lý dữ liệu cũ đảm nhiệm những phần còn lại. Hãy kiểm chứng bằng biểu đồ tải thực và giới hạn độ mới dữ liệu, không chỉ bằng việc thấy các giá trị TTL khác nhau.
