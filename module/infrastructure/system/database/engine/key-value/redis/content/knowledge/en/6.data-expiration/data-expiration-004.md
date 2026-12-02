# PERSIST và các thao tác làm thay đổi thời hạn khóa

Một khóa Redis có thể tồn tại vô thời hạn hoặc mang **thời điểm hết hạn (expiration)**. Khi học TTL, nhiều người chỉ nhớ `EXPIRE` để đặt hạn và `TTL` để đọc số giây còn lại. Nhưng trong ứng dụng thực tế, **một lệnh cập nhật dữ liệu có thể giữ, xóa, thay thế hoặc chuyển theo thời hạn của khóa**. Hiểu sự khác nhau giữa những hành vi đó giúp tránh cache sống mãi ngoài ý muốn, session hết hạn quá sớm, bộ đếm không được dọn hoặc khóa bị xóa sau một thao tác đổi tên.

Redis là kho dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams và các cấu trúc khác. Các quy tắc trong bài chủ yếu áp dụng cho **TTL ở cấp khóa**, bất kể giá trị thuộc kiểu nào. Đây là phần **Thời hạn dữ liệu** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, chuẩn bị cho thiết kế key, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng.

Sau bài học, bạn cần giải thích được khi nào `PERSIST` nên được gọi, lệnh nào giữ TTL hiện có, lệnh nào làm mất TTL, cách bảo toàn TTL bằng `KEEPTTL`, cách kéo dài hoặc rút ngắn hạn bằng `GETEX`/`EXPIRE` và cách kiểm chứng trạng thái bằng `TTL`/`PTTL`.

## 1. Trạng thái thời hạn của một khóa

Redis duy trì dữ liệu của khóa và, nếu có, metadata về **thời điểm khóa sẽ hết hạn**. TTL (*time to live*) là khoảng thời gian **còn lại** tính tới thời điểm đó. Khi thời gian hết, Redis coi khóa là không tồn tại đối với lệnh truy cập; việc dọn bộ nhớ vật lý có thể diễn ra qua cơ chế hết hạn chủ động hoặc khi khóa được truy cập.

```mermaid
flowchart LR
    A[Khóa không tồn tại] -->|SET key value| B[Khóa tồn tại, không TTL]
    B -->|EXPIRE key seconds| C[Khóa tồn tại, có TTL]
    C -->|PERSIST key| B
    C -->|Hết hạn hoặc DEL| A
    B -->|DEL| A
    C -->|SET key value không tùy chọn hạn| B
```

Để biết khóa đang ở trạng thái nào, dùng:

```redis
TTL lab:expire:example
PTTL lab:expire:example
EXISTS lab:expire:example
```

| Kết quả | Ý nghĩa |
| --- | --- |
| `TTL key` trả `-2` | Khóa không tồn tại (bao gồm trường hợp đã hết hạn) |
| `TTL key` trả `-1` | Khóa tồn tại nhưng không đặt hạn |
| `TTL key` trả số nguyên không âm | Số giây còn lại, làm tròn xuống; có thể là `0` khi còn dưới một giây |
| `PTTL key` trả số nguyên không âm | Số mili giây còn lại; cũng dùng `-1`/`-2` với ý nghĩa tương ứng |
| `EXISTS key` trả `1` hoặc `0` | Khóa tồn tại hoặc không; không cho biết khóa có TTL hay không |

Lệnh `TTL` trả **thời gian còn lại**, không phải số giây được đặt ban đầu. Giá trị có thể thay đổi giữa hai lần gọi; không nên viết bài kiểm thử yêu cầu nó luôn đúng bằng 60 ngay sau `EXPIRE 60`. Redis cũng hỗ trợ `EXPIRETIME`/`PEXPIRETIME` để hỏi **mốc thời gian hết hạn tuyệt đối**, khi phiên bản Redis hỗ trợ các lệnh đó.

**Phân biệt expiration và eviction:** hết hạn xuất phát từ thời điểm đã đặt cho khóa; eviction xuất phát từ chính sách bộ nhớ như `allkeys-lru` khi Redis cần giải phóng RAM. Một khóa còn TTL vẫn có thể bị eviction nếu chính sách cho phép. Cũng đừng coi TTL như backup hoặc cơ chế bảo đảm lưu bền: persistence và replication giải quyết những nhu cầu khác.

