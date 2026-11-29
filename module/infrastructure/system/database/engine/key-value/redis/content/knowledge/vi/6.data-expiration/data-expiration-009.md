# Rải thời hạn dữ liệu để tránh hết hạn đồng loạt trong Redis

Redis thường được dùng làm cache nhờ các lệnh như `SET`, `GET` và cơ chế hết hạn khóa (`TTL`). Khi mỗi khóa được đặt cùng một thời gian sống và được ghi vào Redis gần như cùng lúc, chúng có thể **hết hạn trong một khoảng thời gian rất ngắn**. Hàng loạt lần đọc cache sau đó trở thành cache miss, khiến ứng dụng đồng thời truy vấn database, gọi API hoặc tính toán lại dữ liệu. Hiện tượng này thường được gọi là **hết hạn đồng loạt** (*synchronized expiration*, *expiration burst*), và có thể góp phần tạo **cache stampede**.

Một kỹ thuật thiết kế đơn giản là thêm độ lệch ngẫu nhiên vào TTL của từng khóa, thường gọi là **TTL jitter**. Thay vì đặt 100.000 khóa đều sống đúng 300 giây, ta rải thời gian sống của chúng trong một khoảng phù hợp với yêu cầu nghiệp vụ, ví dụ từ 270 đến 330 giây. Kết quả là các thời điểm hết hạn có xu hướng trải ra theo thời gian, giúp giảm đỉnh cache miss và tải tái tạo dữ liệu.

Bài thuộc chương **Thời hạn dữ liệu** của mô-đun Redis. Nội dung kết nối thiết kế khóa, String/Hash/Set/Sorted Set/Streams, cache, TTL, tính nguyên tử của thao tác, Java client và chẩn đoán hiệu năng. **TTL jitter là một biện pháp giảm tải**, không tự bảo đảm không còn stampede, không thay thế cơ chế giới hạn đồng thời hoặc cách xử lý tính đúng đắn của dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nhiều khóa có cùng TTL có thể hết hạn gần đồng thời, tạo tải lớn lên hệ thống phía sau Redis.
2. Phân biệt **hạn hiệu lực logic của khóa**, **việc thu hồi bộ nhớ**, **cache miss** và **tái tạo cache**.
3. Chọn một cách rải TTL phù hợp: lệch giảm, lệch hai phía hoặc dải thời gian có giới hạn.
4. Viết lệnh Redis và mã Java để đặt giá trị kèm TTL ngẫu nhiên **ngay trong một thao tác**.
5. Nhận ra các trường hợp không nên rải TTL như thời điểm hết hạn của token bảo mật, dữ liệu chịu yêu cầu lưu giữ chính xác hoặc quy tắc nghiệp vụ có deadline cố định.
6. Kết hợp jitter với kiểm soát tải tái tạo cache, theo dõi metric và kiểm tra tính đúng đắn dưới tải.

## 2. Khi nào xuất hiện hết hạn đồng loạt?

Giả sử hệ thống chạy một job lúc 12:00, nạp 100.000 sản phẩm vào Redis và đặt cùng TTL:

```text
12:00:00  SET cache:product:1   "..." EX 300
12:00:00  SET cache:product:2   "..." EX 300
...
12:00:10  SET cache:product:100000 "..." EX 300
```

Các khóa có thể trở nên hết hạn từ khoảng **12:05:00 đến 12:05:10**. Nếu ngay lúc đó có lưu lượng đọc cao, ứng dụng phải truy vấn dữ liệu gốc và ghi lại Redis cho nhiều khóa gần như cùng lúc. Hiệu ứng còn rõ hơn khi các worker dùng lịch làm mới giống nhau, khi toàn bộ cache được khởi tạo lại sau deploy/restart hoặc khi nhiều tiến trình đồng thời nạp dữ liệu cùng một đợt.

```mermaid
flowchart LR
    A["Nhiều khóa được cache<br/>gần cùng thời điểm"] --> B["TTL giống nhau"]
    B --> C["Nhiều khóa hết hạn<br/>trong một khoảng ngắn"]
    C --> D["Nhiều request gặp cache miss"]
    D --> E["DB / API gốc / tính toán lại<br/>chịu tải đột biến"]
    E --> F["Độ trễ tăng, timeout,<br/>retry có thể khuếch đại tải"]
```

**Điểm cần tách biệt:**

- *Hết hạn đồng loạt của nhiều khóa*: nhiều khóa khác nhau hết hạn gần nhau.
- *Cache stampede trên một khóa nóng*: nhiều request cùng cần tái tạo **một khóa** vừa hết hạn, ví dụ `cache:homepage`. Jitter có thể giảm việc nhiều **khóa khác nhau** hết hạn đồng thời, nhưng không ngăn 1.000 request cùng đập vào nguồn dữ liệu để tái tạo **một khóa nóng**.
- *Cache avalanche*: cách gọi thường dùng cho tình huống nhiều cache miss hoặc cache service gặp sự cố cùng lúc, khiến tải đổ dồn xuống nguồn dữ liệu. TTL đồng loạt là một nguyên nhân có thể dẫn đến tình huống này, không phải nguyên nhân duy nhất.

