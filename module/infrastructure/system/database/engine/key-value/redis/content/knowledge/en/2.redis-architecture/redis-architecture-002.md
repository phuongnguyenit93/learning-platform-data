# Mô hình thực thi lệnh và ý nghĩa của xử lý tuần tự trong Redis

## 1. Vì sao cần hiểu mô hình thực thi lệnh?

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL và nhiều thao tác dữ liệu khác. Điểm quan trọng khi xây dựng cache, bộ đếm, hàng đợi, rate limiter hay dịch vụ Java sử dụng Redis là **phân biệt việc phục vụ đồng thời nhiều kết nối với việc thực thi đồng thời nhiều lệnh**.

Với các lệnh dữ liệu thông thường trên **một Redis server (một tiến trình thực thi lệnh)**, Redis xử lý các lệnh theo một thứ tự tuần tự: một lệnh hoàn tất phần thực thi của nó trước khi lệnh dữ liệu tiếp theo được thực thi. Nhờ đó, nhiều thao tác như `INCR`, `HINCRBY`, `LPUSH` hoặc `SET key value NX EX ...` có tính nguyên tử đối với các lệnh khác trên cùng server. Tuy nhiên, nếu một yêu cầu nghiệp vụ phải gọi **nhiều lệnh riêng lẻ**, những lệnh từ client khác vẫn có thể xen vào giữa chúng.

Sau bài học, bạn cần có thể:

- Mô tả đường đi từ kết nối client qua event loop đến bộ xử lý lệnh Redis.
- Giải thích vì sao Redis có thể phục vụ nhiều client cùng lúc dù phần lớn lệnh dữ liệu được thực thi tuần tự.
- Phân biệt tính nguyên tử của **một lệnh**, **pipeline**, **`MULTI/EXEC`** và **Lua script/Redis Function**.
- Nhận diện race condition giữa nhiều lệnh và ảnh hưởng của lệnh chậm, dữ liệu lớn, TTL, replication, cluster.
- Chọn thao tác Redis phù hợp cho ứng dụng Java có nhiều luồng hoặc nhiều instance.

## 2. Đường đi của một lệnh Redis

Redis vận hành theo kiểu **event-driven**. Thay vì tạo một luồng xử lý lệnh riêng cho từng kết nối, một vòng lặp sự kiện (event loop) theo dõi nhiều socket, nhận dữ liệu đã sẵn sàng, giải mã yêu cầu, thực thi lệnh và chuẩn bị phản hồi.

```mermaid
flowchart TD
    A["Client A (Java)"] --> N["Các kết nối TCP / giao thức RESP"]
    B["Client B (CLI)"] --> N
    C["Client C (service khác)"] --> N
    N --> E["Event loop: phát hiện socket sẵn sàng"]
    E --> P["Đọc và phân tích cú pháp lệnh"]
    P --> X["Bộ thực thi lệnh dữ liệu: xử lý lần lượt"]
    X --> M[("Keyspace trong bộ nhớ")]
    X --> R["Chuẩn bị phản hồi cho client"]
    R --> N
    X -. "Phát sinh hoạt động liên quan" .-> BG["Persistence / replication / tác vụ nền"]
```

Một vòng xử lý có thể khái quát như sau:

1. Nhiều client gửi yêu cầu qua các kết nối TCP. Redis có thể nhận và giữ hàng nghìn kết nối tùy cấu hình, tài nguyên và tải thực tế.
2. Cơ chế I/O multiplexing (ví dụ `epoll` trên Linux, `kqueue` trên một số hệ điều hành khác) thông báo socket nào sẵn sàng, giảm nhu cầu tạo một thread cho mỗi kết nối.
3. Redis đọc và phân tích lệnh; khi đến lượt, lệnh dữ liệu được thực thi trên trạng thái hiện tại.
4. Redis tạo kết quả, đưa dữ liệu phản hồi vào bộ đệm và gửi lại qua mạng.
5. Những hoạt động liên quan như ghi AOF, tạo snapshot RDB hoặc truyền dữ liệu tới replica có thể có cơ chế bất đồng bộ, tiến trình hay thread riêng theo cấu hình.

