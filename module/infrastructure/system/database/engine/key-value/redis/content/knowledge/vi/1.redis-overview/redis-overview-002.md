# Mô hình khóa–giá trị và máy chủ cấu trúc dữ liệu trong Redis

Redis thường được giới thiệu là một cơ sở dữ liệu **khóa–giá trị (key–value)**. Cách gọi này đúng nhưng chưa đủ: Redis còn là **máy chủ cấu trúc dữ liệu (data structure server)**, nơi ứng dụng gửi lệnh để máy chủ thao tác trực tiếp trên String, Hash, List, Set, Sorted Set, Stream và các kiểu dữ liệu khác.

Điểm cần nắm là: mỗi khóa định danh một giá trị có kiểu; kiểu đó quyết định các phép toán Redis có thể thực hiện **ngay trên máy chủ**. Nhờ vậy, ứng dụng không nhất thiết phải đọc toàn bộ giá trị về, sửa trong bộ nhớ của mình rồi ghi lại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mô hình `key → value` của Redis, phân biệt **tên khóa**, **kiểu của giá trị** và **nội dung giá trị**.
- Mô tả vì sao Redis là máy chủ cấu trúc dữ liệu, không chỉ là nơi lưu chuỗi theo khóa.
- Chọn String, Hash, List, Set, Sorted Set hoặc Stream cho một nhu cầu phổ biến.
- Đọc và thực hành các lệnh Redis căn bản, nhận biết tình huống sai kiểu dữ liệu (`WRONGTYPE`).
- Nêu được ảnh hưởng của TTL, cách xử lý lệnh nguyên tử, bộ nhớ, lưu bền và thiết kế khóa đến ứng dụng thực tế.

## 2. Redis lưu trữ dữ liệu như thế nào?

Có thể hình dung Redis đang quản lý một tập ánh xạ:

```text
key                            value (có một kiểu dữ liệu)
---------------------------------------------------------------
session:token_A7              String  "user:42"
user:42                       Hash    {name: "Linh", level: "gold"}
users:online                  Set     {"42", "81"}
leaderboard:weekly            Sorted Set {("user:42", 150), ...}
queue:emails                  List    ["msg-1", "msg-2"]
stream:orders                 Stream  các bản ghi có ID theo thứ tự
```

**Khóa (key)** là tên duy nhất trong một Redis database logic. Khóa là một chuỗi byte; trong thực hành thường dùng ký tự dễ đọc và dấu `:` để phân nhóm, ví dụ `user:42` hay `session:token_A7`. Dấu `:` chỉ là quy ước đặt tên, Redis không tự tạo quan hệ hay thư mục từ dấu này.

**Giá trị (value)** gắn với mỗi khóa có **một kiểu Redis xác định** ở thời điểm đó. Một giá trị Hash có thể chứa nhiều cặp field–value, một Set chứa nhiều phần tử, nhưng tất cả vẫn thuộc *một khóa*. Hai khóa khác nhau có thể mang hai kiểu dữ liệu khác nhau; Redis không yêu cầu mọi khóa tuân theo cùng một schema.

**Ví dụ:** `user:42` là một khóa có kiểu Hash. `name` và `level` là *field bên trong Hash*, không tự động là các khóa độc lập. Lệnh `HGET user:42 name` đọc một field; lệnh `GET user:42` lại không hợp lệ vì `GET` chỉ làm việc với giá trị String.

> Lưu ý thuật ngữ: String trong Redis là **chuỗi byte**, có thể chứa văn bản, số ở dạng biểu diễn chuỗi hoặc dữ liệu nhị phân. Không nên hiểu String chỉ dùng để lưu văn bản.

## 3. Vì sao gọi Redis là “máy chủ cấu trúc dữ liệu”?

Ứng dụng kết nối đến Redis qua giao thức của Redis (thường dùng TCP, với Redis Serialization Protocol — RESP). Ứng dụng gửi **lệnh** như `HSET`, `SADD`, `ZADD`, `INCR`; Redis kiểm tra kiểu dữ liệu, xử lý lệnh trên dữ liệu do máy chủ quản lý, rồi trả kết quả.

