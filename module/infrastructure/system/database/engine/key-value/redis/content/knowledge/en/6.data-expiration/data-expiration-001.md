# TTL, PTTL và ý nghĩa các giá trị trả về

Redis là hệ thống lưu trữ khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams và nhiều cấu trúc khác. Trong các bài toán cache, phiên đăng nhập, dữ liệu tạm, bộ đếm hoặc trạng thái xử lý, một khóa thường chỉ cần tồn tại trong một khoảng thời gian. Redis hỗ trợ **thời hạn tồn tại của khóa** (*time to live*, TTL) và có thể tự làm khóa hết hiệu lực sau thời hạn đó.

Hai lệnh `TTL` và `PTTL` giúp quan sát **thời gian còn lại** của một khóa. Để dùng đúng, cần hiểu sự khác nhau về đơn vị, ý nghĩa chính xác của các giá trị `-2`, `-1` và số không âm, cũng như những thay đổi thời hạn khi ứng dụng ghi dữ liệu. Bài này thuộc chương *Thời hạn dữ liệu* của mô-đun Redis, hướng tới việc thiết kế và kiểm tra dữ liệu có hạn dùng trong ứng dụng thực tế, kể cả ứng dụng Java.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Sử dụng `TTL key` và `PTTL key` để kiểm tra thời gian sống còn lại của khóa.
- Phân biệt khóa không tồn tại, khóa tồn tại nhưng không có thời hạn và khóa có thời hạn đang đếm ngược.
- Hiểu tại sao `TTL` có thể trả về `0` trong lúc `PTTL` vẫn dương, và vì sao kết quả thay đổi giữa hai lần gọi.
- Áp dụng `EXPIRE`, `PEXPIRE`, `SET ... EX/PX` và `PERSIST` để tạo, thay đổi hoặc gỡ thời hạn.
- Tránh các lỗi phổ biến khi dùng giá trị TTL trong logic nghiệp vụ, giám sát và kiểm thử.

## 2. TTL là gì?

Mỗi khóa Redis có thể ở một trong ba trạng thái quan trọng:

1. **Không tồn tại:** khóa chưa được tạo, đã bị xóa, đã hết hạn hoặc bị loại bỏ bởi cơ chế quản lý bộ nhớ.
2. **Tồn tại vô thời hạn theo cấu hình hiện tại:** khóa có giá trị, nhưng không được gắn thời điểm hết hạn.
3. **Tồn tại và có thời hạn:** Redis lưu thời điểm hết hạn cho khóa; thời gian còn lại giảm dần theo thời gian thực.

TTL trong ngữ cảnh này là **thời gian còn lại cho đến lúc khóa hết hạn**, không phải tuổi đời của khóa và cũng không phải khoảng thời gian được cấu hình ban đầu. Ví dụ, nếu một khóa được tạo với hạn dùng 60 giây và đã trôi qua khoảng 18 giây, thời gian còn lại xấp xỉ 42 giây.

Thời hạn Redis áp dụng ở **cấp khóa**. Một Hash có nhiều field vẫn có một TTL cấp khóa chung khi kiểm tra bằng `TTL hash:key`; một Stream hay Sorted Set cũng tương tự. Một số phiên bản Redis mới có lệnh quản lý hạn dùng riêng cho field của Hash, nhưng `TTL` và `PTTL` không dùng để truy vấn thời hạn của từng field.

## 3. Cú pháp và sự khác nhau giữa TTL với PTTL

```redis
TTL key
PTTL key
```

Cả hai lệnh đều không yêu cầu biết kiểu dữ liệu của khóa. Chúng trả về **số nguyên có dấu**, theo đơn vị tương ứng:

| Lệnh | Đơn vị khi thời hạn còn lại không âm | Ví dụ |
| --- | --- | --- |
| `TTL user:session:123` | Giây | `42` nghĩa là còn khoảng 42 giây |
| `PTTL user:session:123` | Mili giây (ms) | `42135` nghĩa là còn khoảng 42,135 giây |

