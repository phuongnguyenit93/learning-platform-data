# `GETDEL`, `GETEX` và cập nhật vòng đời khi đọc

## 1. Tại sao có những thao tác đọc đồng thời thay đổi dữ liệu?

Trong Redis, kiểu **String** lưu một giá trị nhị phân gắn với tên khóa; giá trị có thể biểu diễn chuỗi văn bản, JSON do ứng dụng tự tuần tự hóa, mã thông báo hoặc một số nguyên dùng cho bộ đếm. Các lệnh `GET` và `SET` giải quyết nhu cầu đọc và ghi cơ bản. Tuy nhiên, nhiều bài toán cache và trạng thái tạm thời còn cần thay đổi **vòng đời** của khóa ngay tại thời điểm đọc.

Hai tình huống thường gặp:

- Một mã chỉ được sử dụng **một lần**. Ứng dụng muốn đọc giá trị rồi xóa khóa sao cho hai request đồng thời không cùng nhận một giá trị.
- Một session cần hết hạn sau **30 phút không hoạt động**. Mỗi lần truy cập hợp lệ, ứng dụng muốn đọc giá trị và đặt lại thời hạn sống trong cùng một thao tác Redis.

Redis cung cấp hai lệnh dành cho String để xử lý những tình huống đó:

- **`GETDEL key`**: lấy giá trị String hiện tại rồi xóa khóa trong **một lệnh nguyên tử**.
- **`GETEX key [tùy chọn]`**: lấy giá trị String hiện tại và tùy chọn cập nhật hoặc bỏ thời hạn hết hạn của chính khóa ấy trong **một lệnh nguyên tử**.

Cả hai được giới thiệu từ **Redis 6.2.0**. Chúng hữu ích với cache, token, session và các luồng xử lý Java, nhưng cần hiểu rõ rằng “nguyên tử trong Redis” không đồng nghĩa với “xử lý nghiệp vụ thành công chính xác một lần”.

Sau bài học, người học có thể đọc và giải thích cú pháp `GETDEL`, `GETEX`, so sánh với `GET` và chuỗi lệnh `GET`–`DEL`/`EXPIRE`, thiết kế TTL theo yêu cầu nghiệp vụ, nhận biết lỗi và kiểm chứng hành vi bằng `redis-cli` hoặc Java client.

## 2. Ôn lại vòng đời của một khóa String

Một khóa trong Redis có thể **không có thời hạn** hoặc có một mốc hết hạn xác định. Khi đến mốc đó, Redis coi khóa là hết hiệu lực; khóa có thể được loại bỏ lúc truy cập (*passive expiration*) hoặc bởi cơ chế dọn chủ động (*active expiration*). Vì vậy một lệnh đọc sau thời điểm hết hạn sẽ không nhận giá trị cũ, ngay cả khi việc thu hồi bộ nhớ vật lý diễn ra muộn hơn.

Các lệnh nền tảng:

| Lệnh | Tác dụng | Ảnh hưởng đến vòng đời |
| --- | --- | --- |
| `GET key` | Đọc giá trị String hiện tại. | Không tự xóa hoặc gia hạn TTL. |
| `SET key value` | Đặt một giá trị String. | Thông thường loại bỏ TTL cũ khi ghi đè, trừ tùy chọn phù hợp. |
| `SET key value EX 60` | Ghi giá trị và đặt TTL 60 giây. | Khởi tạo thời hạn ngay khi ghi. |
| `EXPIRE key 60` | Đặt lại TTL 60 giây nếu khóa tồn tại. | Thay đổi hạn, không trả giá trị String. |
| `TTL key` / `PTTL key` | Hỏi thời gian sống còn lại. | Đọc TTL, không gia hạn; độ phân giải lần lượt là giây/mili giây. |
| `PERSIST key` | Bỏ hạn hết hạn. | Khóa trở thành không có TTL nếu vẫn tồn tại. |
| `DEL key` | Xóa khóa. | Trả số khóa được xóa, không trả giá trị trước khi xóa. |
| **`GETDEL key`** | Lấy giá trị và xóa khóa. | Kết thúc vòng đời khi lệnh thành công trên khóa String còn hiệu lực. |
| **`GETEX key EX 60`** | Lấy giá trị và đặt lại TTL. | Có thể gia hạn **hoặc rút ngắn** thời gian sống còn lại. |