Redis quản lý TTL ở cấp khóa. Các cấu trúc Redis khác nhau có thể được gắn thời gian sống cho **khóa chứa chúng**; vì vậy việc dùng Hash hoặc Sorted Set không tự tránh được hiện tượng TTL đồng loạt.

## 3. Redis thực hiện hết hạn như thế nào?

### 3.1. TTL và các lệnh nền tảng

Ví dụ:

```bash
redis-cli SET cache:product:9 '{"name":"Keyboard"}' EX 300
redis-cli TTL cache:product:9
redis-cli PTTL cache:product:9
redis-cli EXPIRE cache:product:9 180
redis-cli EXPIRETIME cache:product:9
```

- `SET ... EX 300` ghi giá trị và đặt TTL **300 giây trong cùng một lệnh**.
- `TTL` trả thời gian sống còn lại tính bằng giây; `PTTL` trả mili giây.
- `EXPIRE key seconds` đặt lại hạn sử dụng của một khóa đang tồn tại.
- `EXPIRETIME` (trên các phiên bản hỗ trợ) trả thời điểm hết hạn tuyệt đối dưới dạng Unix timestamp tính bằng giây.

Ý nghĩa đặc biệt của `TTL`:

| Kết quả | Ý nghĩa |
| --- | --- |
| Số dương hoặc `0` | Khóa còn tồn tại và có hạn sử dụng; số giây còn lại được làm tròn theo cách Redis trả kết quả |
| `-1` | Khóa tồn tại nhưng **không có TTL** |
| `-2` | Khóa không tồn tại, bao gồm trường hợp đã hết hạn |

Khi `TTL` trả `-2`, không thể chỉ từ kết quả đó biết khóa bị xóa chủ động hay đã hết hạn.

### 3.2. Hết hiệu lực không đồng nghĩa thu hồi RAM ngay lập tức

Redis có hai đường xử lý hết hạn chính:

- **Passive expiration:** khi một client truy cập khóa đã quá thời điểm hết hạn, Redis có thể phát hiện khóa không còn hợp lệ và xử lý hết hạn.
- **Active expiration:** Redis định kỳ tìm và dọn các khóa đã hết hạn, ngay cả khi không có client truy cập.

Không nên hiểu Redis lập một bộ hẹn giờ riêng và giải phóng toàn bộ bộ nhớ **đúng tại một mili giây cố định** cho mọi khóa. Khóa có thể đã hết hiệu lực với ứng dụng, trong khi hoạt động dọn bộ nhớ diễn ra ở thời điểm khác. Tải từ việc hết hạn hàng loạt có thể đến từ **cả các cache miss ở tầng ứng dụng lẫn công việc expire của Redis**, nhưng hai đường chi phí này không giống nhau.

TTL jitter làm thay đổi **thời điểm khóa hết hiệu lực** mà Redis lưu trong metadata; nó không thay thế active/passive expiration và không phải công tắc điều khiển tốc độ thu hồi bộ nhớ.

## 4. TTL jitter là gì?

Gọi:

- `T`: TTL cơ sở, ví dụ 300 giây.
- `J`: độ lệch tối đa, ví dụ 30 giây.
- `U(a, b)`: giá trị ngẫu nhiên được lấy trong khoảng từ `a` đến `b` theo quy tắc chọn.

Hai công thức thường gặp:

**Lệch hai phía:**

\[
\mathrm{TTL}_i = T + U(-J,J)
\]

Với `T = 300` và `J = 30`, TTL của mỗi khóa nằm trong khoảng **270–330 giây**. Trung bình theo phân phối đều lý tưởng là khoảng 300 giây; độ tươi dữ liệu tối đa có thể là **330 giây**.

**Chỉ giảm so với giới hạn tối đa:**

\[
\mathrm{TTL}_i = T - U(0,J)
\]

Với cùng tham số, TTL nằm trong khoảng **270–300 giây**. Cách này hợp lý khi **300 giây là thời gian cache tối đa được phép tồn tại** và không muốn một khóa nào bị giữ lâu hơn giới hạn đó.

```mermaid
flowchart TB
    Input["Mỗi khóa được ghi vào cache"] --> Decide{"Giới hạn TTL nghiệp vụ?"}
    Decide -->|"Tối đa 300 giây"| Down["Chọn ngẫu nhiên 270–300 giây"]
    Decide -->|"Cho phép tới 330 giây"| Two["Chọn ngẫu nhiên 270–330 giây"]
    Down --> Write["SET key value EX ttl"]
    Two --> Write
    Write --> Dist["Các khóa phân tán thời điểm hết hạn"]
```

### 4.1. Phân phối đều, tỷ lệ phần trăm và dải cố định