Một giây bằng 1.000 mili giây. `PTTL` thích hợp khi cần phân biệt những khoảng ngắn dưới một giây, kiểm tra timeout với độ phân giải ms hoặc quan sát thời gian còn lại của khóa TTL ngắn. `TTL` thường đủ cho cache và phiên có thời hạn hàng chục giây, phút hoặc giờ.

Cả hai lệnh có độ phức tạp thời gian `O(1)` cho việc truy vấn một khóa. **Chúng chỉ đọc thời hạn; không tự gia hạn hay làm mới TTL.**

### 3.1. Bảng ý nghĩa các giá trị trả về

| Giá trị trả về | `TTL` | `PTTL` | Ý nghĩa cần hiểu |
| --- | --- | --- | --- |
| `-2` | Khóa không tồn tại | Khóa không tồn tại | Có thể chưa tạo, đã xóa, đã hết hạn hoặc bị eviction |
| `-1` | Khóa tồn tại nhưng không có thời hạn hết hạn | Tương tự | Khóa đang được giữ cho đến khi có tác động xóa, thay đổi hoặc cơ chế khác |
| `0` | Còn **dưới một giây** theo đơn vị làm tròn xuống | Còn **dưới một mili giây** theo đơn vị làm tròn xuống | Khóa có thể vẫn tồn tại tại thời điểm lệnh trả về |
| Số nguyên dương | Số giây còn lại | Số mili giây còn lại | Khóa có thời hạn và chưa hết hạn tại thời điểm đo |

Hai giá trị âm `-2` và `-1` là **mã trạng thái**, không phải thời gian âm. Không nên lấy chúng làm số giây để tính thời điểm hết hạn.

Lưu ý: bảng trên mô tả ngữ nghĩa Redis hiện đại (từ Redis 2.8). Các phiên bản rất cũ từng có cách trả giá trị khác cho khóa không tồn tại; khi xây dựng hệ thống mới, nên kiểm tra phiên bản Redis thực tế thay vì áp dụng giả định từ tài liệu cũ.

### 3.2. `TTL = 0` có nghĩa là đã hết hạn chưa?

**Chưa chắc.** Ví dụ một khóa còn 850 ms:

- `PTTL key` có thể trả khoảng `850`.
- `TTL key` trả `0`, do thời gian còn lại tính theo giây chưa đủ một giây trọn vẹn.
- Nếu khóa hết hạn trước lần truy vấn tiếp theo, cả `TTL` và `PTTL` có thể trả `-2`.

Vì vậy, kiểm tra `TTL > 0` **không tương đương** với kiểm tra khóa còn tồn tại. Khóa có thời hạn gần hết vẫn có thể cho `TTL = 0`. Nếu cần phân biệt trạng thái chính xác trong miền mili giây, dùng `PTTL`; nếu cần kiểm tra tồn tại, dùng thao tác phù hợp như `EXISTS` hoặc đọc giá trị và xử lý kết quả.

## 4. Thực hành trong redis-cli: từ không tồn tại đến hết hạn

Các lệnh dưới đây minh họa vòng đời một khóa riêng cho việc học. Giả sử chưa có dữ liệu quan trọng mang tên `demo:ttl:session`; các con số đếm ngược được ghi là **ví dụ**, không phải đầu ra cố định.

### 4.1. Khóa chưa tồn tại

```redis
DEL demo:ttl:session
TTL demo:ttl:session
PTTL demo:ttl:session
```

Kết quả của `TTL` và `PTTL` đều là `-2`. Lệnh `DEL` có thể trả `0` nếu khóa vốn không tồn tại; đó là **kết quả của DEL**, không phải mã TTL.

### 4.2. Khóa tồn tại nhưng chưa có thời hạn

```redis
SET demo:ttl:session "user-42"
TTL demo:ttl:session
PTTL demo:ttl:session
```

Lệnh `SET` ở đây không khai báo hết hạn, nên cả hai lệnh truy vấn trả `-1`. Khóa không tự động hết hạn chỉ vì ứng dụng coi đây là một phiên; cần gắn thời hạn bằng lệnh thích hợp.