Kiểm tra TTL:

```redis
SET lab:lifecycle "active" EX 60
TTL lab:lifecycle
PTTL lab:lifecycle
```

Trong một thời gian ngắn sau khi ghi, `TTL` thường trả giá trị gần 60 và `PTTL` gần 60.000. Chú ý hai giá trị đặc biệt:

- **`-1`**: khóa tồn tại nhưng **không có TTL**.
- **`-2`**: khóa **không tồn tại** (có thể chưa tạo, đã bị xóa hoặc đã hết hạn).

Thời hạn đếm giảm theo thời gian thực. Kết quả giữa hai lần kiểm tra không phải phép đo nguyên tử với các lệnh `GETDEL`/`GETEX` được thực hiện trước đó.

## 3. `GETDEL`: đọc một lần và xóa ngay

### Cú pháp và kết quả

```redis
GETDEL key
```

`GETDEL` có một đối số là tên khóa. Nếu khóa đang tồn tại và chứa String, Redis trả về giá trị hiện tại rồi xóa khóa trong cùng một lần thực thi lệnh. Nếu khóa không tồn tại hoặc đã hết hạn, kết quả là `nil` (được một số client Java giải mã thành `null`). Nếu khóa chứa kiểu khác String, chẳng hạn Hash hoặc List, Redis báo lỗi **`WRONGTYPE`** thay vì lấy và xóa dữ liệu kiểu đó.

Ví dụ trong môi trường thử nghiệm:

```redis
SET lab:ticket:001 "admit-001" EX 120
TTL lab:ticket:001
GETDEL lab:ticket:001
GET lab:ticket:001
TTL lab:ticket:001
GETDEL lab:ticket:001
```

Kết quả tiêu biểu:

```text
SET                  -> OK
TTL                  -> số giây còn lại, gần 120
GETDEL đầu tiên       -> "admit-001"
GET sau đó            -> (nil)
TTL sau đó            -> -2
GETDEL lần thứ hai    -> (nil)
```

Nếu bản ghi đã hết TTL trước khi thực thi `GETDEL`, lệnh trả `nil` và không cấp lại giá trị hết hạn. Nếu lệnh `GETDEL` được thực thi thành công, TTL cũng biến mất vì **cả khóa đã bị xóa**.

### Vì sao không thay bằng `GET` rồi `DEL`?

Xét hai request A và B cùng dùng khóa `ticket:001`. Khi ứng dụng ghép hai lệnh riêng:

```text
Thời gian     Request A                 Request B
---------------------------------------------------------
t1            GET ticket:001 -> "T"
t2                                      GET ticket:001 -> "T"
t3            DEL ticket:001 -> 1
t4                                      DEL ticket:001 -> 0
```

Cả A và B đều đã nhận giá trị `"T"`; việc `DEL` của B trả `0` không thể thu hồi giá trị đã lộ ở bước `GET`. Nếu cả hai request đã xử lý nghiệp vụ trước khi kiểm tra kết quả `DEL`, mã một lần có thể bị dùng hai lần.

Với một khóa String và `GETDEL`, Redis thực thi mỗi lệnh thành một thao tác đơn lẻ:

```text
Thời gian     Request A                 Request B
---------------------------------------------------------
t1            GETDEL ticket:001 -> "T"
t2                                      GETDEL ticket:001 -> nil
```

Nếu B được xử lý trước A thì B nhận giá trị còn A nhận `nil`; **không có hai `GETDEL` lấy cùng một phiên bản giá trị** khi không có thao tác khác tạo lại khóa ở giữa. Lệnh này có thể xem như *claim* một giá trị một lần trong phạm vi thao tác trên Redis.

Đây là **tính nguyên tử của lệnh trên một server/primary**, không bảo đảm một request xử lý nghiệp vụ thành công rồi mới xóa khóa. Khi đã nhận kết quả `GETDEL`, mã ứng dụng có thể gặp lỗi trước khi hoàn tất bước tiếp theo.

### Trường hợp nên và không nên dùng