| Cách chọn | Ví dụ | Khi thích hợp | Lưu ý |
| --- | --- | --- | --- |
| Dải đều cố định | `270–330s` | Cache cùng nhóm có TTL mục tiêu 300s | Có thể tăng tuổi cache tối đa lên 330s |
| Dải giảm | `270–300s` | TTL 300s là giới hạn tuyệt đối | TTL trung bình ngắn hơn, tăng tỷ lệ tải nguồn theo thời gian |
| Theo tỷ lệ | `T ± 10%` | Các nhóm cache có TTL cơ sở khác nhau | Phải tính cận hợp lệ cho từng nhóm |
| Phân lớp theo loại dữ liệu | Sản phẩm 4–5 phút; cấu hình 15–20 phút | Các loại dữ liệu có mức tươi khác nhau | Không dùng một công thức cho mọi khóa |
| Thời điểm tuyệt đối được xác định trước | `EXAT deadline` | Token, thời hạn nghiệp vụ | Không tự ý random hóa deadline |

Jitter nên được tính **độc lập khi ghi mỗi khóa hoặc mỗi lần làm mới**. Nếu mọi tiến trình dùng cùng một giá trị jitter cho cả batch, các khóa trong batch vẫn có thể hết hạn cùng nhau.

### 4.2. Dải jitter rộng đến đâu?

Một nguyên tắc khởi đầu là chọn độ lệch tương đối vừa phải, chẳng hạn **5–20% của TTL cơ sở**, rồi kiểm chứng bằng workload thật. Con số này là **tham số thử nghiệm**, không phải chuẩn cố định cho mọi hệ thống.

Dải quá hẹp có thể không làm giảm đáng kể đỉnh cache miss. Dải quá rộng có thể làm dữ liệu quá cũ (nếu tăng TTL) hoặc làm cache miss thường xuyên hơn (nếu giảm TTL). Do đó cần cùng lúc xem:

1. Giới hạn chấp nhận được về độ cũ của dữ liệu.
2. Tốc độ ghi/làm mới cache và phân phối lưu lượng đọc.
3. Khả năng chịu tải của DB hoặc dịch vụ nguồn.
4. Tỷ lệ cache miss và mức chênh lệch giữa request trung bình với request cao điểm.
5. Bản chất đối tượng: khóa nóng, khóa lạnh, dữ liệu ít thay đổi hoặc dữ liệu yêu cầu tính đúng đắn cao.

**Ví dụ tính tải kỳ vọng:** 60.000 khóa được ghi gần cùng lúc, nếu mọi khóa dùng đúng 300 giây thì chúng có thể hết hạn trong cùng một khoảng rất nhỏ. Nếu TTL được lấy độc lập và tương đối đều trong **60 giá trị giây khác nhau**, kỳ vọng lý tưởng khoảng **1.000 khóa đạt hạn trên mỗi giây**. Đây chỉ là phép tính minh họa phân phối; tải thực tế còn phụ thuộc thời điểm ghi, mức truy cập từng khóa, ngẫu nhiên và hoạt động expire của Redis. Không có bảo đảm mỗi giây đúng 1.000 cache miss.

## 5. Thực hành bằng Redis CLI

### 5.1. Thử một nhóm khóa có TTL bằng nhau

Trên Redis **dành riêng cho thực hành**:

```bash
redis-cli SET demo:ttl:fixed:1 v1 EX 300
redis-cli SET demo:ttl:fixed:2 v2 EX 300
redis-cli SET demo:ttl:fixed:3 v3 EX 300

redis-cli TTL demo:ttl:fixed:1
redis-cli TTL demo:ttl:fixed:2
redis-cli TTL demo:ttl:fixed:3
```

Nếu ghi gần nhau, các giá trị TTL còn lại thường gần bằng nhau. Đọc `TTL` vào những thời điểm khác nhau nên không mong đợi kết quả hoàn toàn trùng nhau.

### 5.2. Rải TTL cho các khóa mẫu

Để nhìn rõ ý tưởng, đặt sẵn **ba giá trị đã được chọn** thay cho hàm ngẫu nhiên; trong ứng dụng thật, hãy sinh TTL độc lập cho từng lần ghi:

```bash
redis-cli SET demo:ttl:jitter:1 v1 EX 275
redis-cli SET demo:ttl:jitter:2 v2 EX 301
redis-cli SET demo:ttl:jitter:3 v3 EX 324

redis-cli TTL demo:ttl:jitter:1
redis-cli TTL demo:ttl:jitter:2
redis-cli TTL demo:ttl:jitter:3
redis-cli PTTL demo:ttl:jitter:2
```

Các khóa có thời hạn khác nhau ngay từ lúc đặt, nên không còn cùng mốc hết hạn nếu chúng được ghi gần nhau. Ví dụ dùng `SET ... EX ttl` vì việc ghi giá trị và TTL diễn ra **nguyên tử trong một lệnh**. Tránh quy trình ghi `SET` rồi sau đó mới gọi `EXPIRE` riêng nếu công việc yêu cầu khóa luôn có TTL ngay khi được tạo: ứng dụng có thể gặp sự cố giữa hai lệnh và để lại một khóa không hạn sử dụng.

### 5.3. Khi nào dùng `EXPIRE`?

Với khóa đã tồn tại, có thể đổi hạn:

```bash
redis-cli SET demo:ttl:extend v EX 300
redis-cli EXPIRE demo:ttl:extend 285
redis-cli TTL demo:ttl:extend
```

Nhưng cần hiểu:

- `EXPIRE` thay **thời điểm hết hạn của khóa hiện có**, không sửa dữ liệu bên trong.
- `SET key value` thông thường sẽ **xóa TTL cũ** nếu không kèm tùy chọn TTL phù hợp; ứng dụng phải đặt lại hạn bằng `EX`/`PX` hoặc cân nhắc `KEEPTTL` nếu thực sự muốn giữ deadline cũ.
- `SET ... KEEPTTL` giữ TTL đang có của khóa, **không tạo một TTL jitter mới**. Dùng sai có thể khiến một bản cache vừa được làm mới vẫn sớm hết hạn do giữ deadline cũ.
- `EXPIRE key seconds NX|XX|GT|LT` (ở các phiên bản hỗ trợ) giúp đặt hoặc thay TTL có điều kiện; không phải mọi chính sách TTL đều cần tính năng này.

## 6. Mẫu Java với Lettuce: sinh TTL khi ghi cache

Giả sử ứng dụng Java sử dụng Lettuce và muốn mỗi khóa cache sản phẩm tồn tại tối đa **300 giây**, tối thiểu **270 giây**. Giá trị TTL phải là số nguyên dương và được chọn khi ghi.

```java
import java.util.concurrent.ThreadLocalRandom;

import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class CacheWithTtlJitter {
    // Quy tắc nghiệp vụ: không giữ cache sản phẩm quá 300 giây.
    private static final long MIN_TTL_SECONDS = 270L;
    private static final long MAX_TTL_SECONDS = 300L;

    private static long randomTtlSeconds() {
        // nextLong(lower, upper) bao gồm lower, không bao gồm upper.
        return ThreadLocalRandom.current()
                .nextLong(MIN_TTL_SECONDS, MAX_TTL_SECONDS + 1L);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String productId = "9";
            String key = "cache:product:" + productId;
            String payload = "{\"name\":\"Keyboard\",\"price\":120}";

            long ttlSeconds = randomTtlSeconds();

            // Ghi giá trị và TTL nguyên tử trên Redis.
            commands.setex(key, ttlSeconds, payload);

            System.out.println("TTL da chon: " + ttlSeconds + " giay");
            System.out.println("TTL con lai: " + commands.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
```

Lưu ý về đoạn mã:

- Cần thêm dependency `lettuce-core` tương thích trong dự án. Ví dụ giả định Redis local không yêu cầu xác thực; môi trường thật phải cấu hình URL/ACL/TLS theo chính sách.
- `ThreadLocalRandom` cung cấp giá trị giả ngẫu nhiên phù hợp cho mục tiêu **phân tán tải**, không dùng làm nguồn sinh token bí mật hoặc dữ liệu mật mã.
- `nextLong(min, max + 1)` cho kết quả trong khoảng nguyên **270–300**. Với các giới hạn cực lớn, cần kiểm tra tràn số; ví dụ này dùng TTL nhỏ đã kiểm soát.
- `setex` ghi giá trị kèm thời hạn trong cùng một lệnh Redis; không có khoảng trống logic giữa hai lệnh `SET` và `EXPIRE`.
- Trong trường hợp nhiều request cùng gặp cache miss cho **một khóa**, mỗi request có thể tự tính TTL và viết cache. Jitter không giải quyết tranh chấp khi tái tạo cùng khóa; cần xem phần tiếp theo.

Nếu chính sách cho phép TTL đối xứng từ 270 đến 330 giây, thay cận thành `MIN_TTL_SECONDS = 270L` và `MAX_TTL_SECONDS = 330L`; chỉ thực hiện khi việc giữ dữ liệu cache thêm tối đa 30 giây là chấp nhận được.

## 7. Jitter trong luồng cache-aside

**Cache-aside** thường hoạt động như sau:

1. Ứng dụng đọc cache bằng `GET`.
2. Nếu tìm thấy giá trị hợp lệ, trả kết quả.
3. Nếu miss, ứng dụng đọc DB hoặc gọi service nguồn.
4. Ứng dụng ghi giá trị mới vào Redis với TTL.
5. Lần đọc sau được phục vụ từ cache.

```mermaid
flowchart TD
    Request["Request đọc sản phẩm"] --> Get["GET cache:product:id"]
    Get --> Hit{"Cache hit?"}
    Hit -->|"Có"| Return["Trả dữ liệu"]
    Hit -->|"Không"| Load["Đọc DB / API nguồn"]
    Load --> Select["Chọn TTL jitter độc lập"]
    Select --> Set["SET key value EX ttl"]
    Set --> Return
```

Khi nhiều khóa hết hạn đồng loạt, jitter có thể làm **phân tán số cache miss theo thời gian**. Nhưng với một sản phẩm rất nóng, 1.000 request có thể vẫn cùng đi qua nhánh miss trước khi request đầu tiên ghi giá trị mới. Cần kết hợp các biện pháp khác tùy ngữ cảnh:

| Biện pháp | Giải quyết vấn đề gì? | Giới hạn |
| --- | --- | --- |
| **TTL jitter** | Rải thời điểm hết hạn giữa nhiều khóa | Không bảo đảm chỉ một request tái tạo một khóa nóng |
| **Single-flight trong một instance ứng dụng** | Gộp các request đồng thời cho cùng khóa thành một lần tải nguồn trên **một tiến trình** | Không tự gộp giữa nhiều instance |
| **Điều phối tái tạo phân tán** | Giảm việc nhiều instance cùng xây lại một khóa | Cần thiết kế lock/lease, timeout, tính idempotent và xử lý lỗi |
| **Làm mới trước hạn (refresh-ahead)** | Tái tạo dữ liệu trước khi cache hết hiệu lực | Có thể tăng công việc nền và làm mới cả dữ liệu ít được dùng |
| **Phục vụ dữ liệu cũ có kiểm soát (stale-while-revalidate)** | Giảm miss chờ nguồn khi dữ liệu cũ còn được phép dùng | Không phù hợp nghiệp vụ đòi hỏi dữ liệu luôn mới |
| **Rate limit, bulkhead, circuit breaker** | Bảo vệ DB/API gốc khi có đỉnh tải | Có thể phải từ chối hoặc suy giảm chức năng khi vượt ngưỡng |

Không có một giải pháp phù hợp cho mọi khóa. Với cache thông tin sản phẩm, cho phép dữ liệu cũ thêm một khoảng ngắn có thể ổn; với số dư tài khoản, tồn kho cần chính xác hoặc kết quả thanh toán, yêu cầu nhất quán phải được ưu tiên hơn việc giảm cache miss.

### 7.1. Lưu ý khi làm mới bởi nhiều worker

Nếu mọi instance ứng dụng dùng **cùng một công thức nhưng sinh số độc lập**, TTL có xu hướng được rải. Tránh:

- Khởi tạo một random seed cố định giống nhau ở mỗi worker, khiến các worker có thể tạo **chuỗi TTL giống nhau**.
- Chọn **một số ngẫu nhiên duy nhất cho cả đợt** rồi áp dụng cho mọi khóa.
- Chạy job preload đồng loạt mỗi lần deploy và áp dụng đúng một TTL cứng cho cả batch.
- Dùng thời gian hệ thống được làm tròn (ví dụ “hết hạn đúng mỗi phút”) làm deadline cho toàn bộ khóa nếu không có yêu cầu nghiệp vụ.

Với keyspace rất lớn, ngoài jitter có thể **rải lịch preload và refresh** để tránh đỉnh ghi đồng thời. TTL jitter chỉ phân phối thời điểm mất hiệu lực; việc tạo lại dữ liệu cũng cần có lịch và giới hạn tài nguyên.

## 8. Giới hạn quan trọng: không random hóa mọi loại thời hạn

Có những khóa có hạn sử dụng **mang ý nghĩa nghiệp vụ hoặc bảo mật**, không được phép kéo dài hay rút ngắn tùy ý.

### 8.1. Token và phiên đăng nhập

Giả sử một token phải hết hạn đúng 15:00 theo chính sách bảo mật. Nếu random thêm 10% TTL, một số token có thể còn tồn tại sau 15:00, vi phạm yêu cầu. Giải pháp là dùng deadline tuyệt đối hoặc thời hạn được tính chính xác dựa trên thời điểm hiện tại và quy tắc xác thực.

Ví dụ lệnh Redis hỗ trợ thời điểm tuyệt đối:

```text
SET session:tokenA value EXAT <unix_timestamp_seconds>
```

`EXAT` cho Redis một timestamp tuyệt đối, với phiên bản hỗ trợ; trong ứng dụng thật phải thay placeholder bằng thời điểm đã được tính từ chính sách. Định dạng thời điểm có thể cần xét đồng hồ hệ thống, chênh lệch thời gian và thời điểm ban hành token.

Một cache phụ trợ có liên quan đến token chỉ có thể áp dụng jitter nếu **không vượt quá hạn hiệu lực thực tế** và các kiểm tra xác thực vẫn được thực hiện đầy đủ.

### 8.2. Dữ liệu có TTL tối đa theo yêu cầu pháp lý hoặc nghiệp vụ

Nếu dữ liệu chỉ được phép giữ tối đa 24 giờ, không dùng jitter đối xứng có thể tăng lên 26 giờ. Có thể chọn jitter giảm, nhưng cần xác định việc xóa sớm có phá vỡ chức năng hay không. Nếu yêu cầu là **xóa đúng một thời điểm** hoặc bảo đảm xóa theo quy trình quản trị, cần cơ chế bổ sung ngoài TTL vì việc thu hồi bộ nhớ vật lý của Redis không nhất thiết xảy ra đúng mili giây hết hạn.

### 8.3. Các trường hợp không nên dùng jitter

- Thời hạn thanh toán, khuyến mãi, vé, đặt chỗ hoặc giữ quyền truy cập có deadline chính xác.
- Rate limit cần ranh giới cửa sổ cố định được định nghĩa rõ ràng; thay TTL có thể thay đổi ngữ nghĩa bộ đếm.
- Lock/lease phân tán khi thời hạn là một phần của giao thức an toàn; việc sửa TTL tùy tiện có thể làm thay đổi điều kiện sở hữu.
- Quy tắc xóa dữ liệu có yêu cầu kiểm toán hoặc thời hạn chính xác.
- Khóa vốn không cần TTL hoặc cần được quản lý lâu dài; jitter không phải lý do để thêm TTL một cách máy móc.