## 2. PERSIST: xóa thời hạn, giữ nguyên khóa và giá trị

`PERSIST` là lệnh **loại bỏ metadata hết hạn** của một khóa đang tồn tại. Nó **không xóa khóa, không thay đổi kiểu hay giá trị** và không đặt hạn mới.

Cú pháp:

```redis
PERSIST key
```

Giá trị trả về:

| Giá trị | Diễn giải |
| --- | --- |
| `1` | Đã xóa thời hạn của khóa thành công |
| `0` | Không có thời hạn nào để xóa: khóa không tồn tại hoặc đang không có TTL |

Thực hành:

```redis
SET lab:expire:profile:7 "An" EX 120
TTL lab:expire:profile:7
PERSIST lab:expire:profile:7
TTL lab:expire:profile:7
GET lab:expire:profile:7
PERSIST lab:expire:profile:7
```

Kết quả dự kiến: `TTL` đầu tiên là số dương gần 120; `PERSIST` lần đầu trả `1`; `TTL` tiếp theo trả `-1`; `GET` vẫn trả `An`; `PERSIST` lần thứ hai trả `0`. Nếu chờ quá lâu làm khóa hết hạn trước khi gọi `PERSIST`, lần đầu cũng có thể trả `0`.

`PERSIST` áp dụng cho **toàn bộ khóa**: nếu `lab:expire:profile:7` là Hash, Set hoặc Sorted Set, nó cũng gỡ TTL của khóa đó. Không nhầm với các tính năng TTL ở cấp trường Hash có thể có ở những phiên bản Redis mới hơn: `PERSIST` ở đây là thao tác cấp khóa.

### Khi nào PERSIST hữu ích?

- Chuyển một bản ghi tạm thành bản ghi cần giữ lại lâu hơn, **khi đó là quyết định nghiệp vụ có chủ đích**.
- Khôi phục trạng thái một khóa bị đặt TTL nhầm, sau khi xác nhận nó phải được giữ.
- Thực hành phân biệt “khóa hiện có không TTL” với “khóa đã hết hạn”.

Đặc biệt cẩn thận với cache và session: gọi `PERSIST` cho khóa cache có thể khiến dữ liệu cũ không bao giờ tự hết hạn; gỡ TTL của session có thể phá vỡ chính sách hết hạn phiên. Việc giữ khóa lâu dài cũng không đồng nghĩa Redis sẽ không bao giờ mất khóa vì eviction, reset, sự cố hoặc chính sách lưu bền.

## 3. Những lệnh cập nhật giá trị nhưng thường giữ TTL

**Nguyên tắc:** các thao tác chỉ **sửa nội dung của khóa hiện có**, mà không thay thế toàn bộ khóa, thường giữ lại thời điểm hết hạn đã gán. Ví dụ:

| Kiểu dữ liệu | Lệnh thường giữ TTL hiện có | Vì sao cần chú ý? |
| --- | --- | --- |
| String số nguyên | `INCR`, `INCRBY`, `DECR` | Bộ đếm vẫn hết hạn dù giá trị được tăng nhiều lần |
| String | `APPEND`, `SETRANGE` | Chỉnh sửa nội dung hiện có, không phải `SET` thay thế toàn bộ giá trị |
| Hash | `HSET`, `HDEL`, `HINCRBY` | Cập nhật field không tự xóa TTL của Hash |
| List | `LPUSH`, `RPUSH`, `LPOP` | Thao tác trên List vẫn giữ TTL **nếu khóa còn tồn tại** |
| Set | `SADD`, `SREM` | Chỉnh sửa thành viên của Set |
| Sorted Set | `ZADD`, `ZINCRBY`, `ZREM` | Cập nhật score/member không tự làm mới hạn |
| Stream | `XADD`, `XTRIM` | Thêm/cắt bản ghi không tự đặt lại TTL của khóa Stream |

