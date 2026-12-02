# Độ phức tạp lệnh và kích thước dữ liệu đầu vào trong Redis

> **Chương:** Kiến trúc xử lý  
> **Phạm vi:** Redis như hệ thống khóa–giá trị với String, Hash, Set, Sorted Set, List và Streams; ảnh hưởng của số lượng phần tử, kích thước giá trị và lượng dữ liệu trả về đến độ trễ.

Redis thường được chọn vì các thao tác đọc/ghi phổ biến có thời gian xử lý rất thấp. Nhưng câu nói “Redis rất nhanh” chỉ đúng khi ta hiểu **lệnh nào được gọi, lệnh phải duyệt bao nhiêu phần tử, mỗi phần tử lớn đến đâu và có bao nhiêu dữ liệu cần truyền về client**. Một lệnh `GET` truy cập một giá trị nhỏ khác rất xa `GET` một chuỗi hàng chục MB; `HGET` một trường cũng khác `HGETALL` một Hash có hàng trăm nghìn trường.

Sau bài này, người học có thể:

- Đọc ký hiệu Big-O trong tài liệu lệnh Redis và xác định chính xác biến đầu vào.
- Ước lượng tác động của **số key**, **số phần tử trong một key**, **số phần tử trả về** và **số byte truyền tải**.
- Phân biệt chi phí xử lý trên Redis với độ trễ quan sát được từ ứng dụng Java.
- Nhận ra các lệnh có thể kéo dài thời gian phục vụ yêu cầu khác và lựa chọn cách truy cập dữ liệu có giới hạn.
- Dùng số liệu thực nghiệm để kiểm tra giả định trước khi đưa cấu trúc dữ liệu vào tải thật.

## 1. Big-O trả lời câu hỏi gì?

Big-O mô tả **tốc độ tăng chi phí** khi kích thước đầu vào tăng. Ký hiệu này không cho biết trực tiếp lệnh mất bao nhiêu microsecond hoặc millisecond.

| Ký hiệu | Ý nghĩa thực dụng | Ví dụ trong Redis |
| --- | --- | --- |
| `O(1)` | Chi phí lý thuyết không tăng theo số phần tử đang xét | `GET` tra cứu key; `HLEN`; `LLEN` |
| `O(log N)` | Chi phí tăng chậm khi collection lớn dần | Thêm một member vào Sorted Set với `ZADD` |
| `O(N)` | Chi phí tăng cùng số phần tử phải xử lý | `HGETALL`, `SMEMBERS`, `KEYS` |
| `O(log N + M)` | Tìm vị trí rồi xuất `M` kết quả | `ZRANGE` |
| `O(S + M)` | Đi đến vị trí bắt đầu rồi đọc `M` phần tử | `LRANGE`, với `S` là khoảng cách đến vị trí bắt đầu |

**Phải đọc định nghĩa `N` của từng lệnh.** `N` trong `KEYS` là số key trong keyspace được duyệt, trong `HGETALL` là số field của một Hash, còn trong `ZRANGE` là số member của một Sorted Set. Không thể so sánh chi phí của hai lệnh chỉ bằng ký hiệu `O(N)` mà bỏ qua ý nghĩa và kích thước thực tế của `N`.

Trong bài, dùng các ký hiệu sau:

| Ký hiệu | Đại lượng |
| --- | --- |
| `K` | Số key được truyền vào một lệnh nhiều key (`MGET`, `DEL`...) |
| `N` | Tổng số phần tử của collection hoặc keyspace được xét, tùy lệnh |
| `M` | Số phần tử đầu ra hoặc số phần tử yêu cầu xử lý |
| `S` | Khoảng cách đến vị trí bắt đầu của một đoạn List |
| `B` | Số byte ở dữ liệu đầu vào và/hoặc phản hồi |
| `R` | Số lần gọi lệnh từ client đến server |

### 1.1. `O(1)` không đồng nghĩa với “miễn phí”

Ví dụ, `GET product:17` thường được mô tả là `O(1)` vì Redis tìm một key trong bảng băm; tuy nhiên giá trị có thể là 200 byte hoặc 20 MB. Phần tra cứu có cùng cấp độ phức tạp, còn việc tạo/truyền/giải mã phản hồi và cấp phát bộ nhớ ở client chịu ảnh hưởng rõ rệt của `B`.