```mermaid
flowchart LR
    A["Ứng dụng / redis-cli"] -->|"Lệnh Redis qua mạng"| R["Redis server"]
    R --> K1["session:token_A7<br/>String"]
    R --> K2["user:42<br/>Hash"]
    R --> K3["users:online<br/>Set"]
    R --> K4["leaderboard:weekly<br/>Sorted Set"]
    R --> K5["stream:orders<br/>Stream"]
    R -->|"Phản hồi"| A
```

Hãy so sánh hai cách tăng bộ đếm:

- Với một kho key–value chỉ hỗ trợ đọc/ghi cả giá trị, ứng dụng thường phải `GET`, tính `+1`, rồi `SET`. Hai ứng dụng cùng làm có thể ghi đè kết quả của nhau.
- Với Redis, ứng dụng dùng `INCR page:views`. Máy chủ tự tăng số theo **một lệnh nguyên tử** và trả giá trị mới. Không cần chuyển cả giá trị về để tính và ghi lại.

Sự khác biệt cũng thể hiện ở `SISMEMBER` (kiểm tra phần tử trong Set), `HINCRBY` (tăng field số của Hash) hay `ZRANGE` (lấy thành viên theo thứ hạng trong Sorted Set). Các phép toán được định nghĩa theo **cấu trúc dữ liệu** thay vì chỉ `GET` và `SET`.

Redis xử lý phần lớn lệnh bằng vòng lặp sự kiện, và việc thực thi từng lệnh thông thường có tính nguyên tử trên máy chủ. Điều này **không** có nghĩa một chuỗi nhiều lệnh độc lập tự động trở thành một giao dịch, hoặc mọi lệnh có cùng chi phí xử lý.

## 4. Các kiểu dữ liệu chính và cách chọn

| Kiểu dữ liệu | Dữ liệu và tính chất | Lệnh tiêu biểu | Dùng khi |
| --- | --- | --- | --- |
| **String** | Một dãy byte; có thể biểu diễn số | `SET`, `GET`, `INCR`, `MGET` | Cache đơn giản, token phiên, cấu hình, bộ đếm |
| **Hash** | Tập các cặp field–value bên trong một khóa | `HSET`, `HGET`, `HMGET`, `HINCRBY` | Hồ sơ người dùng, thuộc tính của một đối tượng |
| **List** | Dãy có thứ tự, cho phép phần tử trùng lặp; thao tác ở hai đầu | `LPUSH`, `RPUSH`, `LPOP`, `LRANGE` | Hàng đợi đơn giản, danh sách tác vụ, lịch sử gần đây |
| **Set** | Tập phần tử **không trùng lặp**, không đảm bảo thứ tự | `SADD`, `SISMEMBER`, `SREM`, `SINTER` | Nhóm thành viên, quyền, nhãn, quan hệ tập hợp |
| **Sorted Set (ZSet)** | Mỗi member duy nhất có một **score**; sắp xếp theo score | `ZADD`, `ZSCORE`, `ZRANGE`, `ZINCRBY` | Bảng xếp hạng, danh sách ưu tiên, dữ liệu có điểm |
| **Stream** | Chuỗi bản ghi có ID theo thứ tự; hỗ trợ đọc tiếp và consumer group | `XADD`, `XRANGE`, `XREAD`, `XREADGROUP` | Luồng sự kiện, nhật ký nghiệp vụ, xử lý bất đồng bộ |

Các điểm dễ nhầm:

- **List khác Set:** List có thứ tự vị trí và có thể lặp; Set bảo đảm mỗi phần tử chỉ xuất hiện một lần, nhưng thứ tự hiển thị không cố định.
- **Set khác Sorted Set:** Set phù hợp để hỏi “có thuộc tập không?”; Sorted Set thêm score để hỏi “đứng thứ mấy?” hoặc “những ai có điểm cao nhất?”.
- **Stream khác List:** List thuận tiện cho hàng đợi đơn giản; Stream có ID bản ghi và cơ chế đọc bằng consumer group. Stream không tự bảo đảm xử lý đúng một lần; ứng dụng cần thiết kế xác nhận và xử lý lặp phù hợp.
- **Hash khác JSON dạng String:** Hash cho phép đọc/sửa từng field với `HGET`/`HSET`. Nếu lưu toàn bộ JSON bằng String thông thường, `GET`/`SET` sẽ thao tác trên cả chuỗi JSON; các lệnh riêng cho tài liệu JSON cần tính năng hoặc mô-đun tương ứng.