**Ngoại lệ quan trọng:** một lệnh xóa phần tử cuối cùng có thể khiến **toàn bộ khóa bị xóa**; khi đó TTL cũng biến mất vì khóa không còn. Nếu dùng một lệnh trên khóa chưa tồn tại và lệnh đó tạo khóa mới (ví dụ `INCR` hoặc `SADD`), khóa mới thường không tự có TTL. Phải đặt hạn riêng nếu muốn nó tự hết hạn.

Ví dụ:

```redis
SET lab:expire:views 10 EX 90
INCR lab:expire:views
TTL lab:expire:views

HSET lab:expire:user:7 name "An"
EXPIRE lab:expire:user:7 90
HSET lab:expire:user:7 level "intermediate"
TTL lab:expire:user:7

SADD lab:expire:members learner:7
EXPIRE lab:expire:members 90
SADD lab:expire:members learner:8
TTL lab:expire:members
```

Các lần gọi `TTL` tiếp theo sẽ còn thời hạn gần 90 giây, chứ không trở về `-1`. Quan trọng hơn, `INCR`, `HSET`, `SADD` **không tự gia hạn** TTL trở lại 90 giây; đồng hồ vẫn tiếp tục đếm từ lần đặt `EXPIRE` hoặc `SET ... EX`.

## 4. Ghi đè toàn bộ khóa có thể loại bỏ TTL cũ

Lệnh `SET key value` thông thường **thay thế giá trị của khóa** và **xóa TTL đang có**. Đây là một lỗi phổ biến của cache: ứng dụng gọi `SET` để cập nhật payload nhưng quên đặt lại hạn, khiến khóa trở thành vĩnh viễn theo cơ chế expiration.

```redis
SET lab:expire:cache:42 "version-1" EX 120
TTL lab:expire:cache:42
SET lab:expire:cache:42 "version-2"
TTL lab:expire:cache:42
GET lab:expire:cache:42
```

Kết quả: sau `SET` thứ hai, `TTL` trả `-1` và giá trị là `version-2`. Tương tự, những lệnh thay thế toàn bộ giá trị String như `GETSET` hoặc ghi đè bằng `MSET` có thể làm mất hạn cũ của những khóa được ghi lại. Trong ví dụ dùng `MSET`, các khóa không nằm trong danh sách được ghi không bị thay đổi.

Ngược lại, nếu khóa đã có TTL mà bạn dùng `HSET` để thêm một field hoặc `ZADD` để cập nhật score, hạn được giữ lại theo quy tắc ở phần 3. Không nên áp dụng quy tắc của `SET` cho mọi lệnh ghi, cũng không nên giả định mọi lệnh ghi đều giữ TTL.

Một số lệnh tạo lại giá trị cùng với hạn xác định:

```redis
SET lab:expire:cache:42 "version-3" EX 60
TTL lab:expire:cache:42
SET lab:expire:cache:42 "version-4" PX 15000
PTTL lab:expire:cache:42
```

`EX 60` đặt hạn mới theo giây; `PX 15000` đặt hạn mới 15.000 mili giây. Hai thao tác đều **thay thế** hạn trước đó. Các lệnh chuyên biệt như `SETEX` và `PSETEX` cũng ghi giá trị kèm hạn, nhưng với mã mới, `SET` cùng tùy chọn hạn thường giúp gom cú pháp rõ ràng.

## 5. SET KEEPTTL: cập nhật String mà không xóa hạn

Khi muốn ghi đè giá trị String nhưng **giữ nguyên thời điểm hết hạn trước đó**, dùng tùy chọn `KEEPTTL`:

```redis
SET lab:expire:cache:42 "payload-a" EX 120
TTL lab:expire:cache:42
SET lab:expire:cache:42 "payload-b" KEEPTTL
TTL lab:expire:cache:42
GET lab:expire:cache:42
```

`TTL` sau `KEEPTTL` tiếp tục đếm từ thời điểm đã đặt ban đầu, chứ không tự trở về 120 giây. Tùy chọn `KEEPTTL` khác với `EX`, `PX`, `EXAT` và `PXAT`: một bên **giữ** hạn cũ, một bên **thiết lập** hạn mới. Không kết hợp `KEEPTTL` cùng một tùy chọn đặt hạn mới trong cùng lệnh `SET`.