Tương tự, `HGETALL` được mô tả là `O(N)` theo số field của Hash, nhưng mỗi field có thể chứa giá trị rất dài. Cần xét cả số field **và** tổng số byte phải xử lý. Big-O trong tài liệu lệnh thường tóm tắt thuật toán chính; nó không đại diện cho toàn bộ thời gian của một yêu cầu ứng dụng.

### 1.2. Từ thời gian lệnh đến thời gian ứng dụng

Một mô hình định tính hữu ích:

```text
T_response ≈ T_network_round_trip
           + T_queue_on_server
           + T_execute_command(N, M, B)
           + T_transfer_reply(B)
           + T_decode_and_process_on_client(B)
```

Đây là mô hình để phân tích nguyên nhân, **không phải công thức cộng độc lập tuyệt đối** vì các giai đoạn có thể chồng lấp. Với nhiều lần gọi tuần tự, chi phí round-trip có thể lặp lại `R` lần. `Pipeline` giảm số lượt trao đổi qua mạng nhưng **không làm thay đổi Big-O của mỗi lệnh**; gửi một lô lớn còn có thể tạo áp lực xử lý và bộ nhớ ở cả server lẫn client.

Redis xử lý logic của phần lớn các lệnh trên luồng thực thi chính, dù các phiên bản Redis có những cơ chế I/O và tác vụ nền dùng luồng khác. Vì vậy một thao tác phải duyệt/giải phóng quá nhiều dữ liệu có thể khiến các yêu cầu khác cùng nút phải đợi. Điều cần quan sát không chỉ là thời gian trung bình mà còn **độ trễ p95/p99** khi có các lệnh bất thường.

## 2. Bảng độ phức tạp theo kiểu dữ liệu

Các giá trị dưới đây là độ phức tạp theo tài liệu Redis cho cách gọi phổ biến; một số thao tác sử dụng bảng băm có tính chất trung bình/kỳ vọng, và kiểu mã hóa nội bộ có thể làm thay đổi hằng số cũng như đường xử lý.

### 2.1. String, Hash và Set

| Lệnh | Độ phức tạp chính | Cẩn thận với |
| --- | --- | --- |
| `GET key` | `O(1)` khi tra cứu | `B`: giá trị lớn làm phản hồi lớn |
| `SET key value` | `O(1)` theo mô tả lệnh | Kích thước `value`, cấp phát/giải phóng và lưu bền |
| `MGET key1 ... keyK` | `O(K)` | Tổng byte phản hồi của `K` key |
| `HGET key field` | Thường `O(1)` | Kiểu mã hóa Hash và kích thước field/value |
| `HSET key field value` | Thường `O(1)` cho một field | Số field trong lệnh, cấp phát và mã hóa |
| `HLEN key` | `O(1)` | Chỉ trả số field, không đọc nội dung |
| `HGETALL key` | `O(N)` với `N` là số field | Trả **toàn bộ** field và value |
| `HKEYS key`, `HVALS key` | `O(N)` | Xuất tất cả tên field hoặc value |
| `SISMEMBER key member` | Thường `O(1)` | Tra cứu một member |
| `SADD key member...` | Thường `O(1)` cho mỗi member | Chi phí tăng theo số member truyền vào |
| `SCARD key` | `O(1)` | Trả số member, không liệt kê member |
| `SMEMBERS key` | `O(N)` | Trả toàn bộ Set, có thể rất lớn |

Ví dụ nghiệp vụ: nếu chỉ cần tên người dùng, `HGET profile:17 name` có phạm vi công việc hẹp hơn `HGETALL profile:17`. Dù Hash hiện chỉ có 10 field, việc dùng `HGETALL` ở tất cả đường đọc sẽ trở thành vấn đề nếu thiết kế sau này thêm hàng nghìn trường vào cùng key.

### 2.2. List, Sorted Set và Streams