**Quy tắc:** jitter chỉ phù hợp khi có một **khoảng thời gian sống được nghiệp vụ cho phép**. Đừng chọn ngẫu nhiên trước rồi mới cân nhắc tính đúng đắn.

## 9. Phối hợp TTL jitter với thiết kế cấu trúc dữ liệu

Cơ chế TTL trong các ví dụ tác động lên **khóa**:

| Khóa | Kiểu Redis | Ý nghĩa khi hết TTL |
| --- | --- | --- |
| `cache:product:9` | String | Chuỗi dữ liệu sản phẩm bị coi là hết hiệu lực |
| `cache:user:42` | Hash | Toàn bộ Hash ở khóa đó hết hiệu lực |
| `cache:tags:9` | Set | Toàn bộ tập tag biến mất khỏi keyspace |
| `leaderboard:weekly` | Sorted Set | Cả bảng xếp hạng ở khóa đó hết hiệu lực |
| `stream:events:temp` | Stream | Cả Stream bị hết hạn; không phải chỉ một sự kiện |
| `cache:product:9:v2` | String | Khóa phiên bản mới có lịch hết hạn riêng |

Nếu nhiều field của Hash cần thời hạn độc lập, dùng TTL cấp khóa không tự tách hạn từng field. Một số phiên bản Redis mới cung cấp cơ chế hết hạn ở cấp field của Hash, nhưng khả năng hỗ trợ cần được kiểm tra với phiên bản triển khai. Với các kiểu dữ liệu khác, đừng giả định mỗi phần tử tự có TTL riêng chỉ vì khóa chứa nó có TTL.

Khi dùng **Redis Cluster**, các khóa được phân phối qua các primary theo hash slot. TTL jitter nên được áp dụng trong đường ghi cache trên mọi primary/shard liên quan. Việc rải TTL giữa các khóa vẫn có giá trị, nhưng cần quan sát số cache miss và tải nguồn theo **từng shard**, đặc biệt khi nhiều khóa nóng tập trung vào một nhóm hash tag.

### 9.1. Vòng đời cache và thay đổi TTL khi cập nhật

Giả sử `cache:product:9` có TTL còn 20 giây. Ứng dụng ghi lại giá trị mới:

```bash
redis-cli SET cache:product:9 "new-value" EX 285
redis-cli TTL cache:product:9
```

Sau lệnh, khóa nhận một TTL mới, không tiếp tục đếm 20 giây. Điều này phù hợp với chính sách **làm mới cache bắt đầu thời hạn sống mới**. Nếu nghiệp vụ yêu cầu hạn sử dụng tuyệt đối tính từ nguồn dữ liệu, việc làm mới có thể cần **giữ hoặc tính lại deadline dựa trên nguồn**, không dùng một TTL mới một cách mù quáng.

Một trường hợp khác là chỉ đổi giá trị bằng `SET key new-value` không kèm hạn: TTL có thể bị xóa và khóa trở thành **không có hạn sử dụng**. Vì vậy, bất kỳ đường ghi cache nào cũng cần nhất quán về việc thiết lập TTL.

## 10. Cách thử nghiệm và đo hiệu quả

TTL jitter là kỹ thuật giảm đỉnh tải nên cần kiểm chứng bằng số liệu. Trên môi trường thử nghiệm, có thể so sánh hai kịch bản dưới cùng workload:

- **Kịch bản A (cố định):** cùng batch 10.000 khóa được ghi trong một khoảng ngắn với `EX 300`.
- **Kịch bản B (có jitter):** cùng batch 10.000 khóa, cùng kiểu và kích thước giá trị, nhưng TTL được chọn độc lập trong khoảng **270–330 giây**, với tải đọc giống kịch bản A.

Các chỉ số cần quan sát:

| Chỉ số | Vì sao quan trọng | Nguồn theo dõi gợi ý |
| --- | --- | --- |
| Cache hit/miss theo giây | Thấy đỉnh miss quanh thời điểm hết hạn | Metrics trong Java client/cache layer |
| Số lượt truy vấn DB hoặc gọi API nguồn theo giây | Đo trực tiếp tải tái tạo cache | Metrics DB, API upstream, traces |
| p50/p95/p99 latency của request | Xác định ảnh hưởng lên người dùng | APM, tracing, histogram tại service |
| Thời gian tái tạo một khóa và số job đồng thời | Tìm hiện tượng nhiều request tái tạo cùng một khóa | Metrics của cache loader/single-flight |
| `expired_keys` | Đếm số khóa Redis đã hết hạn theo thống kê | `INFO stats` |
| `keyspace_hits` / `keyspace_misses` | Quan sát xu hướng hit/miss tại Redis | `INFO stats` (cần hiểu phạm vi thống kê) |
| `used_memory`, `evicted_keys` | Phân biệt expire và áp lực eviction | `INFO memory`, `INFO stats` |
| CPU và độ trễ Redis | Xác định chi phí active expire hoặc lệnh nặng | `INFO cpu`, `LATENCY LATEST`, metrics host |