**Phạm vi của chữ “đơn luồng”:** trong kiến trúc Redis phổ biến, **đường thực thi các lệnh trên keyspace chủ yếu tuần tự trên main thread**, còn hệ thống nói chung không chỉ có một thread. Redis có các tác vụ nền và các phiên bản hiện đại có thể dùng I/O threads để hỗ trợ đọc/ghi socket. I/O threads **không có nghĩa** các lệnh thông thường như `INCR` trên cùng một instance được thực thi song song trên nhiều lõi CPU. Một số module/tính năng chuyên biệt có thể dùng cơ chế thực thi riêng; khi dùng chúng cần xem hợp đồng nhất quán và concurrency của chính tính năng đó.

## 3. Tuần tự hóa lệnh đem lại điều gì?

Giả sử giá trị `visits` đang là `10` và hai client cùng yêu cầu `INCR visits`:

```text
Trạng thái ban đầu: visits = 10

Client A: INCR visits  ──┐
                         ├─> Redis chọn một thứ tự thực thi
Client B: INCR visits  ──┘

Trường hợp A trước: A nhận 11, B nhận 12
Trường hợp B trước: B nhận 11, A nhận 12

Trạng thái sau cùng: visits = 12
```

Điểm cốt lõi:

- **Không có hai lệnh `INCR` cùng sửa giá trị ở đúng một thời điểm** trên đường thực thi dữ liệu thông thường của server đó. Redis tự đọc, tăng và ghi giá trị trong một lệnh; không cần client tự khóa cho phép cộng này.
- **Thứ tự giữa các client không được định trước.** Nó phụ thuộc thời điểm dữ liệu đến và cách event loop phục vụ các kết nối. Client A gửi “gần như cùng lúc” không có nghĩa A luôn chạy trước B.
- **Thứ tự trên cùng một kết nối được giữ theo thứ tự lệnh gửi đi.** Điều này không tạo thứ tự toàn cục cho nhiều kết nối.
- **Một lệnh nguyên tử không đồng nghĩa một quy trình nghiệp vụ nguyên tử.** Trạng thái có thể thay đổi ở khoảng giữa hai lệnh riêng biệt.

### 3.1. Ví dụ race condition: `GET` rồi `SET`

Hai tiến trình Java dùng cách tăng bộ đếm sau:

```java
String oldValue = commands.get("visits");
long nextValue = Long.parseLong(oldValue) + 1;
commands.set("visits", Long.toString(nextValue));
```

Giả sử ban đầu `visits = 10`. Một lịch thực thi hợp lệ là:

| Lượt xử lý | Client | Lệnh | Kết quả |
|---|---|---|---|
| 1 | A | `GET visits` | Trả `10` |
| 2 | B | `GET visits` | Trả `10` |
| 3 | A | `SET visits 11` | Giá trị thành `11` |
| 4 | B | `SET visits 11` | Giá trị vẫn là `11` |

Hai lượt tăng nhưng kết quả chỉ tăng một đơn vị: đây là **lost update**. Không có lệnh riêng lẻ nào thực thi sai; sai ở giả định rằng ba bước “đọc → tính → ghi” là một thao tác không thể bị chen ngang.

Với bộ đếm số nguyên, giải pháp trực tiếp là dùng **một lệnh nguyên tử**:

```redis
SET visits 10
INCR visits
INCR visits
GET visits
```

Các câu lệnh trên lần lượt trả về `OK`, `11`, `12` và `"12"`. Trong Java, với Lettuce `RedisCommands<String, String> commands` đã kết nối:

```java
Long newValue = commands.incr("visits");
```

Một lệnh `INCR` vừa giảm số lần đi lại qua mạng vừa tránh race condition của `GET + SET`.

### 3.2. “Atomic” có giới hạn cụ thể