| Lệnh | Độ phức tạp chính | Cẩn thận với |
| --- | --- | --- |
| `LPUSH` / `RPUSH` | `O(M)` với `M` phần tử được thêm | Một lệnh thêm hàng loạt vẫn có công việc tỷ lệ số phần tử |
| `LPOP` / `RPOP` (một phần tử) | `O(1)` | Lấy nhiều phần tử cần xét theo số phần tử lấy |
| `LLEN key` | `O(1)` | Không đọc phần tử |
| `LRANGE key start stop` | `O(S + M)` | Vị trí bắt đầu và **số phần tử trả về** |
| `ZADD key score member` | `O(log N)` cho mỗi member | Chèn/cập nhật nhiều member cộng dồn chi phí |
| `ZCARD key` | `O(1)` | Chỉ đếm member |
| `ZCOUNT key min max` | `O(log N)` | Đếm theo khoảng score, không phải xuất toàn bộ member |
| `ZRANGE key start stop` | `O(log N + M)` | `M` là số member trả về; `REV`, `WITHSCORES` làm tăng dữ liệu phản hồi |
| `XADD` | Thường `O(1)` khi thêm một entry | Kích thước payload entry, lưu trữ và cơ chế trim nếu dùng |
| `XRANGE` | `O(log N + M)` | Giới hạn `COUNT` để tránh lấy quá nhiều entry |

**Lưu ý về `LRANGE`:** Redis mô tả `S` là khoảng cách từ `start` tới đầu List với List nhỏ, hoặc tới đầu gần hơn (`HEAD`/`TAIL`) với List lớn. Vì vậy chỉ nhìn `stop - start` chưa đủ. Đồng thời, `LRANGE feed 0 -1` có thể trả *mọi* phần tử; một vùng đọc bắt đầu sớm vẫn chậm nếu `M` quá lớn.

**Lưu ý về `ZRANGE`:** `ZRANGE leaderboard 0 19 REV WITHSCORES` dùng Sorted Set để lấy tối đa 20 member đứng đầu; chi phí gắn với `log N + 20`. `ZRANGE leaderboard 0 -1` lại trả tất cả `N` member, khi đó phần xuất dữ liệu có thể áp đảo phần tìm vị trí. Độ phức tạp của các biến thể truy vấn khoảng, bao gồm `LIMIT` và offset sâu, cần xem mô tả chính xác của lệnh/phiên bản đang dùng.

Với Streams, việc chỉ dùng `XADD` nhanh không đảm bảo toàn bộ pipeline nhanh: kích thước entry, số entry lấy bằng `XREAD`/`XRANGE`, tồn đọng consumer và cơ chế cắt dữ liệu cũng quyết định tải thực tế.

### 2.3. Các thao tác liên quan keyspace

| Lệnh | Độ phức tạp chính | Rủi ro |
| --- | --- | --- |
| `EXISTS key1 ... keyK` | `O(K)` | Kiểm tra nhiều key vẫn tuyến tính theo `K` |
| `TTL key`, `EXPIRE key seconds` | `O(1)` | TTL không tự động chia nhỏ một giá trị rất lớn |
| `KEYS pattern` | `O(N)` với `N` key trong phạm vi duyệt | Quét keyspace trong một lệnh, còn có thể trả về khối lượng key lớn |
| `SCAN cursor ...` | `O(1)` mỗi lần gọi theo mô hình tài liệu, `O(N)` cả vòng | `COUNT` là gợi ý, số kết quả/lần không cố định |
| `DEL key1 ... keyK` | Tỷ lệ số key; xóa từng collection có thể cần `O(N)` theo số phần tử | Giải phóng một cấu trúc lớn có thể chiếm thời gian luồng xử lý lệnh |
| `UNLINK key1 ... keyK` | Khoảng `O(1)` mỗi key để tách khỏi keyspace | Công việc thu hồi bộ nhớ được chuyển sang tác vụ nền; vẫn tiêu tốn tài nguyên |

Lưu ý tính toán của `DEL`: xóa một key chứa String được mô tả là `O(1)`; xóa một key chứa List/Set/Sorted Set/Hash có thể cần thời gian tỷ lệ số phần tử trong cấu trúc. Với nhiều key, phải cộng chi phí của từng key, không coi mọi `DEL` là `O(1)`.

## 3. Kích thước dữ liệu đầu vào có nhiều lớp

Có ít nhất bốn phép đo cần theo dõi, vì **một key lớn** và **nhiều key nhỏ** tạo ra các kiểu tải khác nhau.