| Trường hợp | Có phù hợp? | Lý do |
| --- | --- | --- |
| Mã truy cập một lần, đã xác định đúng khóa token | Thường phù hợp. | Một request lấy được giá trị; request sau không còn giá trị cũ. |
| Đọc một giá trị cấu hình rồi hủy ngay | Có thể phù hợp. | Giá trị chỉ được dùng một lần theo quy tắc ứng dụng. |
| Cache được truy cập nhiều lần | Không phù hợp để thay `GET`. | Lần đọc đầu đã phá cache và tạo miss ở các lần sau. |
| Hàng đợi cần retry, xác nhận xử lý và không mất việc | Thường không phù hợp. | Giá trị bị xóa trước khi công việc bên ngoài xác nhận thành công; cân nhắc Streams/queue có cơ chế ack. |
| Thao tác trên Hash, List, Set | Không phù hợp. | `GETDEL` chỉ xử lý giá trị kiểu String. |

## 4. `GETEX`: đọc và quyết định TTL trong cùng lệnh

### Cú pháp đầy đủ

```redis
GETEX key [EX seconds | PX milliseconds | EXAT unix-time-seconds | PXAT unix-time-milliseconds | PERSIST]
```

Các tùy chọn thay thế nhau, dùng **tối đa một** tùy chọn:

| Cú pháp | Ảnh hưởng đến thời hạn của khóa nếu tồn tại | Bài toán ví dụ |
| --- | --- | --- |
| `GETEX key` | Chỉ trả về giá trị; không thay đổi TTL hiện có. | Đọc theo cú pháp `GETEX` mà không chủ động cập nhật hạn. |
| `GETEX key EX 1800` | Đặt thời hạn 1.800 giây **tính từ lúc chạy lệnh**. | Gia hạn session 30 phút sau thao tác đọc hợp lệ. |
| `GETEX key PX 2500` | Đặt thời hạn 2.500 mili giây tính từ lúc chạy lệnh. | Cache tồn tại thêm 2,5 giây sau khi đọc. |
| `GETEX key EXAT 1893456000` | Đặt hạn tại mốc Unix time tính bằng **giây**. | Hạn kết thúc tuyệt đối của một dữ liệu tạm. |
| `GETEX key PXAT 1893456000000` | Đặt hạn tại mốc Unix time tính bằng **mili giây**. | Thời điểm hết hạn tuyệt đối với độ phân giải cao hơn. |
| `GETEX key PERSIST` | Bỏ TTL hiện có; khóa trở thành không có thời hạn. | Chuyển dữ liệu tạm sang dữ liệu được giữ tới khi xóa chủ động. |

Hai giá trị epoch trong bảng chỉ minh họa một thời điểm tương lai, không phải khuyến nghị thời hạn cho môi trường production. Với `EX`/`PX`, thời lượng phải là số nguyên dương hợp lệ. Với `EXAT`/`PXAT`, nếu mốc được đặt đã qua, khóa có thể hết hạn ngay sau thao tác; tuyệt đối không dùng thời điểm quá khứ làm ví dụ gia hạn thực tế.

`GETEX` trả cùng dạng dữ liệu giá trị String như `GET`. Khi khóa không tồn tại hoặc đã hết hạn, kết quả là `nil`; không có khóa mới được tạo chỉ bằng `GETEX`. Với khóa mang kiểu dữ liệu khác String, Redis trả **`WRONGTYPE`**.

### Ví dụ: sliding TTL cho session

```redis
SET lab:session:42 "user=42" EX 30
TTL lab:session:42
GETEX lab:session:42 EX 120
TTL lab:session:42
```

Giả sử `GETEX` được thực hiện khi session còn hiệu lực:

- Nó trả về `"user=42"`.
- TTL được cập nhật thành gần **120 giây kể từ thời điểm đọc**, chứ không cộng thêm 120 giây vào hạn cũ.
- Nếu TTL cũ còn 300 giây, `GETEX ... EX 120` lại **rút ngắn** hạn xuống 120 giây. Vì vậy “cập nhật TTL khi đọc” không phải lúc nào cũng là “gia hạn”.

Ví dụ đọc rồi làm khóa trở nên vĩnh viễn:

```redis
SET lab:profile:42 "draft" EX 60
GETEX lab:profile:42 PERSIST
TTL lab:profile:42
```

Khi khóa còn tồn tại, `GETEX ... PERSIST` trả `"draft"`, sau đó `TTL` trả `-1`. Đây là thay đổi lớn về vòng đời: khóa không còn tự hết hạn nữa, nên cần xác định rõ cơ chế dọn dữ liệu.