Trong phạm vi các lệnh bình thường trên cùng instance, một lệnh quan sát và thay đổi dữ liệu như một thao tác không bị lệnh khác chen vào giữa. Tuy nhiên:

- Tính nguyên tử **không tự bảo đảm độ bền** sau mất điện. Redis có chính sách AOF/RDB riêng; một lệnh đã trả về thành công chưa chắc đã được đồng bộ xuống đĩa.
- Tính nguyên tử **không bảo đảm replica thấy ngay dữ liệu mới**. Replication Redis thông thường là bất đồng bộ, nên đọc từ replica có thể thấy dữ liệu cũ.
- Tính nguyên tử **không mở rộng qua nhiều Redis primary** trong Redis Cluster. Mỗi primary có thứ tự xử lý riêng, và các thao tác nhiều khóa trong Cluster còn chịu ràng buộc hash slot.
- TTL, eviction hoặc client khác có thể làm một khóa thay đổi hoặc biến mất **giữa** hai lệnh của ứng dụng.

## 4. Đồng thời ở phía client và thực thi tuần tự ở Redis

Một ứng dụng Java có thể có hàng trăm request HTTP, thread hay coroutine cùng dùng Redis. Những request ấy **concurrent ở phía ứng dụng**, nhưng các lệnh tới một Redis primary phải đi qua đường xử lý lệnh của primary đó. Điều này đem lại cách lập trình đơn giản với các primitive nguyên tử, đồng thời tạo điểm nghẽn chung nếu một lệnh tốn quá nhiều thời gian.

Ví dụ thứ tự được Redis thực sự xử lý có thể là:

```text
Connection A          Redis (một luồng lệnh)          Connection B
    |                        |                            |
    | --- SET user:1 ... --> |                            |
    |                        | <-- HGETALL profile:2 -----|
    | <-------- OK --------- |                            |
    |                        | ---- dữ liệu profile ----->|
    | --- INCR views ------> |                            |
    | <-------- 1 ---------- |                            |
```

Các đường mạng có thể hoạt động đồng thời; hình chỉ minh họa **một thứ tự hợp lệ**, không quy định tất cả lịch xử lý.

**Một điểm khác biệt:** các lệnh *blocking* được thiết kế để **chờ dữ liệu**, chẳng hạn `BLPOP` hoặc `XREAD BLOCK`, có thể treo **client đang đợi** mà vẫn để Redis tiếp tục xử lý lệnh của các client khác. Ngược lại, một lệnh tính toán nặng hoặc script chạy lâu trong main thread sẽ kéo dài thời gian các lệnh phía sau phải chờ. “Client bị chặn” và “event loop bị chiếm” là hai tình huống khác nhau.

## 5. Hệ quả về độ trễ và hiệu năng

Xử lý tuần tự tránh nhiều chi phí đồng bộ khi sửa keyspace, nhưng tạo **head-of-line blocking**: một thao tác chậm làm các thao tác đằng sau trong hàng đợi trễ theo.

```text
Lệnh A: 0,1 ms  | Lệnh B: 35 ms (quét dữ liệu lớn) | Lệnh C: 0,1 ms
                ^                                 ^
                C phải chờ B xong mới được thực thi
```

Độ trễ mà client nhìn thấy còn gồm thời gian chờ hàng đợi, mạng, tuần tự hóa/giải mã phản hồi và tải của hệ thống. Vì vậy “mỗi lệnh nhỏ chạy rất nhanh” **không đủ** để kết luận hệ thống có độ trễ tốt khi đang có các lệnh nặng.

### 5.1. Những thao tác cần xem xét kỹ