1. **Số key (`key count`)**: ảnh hưởng đến thao tác duyệt không gian khóa như `KEYS`, một vòng `SCAN` và quản lý metadata.
2. **Số phần tử của một key (`cardinality`)**: Hash có bao nhiêu field; Set/ZSet có bao nhiêu member; List/Stream có bao nhiêu entry. Đây là kích thước đầu vào của các lệnh duyệt collection.
3. **Kích thước từng phần tử và tổng payload (`B`)**: cùng 1.000 field, mỗi value 20 byte khác rất xa mỗi value 50 KB.
4. **Kích thước kết quả yêu cầu (`M`) và tần suất gọi (`R`)**: lấy 20 phần tử mỗi giây khác lấy 200.000 phần tử hàng trăm lần/giây.

Ví dụ giả định minh họa (không phải benchmark):

| Dữ liệu | Truy vấn | Nhận định |
| --- | --- | --- |
| Hash 15 field nhỏ | `HGETALL` | `O(15)`; có thể hợp lý nếu thật sự cần mọi trường |
| Hash 500.000 field | `HGETALL` | `O(500.000)`; phản hồi rất lớn, nên xem lại mô hình lưu trữ và API |
| Sorted Set 2 triệu member | `ZRANGE ... 0 19 REV` | `O(log N + 20)`; phù hợp API top 20 |
| Sorted Set 2 triệu member | `ZRANGE ... 0 -1` | `M = N`; xuất toàn bộ dữ liệu có thể ảnh hưởng độ trễ |
| String 100 byte | `GET` | Tra cứu `O(1)`, payload nhỏ |
| String 30 MB | `GET` | Vẫn tra cứu `O(1)` theo số key nhưng gửi/đọc 30 MB tốn tài nguyên |

### 3.1. Mô hình lưu trữ ảnh hưởng chi phí như thế nào?

Redis chọn cấu trúc nội bộ theo kiểu dữ liệu và kích thước: ví dụ Hash nhỏ có thể dùng mã hóa nén như `listpack`, khi vượt ngưỡng có thể đổi sang biểu diễn bảng băm; List và Sorted Set cũng có biểu diễn phù hợp với chức năng của chúng. Việc tối ưu bộ nhớ có thể đánh đổi thời gian duyệt tuyến tính trên một collection nhỏ. Vì vậy bảng Big-O ở trên là hướng dẫn chọn lệnh, còn độ trễ cụ thể cần đo trên phiên bản và dữ liệu thực tế.

Đặc biệt, một key chỉ chứa vài phần tử nhưng mỗi phần tử hàng MB vẫn gây vấn đề cho mạng và bộ nhớ; ngược lại hàng triệu key nhỏ khiến các tác vụ quét keyspace trở nên đáng chú ý. Cần theo dõi **byte** bên cạnh **cardinality**.

## 4. Những sai lầm thường gặp khi code ứng dụng

### 4.1. Liệt kê mọi thứ rồi lọc trong Java

```text
HGETALL cart:customer:17
SMEMBERS active:sessions
LRANGE activity:customer:17 0 -1
ZRANGE ranking:season 0 -1
```

Các lệnh trên buộc Redis làm việc theo lượng phần tử được trả về, sau đó client Java lại tạo cấu trúc dữ liệu và lọc/giới hạn. `LIMIT 20` ở code Java **sau khi nhận kết quả** không giảm lượng dữ liệu Redis đã gửi.

Hãy thu hẹp truy vấn ngay tại Redis theo kiểu dữ liệu:

```text
HGET cart:customer:17 item-count
LRANGE activity:customer:17 0 49
ZRANGE ranking:season 0 19 REV WITHSCORES
SCARD active:sessions
```

`SCARD` chỉ thay thế `SMEMBERS` nếu bài toán cần **số lượng**, không phải chính xác danh sách member. Nếu cần duyệt toàn Set, dùng `SSCAN` theo nhiều lượt và thiết kế xử lý trùng lặp.

### 4.2. Dùng `KEYS` trong đường xử lý request

Giả sử endpoint `/sessions/active` gọi:

```text
KEYS session:*
```