Redis còn hỗ trợ các cách biểu diễn và lệnh chuyên biệt cho bitmap, HyperLogLog, dữ liệu địa lý và những cấu trúc khác. Trước tiên nên hiểu sáu kiểu trên vì chúng cho thấy rõ tư duy lựa chọn cấu trúc dữ liệu theo phép toán cần thực hiện.

## 5. Thực hành với `redis-cli`

Giả sử đang xây dựng một ứng dụng bán hàng. Các ví dụ sau dùng `redis-cli` kết nối đến một Redis đã chạy và được cấu hình cho môi trường thực hành. Mỗi lệnh có thể chạy riêng; các tên khóa chỉ là ví dụ.

### 5.1. String: phiên đăng nhập có thời hạn và bộ đếm

```bash
redis-cli SET session:token_A7 "user:42" EX 900
redis-cli GET session:token_A7
redis-cli TTL session:token_A7

redis-cli SET stats:product:9:views 0
redis-cli INCR stats:product:9:views
redis-cli INCRBY stats:product:9:views 5
redis-cli GET stats:product:9:views
```

`SET ... EX 900` ghi giá trị và đặt thời gian sống **900 giây trong cùng một lệnh**. `TTL` trả số giây còn lại (thay đổi theo thời gian); `-1` nghĩa là khóa tồn tại nhưng không có thời hạn, `-2` nghĩa là khóa không tồn tại. Chuỗi phiên hết hạn sẽ không còn được đọc như một khóa hợp lệ.

Bộ đếm bắt đầu từ `0`, tăng lần lượt `1` và `5`, nên lần `GET` cuối trả `"6"`. `INCR` và `INCRBY` thao tác nguyên tử với số nguyên biểu diễn bằng String; nếu giá trị không phải số nguyên hợp lệ, lệnh sẽ báo lỗi.

### 5.2. Hash: lưu một đối tượng theo từng thuộc tính

```bash
redis-cli HSET user:42 name "Linh" level "gold" login_count 4
redis-cli HGET user:42 name
redis-cli HMGET user:42 name level
redis-cli HINCRBY user:42 login_count 1
redis-cli HGETALL user:42
```

`user:42` là **một khóa Hash**, với ba field `name`, `level`, `login_count`. `HINCRBY` chỉ tăng field số, không cần đọc rồi ghi lại cả đối tượng. `HGETALL` lấy toàn bộ field và giá trị; với Hash rất lớn, nên cân nhắc chi phí trả về nhiều dữ liệu.

### 5.3. Set: lưu tập thành viên duy nhất

```bash
redis-cli SADD users:online "42" "81" "42"
redis-cli SISMEMBER users:online "42"
redis-cli SCARD users:online
redis-cli SMEMBERS users:online
```

Dù thêm `"42"` hai lần, Set vẫn chỉ chứa hai thành viên phân biệt; `SCARD` trả `2`. `SISMEMBER` trả `1` khi phần tử tồn tại, `0` khi không có. Kết quả của `SMEMBERS` không có thứ tự bảo đảm; không nên dựa vào thứ tự trả về để phân trang hoặc làm thứ hạng.

### 5.4. List: hàng đợi đơn giản

```bash
redis-cli RPUSH queue:emails "msg-1" "msg-2"
redis-cli LRANGE queue:emails 0 -1
redis-cli LPOP queue:emails
```