| Thao tác | Điều có thể làm chậm server | Cách thiết kế phù hợp |
|---|---|---|
| `KEYS *` | Quét toàn bộ keyspace, độ phức tạp tăng theo số khóa | Dùng `SCAN` theo từng đợt cho tác vụ khám phá/duy trì; không chạy `KEYS *` trong đường request lớn |
| `HGETALL`, `SMEMBERS`, `LRANGE 0 -1` | Trả về toàn bộ cấu trúc rất lớn; chi phí xử lý và truyền dữ liệu | Hạn chế kích thước cấu trúc; phân trang/quét theo nhu cầu bằng `HSCAN`, `SSCAN`, `LRANGE` giới hạn |
| `SUNION`, `SORT`, thao tác tập hợp lớn | Chi phí CPU và tạo kết quả tỷ lệ với lượng dữ liệu | Xem độ phức tạp từng lệnh; cân nhắc tiền tính toán hoặc giới hạn phạm vi |
| Lua script / Redis Function chạy lâu | Chiếm đường thực thi lệnh, các client khác phải đợi | Giữ script ngắn, tránh vòng lặp không giới hạn theo dữ liệu |
| Xóa một key chứa rất nhiều phần tử | Giải phóng bộ nhớ có thể tốn thời gian | Cân nhắc `UNLINK` để giải phóng bộ nhớ theo cơ chế bất đồng bộ |
| Pipeline hàng chục nghìn lệnh không giới hạn | Tăng bộ đệm, thời gian hàng đợi và rủi ro gây chậm client khác | Chia thành các batch vừa phải, theo dõi độ trễ và memory |

**Lưu ý về `SCAN`:** mỗi lần gọi thường thực hiện ít công việc hơn so với `KEYS *`, nhưng `SCAN` vẫn cần được giới hạn và quản lý khối lượng. `COUNT` là gợi ý cho server, không bảo đảm chính xác số phần tử trả về. Việc duyệt toàn bộ có thể trả phần tử trùng lặp và thay đổi trong lúc quét, nên ứng dụng phải xử lý phù hợp.

### 5.2. Các công cụ quan sát

```bash
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli --latency
```

- `SLOWLOG` ghi nhận các lệnh vượt ngưỡng thời gian thực thi được cấu hình; thời gian này chủ yếu phản ánh thực thi lệnh và **không bao gồm thời gian đi qua mạng**. Nó hữu ích để tìm lệnh đắt.
- `LATENCY DOCTOR` giúp phân tích các spike mà hệ thống theo dõi latency ghi nhận (cần cấu hình theo dõi tương ứng).
- `INFO commandstats` cho biết thống kê thực thi theo loại lệnh; `INFO stats` cung cấp các chỉ số tổng quan như số lệnh xử lý.
- `redis-cli --latency` đo trải nghiệm round-trip của client tại vị trí chạy lệnh, chịu tác động cả của mạng lẫn tải server.

Khi điều tra độ trễ, hãy kết hợp số liệu Redis, độ trễ ở ứng dụng và đặc điểm kích thước dữ liệu; tránh kết luận chỉ từ một chỉ số.

## 6. Nhiều lệnh: pipeline, transaction và script khác nhau thế nào?

| Cơ chế | Công dụng chính | Client khác có thể chen giữa các lệnh trong nhóm? | Có rollback tự động khi một lệnh lỗi? |
|---|---|---|---|
| Gửi nhiều lệnh riêng | Đơn giản, xử lý từng request | Có | Không |
| **Pipeline** | Giảm số lượt đi–về mạng bằng cách gửi nhiều lệnh trước khi đợi kết quả | Không có cam kết nguyên tử cho cả nhóm | Không |
| **`MULTI/EXEC`** | Xếp hàng rồi thực thi các lệnh của transaction liền nhau khi `EXEC` | Không, trong pha thực thi `EXEC` trên cùng instance | Không |
| **Lua script / Redis Function** | Gom kiểm tra và cập nhật thành logic thực thi nguyên tử | Không với đoạn script/function đồng bộ thông thường | Không |

### 6.1. Pipeline tối ưu mạng, không tạo transaction

Nếu Java gửi `SET a 1` rồi đợi phản hồi, sau đó mới gửi `SET b 2`, client tốn hai lượt chờ round-trip. Pipeline gửi nhiều lệnh liên tiếp mà chưa cần đợi mỗi phản hồi, giúp cải thiện throughput khi độ trễ mạng đáng kể.