### 4.3. Gắn thời hạn 60 giây

```redis
EXPIRE demo:ttl:session 60
TTL demo:ttl:session
PTTL demo:ttl:session
```

`EXPIRE` trả `1` khi gắn thời hạn thành công cho khóa hiện có. Ngay sau đó, `TTL` có thể trả `60` hoặc `59` tùy thời gian trôi qua; `PTTL` có thể trả một số dương không vượt quá khoảng `60000`. Các lần gọi sau tiếp tục giảm dần.

Ví dụ kết quả tại một thời điểm:

```text
TTL demo:ttl:session
(integer) 42

PTTL demo:ttl:session
(integer) 41820
```

Sự khác biệt là bình thường: hai lệnh chạy tại **hai thời điểm khác nhau**, và `TTL` trả đơn vị giây, trong khi `PTTL` trả đơn vị mili giây.

### 4.4. Xóa thời hạn nhưng giữ lại giá trị

```redis
PERSIST demo:ttl:session
TTL demo:ttl:session
GET demo:ttl:session
```

Nếu khóa còn tồn tại và có hạn dùng, `PERSIST` trả `1`, `TTL` sau đó trả `-1`, còn `GET` vẫn đọc được `"user-42"`. `PERSIST` trả `0` khi khóa không tồn tại hoặc vốn không có thời hạn để xóa.

### 4.5. Tạo khóa với TTL ngay từ đầu

```redis
SET demo:ttl:session "user-42" EX 10
PTTL demo:ttl:session
```

Khóa được ghi và gắn hạn 10 giây trong cùng một lệnh. Sau khi đủ 10 giây trôi qua, các lần đọc như `GET` sẽ không còn lấy được giá trị và `TTL` / `PTTL` trả `-2` (nếu khóa không được ghi lại trong thời gian đó).

Không cần gọi `SET` trước rồi `EXPIRE` sau nếu có thể sử dụng `SET ... EX` hoặc `SET ... PX`: dạng một lệnh không có cửa sổ mà khóa đã được tạo nhưng chưa kịp gắn TTL.

## 5. Các lệnh thiết lập, thay đổi và loại bỏ TTL

| Lệnh | Tác dụng | Đơn vị / ghi chú |
| --- | --- | --- |
| `EXPIRE key seconds` | Gắn thời hạn tương đối cho khóa hiện có | Giây |
| `PEXPIRE key milliseconds` | Gắn thời hạn tương đối | Mili giây |
| `EXPIREAT key unix_seconds` | Gắn thời điểm hết hạn tuyệt đối | Unix timestamp, giây |
| `PEXPIREAT key unix_milliseconds` | Gắn thời điểm hết hạn tuyệt đối | Unix timestamp, mili giây |
| `SET key value EX seconds` | Ghi String và gắn thời hạn trong cùng lệnh | Giây |
| `SET key value PX milliseconds` | Ghi String và gắn thời hạn trong cùng lệnh | Mili giây |
| `SET key value KEEPTTL` | Ghi lại String và giữ thời hạn hiện tại nếu có | Không đặt lại đồng hồ đếm |
| `PERSIST key` | Gỡ thời hạn, giữ nguyên giá trị khóa | `TTL` sau đó thường là `-1` |
| `TTL key` / `PTTL key` | Chỉ truy vấn thời gian còn lại | Không gia hạn thời hạn |

Redis cũng hỗ trợ các lựa chọn đặt thời điểm tuyệt đối và điều kiện cho một số lệnh ở các phiên bản phù hợp; khi triển khai cần kiểm tra cú pháp và phiên bản máy chủ.

### 5.1. Phân biệt các giá trị trả về của lệnh thiết lập với lệnh truy vấn

Đừng nhầm `EXPIRE` với `TTL`:

```redis
SET demo:counter 7
EXPIRE demo:counter 30
TTL demo:counter
PERSIST demo:counter
TTL demo:counter
```