Nếu chỉ cần đọc mà giữ nguyên TTL, thông thường dùng `GET` đơn giản hơn. Mặc dù `GETEX key` không có tùy chọn không chủ ý thay đổi thời hạn, **`GETEX` được Redis phân loại là lệnh ghi** do nó có khả năng sửa metadata TTL; quyền ACL và các kết nối đọc replica phải được xem xét theo phân loại của lệnh.

### `GETEX` so với `GET` rồi `EXPIRE`

Chuỗi lệnh:

```redis
GET session:42
EXPIRE session:42 1800
```

là hai lệnh độc lập. Xen giữa chúng, request khác có thể xóa, thay thế hoặc cập nhật khóa; khi đó `EXPIRE` có thể tác động tới một phiên bản dữ liệu **khác** với phiên bản vừa đọc. Lệnh `GETEX session:42 EX 1800` trả giá trị và thay TTL của chính khóa được đọc **trong cùng một thao tác nguyên tử**, tránh cửa sổ tranh chấp giữa hai lệnh.

```text
GET + EXPIRE:
 A: GET(session) -> giá trị cũ
 B: DEL(session)
 B: SET(session, giá trị mới)
 A: EXPIRE(session, 1800)  <-- vô tình gán hạn cho giá trị mới

GETEX:
 A: GETEX(session, EX 1800) -> đọc và đặt hạn cùng lúc
 B: chỉ được chạy trước hoặc sau toàn bộ lệnh của A
```

`GETEX` không giải quyết tất cả vấn đề tranh chấp: nếu nghiệp vụ cần kiểm tra trạng thái hoặc phiên bản giá trị trước khi gia hạn, vẫn phải thiết kế điều kiện phù hợp, ví dụ Lua script hoặc giao dịch có `WATCH` khi cần kiểm tra và cập nhật dựa trên giá trị cũ. Cũng cần giới hạn quyền gia hạn ở các phiên đăng nhập đã được xác thực hợp lệ.

## 5. Đọc giá trị, sửa TTL và bảo vệ hạn tuyệt đối

### Sliding expiration và absolute expiration

**Sliding expiration**: hạn tự kéo dài sau mỗi hoạt động hợp lệ. Ví dụ, đăng nhập còn hiệu lực trong 30 phút kể từ lần hoạt động gần nhất. Nếu dùng `GETEX ... EX 1800`, mỗi lượt đọc hợp lệ đặt lại đồng hồ 30 phút.

**Absolute expiration**: thời điểm kết thúc cố định, ví dụ một mã không được tồn tại sau 12:00 hôm nay dù được đọc nhiều lần. Nếu dùng `GETEX ... EX 1800` vô điều kiện, ứng dụng có thể gia hạn vượt giới hạn này.

Một thiết kế session có cả hai hạn cần xác định:

```text
Thời điểm hết hạn mới = min(
    thời điểm hiện tại + idle_timeout,
    absolute_deadline
)
```

Sơ đồ:

```text
t0: đăng nhập                       absolute_deadline
|-----------------------------------------------|
        ^          ^                ^
        |          |                |
    hoạt động    hoạt động      vẫn hoạt động
      -> gia hạn idle, nhưng không vượt deadline tuyệt đối
```

Nếu deadline tuyệt đối nằm trong nội dung String, ứng dụng có thể cần tính toán trước và phối hợp một thao tác kiểm tra-cập nhật nguyên tử (Lua script/giao dịch được thiết kế phù hợp) để tránh sự thay đổi đồng thời của giá trị. Nếu deadline được quản lý độc lập và đã được xác thực, `GETEX ... EXAT <deadline>` hoặc `PXAT` giúp đặt chính xác mốc đó, nhưng **chính sách nghiệp vụ** vẫn phải kiểm tra trạng thái phiên.

Khi cache dữ liệu không thay đổi theo lượt đọc, kéo TTL liên tục có thể giữ dữ liệu cũ lâu hơn yêu cầu. Hãy phân biệt TTL dựa trên *thời điểm ghi/cập nhật* với TTL dựa trên *thời điểm truy cập cuối*.

### Trường hợp không tồn tại và hết hạn đúng lúc đọc

Thử:

```redis
SET lab:brief "hello" PX 1500
```

Sau hơn 1,5 giây thực tế:

```redis
GETEX lab:brief EX 60
TTL lab:brief
```

Kết quả dự kiến là `nil` và `-2`: `GETEX` không thể “hồi sinh” một giá trị đã hết hạn chỉ bằng yêu cầu đặt TTL mới. Muốn có giá trị mới, ứng dụng phải tạo/ghi khóa với lệnh thích hợp.

## 6. Bảng lựa chọn nhanh

| Yêu cầu | Lệnh phù hợp | Vì sao |
| --- | --- | --- |
| Chỉ đọc giá trị, giữ TTL | `GET key` | Không thay đổi dữ liệu hay metadata hạn. |
| Đọc giá trị đúng một lần và loại bỏ khóa | `GETDEL key` | Giá trị và thao tác xóa nằm trong một lệnh. |
| Đọc và đặt lại thời gian sống tương đối | `GETEX key EX seconds` / `PX milliseconds` | Đọc và thay TTL nguyên tử. |
| Đọc và ấn định deadline tuyệt đối | `GETEX key EXAT epoch` / `PXAT epochMs` | Thời hạn tính theo Unix timestamp. |
| Đọc rồi bỏ TTL cũ | `GETEX key PERSIST` | Giá trị vẫn giữ, khóa trở thành không có hạn. |
| Chỉ cần thay TTL mà không trả giá trị | `EXPIRE`, `PEXPIRE`, `EXPIREAT`, `PEXPIREAT` | Không cần trả dữ liệu String về client. |
| Ghi đè String và đặt TTL trong cùng lệnh | `SET key value EX seconds` / `PX milliseconds` | Tránh khoảng trống giữa tạo giá trị và đặt TTL. |
| Thay String, đồng thời muốn nhận giá trị cũ | `SET key value GET` | Đây là thao tác **ghi giá trị mới**, khác `GETEX` và `GETDEL`. |

Chú ý `GETDEL`/`GETEX` **chỉ dùng cho kiểu String**, dù khóa String đó có thể chứa số và thường được sử dụng cùng các lệnh bộ đếm `INCR`/`DECR`. Khi cập nhật số bằng `INCR` trên khóa đang có TTL, Redis thường giữ TTL hiện tại; nếu dùng `GETEX` để đọc giá trị bộ đếm và đặt lại TTL, cần chắc chắn hành vi gia hạn là đúng với bài toán đếm.

## 7. Ví dụ với bộ đếm và giới hạn thời gian

Giả sử ứng dụng đếm số lượt gọi API theo một cửa sổ thời gian 60 giây. Một thiết kế đơn giản:

```redis
SET lab:rate:api:42 0 EX 60 NX
INCR lab:rate:api:42
TTL lab:rate:api:42
```

`SET ... NX` chỉ khởi tạo khi khóa chưa tồn tại. `INCR` tăng giá trị và thường giữ TTL đang có. Lưu ý đây là **minh họa**: hai lệnh khởi tạo và tăng không tạo thành một nghiệp vụ nguyên tử, và hệ thống production cần thiết kế cơ chế rate limit đúng với tính đồng thời, lỗi giữa các lệnh và chính sách cửa sổ.

Nếu dùng:

```redis
GETEX lab:rate:api:42 EX 60
```

thì mỗi lần đọc lại khởi động thời hạn 60 giây. Điều đó biến bộ đếm từ cửa sổ cố định tính từ lúc khởi tạo thành một kiểu timeout tính từ lần đọc gần nhất. Nếu chủ đích là **đếm lượt gọi trong một cửa sổ cố định**, đây là thay đổi không mong muốn. Còn với session có cơ chế không hoạt động thì gia hạn khi đọc có thể là hành vi chủ đích.

Không dùng `GETDEL` để “xem” bộ đếm đang chạy: nó **xóa bộ đếm**, khiến lần tăng tiếp theo có thể bắt đầu một giá trị mới và phá logic giới hạn.

## 8. Ví dụ Java với Lettuce

Trong ứng dụng Java kết nối Redis standalone, thư viện Lettuce có API đồng bộ cho `GETDEL` và `GETEX` ở các phiên bản hỗ trợ Redis 6.2. Ví dụ sau chỉ dành cho Redis thử nghiệm; dự án thực tế cần cấu hình xác thực, TLS và quản lý kết nối phù hợp.