Tuy nhiên, pipeline **không định nghĩa** một giao dịch nguyên tử. Hệ thống không được dựa vào giả định các lệnh trong pipeline luôn là một khối không thể xen ngang. Nếu nghiệp vụ đòi hỏi bất biến trên nhiều bước, hãy chọn primitive nguyên tử, transaction hoặc script.

### 6.2. `MULTI/EXEC`: thực thi tuần tự như một nhóm

```redis
MULTI
INCR stats:orders
LPUSH audit:events "order-created"
EXEC
```

Redis phản hồi `QUEUED` cho các lệnh đã xếp hàng; tới `EXEC`, Redis thực thi chúng liên tiếp mà không chèn lệnh của client khác vào giữa nhóm. Mục đích là giữ một chuỗi thay đổi như một khối trong lịch thực thi của Redis.

Hai giới hạn thiết kế cần nhớ:

1. **Không có rollback kiểu cơ sở dữ liệu quan hệ.** Một lệnh lỗi tại thời điểm `EXEC` (ví dụ `WRONGTYPE`) không đồng nghĩa các thay đổi thành công khác trong transaction bị hoàn tác.
2. `MULTI/EXEC` đơn thuần không giúp một client đọc dữ liệu, tính toán trong Java rồi sửa dữ liệu mà không gặp race condition. Logic đọc bên ngoài transaction vẫn có thể cũ.

Khi cần cập nhật có điều kiện dựa trên dữ liệu đã đọc ở client, có thể dùng **`WATCH` + `MULTI/EXEC`** theo mô hình optimistic concurrency:

```text
WATCH stock:sku-1
GET stock:sku-1
... ứng dụng kiểm tra còn hàng ...
MULTI
DECR stock:sku-1
EXEC
```

Nếu khóa được `WATCH` thay đổi trong khoảng theo dõi (kể cả các trường hợp hết hạn/loại bỏ khóa được Redis xem là thay đổi), `EXEC` sẽ bị hủy; ứng dụng phải kiểm tra kết quả và có thể đọc rồi thử lại với giới hạn phù hợp. Ví dụ chỉ mô tả luồng xử lý, không thay thế việc kiểm tra kết quả và chính sách retry trong mã thực tế.

### 6.3. Lua script: kiểm tra và cập nhật trong một lượt

Với tình huống “chỉ trừ tồn kho nếu còn hàng”, tách `GET` và `DECR` thành hai lệnh có race condition. Một đoạn Lua nhỏ có thể giải quyết:

```lua
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if stock <= 0 then
    return 0
end
return redis.call('DECR', KEYS[1])
```

Ví dụ gọi với một key `stock:sku-1`:

```bash
redis-cli SET stock:sku-1 2
redis-cli EVAL "local n=tonumber(redis.call('GET',KEYS[1]) or '0'); if n<=0 then return 0 end; return redis.call('DECR',KEYS[1])" 1 stock:sku-1
```

Lần chạy đầu trả `1`; các lần tiếp theo trả `0` rồi `0`, không trừ xuống số âm nếu mọi thao tác trừ tồn kho cùng tuân thủ quy tắc đó. Redis thực thi script đồng bộ như một đơn vị, nên client khác không chen vào giữa phần kiểm tra và phần `DECR`.

Giữ script **ngắn, xác định được chi phí**, chỉ truy cập các key đã khai báo đúng cách (đặc biệt ở Cluster) và xử lý cả trường hợp input không hợp lệ. Script lỗi cũng không tự động rollback các thay đổi đã thực hiện trước lỗi. Với các nghiệp vụ cần độ bền, kiểm toán, đặt hàng đa dịch vụ hoặc cập nhật nhiều hệ thống, vẫn phải thiết kế thêm tầng giao dịch/phối hợp ở ứng dụng.