- `EXPIRE` thường trả `1` khi đã đặt hạn, `0` nếu khóa không tồn tại hoặc điều kiện đặt hạn không thỏa.
- `TTL` sau `EXPIRE` trả **thời gian còn lại**, ví dụ `29`, chứ không phải mã thành công `1`.
- `PERSIST` trả `1` nếu thực sự loại bỏ được thời hạn; `TTL` sau đó trả `-1`.

Một lệnh `EXPIRE key 0` hoặc thời hạn tương đối âm có hiệu lực làm khóa hết hạn ngay (bị xóa), nếu khóa đó tồn tại. Khi ấy `TTL key` trở thành `-2`, **không phải `0`**. Điều này khác với trường hợp `TTL` tự trả `0` vì khóa còn chưa đến một giây.

### 5.2. Ghi đè giá trị có thể làm mất TTL

Đây là lỗi rất thường gặp trong hệ thống cache hoặc lưu session:

```redis
SET demo:token abc EX 300
TTL demo:token
SET demo:token xyz
TTL demo:token
```

Lệnh `SET demo:token xyz` thông thường **xóa thời hạn đang gắn với khóa**; vì vậy `TTL` cuối trả `-1`. Token trước đó dự kiến hết hạn sau 5 phút giờ đã trở thành khóa không có TTL.

Nếu ý định là **giữ nguyên thời điểm hết hạn cũ**, dùng:

```redis
SET demo:token abc EX 300
SET demo:token xyz KEEPTTL
PTTL demo:token
```

Trong trường hợp này, giá trị đổi thành `xyz` nhưng đồng hồ hết hạn tiếp tục chạy. Ngược lại, nếu muốn **gia hạn** 300 giây tính từ lần cập nhật, dùng `SET demo:token xyz EX 300`.

Các thao tác sửa giá trị *tại chỗ* như `INCR` hoặc `HSET` thường giữ TTL của khóa hiện có. Những thao tác thay thế toàn bộ giá trị bằng `SET` thông thường lại xóa TTL, trừ khi cung cấp lựa chọn thích hợp. Không nên suy ra hành vi TTL chỉ từ việc tên lệnh là “ghi”.

## 6. Cách diễn giải kết quả trong chương trình

Trong code, nên xử lý từng trạng thái bằng điều kiện tường minh, thay vì coi mọi giá trị `<= 0` là “khóa đã chết”.

### 6.1. Bảng quyết định

| `PTTL key` | Phân loại trong ứng dụng | Cách xử lý thường gặp |
| --- | --- | --- |
| `-2` | `MISSING` | Cache miss, dữ liệu đã hết hạn hoặc chưa từng được lưu |
| `-1` | `NO_EXPIRATION` | Giữ lại, cảnh báo hoặc gắn TTL tùy chính sách nghiệp vụ |
| `0` | `EXPIRING_IMMINENTLY` | Khóa đang ở ngưỡng cực ngắn; không đồng nhất với missing |
| `> 0` | `EXPIRING` | Có thời hạn; có thể tính thời gian còn lại bằng ms |

Với `TTL`, logic phân loại tương tự, nhưng `0` có thể đại diện cho phần còn lại từ 1 đến 999 ms; `PTTL` thích hợp hơn nếu chương trình ra quyết định trong khoảng dưới một giây.

### 6.2. Ví dụ Java với Redis client

Giả sử ứng dụng đã có một connection Lettuce và sử dụng API đồng bộ:

```java
import io.lettuce.core.api.sync.RedisCommands;

public final class TtlInspector {
    public static String describe(
            RedisCommands<String, String> redis,
            String key) {
        Long remainingMs = redis.pttl(key);

        if (remainingMs == -2L) {
            return "MISSING";
        }
        if (remainingMs == -1L) {
            return "NO_EXPIRATION";
        }
        if (remainingMs == 0L) {
            return "EXPIRING_IMMINENTLY";
        }
        if (remainingMs > 0L) {
            return "EXPIRING: " + remainingMs + " ms";
        }
        throw new IllegalStateException("Unexpected PTTL: " + remainingMs);
    }
}
```