Các tùy chọn hay gặp:

| Cú pháp | Tác động lên TTL |
| --- | --- |
| `SET k v` | Thay giá trị, xóa hạn cũ |
| `SET k v KEEPTTL` | Thay giá trị, giữ hạn cũ nếu khóa đã có |
| `SET k v EX 60` | Thay giá trị, đặt hạn 60 giây |
| `SET k v PX 1500` | Thay giá trị, đặt hạn 1.500 mili giây |
| `SET k v EXAT 1893456000` | Đặt **mốc hết hạn tuyệt đối** theo giây Unix |
| `SET k v PXAT 1893456000000` | Đặt **mốc hết hạn tuyệt đối** theo mili giây Unix |
| `SET k v NX EX 60` | Chỉ tạo khi khóa chưa tồn tại; đặt TTL nếu tạo thành công |
| `SET k v XX KEEPTTL` | Chỉ ghi khi khóa đang tồn tại; giữ hạn cũ |

Các timestamp ở bảng chỉ minh họa cú pháp, không phải mốc khuyến nghị cho dữ liệu đang chạy. Nếu truyền mốc thời gian đã qua, khóa có thể bị coi là hết hạn ngay. `NX` và `XX` là các điều kiện ghi loại trừ nhau, không dùng đồng thời. Khi điều kiện ghi không thỏa mãn, Redis không thay đổi giá trị lẫn TTL của khóa.

**Chú ý khi dùng Java client:** API cho `SET` có thể đặt tên tùy chọn thành `SetParams`, `SetArgs` hoặc cấu trúc tương tự tùy Jedis, Lettuce hay phiên bản thư viện. Cần kiểm tra lệnh thực sự được gửi đến Redis; một lời gọi `set(key, value)` đơn giản thường làm mất TTL dù trước đó khóa được tạo bằng `setex`.

## 6. EXPIRE, PEXPIRE và các điều kiện gia hạn/rút hạn

`EXPIRE` đặt thời hạn tương đối tính bằng **giây**, `PEXPIRE` tính bằng **mili giây**. `EXPIREAT`/`PEXPIREAT` nhận mốc thời gian tuyệt đối theo giây/mili giây Unix.

```redis
SET lab:expire:job "pending"
EXPIRE lab:expire:job 60
TTL lab:expire:job
PEXPIRE lab:expire:job 15000
PTTL lab:expire:job
```

Đặt `EXPIRE` lần nữa sẽ **thay thời điểm hết hạn** hiện tại, không cộng thêm số giây vào TTL cũ. Lệnh trả `1` khi đặt hạn thành công và `0` khi không thể đặt hạn (ví dụ khóa không tồn tại hoặc điều kiện không thỏa mãn). Giá trị hạn tương đối bằng 0 hoặc âm, hoặc mốc hết hạn tuyệt đối trong quá khứ, sẽ làm khóa bị xóa ngay thay vì giữ khóa với một “TTL âm”.

Từ Redis 7, `EXPIRE`/`PEXPIRE`/`EXPIREAT`/`PEXPIREAT` hỗ trợ một số **tùy chọn điều kiện**:

| Tùy chọn | Ý nghĩa | Ví dụ mục đích |
| --- | --- | --- |
| `NX` | Chỉ đặt hạn khi khóa **chưa có** hạn | Gắn TTL lần đầu, tránh làm mới hạn sẵn có |
| `XX` | Chỉ đặt hạn khi khóa **đã có** hạn | Không vô tình làm một khóa vĩnh viễn thành tạm |
| `GT` | Chỉ đặt khi hạn mới **muộn hơn** hạn hiện tại | Gia hạn nhưng không rút ngắn |
| `LT` | Chỉ đặt khi hạn mới **sớm hơn** hạn hiện tại | Rút ngắn nhưng không gia hạn |

`GT` và `LT` xem khóa không có TTL như có hạn **vô hạn**. Do đó `EXPIRE key 60 GT` không đặt TTL lên một khóa vĩnh viễn, còn `EXPIRE key 60 LT` có thể đặt hạn cho nó. Không kết hợp `NX` với `XX`, `GT` hoặc `LT`; `GT` và `LT` cũng loại trừ nhau.