`RPUSH` thêm vào cuối, `LPOP` lấy từ đầu, vì vậy phần tử đầu tiên lấy ra là `msg-1`. Nếu cần nhiều worker, retry, xác nhận hoàn tất hoặc lưu lịch sử sự kiện, cần thiết kế thêm cơ chế tin cậy; có thể cân nhắc Stream cho luồng xử lý có consumer group.

### 5.5. Sorted Set: bảng xếp hạng

```bash
redis-cli ZADD leaderboard:weekly 150 "user:42" 170 "user:81"
redis-cli ZINCRBY leaderboard:weekly 30 "user:42"
redis-cli ZRANGE leaderboard:weekly 0 9 REV WITHSCORES
```

Mỗi member có **một score**. Sau khi tăng, `user:42` đạt `180`, đứng trên `user:81` có `170`. `REV` lấy theo thứ tự score giảm dần; `WITHSCORES` hiển thị cả điểm số. Nếu bằng điểm, Redis áp dụng quy tắc sắp xếp bổ sung theo member; ứng dụng cần hiểu điều này khi giải quyết đồng hạng.

### 5.6. Stream: ghi sự kiện có ID

```bash
redis-cli XADD stream:orders '*' order_id "o1001" event "created"
redis-cli XADD stream:orders '*' order_id "o1001" event "paid"
redis-cli XRANGE stream:orders - +
```

`XADD` với `*` nhờ Redis sinh ID bản ghi. `XRANGE ... - +` đọc các bản ghi trong khoảng ID từ đầu đến cuối. Stream phù hợp khi cần theo dõi chuỗi sự kiện thay vì chỉ trạng thái cuối cùng của đối tượng. Với ứng dụng chạy lâu dài, cần chủ động quản lý kích thước Stream và chiến lược xác nhận/đọc lại của consumer group.

### 5.7. Kiểm tra kiểu và lỗi thường gặp

```bash
redis-cli TYPE user:42
redis-cli HGET user:42 name
redis-cli GET user:42
redis-cli EXISTS user:42
```

`TYPE user:42` cho kết quả `hash`; `HGET` hợp lệ, còn `GET user:42` trả lỗi `WRONGTYPE` vì lệnh `GET` yêu cầu String. `EXISTS` trả `1` nếu khóa tồn tại. Điều này cho thấy tên khóa **không tự mang schema**: ứng dụng phải dùng đúng lệnh cho kiểu dữ liệu đã lưu.

## 6. Mô hình hóa dữ liệu: chọn phép toán trước khi chọn khóa

Redis không vận hành như bảng quan hệ với cột, khóa ngoại và lệnh `JOIN` tổng quát. Khi thiết kế, nên đặt câu hỏi: **ứng dụng cần truy vấn hay cập nhật theo cách nào?** Sau đó chọn cấu trúc và tên khóa phù hợp.

| Nhu cầu | Gợi ý tổ chức khóa | Vì sao |
| --- | --- | --- |
| Lấy tên và cấp độ người dùng theo ID | `user:42` → Hash | Đọc/sửa từng field bằng `HGET`/`HSET` |
| Tra phiên đăng nhập và tự hết hạn | `session:token_A7` → String + TTL | `GET` nhanh, `SET ... EX` đặt hạn ngay khi tạo |
| Kiểm tra thành viên đang trực tuyến | `users:online` → Set | Tránh trùng và hỗ trợ `SISMEMBER` |
| Lấy 10 người có điểm cao nhất tuần | `leaderboard:weekly` → Sorted Set | Truy vấn theo thứ tự score |
| Đọc các sự kiện đơn hàng theo ID | `stream:orders` → Stream | Có thứ tự bản ghi và điểm tiếp tục đọc |
| Tăng số lượt truy cập trang | `stats:page:home:views` → String | Dùng `INCR` nguyên tử |

Một cách đặt tên dễ quản lý là `<loại-thực-thể>:<định-danh>:<mục-đích>`, chẳng hạn `product:9:stock` hoặc `user:42:notifications`. Đây là quy ước từ phía ứng dụng; Redis không ép tên theo cấu trúc này. Các khóa cần vừa đủ ngắn để tiết kiệm bộ nhớ, vừa đủ rõ để vận hành và tránh đụng tên giữa các tính năng.