Ở đây `pttl` trả `Long`; connection và cấu hình client được tạo ở phần khác của ứng dụng. Đoạn mã minh họa cách **phân nhánh theo kết quả**, không phải phương án kiểm soát vòng đời session hoàn chỉnh. Khi chuyển giữa client hoặc framework khác, cần kiểm tra cách API đó biểu diễn giá trị đặc biệt: có thư viện bọc TTL thành `Duration` hoặc kiểu kết quả khác.

Đặc biệt không dùng:

```java
// Sai: -1 (không có TTL) và 0 (còn dưới 1 giây) bị coi như mất khóa.
boolean missing = redis.ttl(key) <= 0;
```

Nếu mục tiêu đúng là kiểm tra khóa tồn tại, không dùng điều kiện trên. Và nếu logic cần **đọc rồi thay đổi** dữ liệu dựa trên TTL, hai lời gọi rời rạc có thể gặp race condition.

## 7. TTL thay đổi theo thời gian: độ chính xác và race condition

### 7.1. TTL là ảnh chụp tại thời điểm lệnh chạy

Ví dụ:

```text
t = 0 ms:    SET k v PX 1500
t = 100 ms:  PTTL k  -> khoảng 1400
t = 100 ms:  TTL  k  -> 1
t = 700 ms:  TTL  k  -> 0
t = 1500 ms: GET  k  -> nil (nếu chưa được gia hạn/ghi lại)
              PTTL k  -> -2
```

Các giá trị trên mang tính minh họa. Độ trễ mạng, lịch chạy và thứ tự lệnh thực tế khiến kết quả không ổn định ở đúng từng mili giây. Ngay cả hai lệnh `TTL` và `PTTL` gửi liên tiếp cũng có thể thấy các trạng thái khác nhau vì khóa vừa hết hạn giữa hai lần gọi.

Do vậy, khi viết kiểm thử:

- Tránh yêu cầu `TTL key == 60` ngay sau `EXPIRE key 60`; có thể đã trôi qua một phần giây.
- Nếu cần kiểm tra khoảng, xác nhận `0 <= PTTL key <= 60000` khi chắc chắn thời hạn chưa kết thúc.
- Trong kiểm thử có chờ thật, dành biên sai số phù hợp và kiểm tra cuối cùng rằng dữ liệu đã hết hạn bằng `PTTL == -2` hoặc `GET == nil`.
- Nếu hệ thống thay đổi đồng hồ, chịu failover hoặc chạy trên máy khác, tránh kết luận sai chỉ từ một phép đo TTL.

### 7.2. Đọc TTL rồi thao tác tiếp không phải một phép nguyên tử

Giả sử chương trình:

```text
1. PTTL session:42  -> 200
2. Xử lý nghiệp vụ trong 500 ms
3. GET session:42   -> nil
```

Đây là hành vi bình thường: tại bước 1 khóa còn 200 ms, nhưng trước bước 3 nó đã hết hạn. `PTTL > 0` không “đặt giữ” khóa cho những lệnh phía sau.

Nếu cần đọc giá trị và điều chỉnh hạn dùng trong **cùng một thao tác**, Redis cung cấp `GETEX` cho String:

```redis
GETEX session:42 EX 1800
```

Lệnh trên trả giá trị String hiện tại và đặt lại hạn dùng 1.800 giây nếu khóa tồn tại. Đây là mô hình **sliding expiration**: mỗi lần truy cập được chọn có thể làm mới hạn. Chỉ nên dùng khi nghiệp vụ thực sự muốn gia hạn trên lượt truy cập; `GET` thường và `TTL` / `PTTL` không có tác dụng này.

Nếu cần kiểm tra giá trị, thời hạn và thay đổi nhiều khóa trong một điều kiện nghiệp vụ, có thể dùng Redis Lua script hoặc transaction phù hợp để gom thao tác, với giới hạn nguyên tử và yêu cầu cùng hash slot trong Redis Cluster. Việc chỉ gọi `PTTL` trước khi ghi không loại bỏ được race condition.

## 8. Hết hạn xảy ra thế nào trong Redis?

Redis sử dụng hai hướng chính để xử lý khóa hết hạn:

- **Hết hạn thụ động (passive / lazy expiration):** khi một lệnh truy cập khóa đã quá hạn, Redis nhận biết và xử lý khóa như không còn tồn tại.
- **Hết hạn chủ động (active expiration):** Redis định kỳ kiểm tra một phần các khóa có thời hạn để dọn khóa đã quá hạn mà không cần chờ truy cập trực tiếp.

Đối với logic ứng dụng, khi thời hạn đã qua và khóa không bị ghi lại, thao tác đọc thông thường sẽ không xem dữ liệu cũ là còn hợp lệ. Tuy nhiên, Redis không bảo đảm rằng mọi byte bộ nhớ dành cho mọi khóa vừa hết hạn đều được giải phóng **ngay tức thì** đúng thời điểm đó. Vì vậy cần phân biệt:

1. **Tính hợp lệ khi truy cập:** khóa đã quá hạn không còn được xem là dữ liệu hợp lệ.
2. **Thời điểm thu hồi bộ nhớ:** có thể phụ thuộc vào quá trình dọn khóa và tải máy chủ.
3. **Thông báo sự kiện hết hạn:** keyspace notification, nếu được bật, không phải bộ hẹn giờ chính xác tuyệt đối hay hàng đợi bảo đảm phát đúng thời điểm.

TTL cũng không có nghĩa “khóa chắc chắn còn đến cuối hạn”: ứng dụng có thể xóa khóa bằng `DEL`, ghi đè hoặc Redis có thể eviction khóa trước hạn tùy chính sách bộ nhớ. Lưu dữ liệu bền vững, replication và failover là các vấn đề riêng; không dùng TTL như bảo đảm lưu giữ dữ liệu tối thiểu.

## 9. Những tình huống thực tế cần chú ý

### 9.1. Cache kết quả truy vấn

```redis
SET cache:product:42 "{\"name\":\"Keyboard\",\"stock\":7}" EX 120
TTL cache:product:42
```

Kết quả `-2` nghĩa là cache miss; ứng dụng có thể lấy từ nguồn dữ liệu gốc và ghi lại. Kết quả `-1` cho thấy khóa cache không có hạn và có thể là lỗi cấu hình nếu mọi bản ghi cache đều phải hết hạn. Giá trị `0` hoặc số dương nghĩa là cache còn hạn tại thời điểm đo; không dùng TTL thay cho việc đọc dữ liệu thật.

### 9.2. Phiên đăng nhập

Nếu session cần hết hạn sau 30 phút **không hoạt động**, chính sách có thể gia hạn khi có hoạt động hợp lệ. Nhưng lệnh `TTL session:key` chỉ quan sát thời hạn, còn `GETEX`, `EXPIRE` hoặc một thao tác nghiệp vụ tương ứng mới điều chỉnh thời hạn. Nếu session phải hết hạn tuyệt đối sau 12 giờ từ lúc đăng nhập, việc gia hạn vô hạn trên mọi request có thể vi phạm chính sách; nên lưu và kiểm tra thêm mốc hết hạn tuyệt đối.

### 9.3. Khóa chống gửi trùng yêu cầu

```redis
SET dedupe:payment:order-123 processed NX EX 86400
PTTL dedupe:payment:order-123
```

`SET ... NX EX` thường được dùng để đặt một dấu vết có hạn trong một thao tác. `PTTL` cho biết dấu vết còn bao lâu, nhưng **không chứng minh** nghiệp vụ thanh toán bên ngoài Redis đã hoàn tất. Khi khóa hết hạn hoặc bị xóa, cùng request có thể xuất hiện lại và được xử lý như mới; các bài toán cần tính đúng dài hạn phải có cơ chế idempotency bền vững phù hợp.

### 9.4. Lỗi do giám sát TTL sai

Một dashboard đếm mọi khóa có `TTL <= 0` là “đã hết hạn” sẽ cộng nhầm:

- `-2`: khóa không tồn tại.
- `-1`: khóa tồn tại nhưng không có TTL.
- `0`: khóa có TTL nhưng còn ít hơn một giây.