Thí nghiệm nhỏ trên một khóa:

```redis
SET lab:expire:conditional "value"
EXPIRE lab:expire:conditional 60 NX
EXPIRE lab:expire:conditional 120 NX
EXPIRE lab:expire:conditional 120 GT
EXPIRE lab:expire:conditional 30 LT
TTL lab:expire:conditional
```

Trong điều kiện thao tác nhanh, các lệnh `EXPIRE` lần lượt trả `1`, `0`, `1`, `1`. TTL cuối gần 30 giây. Thử `PERSIST` trước rồi gọi `EXPIRE ... GT` để kiểm chứng quy tắc hạn vô hạn.

## 7. GETEX: đọc đồng thời điều chỉnh thời hạn

`GETEX` đọc **giá trị String** và có thể **thay đổi hạn trong cùng một lệnh**. Cú pháp:

```text
GETEX key [EX seconds | PX milliseconds | EXAT unix-seconds | PXAT unix-milliseconds | PERSIST]
```

Ví dụ gia hạn session ở mỗi lần được truy cập:

```redis
SET lab:expire:session:7 "active" EX 60
TTL lab:expire:session:7
GETEX lab:expire:session:7 EX 60
TTL lab:expire:session:7
```

`GETEX ... EX 60` đọc giá trị rồi đặt lại hạn **60 giây kể từ lệnh GETEX**, nên có thể làm mới thời gian hết hạn khi có hoạt động. Không nhầm với `GET` thường: `GET` chỉ đọc và **không thay đổi** thời gian hết hạn. Redis còn có:

```redis
GETEX lab:expire:session:7 PERSIST
TTL lab:expire:session:7
```

Trong ví dụ, `GETEX ... PERSIST` vừa trả về `active` vừa **gỡ TTL**: `TTL` trở thành `-1`. Đây là hành vi dễ bị bỏ sót nếu mục tiêu là session phải có thời hạn. `GETEX` đòi hỏi khóa kiểu String (hoặc khóa chưa tồn tại); nếu khóa là Hash/List, lệnh sẽ báo `WRONGTYPE`.

### Gia hạn phiên có thật sự phù hợp?

Một phiên đăng nhập có thể có hai giới hạn: **idle timeout** (hết hạn nếu không hoạt động) và **absolute lifetime** (hết hạn bắt buộc sau một thời điểm). Nếu cứ gọi `GETEX ... EX 60` mỗi request, khóa có thể tồn tại rất lâu miễn người dùng liên tục truy cập. Khi nghiệp vụ yêu cầu hạn tuyệt đối, ứng dụng phải giữ và kiểm tra hạn đó riêng rồi không gia hạn vượt quá ngưỡng được phép.

Tương tự, tự động gia hạn TTL của cache sau **mỗi lần đọc** có thể khiến dữ liệu ít được làm mới nhưng thường được truy cập luôn giữ giá trị cũ. Cache cần chính sách **độ tươi** và invalidation, không chỉ TTL trượt (*sliding expiration*).

## 8. Đổi tên, sao chép và khôi phục khóa ảnh hưởng TTL thế nào?

Không chỉ lệnh ghi giá trị mới thay đổi vòng đời. Một số thao tác **chuyển khóa** còn chuyển hoặc thay thế thời hạn:

| Lệnh | Hành vi TTL chính |
| --- | --- |
| `RENAME source destination` | Chuyển cả giá trị và TTL của `source` sang `destination`; nếu đích đã tồn tại, trạng thái đích bị thay bởi nguồn |
| `RENAMENX source destination` | Chỉ đổi tên khi đích chưa tồn tại; nếu không đổi, TTL của hai khóa giữ nguyên |
| `COPY source destination [REPLACE]` | Sao chép giá trị và metadata TTL sang khóa đích; nguồn vẫn còn |
| `MOVE key db` | Nếu chuyển thành công sang database khác, khóa mang theo TTL; lệnh không dùng để chuyển tùy ý giữa các node Cluster |
| `DEL`/`UNLINK` | Xóa khóa (hoặc gỡ khỏi keyspace), do đó cũng mất TTL |
| `DUMP` kết hợp `RESTORE` | Payload từ `DUMP` không chứa thời hạn; `RESTORE` nhận TTL riêng tính bằng mili giây hoặc tùy chọn `ABSTTL` |