```java
import io.lettuce.core.GetExArgs;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class ReadLifecycleExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            var redis = conn.sync();

            // Dùng một token thử nghiệm, không phải mã xác thực thật.
            redis.setex("lab:once:42", 120, "sample-secret");
            String first = redis.getdel("lab:once:42");
            String second = redis.getdel("lab:once:42");
            System.out.println("first=" + first + ", second=" + second);

            // Đọc session rồi cập nhật TTL về 1800 giây.
            redis.setex("lab:session:42", 60, "user=42");
            String session = redis.getex(
                    "lab:session:42",
                    GetExArgs.Builder.ex(1800)
            );
            Long remainingSeconds = redis.ttl("lab:session:42");
            System.out.println("session=" + session
                    + ", ttl=" + remainingSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

Kết quả điển hình: lần đầu `getdel` trả `"sample-secret"`, lần hai trả `null`; `getex` trả `"user=42"` và `ttl` sau đó xấp xỉ 1.800 giây. Giá trị `null` phải được xử lý rõ trong mã ứng dụng: có thể token chưa tồn tại, đã hết hạn, hoặc đã bị request khác dùng trước.

**Cẩn trọng về lỗi mạng và retry:** nếu `GETDEL` đã được Redis thực thi nhưng phản hồi mất trên đường truyền, client có thể tưởng thao tác thất bại; retry cùng lệnh sẽ trả `nil` dù request đầu đã lấy và xóa giá trị. Nếu ứng dụng có nghiệp vụ quan trọng, cần thiết kế cơ chế kiểm soát trạng thái và idempotency ở tầng phù hợp, không coi một lần retry là an toàn tuyệt đối. Với `GETEX`, retry có thể làm dịch mốc TTL về muộn hơn dự kiến vì mỗi lệnh thành công đặt lại hạn tương đối.

### Dùng với Redis Cluster

Cả `GETDEL` và `GETEX` thao tác trên **một khóa**, vì vậy client Cluster có thể định tuyến tới primary quản lý hash slot của khóa đó. Cần dùng client có hỗ trợ Redis Cluster và máy chủ hỗ trợ hai lệnh. Chúng không tạo vấn đề `CROSSSLOT` do nhiều khóa như `MGET`, nhưng không được hiểu rằng một lệnh đơn sẽ tạo nguyên tử cho các thao tác thêm ở database khác hoặc dịch vụ bên ngoài.

Kết nối chỉ đọc tới replica hoặc tài khoản ACL chỉ cấp `@read` có thể bị từ chối khi gọi `GETDEL`/`GETEX` vì chúng được phân loại là thao tác ghi, mặc dù kết quả trả về trông giống `GET`. Hãy định tuyến đúng primary và dùng quyền tối thiểu cần thiết.

## 9. Tính nguyên tử, tính bền vững và quyền truy cập

### Nguyên tử không có nghĩa chính xác một lần cho toàn bộ nghiệp vụ

Redis xử lý từng lệnh `GETDEL` hoặc `GETEX` như một đơn vị trên server. Tuy nhiên, quy trình nghiệp vụ có thể gồm nhiều bước:

```text
GETDEL token:key   -> nhận token và xóa khỏi Redis
       |
       +--> kiểm tra điều kiện kinh doanh
       |
       +--> ghi dữ liệu vào cơ sở dữ liệu chính
       |
       +--> gửi thông báo