Cách đúng là phân loại riêng từng giá trị. Chỉ tổng hợp các giá trị không âm khi tính thời gian còn lại; các mã âm phải được đếm theo nhóm trạng thái.

## 10. Bài tập tự kiểm tra

**Bài 1.** Gọi `TTL order:1` thấy `-1`. Có kết luận khóa không tồn tại được không?  
**Giải đáp:** Không. Khóa tồn tại nhưng chưa được gắn thời điểm hết hạn. `-2` mới là mã “khóa không tồn tại”.

**Bài 2.** `TTL cache:k` trả `0` và ngay sau đó `PTTL cache:k` trả `275`. Hai kết quả có mâu thuẫn không?  
**Giải đáp:** Không. Khóa còn 275 ms; tính bằng số giây nguyên chưa đủ 1 giây, nên `TTL` có thể trả `0`.

**Bài 3.** Chạy `SET t x EX 30`, sau đó `SET t y`. `TTL t` là bao nhiêu nếu không có lệnh khác?  
**Giải đáp:** `-1`, vì `SET` thứ hai thông thường làm mất TTL. Muốn giữ thời hạn cũ thì dùng `SET t y KEEPTTL`.

**Bài 4.** `EXPIRE nonexistent 20` trả `0`. Nếu ngay sau đó gọi `PTTL nonexistent`, giá trị dự kiến?  
**Giải đáp:** `-2` vì khóa vẫn không tồn tại; `0` của `EXPIRE` chỉ là mã không đặt thời hạn thành công.

**Bài 5.** Một ứng dụng muốn mỗi lần đọc session lại gia hạn 15 phút. Chỉ gọi `GET` rồi `TTL` có đủ không?  
**Giải đáp:** Không. Hai lệnh này không gia hạn. Cần lệnh thay đổi thời hạn như `GETEX ... EX 900` cho String hoặc một quy trình phù hợp với kiểu dữ liệu và điều kiện nghiệp vụ.

**Bài 6.** Sau `EXPIRE token 0`, `TTL token` trả `0` hay `-2`?  
**Giải đáp:** `-2` nếu token đã bị xóa bởi lệnh hết hạn ngay. Cần phân biệt **đặt hạn bằng 0** với **TTL trả 0 vì còn dưới một giây**.

## 11. Checklist khi sử dụng TTL và PTTL

- [ ] Đã chọn đúng đơn vị: `TTL` tính bằng giây, `PTTL` tính bằng mili giây.
- [ ] Đã xử lý riêng `-2` (không tồn tại), `-1` (không có thời hạn) và `0` (sắp hết hạn).
- [ ] Không dùng `TTL <= 0` thay cho phép kiểm tra khóa tồn tại.
- [ ] Không kỳ vọng đầu ra chính xác từng giây/mili giây sau một chuỗi lệnh chạy qua mạng.
- [ ] Khi tạo cache hoặc session, đã gắn hạn ngay trong lệnh ghi nếu cần; tránh khoảng trống giữa `SET` và `EXPIRE`.
- [ ] Khi cập nhật khóa, đã quyết định giữ TTL cũ (`KEEPTTL`), đặt lại TTL hay bỏ TTL.
- [ ] Không dựa vào phép đọc TTL trước đó để bảo đảm khóa vẫn tồn tại cho thao tác sau.
- [ ] Đã xác định TTL là thời hạn hợp lệ của dữ liệu; không dùng nó thay thế yêu cầu về lưu bền hoặc cơ chế idempotency nghiệp vụ.

Điểm cốt lõi: **`TTL` và `PTTL` cùng đo thời gian sống còn lại của một khóa Redis, khác nhau ở đơn vị**. Giá trị `-2` biểu thị khóa không tồn tại, `-1` biểu thị khóa có mặt nhưng không có thời hạn, còn `0` hoặc số dương biểu thị khóa có thời hạn tại thời điểm đo. Hiểu rõ các giá trị này giúp tránh lỗi cache, session và kiểm tra hết hạn trong ứng dụng Redis.