Thử nghiệm đổi tên và sao chép trên hai nhóm khóa riêng:

```redis
SET lab:expire:rename:source "old-value" EX 90
SET lab:expire:rename:dest "previous-dest" EX 300
RENAME lab:expire:rename:source lab:expire:rename:dest
TTL lab:expire:rename:dest
TTL lab:expire:rename:source

SET lab:expire:copy:source "copy-me" EX 120
COPY lab:expire:copy:source lab:expire:copy:dest
TTL lab:expire:copy:source
TTL lab:expire:copy:dest
```

Sau `RENAME`, TTL đích gần 90 giây, còn tên nguồn không tồn tại (`-2`). TTL đích cũ 300 giây đã bị thay thế theo khóa nguồn. Sau `COPY`, cả nguồn lẫn đích tồn tại và có TTL còn lại gần 120 giây (không nhất thiết bằng nhau từng giây).

Trong Redis Cluster, các thao tác đa khóa như `RENAME`/`COPY` còn chịu ràng buộc về hash slot. Đừng thiết kế quy trình chuyển khóa giữa các shard tùy ý chỉ dựa vào hành vi của Redis đơn node.

## 9. Tranh chấp đồng thời: INCR rồi EXPIRE có thực sự an toàn?

Một mẫu thiết kế phổ biến là đếm số request của người dùng trong một cửa sổ:

```text
INCR rate:user:7
EXPIRE rate:user:7 60
```

Nếu `EXPIRE` được gọi **ở mọi request**, thời hạn lại trở về 60 giây sau mỗi lần tăng, khiến cửa sổ bị kéo dài liên tục. Nếu chỉ gọi `EXPIRE` khi `INCR` trả `1`, vẫn tồn tại khoảng trống giữa hai lệnh: tiến trình có thể lỗi sau `INCR` mà chưa kịp đặt TTL. Khi đó bộ đếm có thể sống vô thời hạn. Hai lời gọi độc lập cũng không phải giao dịch nguyên tử.

Một ví dụ **Lua script chạy trong Redis** để tăng bộ đếm và đặt hạn lần đầu trong cùng thao tác:

```lua
-- KEYS[1]: key bộ đếm, ví dụ lab:expire:rate:user:7
-- ARGV[1]: TTL giây, ví dụ 60
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
```

Ví dụ thực hiện trực tiếp từ **redis-cli tương tác**:

```redis
EVAL "local n = redis.call('INCR', KEYS[1]); if n == 1 then redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1])); end; return n" 1 lab:expire:rate:user:7 60
TTL lab:expire:rate:user:7
```

Vì script hoạt động nguyên tử trên server, lệnh từ client khác không chen vào giữa `INCR` và `EXPIRE` của script. Trong Redis Cluster, script thao tác nhiều khóa cần tuân thủ quy tắc hash slot; ví dụ này chỉ dùng một khóa.

Script minh họa **cửa sổ cố định bắt đầu khi bộ đếm được tạo**. Nó chưa xử lý đầy đủ giới hạn tần suất production, như burst ở ranh giới cửa sổ, request retry, clock, chiến lược khi Redis không sẵn sàng hoặc trường hợp khóa có dữ liệu sai/TTL bị gỡ trước đó. Nên dùng test đồng thời và các metric khi đưa vào hệ thống thật.

## 10. Bài lab tổng hợp về vòng đời khóa

Chạy các nhóm lệnh dưới đây trên **Redis dành riêng cho thực hành**, bằng `redis-cli`. Để dễ quan sát, dùng các khóa thuộc namespace `lab:expire:`. Các lệnh có thể chạy lại sau khi xóa những khóa này; không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung.

### A. Phân biệt PERSIST, SET và KEEPTTL

```redis
SET lab:expire:demo:a "v1" EX 180
TTL lab:expire:demo:a
PERSIST lab:expire:demo:a
TTL lab:expire:demo:a
EXPIRE lab:expire:demo:a 90
SET lab:expire:demo:a "v2"
TTL lab:expire:demo:a
EXPIRE lab:expire:demo:a 90
SET lab:expire:demo:a "v3" KEEPTTL
TTL lab:expire:demo:a
```