## 7. Những trường hợp “đơn luồng” dễ bị diễn giải sai

### 7.1. I/O threads và tác vụ nền

Từ Redis 6, có thể cấu hình I/O threading cho một số công việc I/O. Redis còn dùng hoạt động nền cho các tác vụ như ghi tệp, giải phóng bộ nhớ hay fork tiến trình tạo RDB/AOF rewrite tùy phiên bản và cấu hình. Vì vậy câu “Redis chỉ dùng duy nhất một CPU core cho mọi việc” là không chính xác.

Điều cần giữ trong đầu là: **đối với đường thực thi lệnh key-value thông thường của một primary, Redis vẫn phải tuần tự hóa các thao tác trên keyspace**. Tăng số thread trong ứng dụng Java hoặc tăng I/O threads không tự biến một lệnh dữ liệu phức tạp thành tác vụ chạy song song trên nhiều CPU cores.

### 7.2. Blocking client không nhất thiết là blocking server

Khi client gọi `BLPOP jobs 0` mà danh sách `jobs` đang rỗng, Redis ghi nhận client đang chờ. Client khác vẫn có thể gọi `LPUSH jobs task-1`, từ đó kích hoạt việc trả phần tử cho client bị chờ. Một script chạy vòng lặp lớn trong đường xử lý lệnh lại có thể trì hoãn các yêu cầu khác.

### 7.3. Redis Cluster có nhiều hàng đợi thực thi độc lập

Trong Redis Cluster, mỗi primary xử lý phần keyspace của mình. Hai lệnh trên các key thuộc hai primary có thể thực thi song song vì chúng ở **hai server khác nhau**; không có thứ tự lệnh toàn cục cho toàn cluster.

Các thao tác nhiều key cần phù hợp quy tắc hash slot của Redis Cluster. Ví dụ cách đặt tên `{user:42}:profile` và `{user:42}:cart` giúp hai key chia sẻ hash tag `user:42` và nằm trong cùng slot, khi nghiệp vụ cần thao tác kết hợp hợp lệ trên một shard. Dù cùng slot, tính nguyên tử vẫn phụ thuộc cơ chế lệnh, transaction hoặc script được chọn.

### 7.4. Replication, persistence và TTL không được quyết định chỉ bằng thứ tự thực thi lệnh

Một primary đã chạy xong `SET key value` và trả phản hồi vẫn có thể chưa fsync thay đổi xuống đĩa, hoặc replica chưa xử lý đến thay đổi đó. `WAIT` có thể giúp chờ xác nhận từ số replica mong muốn trong giới hạn thời gian, nhưng không biến replication bất đồng bộ thành cam kết dữ liệu tuyệt đối bền vững qua mọi sự cố.

Khóa có TTL có thể hết hạn giữa hai request. Vì thế các thao tác “đọc → kiểm tra → ghi” phải tính đến việc key biến mất, hết hạn, bị eviction hay được client khác sửa. Việc chạy tuần tự không làm biến mất các thay đổi hợp lệ giữa **hai** lệnh.

## 8. Quy tắc thiết kế cho ứng dụng Redis

Khi code với Lettuce, Jedis hoặc một client Java khác, hãy đặt câu hỏi: **bất biến nghiệp vụ nằm trong một lệnh hay trải trên nhiều lệnh?**

| Yêu cầu | Cách tiếp cận |
|---|---|
| Tăng lượt xem, tổng số lần thử, số lượng trong Hash | `INCR`, `INCRBY`, `HINCRBY` thay cho đọc–sửa–ghi |
| Tạo key chỉ khi chưa có, đồng thời đặt TTL | Một lệnh `SET key value NX EX seconds` |
| Lấy phần tử từ hàng đợi theo cách nhiều consumer không lấy trùng cùng một phần tử | Dùng primitive nguyên tử như `LPOP` / `BLPOP`; nếu cần cơ chế xác nhận và xử lý lại, cân nhắc Streams/consumer group |
| Cập nhật có điều kiện dựa trên nhiều bước kiểm tra dữ liệu | Lua script/Redis Function ngắn hoặc `WATCH` + `MULTI/EXEC` có retry |
| Giảm round-trip khi gửi hàng loạt thao tác độc lập | Pipeline có giới hạn kích thước |
| Dữ liệu phân tán trên nhiều primary hoặc nhiều hệ thống | Thiết kế phối hợp, idempotency, xử lý lỗi và nhất quán ở tầng ứng dụng |