Nên phân biệt **một Hash chứa nhiều field** với **nhiều khóa String độc lập**. Ví dụ, một Hash `user:42` có thể gom các thuộc tính hay được đọc cùng nhau; còn `user:42:login_attempts` có thể là một bộ đếm String với chính sách TTL riêng. Việc chọn cách nào phụ thuộc phép toán, vòng đời dữ liệu, truy cập đồng thời và cách mở rộng của hệ thống.

Cần xem xét cả **độ lớn và số lượng phần tử**. Lấy toàn bộ Hash, Set hoặc List khổng lồ qua một lệnh có thể gây chậm và chiếm băng thông; khả năng thao tác trực tiếp trên cấu trúc dữ liệu không có nghĩa mọi lệnh đều có chi phí hằng số.

## 7. Những đặc tính ảnh hưởng đến mô hình khóa–giá trị

### 7.1. TTL gắn với vòng đời dữ liệu

Khóa Redis có thể có hạn sử dụng, chẳng hạn phiên đăng nhập hoặc kết quả cache. Lệnh `EXPIRE session:token_A7 900` đặt thời hạn cho khóa có sẵn; `PERSIST` gỡ thời hạn. Các ví dụ cơ bản áp dụng TTL ở **cấp khóa**, vì vậy khi tách dữ liệu thành nhiều khóa, phải xác định vòng đời cho từng khóa tương ứng. Một số phiên bản Redis còn cung cấp cơ chế hết hạn riêng cho field của Hash; khả năng này phụ thuộc phiên bản đang sử dụng.

TTL là một **chính sách hết hạn dữ liệu**, không thay thế việc xác thực hay thu hồi phiên ở lớp ứng dụng. Đặt TTL phù hợp cũng giúp tránh dữ liệu tạm tồn tại mãi trong bộ nhớ.

### 7.2. Nguyên tử ở cấp lệnh và cập nhật nhiều bước

Một lệnh như `INCR`, `HINCRBY` hoặc `SADD` được Redis thực thi nguyên tử; các client khác không quan sát trạng thái sửa dở bên trong lệnh đó. Nhưng chuỗi `GET` rồi `SET` ở hai lệnh riêng có thể xảy ra tranh chấp khi nhiều client cùng cập nhật.

Khi nghiệp vụ cần **nhiều thao tác liên quan**, hãy đánh giá `MULTI`/`EXEC`, `WATCH`, Lua script hoặc Redis Functions tùy yêu cầu. Tính nguyên tử của thao tác không đồng nghĩa với việc dữ liệu đã được ghi bền xuống đĩa.

### 7.3. Bộ nhớ, lưu bền và nhân bản

Redis thường lưu bộ dữ liệu đang hoạt động trong **RAM**, nên có độ trễ thấp nhưng cần kiểm soát dung lượng và kiểu truy vấn. Redis có thể dùng RDB snapshot và/hoặc AOF để phục hồi dữ liệu, tùy cấu hình. Replication giúp sao chép dữ liệu sang các node khác, còn Cluster giúp phân phối khóa giữa các shard.

Ba khái niệm phải được tách rõ: **thao tác nhanh trong bộ nhớ**, **khả năng khôi phục sau sự cố** và **khả năng phục vụ khi node gặp lỗi**. Không nên suy ra rằng một lệnh trả thành công luôn đã tồn tại bền vững trên đĩa hoặc mọi bản sao đều đã nhận được dữ liệu.

Trong Redis Cluster, các thao tác nhiều khóa còn chịu ràng buộc vị trí hash slot. Thiết kế một tập khóa để dùng cùng nhau cần xét đến phân bố dữ liệu ngay từ đầu.

## 8. Các lỗi thiết kế dễ gặp