Kết quả cần giải thích: `PERSIST` xóa hạn; `SET ... "v2"` không kèm tùy chọn hạn cũng xóa TTL; `SET ... KEEPTTL` giữ hạn mà `EXPIRE 90` vừa đặt.

### B. So sánh cập nhật field và đọc gia hạn hạn

```redis
HSET lab:expire:demo:hash field1 one
EXPIRE lab:expire:demo:hash 90
HSET lab:expire:demo:hash field2 two
TTL lab:expire:demo:hash

SET lab:expire:demo:session "online" EX 60
GET lab:expire:demo:session
TTL lab:expire:demo:session
GETEX lab:expire:demo:session EX 60
TTL lab:expire:demo:session
GETEX lab:expire:demo:session PERSIST
TTL lab:expire:demo:session
```

Hãy chỉ ra: `HSET` giữ TTL của Hash; `GET` không gia hạn; `GETEX ... EX 60` gia hạn; `GETEX ... PERSIST` gỡ hạn của String session.

### C. Kiểm tra điều kiện và việc hết hạn ngay

```redis
SET lab:expire:demo:condition "x"
EXPIRE lab:expire:demo:condition 120 NX
EXPIRE lab:expire:demo:condition 30 LT
EXPIRE lab:expire:demo:condition 120 GT
TTL lab:expire:demo:condition
EXPIRE lab:expire:demo:condition 0
EXISTS lab:expire:demo:condition
TTL lab:expire:demo:condition
```

Trong ví dụ này `EXPIRE ... 0` khiến khóa biến mất ngay; hai lệnh cuối trả `0` và `-2`. Cần phân biệt việc khóa **đã bị xóa** với khóa đang tồn tại và **không có hạn** (TTL = `-1`).

### D. Dọn đúng dữ liệu của bài

```redis
UNLINK lab:expire:profile:7 lab:expire:views lab:expire:user:7 lab:expire:members lab:expire:cache:42 lab:expire:job lab:expire:conditional lab:expire:session:7 lab:expire:rename:source lab:expire:rename:dest lab:expire:copy:source lab:expire:copy:dest lab:expire:rate:user:7 lab:expire:demo:a lab:expire:demo:hash lab:expire:demo:session lab:expire:demo:condition
```

`UNLINK` gỡ các khóa được chỉ định và giải phóng bộ nhớ theo cơ chế phù hợp; giá trị trả về là số khóa thực sự được gỡ, có thể nhỏ hơn danh sách vì một số khóa đã hết hạn. Việc đưa tất cả tên khóa lab vào một danh sách giúp tránh xóa nhầm dữ liệu khác trên Redis. Nếu thực hành mở rộng tạo thêm khóa mới, phải xác nhận các khóa đó thuộc mình trước khi dọn.

## 11. Lỗi thường gặp trong ứng dụng Java và cách kiểm chứng

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Cache không bao giờ hết hạn sau lần cập nhật | `SET` mới ghi đè nhưng không có `EX`/`PX`/`KEEPTTL` | Thiết kế một policy TTL rõ ràng cho mỗi đường ghi; kiểm tra `TTL` sau cập nhật |
| Session sống mãi dù đã cấu hình idle timeout | `PERSIST` hoặc `GETEX ... PERSIST` được gọi nhầm | Kiểm tra điểm gọi Redis và chính sách hết hạn phiên |
| Hash hết hạn giữa lúc ứng dụng đang bổ sung field | `HSET` giữ nguyên TTL cũ, không tự gia hạn | Xác định có cần `EXPIRE` khi cập nhật hay chỉ giữ hạn ban đầu |
| Bộ đếm mới tạo không có TTL | `INCR` tạo khóa rồi ứng dụng lỗi trước `EXPIRE` | Dùng script/function hoặc chiến lược nguyên tử phù hợp |
| Khóa bị xóa sau lệnh đặt TTL | `EXPIRE 0`, `PEXPIRE 0` hoặc mốc `EXPIREAT` đã qua | Kiểm tra giá trị thời gian và đơn vị giây/mili giây |
| Sau `RENAME`, hạn ở đích khác dự kiến | TTL của nguồn chuyển sang đích, thay TTL của đích cũ | Kiểm tra TTL trước/sau thao tác và mục đích đổi tên |
| TTL ở client khác nhau đôi chút | Có thời gian trôi qua giữa các lần gọi hoặc độ trễ mạng | Kiểm tra theo **khoảng hợp lý**, dùng `PTTL` khi cần độ phân giải nhỏ |
| Khóa biến mất trước hạn | Eviction, xóa thủ công, reset hoặc cơ chế ứng dụng khác | Kiểm tra memory policy, metric eviction và log đường ghi |