```

Nếu tiến trình ứng dụng hỏng giữa các bước, Redis đã xóa token nhưng cơ sở dữ liệu chính có thể chưa ghi. Replication, AOF và cấu hình lưu bền còn ảnh hưởng khả năng giữ thao tác sau sự cố máy chủ/failover. Với tác vụ cần xác nhận xử lý, retry hoặc đối soát, nên sử dụng mô hình có trạng thái xử lý và acknowledgement, chẳng hạn Redis Streams hoặc hàng đợi đáng tin cậy, thay vì xem `GETDEL` là hàng đợi giao việc.

### Bảo mật với token một lần

Với token nhạy cảm, không đưa giá trị thô vào log và cần cân nhắc dùng tên khóa dẫn xuất từ bản băm token thay vì nhúng bí mật trực tiếp vào key. Việc `GETDEL` hủy giá trị ngay không thay thế xác thực, chống đoán mã, chống thử lại quá nhanh, TLS hay giới hạn truy cập. Đặc biệt, nếu tra cứu khóa dựa trên tài khoản rồi xóa **trước khi** biết người dùng nhập mã đúng, kẻ tấn công có thể làm tiêu hao mã hợp lệ. Phải thiết kế thứ tự xác minh và tiêu thụ mã một cách an toàn.

### ACL và khả năng tương thích phiên bản

Chạy các lệnh kiểm tra trên môi trường có quyền thích hợp:

```redis
INFO server
COMMAND INFO GETDEL GETEX
```

`COMMAND INFO` giúp xác định tên lệnh có được máy chủ đăng ký hay không (nếu tài khoản được phép gọi lệnh kiểm tra). Với máy chủ trước Redis 6.2, hai lệnh có thể không tồn tại. Một số Redis tương thích hoặc dịch vụ được quản lý có thể có tập lệnh khác; phải kiểm tra server đang chạy, không chỉ dựa vào phiên bản thư viện Java.

Nếu không thể nâng cấp, một Lua script được thiết kế và kiểm thử phù hợp có thể thực hiện kiểm tra và xóa nguyên tử thay cho `GETDEL`; không nên ghép `GET` + `DEL` ở client rồi coi đó là tương đương. Ví dụ minh họa ý tưởng trên một khóa String:

```lua
local value = redis.call('GET', KEYS[1])
if value then
    redis.call('DEL', KEYS[1])