Redis phải duyệt keyspace và có thể trả số key rất lớn; một yêu cầu HTTP có thể làm ảnh hưởng request khác. Dùng `SCAN` khi **cần thao tác quản trị/duyệt từng phần**; nếu ứng dụng thường xuyên phải tìm session theo user, thiết kế index riêng (ví dụ Set ánh xạ user → session ID) và quản lý tính nhất quán của index. `SCAN MATCH session:*` vẫn có tổng công việc duyệt ở cấp keyspace, không biến nó thành tra cứu theo index.

```text
SCAN 0 MATCH session:* COUNT 200
```

Lệnh trả một **cursor mới** và một tập key có thể rỗng. Client phải tiếp tục dùng cursor mới cho đến khi Redis trả về cursor `0`. `COUNT 200` chỉ là gợi ý về lượng công việc mỗi lượt; không đảm bảo đúng 200 kết quả. Key có thể xuất hiện nhiều lần, còn thay đổi đồng thời trong quá trình duyệt khiến tập kết quả không phải snapshot nhất quán. Xử lý nên idempotent hoặc khử trùng lặp theo yêu cầu nghiệp vụ.

### 4.3. Xóa một key “khổng lồ” bằng `DEL`

Giả sử `cache:segments:2026` là Hash chứa hàng triệu field. `DEL cache:segments:2026` không chỉ xóa tên key; Redis có thể phải giải phóng nhiều phân bổ bộ nhớ của cấu trúc này. Nếu mục tiêu là bỏ key khỏi không gian khóa nhanh rồi thu hồi dần, cân nhắc:

```text
UNLINK cache:segments:2026
```

`UNLINK` tách key khỏi keyspace để các lệnh sau không còn đọc được nó; việc giải phóng bộ nhớ diễn ra không đồng bộ. Điều đó **không làm biến mất tổng chi phí**: tiến trình nền vẫn sử dụng CPU/bộ nhớ, và lượng RAM được thu hồi có thể không giảm ngay tức thì. Khi xóa số lượng lớn key, vẫn nên chia thành các lô phù hợp.

### 4.4. Một lệnh đọc nhanh nhưng toàn bộ request chậm

Ví dụ một service Java gọi tuần tự 300 lần `HGET`, mỗi lần một round-trip. Mỗi `HGET` có thể rất nhanh trên server nhưng tổng thời gian mạng chiếm ưu thế. `HMGET` cho nhiều field cùng Hash hoặc pipeline các lệnh độc lập có thể giảm số lượt trao đổi. Quyết định vẫn phải dựa trên tổng byte và kích thước batch; gộp một lần quá nhiều trường có thể tạo phản hồi lớn, tăng bộ nhớ đỉnh.

Tương tự, Lua script hoặc transaction không làm vòng lặp duyệt `N` phần tử trở thành `O(1)`. Một script thực thi lâu có thể giữ luồng xử lý lệnh trong suốt thời gian chạy.

## 5. Tình huống thiết kế: feed và bảng xếp hạng

Một sản phẩm có hai chức năng:

- **Feed hoạt động** của từng user: hiển thị 50 sự kiện mới nhất, có giới hạn lịch sử.
- **Leaderboard** theo điểm: hiển thị 20 người dẫn đầu, có thể cập nhật điểm liên tục.

### 5.1. Feed: giới hạn dữ liệu tại nơi ghi và tại nơi đọc

```redis
LPUSH feed:user:17 event:1001 event:1002 event:1003
LTRIM feed:user:17 0 999
LLEN feed:user:17
LRANGE feed:user:17 0 49
```

Trong mô hình này, `LPUSH` đưa sự kiện mới vào **đầu** List, `LTRIM` giữ tối đa 1.000 phần tử ở đầu và `LRANGE 0 49` lấy tối đa 50 sự kiện mới nhất. Với cách ghi bằng `RPUSH` vào cuối List, hướng đọc và hướng trim cũng phải đổi tương ứng.

Một thiết kế thống nhất, giữ tối đa 1.000 sự kiện gần nhất:

```redis
LPUSH feed:user:17 event:1004
LTRIM feed:user:17 0 999
LRANGE feed:user:17 0 49
```