Một ứng dụng Java thường có nhiều điểm ghi cùng khóa: API tạo mới dùng `SET ... EX`, job đồng bộ dùng `SET`, request đọc dùng `GETEX` và tác vụ dọn dùng `PERSIST` hoặc `DEL`. Chỉ cần một điểm ghi không tuân theo chính sách TTL, vòng đời khóa sẽ khác với thiết kế. Nên tập trung cách tạo/cập nhật key trong một lớp truy cập Redis có quy tắc rõ ràng, kiểm tra sau từng thao tác quan trọng và giám sát các trường hợp `TTL = -1` bất thường cho nhóm khóa bắt buộc có hạn.

**Lưu ý về persistence:** Redis có thể lưu metadata thời điểm hết hạn vào dữ liệu bền theo cơ chế phù hợp; restart không đồng nghĩa TTL được bắt đầu lại từ giá trị ban đầu. Khóa đã qua thời điểm hết hạn khi tải lại sẽ không được coi là dữ liệu còn hợp lệ. Do đó khi kiểm thử phục hồi RDB/AOF, phải phân biệt lỗi lưu bền với việc khóa đã hết hạn đúng thiết kế.

## 12. Câu hỏi tự kiểm tra

1. Sau `SET k v EX 60`, gọi `PERSIST k` hai lần liên tiếp sẽ nhận những kết quả nào? Vì sao `GET k` vẫn đọc được giá trị?
2. Một ứng dụng gọi `SET k "new"` để làm mới cache đang có TTL. TTL sẽ thay đổi thế nào? Có thể dùng những cú pháp `SET` nào để **giữ** hoặc **thay hạn**?
3. Vì sao `HSET` có thể cập nhật Hash mà không xóa TTL, trong khi `SET` thông thường có thể xóa TTL?
4. `GET k`, `GETEX k EX 60` và `GETEX k PERSIST` khác nhau như thế nào với vòng đời session?
5. Khi nào `EXPIRE key 120 GT` thất bại dù khóa vẫn tồn tại? Khác biệt giữa `NX`, `XX`, `GT` và `LT`?
6. Tại sao `RENAME source dest` có thể làm đổi TTL của `dest` mà ứng dụng không gọi `EXPIRE dest`?
7. Nếu nhiều Java instance cùng gọi `INCR` rồi `EXPIRE`, những vấn đề nào có thể xảy ra? Đặt logic trong một script giúp giải quyết điểm nào?
8. Khi `TTL` trả `-2`, có thể khẳng định khóa đã bị eviction không? Cần kiểm tra những nguyên nhân nào khác?

**Ghi nhớ:** `PERSIST` chỉ **gỡ thời hạn**, không xóa dữ liệu. Những lệnh sửa nội dung như `INCR`, `HSET` hoặc `SADD` thường **giữ hạn hiện có**; `SET` thông thường **xóa hạn cũ**, còn `SET ... KEEPTTL` **giữ** và `SET ... EX/PX` **thay** hạn. `GETEX` vừa đọc vừa điều chỉnh hạn, `EXPIRE` có thể đặt điều kiện `NX`/`XX`/`GT`/`LT`, còn `RENAME`/`COPY` mang theo metadata TTL theo quy tắc của lệnh. Hiểu vòng đời của khóa qua từng thao tác là nền tảng để thiết kế cache, session, bộ đếm và hệ thống Redis đáng tin cậy.