Trước khi chọn giải pháp, cần xem **phạm vi nguyên tử**, **độ phức tạp lệnh**, **kích thước key/response**, **thứ tự giữa các client**, **chế độ persistence/replication** và **sự cố trong quá trình retry**.

## 9. Thực hành kiểm chứng

**Bài tập 1 — Bộ đếm:** mở hai terminal cùng kết nối tới một Redis instance và gọi `INCR demo:counter` nhiều lần đồng thời. Trước đó chạy `SET demo:counter 0`. Đếm tổng số lệnh `INCR` thành công, sau đó `GET demo:counter`. Giá trị cuối bằng số lần tăng thành công, miễn không có client khác sửa/xóa key và không gặp sự cố mất dữ liệu. Thử thay mỗi lần `INCR` bằng `GET` rồi `SET` sẽ thấy nguy cơ lost update khi thao tác xen kẽ.

**Bài tập 2 — Lệnh chờ:** ở terminal A chạy `BLPOP demo:jobs 0`, sau đó ở terminal B chạy `LPUSH demo:jobs job-1`. Quan sát A nhận phần tử và Redis vẫn phục vụ B khi A đang đợi.

**Bài tập 3 — Nhận diện lỗi thiết kế:** xét mã sau:

```java
long balance = Long.parseLong(commands.get("points:user:7"));
if (balance >= 10) {
    commands.decrby("points:user:7", 10);
}
```

Hai request cùng đọc `balance = 10` có thể đều vượt qua điều kiện và cùng trừ, khiến số dư âm. Hãy thay bằng script kiểm tra rồi giảm nguyên tử, hoặc dùng `WATCH` với `MULTI/EXEC` và xử lý transaction bị hủy. Việc mỗi lệnh `GET` và `DECRBY` tự nó nguyên tử **không giải quyết** lỗi trên.

**Câu hỏi tự kiểm tra:**

1. Vì sao hai lệnh `INCR` đồng thời không mất cập nhật, trong khi hai chuỗi `GET + SET` có thể mất?
2. Redis nhận nhiều kết nối đồng thời bằng cơ chế nào và vì sao điều đó không đòi hỏi thực thi lệnh cùng lúc trên một keyspace?
3. Pipeline cải thiện điều gì? Tại sao pipeline không được coi là một transaction?
4. Khi một Lua script chạy lâu, điều gì xảy ra với các client khác? Điều này khác gì với `BLPOP`?
5. Tính nguyên tử trên một Redis primary có đảm bảo ghi bền xuống đĩa hoặc nhất quán tức thời trên replica/cluster không?

## 10. Ghi nhớ khi vận dụng

Redis tạo được các thao tác dữ liệu nguyên tử đơn giản nhờ **tuần tự hóa thực thi các lệnh thông thường trên một instance**. Ưu điểm này giúp giảm nhu cầu khóa ở phía ứng dụng và hỗ trợ các primitive nhanh như `INCR`, `SET NX EX`, thao tác danh sách, tập hợp và hash. Đồng thời, lệnh quá nặng có thể làm các request khác chờ.

Khi một bất biến nghiệp vụ cần nhiều bước, hãy chủ động chọn thao tác nguyên tử phù hợp, `MULTI/EXEC` kết hợp `WATCH` hoặc Lua script/Redis Function. Luôn xác định rõ ranh giới của sự bảo đảm: **một lệnh / một nhóm lệnh trên một server**, khác với bảo đảm trên replica, qua nhiều primary hoặc sau sự cố mất điện.