1. **Dùng một String JSON lớn cho mọi nghiệp vụ.** Cập nhật một thuộc tính phải đọc/ghi lại toàn bộ giá trị, tăng lượng truyền tải và nguy cơ ghi đè. Hãy cân nhắc Hash khi thường sửa từng field; JSON dạng String vẫn hợp lý nếu ứng dụng chủ yếu đọc/ghi trọn tài liệu.
2. **Cho rằng Set có thứ tự hoặc phần tử trùng lặp.** Khi cần thứ tự vị trí, chọn List; khi cần thứ hạng theo điểm, chọn Sorted Set.
3. **Trộn kiểu dữ liệu trên cùng tên khóa.** Hai nơi cùng dùng `user:42`, một nơi gọi `SET` và nơi khác gọi `HSET`, sẽ gây lỗi `WRONGTYPE` hoặc phá vỡ giả định của ứng dụng. Thống nhất quy ước đặt tên và kiểu khóa.
4. **Dùng `GET` + `SET` để tăng bộ đếm.** Trong truy cập đồng thời, dễ mất lượt cập nhật. Dùng `INCR`, `INCRBY` hoặc thao tác nguyên tử phù hợp.
5. **Quên TTL hoặc không kiểm soát kích thước cấu trúc.** Session, cache, queue và Stream có thể tăng bộ nhớ liên tục. Thiết kế hạn sử dụng, giới hạn số phần tử, quy tắc xóa và quan sát mức sử dụng thực tế.
6. **Liệt kê toàn bộ khóa bằng `KEYS *` trên hệ thống lớn.** `KEYS` có thể quét toàn bộ không gian khóa và ảnh hưởng độ trễ. Khi cần duyệt từng đợt trong vận hành, cân nhắc `SCAN`, đồng thời hiểu rằng nó không cung cấp ảnh chụp nhất quán của dữ liệu đang thay đổi.

## 9. Tự kiểm tra hiểu biết

**Tình huống A.** Cần kiểm tra một người dùng đã “thích” bài viết hay chưa, không cho phép trùng ID người dùng. Chọn `Set` (ví dụ `post:9:likes`), thêm bằng `SADD` và kiểm tra bằng `SISMEMBER`. Nếu cần đếm, dùng `SCARD`.

**Tình huống B.** Cần xếp hạng người chơi theo số điểm thay đổi liên tục. Chọn `Sorted Set`; thành viên là ID người chơi, score là điểm. Dùng `ZINCRBY` để cập nhật và `ZRANGE ... REV` để đọc nhóm dẫn đầu.

**Tình huống C.** Cần lưu ba thuộc tính của người dùng và chỉ sửa `login_count`. Chọn `Hash`, lưu ở `user:42` và tăng bằng `HINCRBY`. Dùng `GET user:42` sẽ sai kiểu.

**Tình huống D.** Hai client cùng đọc bộ đếm đang là `10`, sau đó mỗi client tự cộng `1` và ghi `SET`. Kết quả có thể chỉ là `11` vì một cập nhật ghi đè cập nhật kia. Hai lệnh `INCR` liên tiếp sẽ đưa bộ đếm lên `12` nếu cả hai đều thành công và không có thao tác khác xen vào làm đổi giá trị.

## 10. Ghi nhớ trọng tâm

- Redis ánh xạ **key → typed value**. Key định danh dữ liệu; kiểu của value xác định tập lệnh được sử dụng.
- Giá trị có thể là **cấu trúc phức hợp do máy chủ quản lý**, vì thế nhiều phép toán được thực hiện trực tiếp ở Redis, tránh chu trình đọc–sửa–ghi toàn bộ.
- Chọn kiểu theo **truy vấn và cập nhật cần làm**: String cho giá trị/counter, Hash cho thuộc tính, List cho dãy, Set cho tính duy nhất, Sorted Set cho điểm/thứ hạng, Stream cho sự kiện có ID.
- Để dùng Redis đúng trong hệ thống thực tế, thiết kế cấu trúc dữ liệu phải đi cùng **TTL, nguyên tử, dung lượng bộ nhớ, khả năng lưu bền và cách phân phối khóa**.

Nắm chắc mô hình này là nền tảng để học tiếp cách thiết kế cache, giao dịch Redis, replication, clustering, Java client và chẩn đoán hiệu năng.