`LTRIM` loại bỏ các phần tử ngoài phạm vi, do đó chi phí phụ thuộc số phần tử bị cắt. Nếu List đã tăng rất lớn hoặc mỗi lần trim phải bỏ nhiều phần tử, thao tác này cũng cần được đo. Với lịch sử có yêu cầu tiêu thụ theo nhóm và replay, cân nhắc Redis Streams (`XADD`, `XREADGROUP`, `XRANGE` có giới hạn) thay vì coi List là hàng đợi đầy đủ chức năng.

### 5.2. Leaderboard: giới hạn đầu ra ngay trên Redis

```redis
ZADD leaderboard:weekly 230 user:17 210 user:42 200 user:8
ZINCRBY leaderboard:weekly 10 user:42
ZCARD leaderboard:weekly
ZRANGE leaderboard:weekly 0 19 REV WITHSCORES
```

`ZADD`/`ZINCRBY` cập nhật member trong Sorted Set; truy vấn top 20 sử dụng thứ tự có sẵn, không cần tải tất cả member rồi sắp xếp trong Java. Nếu cần kết quả của từng user, có thể dùng `ZSCORE`/`ZRANK` hoặc `ZREVRANK` tùy nghiệp vụ.

**Chi phí không nằm ở tên cấu trúc “sorted” hay “list”.** Nó nằm ở thao tác cụ thể: tìm một member, lấy một trang nhỏ, lấy toàn bộ collection, hoặc tái xây dựng ranking nhiều lần.

### 5.3. Ví dụ Java với Jedis

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisPageExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Chỉ đọc đúng field cần thiết.
            String displayName = jedis.hget("profile:17", "displayName");

            // Giới hạn đầu ra tại Redis: tối đa 50 phần tử.
            List<String> events = jedis.lrange("feed:user:17", 0, 49);

            System.out.printf("name=%s, pageSize=%d%n", displayName, events.size());
        }
    }
}
```

Đoạn mã minh họa hành vi truy vấn, không bao gồm quản lý connection pool, lỗi mạng, timeout và độ dài payload. Trong ứng dụng thực tế, connection và timeout nên được cấu hình theo môi trường; việc phân trang cũng cần đảm bảo thứ tự/biến động dữ liệu phù hợp yêu cầu giao diện.

## 6. Quan sát độ phức tạp bằng công cụ Redis

Big-O dùng để **dự đoán lệnh nào sẽ xấu đi khi dữ liệu tăng**. Đo đạc xác nhận điều đó dưới workload thật.

| Cần biết | Công cụ/lệnh | Giới hạn khi diễn giải |
| --- | --- | --- |
| Key lưu kiểu gì? | `TYPE key` | Không phản ánh kích thước |
| Cardinality? | `STRLEN`, `HLEN`, `LLEN`, `SCARD`, `ZCARD`, `XLEN` | `STRLEN` đếm byte String; các lệnh khác đếm phần tử |
| Key chiếm RAM ước lượng bao nhiêu? | `MEMORY USAGE key` | Có overhead; với aggregate thường lấy mẫu theo mặc định |
| Chỉ số lệnh đã thực thi? | `INFO commandstats` | Số liệu cộng dồn, cần so theo khoảng thời gian |
| Lệnh nào xử lý lâu trên server? | `SLOWLOG GET 10` | Chỉ đo thời gian thực thi lệnh, **không gồm** network I/O |
| Có sự kiện độ trễ bất thường? | `LATENCY DOCTOR` | Phụ thuộc cấu hình theo dõi latency/event |
| Key/collection nào lớn bất thường? | `redis-cli --bigkeys` | Thực hiện quét và lệnh đo bổ sung, cần cân nhắc tải |

Ví dụ các thao tác chỉ đọc để kiểm tra một key:

```redis
TYPE feed:user:17
LLEN feed:user:17
MEMORY USAGE feed:user:17
INFO commandstats
SLOWLOG GET 10
```

Theo tài liệu, `MEMORY USAGE` của collection có thể ước lượng theo mẫu; `MEMORY USAGE key SAMPLES 0` xét toàn bộ phần tử lồng nhau và có thể tốn đáng kể thời gian với key lớn. Không dùng mẫu toàn bộ vô điều kiện trong đường request thường xuyên.

Để kiểm chứng, tạo dữ liệu **riêng trên môi trường thử nghiệm** với nhiều cỡ khác nhau (ví dụ 100, 10.000, 100.000 phần tử), đo cùng một lệnh và ghi lại:

1. Số phần tử của key và tổng kích thước phản hồi.
2. Độ trễ lệnh trên Redis (nếu có trong Slow Log) và độ trễ end-to-end từ client.
3. Latency p50, p95, p99 khi nhiều client cùng truy cập.
4. CPU, bộ nhớ, băng thông mạng và sức ép dọn bộ nhớ.

Không nên suy ra “lệnh A luôn nhanh hơn lệnh B” từ một lần chạy: dữ liệu, cấu trúc mã hóa, phiên bản Redis, tình trạng mạng, máy chủ và cách đo đều ảnh hưởng kết quả.

## 7. Bài thực hành nhỏ, có thể chạy trên Redis riêng

Thực hành trên instance thử nghiệm. Mọi key đều có prefix `lab:complexity:` để tránh đụng dữ liệu khác.

```redis
HSET lab:complexity:profile:17 name An tier gold city Hue
HLEN lab:complexity:profile:17
HGET lab:complexity:profile:17 name
HGETALL lab:complexity:profile:17