Một số lệnh gợi ý:

```bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli INFO cpu
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

**Cách đọc đúng metric:**

- Các chỉ số `expired_keys`, `keyspace_hits` và `keyspace_misses` là **bộ đếm tích lũy** của instance; muốn so sánh theo giây, lấy chênh lệch giữa các lần đo trong khoảng thời gian xác định.
- Redis hit/miss theo lệnh không nhất thiết trùng 1:1 với **cache hit/miss nghiệp vụ** của ứng dụng. Ví dụ, pipeline, nhiều lần đọc cùng khóa, kiểm tra tồn tại và các lệnh khác có thể ảnh hưởng kết quả.
- `evicted_keys` phản ánh việc Redis loại khóa do chính sách bộ nhớ, **khác với `expired_keys`**. Nếu Redis thiếu RAM, cache miss có thể tăng vì eviction dù TTL chưa hết.
- `SLOWLOG` cho biết thời gian thực thi lệnh ở Redis, không bao gồm toàn bộ network và thời gian chờ DB phía ứng dụng. Jitter có thể làm giảm latency ở tầng ứng dụng mà không làm thời gian `GET` trong Redis thay đổi đáng kể.

### 10.1. Tiêu chí chấp nhận kết quả

Không chỉ nhìn tỷ lệ hit trung bình. Một thử nghiệm hữu ích kiểm tra:

1. Đỉnh **cache miss/giây** và **DB queries/giây** có giảm so với cấu hình TTL cố định không?
2. **p95/p99 request latency** và timeout của upstream có cải thiện không?
3. Tần suất cập nhật cache và lượng băng thông Redis có tăng quá nhiều không?
4. Độ tươi dữ liệu tối đa có nằm trong giới hạn nghiệp vụ không?
5. Hiệu quả còn giữ được khi số lượng khóa, mức hot-key và thời điểm deploy thay đổi không?

Nếu dải jitter chỉ thay đổi vài giây trong khi 10.000 khóa được làm mới trong cùng giây, kết quả có thể không cải thiện đáng kể. Ngược lại, dải quá rộng có thể tăng miss nền hoặc dữ liệu cũ. Điều chỉnh theo **phân phối đo được**.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mọi khóa dùng `EX 300` và đều được nạp lúc 12:00 | Hàng loạt khóa hết hạn gần 12:05 | Chọn TTL độc lập theo khoảng hợp lệ; cân nhắc rải lịch preload |
| Chọn một số ngẫu nhiên cho cả batch | Mọi khóa trong batch vẫn cùng deadline | Sinh jitter **cho từng khóa/lần ghi** |
| Dùng `SET` rồi `EXPIRE` thành hai lệnh, không có bảo đảm nào | Nếu ngắt giữa hai lệnh, khóa có thể không có TTL | Dùng `SET ... EX` hoặc `SETEX` để đặt cùng lúc |
| Jitter đối xứng cho dữ liệu có hạn tối đa cứng | Một số khóa sống lâu quá thời hạn | Dùng jitter chỉ giảm hoặc deadline tuyệt đối |
| Jitter quá nhỏ so với quy mô batch | Vẫn có đỉnh hết hạn đáng kể | Tăng dải có kiểm soát sau khi đo |
| Jitter quá lớn, làm TTL rất ngắn | Cache miss nền cao, tăng tải DB | Đặt cận dưới, kiểm tra hit rate và chi phí tái tạo |
| Làm mới cache bằng `SET` không có `EX` | Mất TTL, khóa có thể tồn tại không giới hạn | Thống nhất API ghi kèm TTL cho toàn bộ đường cập nhật |
| Dùng `KEEPTTL` khi mong muốn TTL mới | Giá trị mới vẫn hết hạn theo deadline cũ | Chọn rõ chính sách giữ TTL hay làm mới TTL |
| Nghĩ jitter ngăn đồng thời xây lại một khóa nóng | Cache stampede vẫn xảy ra | Thêm single-flight, điều phối tái tạo, giới hạn tải |
| Chỉ đo `expired_keys` mà không đo DB/load | Không biết gánh nặng thực tế của cache miss | Đo cả cache layer, upstream và request latency |
| Đặt TTL cho cả Stream khi chỉ muốn dọn một phần tử | Cả Stream biến mất khi khóa hết hạn | Thiết kế giới hạn/trim Stream theo yêu cầu riêng |
| Xem TTL như cơ chế xóa vật lý đúng giờ tuyệt đối | Không đáp ứng yêu cầu xóa có kiểm chứng | Kết hợp quy trình xóa/kiểm toán phù hợp với chính sách |

## 12. Bài thực hành gợi ý

**Bối cảnh:** ứng dụng bán hàng có 20.000 khóa `cache:product:<id>`. Một job preload chạy sau mỗi lần deploy và đặt TTL đúng 5 phút. Dữ liệu sản phẩm được phép cache tối đa 5 phút; database chịu được tải đều nhưng dễ timeout khi có quá nhiều lần tải lại trong vài giây.

**Thiết kế cần đạt:**

1. Giữ TTL tối đa **300 giây**, không để cache quá cũ.
2. Chọn TTL độc lập trong khoảng **270–300 giây** cho mỗi lần ghi.
3. Dùng lệnh `SET key value EX ttl` hoặc API client tương đương để tránh khóa không có TTL.
4. Với sản phẩm nóng, thêm cơ chế single-flight hoặc giới hạn số lần tái tạo đồng thời.
5. Rải lịch preload thay vì ghi hết 20.000 khóa trong một đợt cực ngắn nếu workload cho phép.
6. Đo cache miss, lưu lượng DB và p99 latency trước/sau thay đổi.

Giả sử 20.000 khóa được ghi gần cùng giây và TTL có 31 giá trị nguyên giây từ 270 đến 300, kỳ vọng giản lược là khoảng **645 khóa chạm deadline mỗi giây** trong cửa sổ này; đó không phải cam kết số miss thực tế. Nếu cần giảm đỉnh hơn nữa mà không thể tăng TTL trên 300 giây, có thể cân nhắc rải **thời điểm tạo cache** hoặc làm mới chủ động, thay vì tiếp tục mở rộng phần TTL ngắn gây nhiều miss nền.

### 12.1. Câu hỏi kiểm tra

**Câu 1.** Tại sao đặt cùng một TTL cho nhiều khóa không phải lúc nào cũng gây hết hạn đồng loạt?

**Đáp án:** Deadline là thời điểm ghi cộng TTL. Nếu các khóa được ghi rải đều theo thời gian thì cùng TTL vẫn có thể dẫn đến deadline phân tán. Nguy cơ cao khi thời điểm ghi đồng bộ, có preload hàng loạt hoặc job refresh theo lịch giống nhau.

**Câu 2.** Công thức `300 + U(-30,30)` có phù hợp khi dữ liệu chỉ được phép cache tối đa 300 giây không?

**Đáp án:** Không, vì một số khóa có thể sống tới 330 giây. Chọn TTL trong khoảng không vượt quá 300, ví dụ `300 - U(0,30)`, hoặc dùng chính sách deadline phù hợp.

**Câu 3.** Jitter cho 5.000 khóa khác nhau có ngăn được 1.000 request cùng tái tạo `cache:homepage` không?

**Đáp án:** Không. Jitter phân tán thời hạn giữa các khóa, còn một khóa nóng vẫn có thể bị nhiều request cùng tải lại. Cần cơ chế gộp request, điều phối tái tạo hoặc phục vụ stale có kiểm soát.

**Câu 4.** `INFO stats` báo `evicted_keys` tăng mạnh trong khi `expired_keys` tương đối ổn định. Nên nghi ngờ điều gì?

**Đáp án:** Redis có thể đang loại khóa vì áp lực bộ nhớ/chính sách eviction, khác với hết hạn do TTL. Cần xem `maxmemory`, kích thước keyspace và tải ghi.

**Câu 5.** Sau khi làm mới `cache:product:9` bằng `SET cache:product:9 new-value`, `TTL` trả `-1`. Vì sao?

**Đáp án:** `SET` không kèm tùy chọn thời hạn thông thường làm mất TTL trước đó. Đường ghi cache phải dùng `SET ... EX ttl` hoặc API tương đương.

**Câu 6.** Redis Cluster có nhiều primary. Có thể chỉ đo `INFO stats` ở một node rồi kết luận tình hình TTL của toàn hệ thống không?

**Đáp án:** Không. `INFO` là thống kê của instance/node được hỏi. Cần tổng hợp các primary liên quan, đồng thời đo tải DB và các cache miss tại ứng dụng.

## 13. Ghi nhớ

- **TTL jitter** rải thời hạn theo khoảng được phép để tránh nhiều khóa được ghi cùng lúc hết hạn tại một mốc giống nhau.
- Với **giới hạn thời gian sống tối đa cứng**, dùng dải TTL không vượt quá hạn đó; chỉ dùng jitter hai phía nếu nghiệp vụ chấp nhận tăng tuổi cache.
- **Sinh TTL độc lập** cho từng khóa/lần ghi và **đặt TTL ngay trong lệnh ghi** là hai điều kiện triển khai quan trọng.
- **TTL jitter không tự ngăn cache stampede của một khóa nóng**. Kết hợp single-flight, refresh-ahead hoặc giới hạn tải khi cần.
- **Expire khác eviction**, và hết hiệu lực logic không đồng nghĩa giải phóng RAM vật lý tức thì. Muốn biết có cải thiện thật không, cần đo cả cache hit/miss, DB RPS, p95/p99 latency, Redis và workload.
- **Không random hóa deadline nghiệp vụ**, thời hạn bảo mật hoặc dữ liệu có quy định lưu giữ chính xác.

Khi thiết kế cache cho Redis, hãy chọn TTL dựa trên độ tươi nghiệp vụ trước, sau đó quyết định dải jitter và cơ chế bảo vệ nguồn dữ liệu. Đây là cách rải hạn sử dụng có kiểm soát, đồng thời giữ được tính đúng đắn của ứng dụng và khả năng quan sát hiệu năng.