end
return value
```

Script cần được gửi bằng cơ chế `EVAL`/`EVALSHA`, truyền tên khóa qua `KEYS[1]` theo hợp đồng Redis; mẫu trên không thay thế kiểm thử, ACL và các ràng buộc của môi trường. Nếu máy chủ hỗ trợ `GETDEL`, dùng lệnh gốc giúp giảm mã phải duy trì.

## 10. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `GETDEL` trả `nil` ngay lần đầu. | Khóa chưa từng tạo, đã hết TTL, bị xóa hoặc bị request khác tiêu thụ trước. | Kiểm tra đường tạo khóa, TTL, concurrency và log nghiệp vụ an toàn. |
| `GETDEL` trả `WRONGTYPE`. | Khóa không mang kiểu String. | `TYPE key`, điều chỉnh cách lưu; không dùng `GETDEL` với Hash/List. |
| `GETEX` làm session sống quá lâu. | Mọi lượt đọc đều kéo TTL, thiếu hạn tuyệt đối. | Chỉ gia hạn khi hoạt động hợp lệ; áp dụng absolute deadline khi cần. |
| `GETEX ... EX 30` làm TTL giảm từ 120 về 30. | Thời lượng mới thay thế TTL còn lại chứ không cộng thêm. | Xác định chính sách trước khi gọi. |
| `GETEX ... PERSIST` khiến khóa không tự biến mất. | Đã chủ động bỏ TTL. | Chỉ dùng khi muốn giữ khóa, kiểm tra kết quả `TTL = -1`. |
| `GETEX` trả `nil` sau khi khóa hết hạn. | TTL đã qua, không có giá trị để gia hạn. | Ghi/tạo lại dữ liệu khi nghiệp vụ cho phép. |
| Redis báo lệnh không tồn tại. | Phiên bản máy chủ quá cũ hoặc dịch vụ không hỗ trợ. | Dùng `INFO server`, `COMMAND INFO`; cân nhắc nâng cấp hoặc giải pháp nguyên tử phù hợp. |
| `NOPERM` hoặc lỗi trên replica. | Thiếu quyền ghi lệnh hoặc chọn endpoint chỉ đọc. | Cấp quyền tối thiểu cho thao tác cần thiết, định tuyến primary. |
| Sau timeout, retry `GETDEL` trả `nil`. | Lệnh trước đã thực thi nhưng phản hồi bị mất. | Thiết kế trạng thái/idempotency, không coi kết quả retry là bằng chứng chưa xử lý. |
| Sau retry `GETEX EX 60`, TTL dài hơn kỳ vọng. | Mỗi lần thực thi thành công đặt lại hạn tính từ thời điểm đó. | Tránh retry không kiểm soát; dùng deadline tuyệt đối khi yêu cầu. |

## 11. Bài thực hành từng bước

Các ví dụ chỉ thực hiện trên Redis thử nghiệm và prefix `lab:`, tránh ảnh hưởng khóa của hệ thống đang chạy.

### Bài A — Một lần đọc một lần mất

```redis
SET lab:redeem:7 "coupon-7" EX 120
GETDEL lab:redeem:7
GETDEL lab:redeem:7
EXISTS lab:redeem:7
```

**Giải thích:** lệnh `GETDEL` đầu trả gì? Vì sao lần hai trả `nil`? Nếu hai client cùng chạy, điều gì quyết định client nào nhận được giá trị?

### Bài B — Gia hạn và rút ngắn TTL

```redis
SET lab:sliding:1 "active" EX 300
TTL lab:sliding:1
GETEX lab:sliding:1 EX 60
TTL lab:sliding:1
GETEX lab:sliding:1 EX 600
TTL lab:sliding:1
```

**Giải thích:** vì sao TTL giảm từ gần 300 về gần 60, sau đó tăng về gần 600? Có phải `GETEX` cộng thêm thời lượng mới vào thời lượng còn lại không?

### Bài C — Bỏ hạn và thử kiểu dữ liệu

```redis
SET lab:draft:1 "draft" EX 90
GETEX lab:draft:1 PERSIST
TTL lab:draft:1
HSET lab:hash:1 field value
GETDEL lab:hash:1
GETEX lab:hash:1 EX 30
```

**Giải thích:** vì sao `TTL lab:draft:1` là `-1`? Vì sao hai lệnh cuối không thể đọc dữ liệu Hash? Lỗi kiểu dữ liệu có làm xóa Hash không?

### Bài D — Kiểm tra chính sách gia hạn session

Thiết kế một luồng session có **idle timeout 30 phút** và **absolute timeout 8 giờ**. Xác định thời điểm đọc nào được gọi `GETEX`, điều kiện xác thực trước khi gia hạn và cách đảm bảo không vượt deadline tuyệt đối. Giải thích điều gì xảy ra khi request đến sau khi session đã hết hạn.

## 12. Câu hỏi tự đánh giá

1. `GETDEL` khác `GET` rồi `DEL` ở đặc điểm đồng thời nào?
2. Khi hai request cùng gọi `GETDEL` trên một khóa mà không có lệnh ghi xen vào, có bao nhiêu request nhận được giá trị cũ?
3. `GETEX key` không có tùy chọn khác gì `GETEX key EX 60`?
4. `GETEX key EXAT 1893456000` khác `GETEX key EX 1893456000` như thế nào?
5. Vì sao `GETEX` có thể được xếp vào loại lệnh ghi, dù thao tác trả một giá trị?
6. Khi `GETDEL` đã thực thi nhưng phản hồi bị mất, retry có an toàn cho nghiệp vụ đòi chính xác một lần không?
7. Tại sao dùng `GETEX ... EX 60` cho một bộ đếm cửa sổ cố định có thể làm sai chính sách?
8. Khi nào nên dùng `PERSIST`, và rủi ro gì xảy ra nếu dùng nó cho session hoặc cache?
9. Vì sao `GETDEL` và `GETEX` không dùng trực tiếp được với Hash?
10. Với session có hạn tuyệt đối, có thể áp dụng công thức nào để TTL không vượt deadline?

## 13. Ghi nhớ

**`GETDEL`** lấy giá trị String và xóa khóa ngay trong một lệnh; thích hợp cho dữ liệu chỉ được tiêu thụ một lần. **`GETEX`** lấy giá trị String rồi tùy chọn đặt lại TTL tương đối, TTL tuyệt đối hoặc bỏ TTL; thích hợp cho những tình huống cần thay đổi vòng đời theo lượt truy cập. Cả hai có từ Redis 6.2 và đều là những thao tác có tác động ghi, cần quyền truy cập và endpoint phù hợp.

Khi viết dịch vụ Java dùng Redis, hãy chọn rõ giữa TTL cố định theo lần ghi, TTL làm mới theo hoạt động và deadline tuyệt đối; kiểm soát kết nối đồng thời, xử lý `nil`/`null` và lỗi kiểu dữ liệu, đồng thời thiết kế retry và xác nhận nghiệp vụ riêng. Một lệnh nguyên tử bảo vệ thao tác **trong Redis**, nhưng không tự biến nhiều bước xử lý bên ngoài thành một giao dịch nguyên tử.