LPUSH lab:complexity:feed:17 evt-1 evt-2 evt-3 evt-4
LLEN lab:complexity:feed:17
LRANGE lab:complexity:feed:17 0 1

ZADD lab:complexity:ranking 90 user-1 110 user-2 100 user-3
ZCARD lab:complexity:ranking
ZRANGE lab:complexity:ranking 0 1 REV WITHSCORES

SCAN 0 MATCH lab:complexity:* COUNT 10
MEMORY USAGE lab:complexity:profile:17
```

Các câu hỏi cần tự giải thích:

- `HLEN` và `HGETALL` có điểm gì khác nhau về lượng dữ liệu đọc và trả về?
- Nếu tăng số member của `lab:complexity:ranking` lên 100.000 nhưng vẫn lấy top 2, thành phần nào của `O(log N + M)` thay đổi?
- Vì sao một lần `SCAN` có thể chưa hiển thị đủ ba key? Khi nào vòng quét kết thúc?
- Nếu mỗi field của Hash tăng từ vài byte lên vài MB thì `HGETALL` có thể chậm hơn vì yếu tố nào ngoài số field?

Khi hoàn tất, dọn đúng các key thử nghiệm:

```redis
UNLINK lab:complexity:profile:17 lab:complexity:feed:17 lab:complexity:ranking
```

Không dùng `FLUSHDB`, `FLUSHALL` hoặc `KEYS *` để dọn bài thực hành trên instance dùng chung.

## 8. Quy tắc lựa chọn lệnh khi thiết kế hệ thống

| Khi yêu cầu là... | Hướng xử lý | Cần kiểm tra thêm |
| --- | --- | --- |
| Lấy một thuộc tính | `HGET`, hoặc `HMGET` cho tập field nhỏ | Payload và số field yêu cầu |
| Đếm phần tử | `HLEN` / `SCARD` / `LLEN` / `ZCARD` / `XLEN` | Đừng lấy cả collection về chỉ để đếm |
| Lấy 20 dòng đầu | `LRANGE` hoặc `ZRANGE` với ranh giới rõ ràng | Vị trí `start`, số phần tử trả về, kích thước mỗi phần tử |
| Duyệt keyspace cho tác vụ vận hành | Lặp `SCAN` theo cursor | Độ trùng, dữ liệu thay đổi, số vòng và tải tổng |
| Duyệt field/member tập lớn | `HSCAN` / `SSCAN` / `ZSCAN` theo lô | `COUNT` là gợi ý; một số mã hóa compact có thể trả nhiều phần tử trong một lượt |
| Xóa collection rất lớn | Cân nhắc `UNLINK` | Chi phí dọn nền, áp lực RAM, số key/lô |
| Tìm top N theo score | `ZRANGE ... REV` trên Sorted Set | Độ lớn kết quả và tần suất cập nhật |
| Truy vấn nhiều key từ ứng dụng | Batch/pipeline khi phù hợp | Round-trip, kích thước batch, quy tắc Redis Cluster |

Một quy trình chọn lệnh có thể áp dụng cho hầu hết yêu cầu Redis:

1. **Định nghĩa kết quả tối thiểu** mà API thật sự cần: một trường, một số đếm, 20 member, hay toàn bộ dữ liệu?
2. **Xác định biến `N`, `M`, `K`, `B`** trong lệnh dự kiến, kể cả mức tăng trong vài tháng tới.
3. **Tra độ phức tạp của đúng lệnh và tùy chọn** trong tài liệu Redis; xem rõ chi phí trên collection lớn.
4. **Đặt giới hạn ở phía Redis** khi lấy dữ liệu: khoảng, count, kích thước collection; tránh tải tất cả rồi mới cắt tại client.
5. **Đo độ trễ thực tế** dưới tải đồng thời và payload gần sản xuất, quan sát p95/p99 cùng Slow Log và thông số memory/network.
6. **Xem xét các công việc gián tiếp**: dọn key lớn, trim, script, transaction, pipeline lớn, persistence và quá trình thu hồi bộ nhớ.

Trong Redis Cluster, các key có thể được phân phối theo hash slot; một số thao tác nhiều key chỉ hoạt động với các key ở slot phù hợp. Cluster giúp phân tán tải giữa các nút nhưng không tự làm nhẹ một lệnh phải xử lý một collection cực lớn trên một nút. Thiết kế partition/key cũng cần tính đến hot key và số lượng phần tử tập trung.

## 9. Tự kiểm tra hiểu biết

**Câu 1.** Một `HGETALL` trả 500.000 field, trong khi `HLEN` chỉ trả con số 500.000. Vì sao chi phí và kích thước phản hồi khác nhau dù đều truy cập một key?

**Câu 2.** `MGET` 100 key có được coi là `O(1)` chỉ vì một `GET` là `O(1)` không? Phân biệt độ phức tạp xử lý nhiều key với số round-trip.

**Câu 3.** Nếu `ZRANGE` trả 20 member từ Sorted Set có 1 triệu member, thành phần `log N` và `M` là gì? Điều gì xảy ra khi đổi sang `ZRANGE ... 0 -1`?

**Câu 4.** Vì sao `SCAN` phù hợp hơn `KEYS` cho công việc duyệt tăng dần, nhưng một vòng `SCAN` hoàn chỉnh vẫn `O(N)`? Vì sao cần xử lý kết quả trùng?

**Câu 5.** Khi Slow Log không ghi nhận `GET`, nhưng ứng dụng Java vẫn thấy request chậm, những yếu tố nào ngoài thời gian thực thi lệnh trên Redis cần được kiểm tra?

**Gợi ý đáp án:** (1) `HLEN` chỉ đọc metadata, `HGETALL` phải xuất toàn bộ field/value; (2) `MGET` `O(K)` và thường giảm round-trip nhưng không giảm tổng dữ liệu cần gửi; (3) `N` là số member, `M` là số member trả về; lấy tất cả làm `M` tăng tới `N`; (4) `SCAN` chia công việc qua nhiều lệnh, một vòng vẫn đi qua dữ liệu, không bảo đảm snapshot và có thể trả trùng; (5) network, kích thước reply, hàng đợi, giải mã client, contention và tải nền.

## Tài liệu tham khảo

Các độ phức tạp được ghi theo tài liệu lệnh chính thức; xem chi tiết lệnh và tùy chọn trong phiên bản Redis đang triển khai:

- [Redis command reference](https://redis.io/docs/latest/commands/)
- [SCAN — cursor, COUNT và bảo đảm trong quá trình duyệt](https://redis.io/docs/latest/commands/scan/)
- [HGETALL — `O(N)` theo số field](https://redis.io/docs/latest/commands/hgetall/)
- [LRANGE — `O(S+N)` theo vị trí và độ dài đoạn](https://redis.io/docs/latest/commands/lrange/)
- [ZRANGE — `O(log(N)+M)`](https://redis.io/docs/latest/commands/zrange/)
- [DEL và UNLINK — khác biệt trong giải phóng bộ nhớ](https://redis.io/docs/latest/commands/del/) · [UNLINK](https://redis.io/docs/latest/commands/unlink/)
- [SLOWLOG — thời gian thực thi không bao gồm network I/O](https://redis.io/docs/latest/commands/slowlog/)
- [MEMORY USAGE — lấy mẫu và chi phí RAM](https://redis.io/docs/latest/commands/memory-usage/)
