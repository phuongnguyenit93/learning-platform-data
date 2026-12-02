# HINCRBY và HINCRBYFLOAT trong Redis Hash

> **Chương:** Hash  
> **Phạm vi:** Redis Hash trong hệ thống khóa–giá trị; bộ đếm số nguyên, chỉ số số thực, tính nguyên tử, kiểu dữ liệu, thời hạn dữ liệu, quản lý tải và truy cập từ Java Jedis.

Một Redis Hash lưu nhiều cặp **field → value** dưới một key. Các value được lưu dưới dạng chuỗi, nhưng Redis có thể diễn giải nội dung của một field như số để thực hiện phép cộng ngay tại server. Hai lệnh quan trọng là **`HINCRBY`** cho số nguyên và **`HINCRBYFLOAT`** cho số thực. Chúng hữu ích khi một bản ghi có nhiều bộ đếm, ví dụ lượt xem, số lỗi, lượt mua hàng hoặc chỉ số đo có phần thập phân.

Thay vì đọc số về Java, cộng rồi ghi lại, hai lệnh thực hiện việc **đọc giá trị hiện tại, cộng một lượng và lưu kết quả trong một thao tác Redis**. Điều này vừa giảm round-trip, vừa tránh lỗi mất cập nhật thường gặp khi nhiều request cùng tăng một field. Tuy nhiên, nguyên tử của một lần tăng không tự đảm bảo toàn bộ quy trình nghiệp vụ đúng một lần, không ngăn việc giảm thành số âm và không thay thế kiểm soát TTL, kiểu dữ liệu hay giới hạn tải.

Sau khi học, bạn có thể:

- Giải thích cú pháp, điều kiện tạo key/field và giá trị trả về của hai lệnh.
- Chọn kiểu số nguyên hoặc số thực phù hợp và phát hiện lỗi định dạng, tràn số, số không hữu hạn.
- Phân biệt atomic increment với quy trình `HGET → tính toán → HSET`.
- Phân tích ảnh hưởng của key TTL, field TTL, thao tác ghi đè và thời điểm dữ liệu hết hạn.
- Thiết kế bộ đếm theo user, nhóm số liệu và cửa sổ thời gian, có cách chống lặp khi retry.
- Dùng Java Jedis để cập nhật, kiểm tra kết quả và đo các chỉ số vận hành.

## 1. Hash là một nhóm field dưới cùng một key

Ví dụ biểu diễn bộ đếm cho một người dùng:

```text
Key: stats:user:17                  (Redis Hash)
├── page_views      → "120"
├── purchases       → "8"
├── refunds         → "1"
└── avg_load        → "0.75"
```

Những giá trị này là **field trong cùng một key**, không phải bốn Redis key độc lập. Ta có thể đọc, ghi và tăng từng field:

```redis
HSET stats:user:17 page_views 120 purchases 8 refunds 1 avg_load 0.75
HGET stats:user:17 page_views
HINCRBY stats:user:17 page_views 1
HINCRBYFLOAT stats:user:17 avg_load 0.05
```

Tên key chọn đơn vị cần lưu chung, còn tên field chọn phép đo. Một Hash có thể chứa vài field hoặc rất nhiều field; không nên mặc định mọi kiểu số đều thích hợp đặt trong một Hash lớn.

### 1.1. Khi nào dùng Hash thay vì nhiều String key?

| Cách lưu | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Một String key cho mỗi bộ đếm | `INCRBY stats:user:17:views 1` | TTL theo từng key, số key nhiều hơn |
| Nhiều field trong một Hash | `HINCRBY stats:user:17 views 1` | Nhóm field theo một đối tượng, key TTL dùng chung |
| Một chuỗi JSON chứa mọi chỉ số | `GET` rồi `SET` JSON mới | Khó cập nhật một bộ đếm cạnh tranh nếu chỉ đọc–ghi thông thường |

Hash phù hợp khi những field liên quan cùng một thực thể, cùng phạm vi sở hữu, và số field có thể kiểm soát được. Nếu cần mỗi bộ đếm hết hạn độc lập, phải xét tính năng **hash field expiration** của phiên bản Redis hoặc đổi cách chia key.

## 2. HINCRBY: tăng hoặc giảm field số nguyên

Cú pháp:

```redis
HINCRBY key field increment
```

- `key`: tên Redis key chứa Hash.
- `field`: field cần cập nhật.
- `increment`: **số nguyên có dấu**, dương để tăng, âm để giảm; `0` là thao tác cộng không.

Ví dụ trên một Redis test:

```redis
HSET lab:hash:005:stats views 10 errors 3
HINCRBY lab:hash:005:stats views 5
HINCRBY lab:hash:005:stats errors -1
HINCRBY lab:hash:005:stats new_visitors 1
HMGET lab:hash:005:stats views errors new_visitors
```

Kết quả mong đợi cho ba lần tăng:

```text
HINCRBY views 5         → 15
HINCRBY errors -1       → 2
HINCRBY new_visitors 1  → 1
HMGET ...               → ["15", "2", "1"]
```

Kết quả trực tiếp của `HINCRBY` là **giá trị số nguyên mới của field**. `HGET` hoặc `HMGET` sau đó đọc lại nội dung dưới dạng String.

### 2.1. Key hoặc field chưa tồn tại

Redis tự xử lý những trường hợp sau:

| Trước lệnh | Ví dụ thao tác | Sau lệnh |
| --- | --- | --- |
| Hash key chưa tồn tại | `HINCRBY newhash clicks 1` | Tạo key kiểu Hash, field `clicks = 1` |
| Hash đã có nhưng field chưa tồn tại | `HINCRBY stats downloads 7` | Field được coi có giá trị ban đầu `0` rồi tăng thành `7` |
| Field có chuỗi số nguyên hợp lệ | `HINCRBY stats views -3` | Lưu số nguyên mới |
| Field có nội dung không phải số nguyên | `HINCRBY stats name 1` | Trả lỗi; không phải phép nối chuỗi |
| Key đang chứa String, List, Set... | `HINCRBY not_a_hash views 1` | Lỗi `WRONGTYPE` |

Ví dụ tự kiểm tra:

```redis
HINCRBY lab:hash:005:fresh items 4
TYPE lab:hash:005:fresh
HGET lab:hash:005:fresh items
TTL lab:hash:005:fresh
```

Hash mới được tạo có field `items = "4"`. Nếu không có thao tác đặt thời hạn, key mới thường có `TTL = -1`, nghĩa là tồn tại không giới hạn bởi TTL.

### 2.2. Giới hạn số nguyên 64 bit và lỗi tràn

`HINCRBY` chấp nhận giá trị trong miền số nguyên có dấu 64 bit:

```text
Min = -9,223,372,036,854,775,808
Max =  9,223,372,036,854,775,807
```

Nếu phép cộng cho kết quả nằm ngoài giới hạn, Redis trả lỗi **overflow**. Không có cơ chế mặc định tự quay về 0 hoặc bão hòa tại giá trị lớn nhất.

Thử trên key riêng trong môi trường học:

```redis
HSET lab:hash:005:bounds amount 9223372036854775807
HINCRBY lab:hash:005:bounds amount 1
HGET lab:hash:005:bounds amount
```

Lệnh tăng dự kiến trả lỗi tràn số; giá trị cũ vẫn phải được quan sát/kiểm tra sau lỗi. Trong ứng dụng Java, đừng ép kết quả xuống `int` 32 bit nếu dữ liệu thực tế có thể vượt miền số nguyên 32 bit; phương thức Jedis tương ứng thường làm việc với `long`/`Long`.

### 2.3. Field chứa "12.5" không phải số nguyên

`HINCRBY` không tự làm tròn field dạng thập phân:

```redis
HSET lab:hash:005:invalid count "12.5"
HINCRBY lab:hash:005:invalid count 1
```

Kết quả là lỗi vì chuỗi hiện tại không được diễn giải như một số nguyên hợp lệ. Nếu schema yêu cầu một bộ đếm integer, phải ngăn client khác ghi giá trị không đúng định dạng vào cùng field. Với số thực, xét `HINCRBYFLOAT`.

## 3. HINCRBYFLOAT: tăng hoặc giảm field số thực

Cú pháp:

```redis
HINCRBYFLOAT key field increment
```

Lệnh này diễn giải giá trị hiện tại và `increment` như số thực, thực hiện phép cộng và lưu kết quả. `increment` âm dùng để giảm. Key hoặc field chưa tồn tại được khởi tạo tương tự từ giá trị ban đầu `0`.

```redis
HSET lab:hash:005:measure temperature 21.5
HINCRBYFLOAT lab:hash:005:measure temperature 0.25
HINCRBYFLOAT lab:hash:005:measure temperature -1.1
HINCRBYFLOAT lab:hash:005:measure humidity 0.5
HMGET lab:hash:005:measure temperature humidity
```

Kết quả về mặt giá trị toán học của các bước là:

```text
temperature: 21.5 → 21.75 → 20.65
humidity:    (missing) → 0.5
```

Trong Redis, phản hồi `HINCRBYFLOAT` là **bulk string** biểu diễn số mới, ví dụ `"20.65"`, chứ không phải RESP integer reply. Client Java có thể chuyển giá trị này thành `double`. Đừng so sánh toàn bộ hệ thống dựa trên giả định rằng mọi chuỗi số thực đều có cùng cách viết dấu chấm, số chữ số hoặc số 0 cuối.

### 3.1. Số thực và độ chính xác

Với số thực, cần phân biệt:

- **Giá trị mong đợi theo toán học:** cộng `0.1 + 0.2` cho `0.3`.
- **Biểu diễn máy tính:** phép tính dấu phẩy động có thể phát sinh sai số làm tròn rất nhỏ.
- **Chuỗi Redis trả về:** Redis chuẩn hóa kết quả về biểu diễn chuỗi số để lưu/trao đổi, nhưng việc đó không biến số thực thành số thập phân chính xác tuyệt đối cho mọi nghiệp vụ.

Số thực thuận tiện cho nhiệt độ, tỷ lệ, phép đo và giá trị thống kê chấp nhận sai số đã định nghĩa. Với **tiền tệ hoặc số liệu phải đúng từng đơn vị nhỏ**, nên ưu tiên số nguyên theo đơn vị nhỏ nhất: đồng, xu, cent… và `HINCRBY`. Không dùng float để đại diện một số tiền mà mọi phép cộng/trừ phải đúng tuyệt đối.

Ví dụ:

```text
price_vnd      = 125000         → HINCRBY, số nguyên đồng
amount_cents   = 1299           → HINCRBY, số nguyên cent
cpu_load       = 0.875          → HINCRBYFLOAT nếu nghiệp vụ cho phép
sensor_offset  = -0.125         → HINCRBYFLOAT nếu có quy tắc làm tròn
```

### 3.2. Sai kiểu, chuỗi không chuyển thành số và số không hữu hạn

Lệnh có thể trả lỗi nếu:

1. `key` chứa dữ liệu khác kiểu Hash.
2. Nội dung của `field` không chuyển được thành số thực hợp lệ.
3. `increment` không chuyển được thành số thực hợp lệ.
4. Phép toán tạo ra kết quả không hợp lệ như NaN hoặc vô cực.

`HINCRBYFLOAT` không được xem là cách hợp thức hóa dữ liệu bẩn. Ví dụ:

```redis
HSET lab:hash:005:badfloat ratio "unknown"
HINCRBYFLOAT lab:hash:005:badfloat ratio 0.25
```

Điều kiện đầu vào phải được kiểm tra ở biên API, nhưng vẫn phải xử lý lỗi Redis vì dữ liệu có thể bị một writer khác sửa sau khi client kiểm tra.

### 3.3. Replication và AOF của phép cộng số thực

Redis ghi nhận kết quả số thực và khi lan truyền thao tác `HINCRBYFLOAT` tới replica hoặc Append Only File, Redis sử dụng một thao tác tương đương `HSET` chứa giá trị đã tính. Cơ chế này nhằm tránh khác biệt của phép tính dấu phẩy động trên các môi trường thực thi khi phục hồi hoặc nhân bản dữ liệu.

Điều đó **không có nghĩa** một hệ thống dùng replica bất đồng bộ có thể đọc được mọi giá trị mới ngay lập tức sau khi primary phản hồi. Độ trễ replication, failover và chính sách lưu bền vẫn phải được phân tích riêng.

## 4. So sánh hai lệnh

| Tiêu chí | `HINCRBY` | `HINCRBYFLOAT` |
| --- | --- | --- |
| Dữ liệu số | Số nguyên có dấu 64 bit | Số thực |
| Increment | Số nguyên âm, dương hoặc 0 | Số thực âm, dương hoặc 0 |
| Key chưa tồn tại | Tạo Hash mới | Tạo Hash mới |
| Field chưa tồn tại | Dùng giá trị ban đầu `0` | Dùng giá trị ban đầu `0` |
| Giá trị trả về | RESP integer | Bulk string |
| Lỗi điển hình | Sai kiểu; không phải integer; overflow | Sai kiểu; không phải float; NaN/Infinity |
| Độ phức tạp mô tả | `O(1)` | `O(1)` |
| Use case | Lượt xem, số lần gọi, tiền theo đơn vị nhỏ | Giá trị đo, tỷ lệ, đại lượng chấp nhận làm tròn |
| Tính nguyên tử mỗi lần gọi | Có trên một Redis node | Có trên một Redis node |
| TTL tự động tạo cho key mới | Không | Không |

**`O(1)` không đồng nghĩa không có chi phí.** Redis vẫn phải phân tích và tạo giá trị số, điều phối lệnh và truyền phản hồi. Một Hash quá lớn, một hot key hoặc hàng trăm nghìn lần tăng/giây vẫn có thể tạo áp lực lên một Redis node.

## 5. Tại sao một lần tăng là nguyên tử?

Hãy so sánh hai cách cập nhật lượt truy cập.

**Cách không an toàn khi nhiều client chạy song song:**

```text
Client A: HGET stats views  → "10"
Client B: HGET stats views  → "10"
Client A: HSET stats views 11
Client B: HSET stats views 11
Kết quả cuối: 11, trong khi có hai lần tăng → mất một cập nhật
```

**Cách dùng lệnh tăng nguyên tử:**

```redis
HINCRBY stats views 1
```

Khi cả A và B gửi thao tác này lên cùng Redis node, mỗi lần tăng được thực thi như một lệnh độc lập, có thứ tự, và trong điều kiện không có thao tác khác can thiệp, kết quả cuối tăng thêm 2. Không cần tạo khóa ứng dụng chỉ để bảo vệ một lần cộng vào field.

### 5.1. Phạm vi nguyên tử có giới hạn

Nguyên tử của `HINCRBY`/`HINCRBYFLOAT` **chỉ bao phủ một lần cập nhật một field**. Các trường hợp sau cần phân tích riêng:

- Tăng `successful` và tăng `total` là **hai lệnh** nếu gọi hai lần; client khác có thể đọc trạng thái ở giữa.
- Đọc field, kiểm tra quota rồi trừ 1 bằng `HINCRBY ... -1` là **hai bước**; client khác có thể vượt quota trong khoảng chờ.
- Gọi Redis rồi ghi dữ liệu liên quan vào PostgreSQL/Kafka không tạo transaction phân tán.
- Một lần tăng được Redis thực thi không đồng nghĩa kết quả đã đồng bộ trên replica hoặc ghi chắc chắn xuống đĩa theo mọi cấu hình.

Nếu nhiều lệnh Redis trên cùng node phải thực thi liên tiếp không xen kẽ, cân nhắc `MULTI`/`EXEC`; nếu cần điều kiện dựa trên giá trị hiện tại trong một thao tác, xét Redis Lua script hoặc Function. Không dùng pipeline để thay thế bảo đảm nguyên tử.

### 5.2. Ví dụ quota: không được âm

Giả sử `quota:user:17 available` bằng 1 và có hai request cùng muốn trừ 1. Nếu mỗi request làm:

```text
HGET quota:user:17 available
if current > 0:
    HINCRBY quota:user:17 available -1
```

cả hai có thể cùng đọc 1 và sau đó trừ thành -1. `HINCRBY` là nguyên tử riêng lẻ, nhưng điều kiện `current > 0` đã được kiểm tra ngoài Redis.

Một cách triển khai là dùng script để **đọc, kiểm tra và cập nhật trong một lần chạy**. Ví dụ Lua dành cho quota nhỏ, không vượt ngưỡng số nguyên an toàn của Lua khi chuyển qua `tonumber`:

```lua
-- KEYS[1]: key của Hash, ARGV[1]: field cần trừ.
-- Chỉ trừ đúng 1 đơn vị nếu hiện tại >= 1.
local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = tonumber(raw or '0')
if current == nil or current < 1 or current ~= math.floor(current) then
    return redis.error_reply('NO_AVAILABLE_QUOTA')
end
return redis.call('HINCRBY', KEYS[1], ARGV[1], -1)
```

Đây là **mô hình minh họa** cho quota integer nhỏ; khi cần giá trị gần biên 64 bit, không được dùng `tonumber` một cách thiếu kiểm soát vì giới hạn chính xác số nguyên của môi trường Lua. Nếu quota là dữ liệu nghiệp vụ quan trọng, còn phải xử lý idempotency khi request bị retry, lỗi giữa các hệ thống và cách cấp lại quota.

## 6. Trả kết quả mới không có nghĩa đúng một lần từ góc nhìn client

Giả sử một service gửi:

```redis
HINCRBY stats:order:17 processed 1
```

Redis đã xử lý lệnh, nhưng kết nối bị ngắt **trước khi Java nhận được phản hồi**. Java chỉ thấy timeout. Nếu client tự động retry, số `processed` có thể tăng thêm 1 lần nữa. Tính nguyên tử của mỗi lệnh **không giải quyết tính đúng-một-lần theo nghiệp vụ**.

| Loại thao tác | Khi retry sau timeout | Cần làm gì? |
| --- | --- | --- |
| Tăng số lượt xem dùng cho thống kê gần đúng | Có thể chấp nhận trùng một lượng nhỏ | Xác định và ghi rõ độ chính xác yêu cầu |
| Tăng số hàng đã xử lý/billing | Trùng có thể làm sai sổ sách | Gắn idempotency key/event ID và dedup |
| Trừ quota có giới hạn | Có thể trừ hai lần cho một request | Kiểm tra request ID nguyên tử cùng cập nhật quota |
| Tăng chỉ số đo thời gian thực | Tùy mục tiêu phân tích | Dùng sequence/aggregation theo cửa sổ |

Một thiết kế event-driven có thể theo dõi ID sự kiện đã áp dụng trong Set hoặc một cấu trúc thích hợp, rồi trong một script kiểm tra ID, tăng counter và ghi dấu đã xử lý. Phải quản lý TTL của dấu dedup tương thích với thời gian message có thể được gửi lại. `HINCRBY` tự nó không có tham số request ID.

### 6.1. Không dùng thao tác trừ bù trừ tùy tiện sau timeout

Nếu timeout xảy ra, việc tự gửi `HINCRBY ... -1` để “undo” có thể làm số đếm sai hơn khi lệnh ban đầu **chưa hề được thực thi**. Với sự kiện nghiệp vụ, cần có nguồn dữ liệu sự thật để đối soát và cơ chế khử lặp/hoàn tác có điều kiện.

## 7. TTL của key Hash và thời hạn từng field

### 7.1. TTL của toàn Hash

`EXPIRE` đặt thời hạn cho **key** chứa Hash. Khi key hết hạn, mọi field bên trong biến mất cùng nhau:

```redis
HINCRBY lab:hash:005:window requests 1
EXPIRE lab:hash:005:window 300
TTL lab:hash:005:window
HINCRBY lab:hash:005:window requests 1
TTL lab:hash:005:window
```

Một lần `HINCRBY` trên field của key đang tồn tại **không tự làm mới TTL của key**. Sau một khoảng thời gian, `TTL` tiếp theo thường nhỏ hơn trước; nếu đã hết hạn, key không còn và một `HINCRBY` mới có thể tạo một Hash khác có cùng tên nhưng không có TTL. Nhờ vậy cần phân biệt “tăng giá trị” và “gia hạn vòng đời”.

Trên key không tồn tại:

```redis
HINCRBY lab:hash:005:new_window requests 1
TTL lab:hash:005:new_window
```

TTL thường là `-1` nếu không có lệnh tạo expiration. Khi dùng counter cho cửa sổ thời gian, **quên đặt TTL lúc tạo mới** có thể khiến key tích tụ vô hạn.

### 7.2. Cách tổ chức cửa sổ thời gian

Ví dụ mỗi giờ lưu một Hash và mỗi field là loại sự kiện:

```text
stats:api:2026-11-29:08
├── ok        → "1250"
├── timeout   → "37"
└── error     → "12"
```

```redis
HINCRBY stats:api:2026-11-29:08 ok 1
EXPIRE stats:api:2026-11-29:08 86400 NX
```

`EXPIRE ... NX` (được hỗ trợ trong Redis 7.0+) chỉ đặt TTL nếu key chưa có expiration. Điều này hữu ích khi muốn giữ một TTL cố định, nhưng **hai lệnh ở trên không nguyên tử**: nếu client ngắt sau `HINCRBY` mà trước `EXPIRE`, key có thể không có TTL. Với workload cần chặt chẽ, gói kiểm tra tạo mới + `HINCRBY` + `EXPIRE` vào một script/Function, hoặc tổ chức writer theo quy trình nhất quán khác.

Nếu muốn TTL tính lại từ request mới nhất, bỏ `NX` sẽ làm mỗi lần `EXPIRE` gia hạn thời hạn tồn tại của toàn Hash. Đó là **sliding expiration**, khác với fixed-window TTL. Phải chọn đúng ngữ nghĩa nghiệp vụ.

### 7.3. Hash field expiration từ Redis 7.4

Redis 7.4 bổ sung expiration ở mức **field** với các lệnh như `HEXPIRE`, `HPEXPIRE`, `HTTL`, `HPTTL`, `HPERSIST`. Ví dụ trên bản hỗ trợ:

```redis
HSET lab:hash:005:fieldttl a 10 b 20
HEXPIRE lab:hash:005:fieldttl 60 FIELDS 1 a
HTTL lab:hash:005:fieldttl FIELDS 1 a
HINCRBY lab:hash:005:fieldttl a 1
HTTL lab:hash:005:fieldttl FIELDS 1 a
```

Theo tài liệu Redis về `HEXPIRE`, những thao tác **thay đổi giá trị field mà không thay thế bằng một giá trị mới theo ngữ nghĩa ghi đè** sẽ giữ field TTL; các lệnh ghi đè/xóa field như `HSET` hoặc `HDEL` có thể xóa field expiration tương ứng. `HINCRBY` là phép cập nhật số hiện tại, nên cần phân biệt với `HSET` khi thiết kế vòng đời field. Xác minh trên đúng phiên bản Redis, đặc biệt nếu dùng Redis managed service.

**Key TTL vẫn có quyền ưu tiên về vòng đời**: nếu cả Hash key và field có TTL, key hết hạn thì mọi field đều mất, kể cả field có thời hạn dài hơn. Đừng cho rằng `HTTL` dài hơn `TTL` giúp field sống vượt qua key.

## 8. Thiết kế bộ đếm: field, key, phiên bản và phân vùng

### 8.1. Một Hash cho mỗi user

```text
metrics:user:17
  views:         "102"
  likes:         "19"
  shares:        "3"
  revenue_cents: "120050"
```

Ưu điểm: mô hình gần đối tượng nghiệp vụ, dễ dùng `HGET`/`HMGET` để lấy các field cần thiết, và cập nhật một số bằng `HINCRBY`.

Giới hạn: Hash có nhiều field hơn dự kiến dễ bị truy vấn toàn bộ bằng `HGETALL`, tốn thời gian và băng thông. Nếu muốn các field có TTL khác nhau, phải xem xét Redis 7.4+ hoặc chia key theo vòng đời.

### 8.2. Một Hash cho mỗi cửa sổ và nhóm số liệu

```text
api:metrics:2026-11-29T08
  /login:success  → "500"
  /login:error    → "12"
  /cart:success   → "1030"
```

Mỗi lần gọi API cập nhật một field. Có thể cấu hình TTL theo cửa sổ và quét `HSCAN` để đọc dần dữ liệu. Tuy nhiên, nếu một giờ có hàng triệu cặp endpoint/client độc nhất, một Hash có thể quá lớn. Lúc đó cân nhắc chia theo tenant, endpoint, khoảng thời gian nhỏ hơn hoặc hash tag hợp lý để phân tán tải.

### 8.3. Hot key và Redis Cluster

`HINCRBY`/`HINCRBYFLOAT` là lệnh một key. Trong Redis Cluster, key được đưa đến node sở hữu hash slot của nó. Những field khác nhau nằm trong **cùng Hash key** cũng nằm trên cùng node; không thể dùng hash tag để tự chia các field của một Hash sang nhiều node.

Nếu mọi service cùng tăng hàng trăm nghìn field trong `stats:global`, node chứa key đó có thể trở thành hotspot. Cần đo khả năng chịu tải theo số lệnh/giây, độ trễ p95/p99 và CPU, rồi cân nhắc **sharded counters** (nhiều key theo shard) hoặc chia theo user/tenant/khung thời gian và tổng hợp ở tầng đọc. Thiết kế shard làm tăng chi phí đọc tổng, nên chỉ dùng khi có bottleneck đo được.

### 8.4. Tránh dùng một field làm nhiều ý nghĩa

Không dùng `balance` vừa để ghi đồng Việt Nam, vừa để lưu giá trị USD hoặc tỷ lệ phần trăm. Quy ước rõ đơn vị trong tên field:

```text
orders_count
amount_vnd
revenue_cents
cpu_load_ratio
latency_ms_sum
```

Nếu field thay đổi đơn vị hoặc schema, cần migration có kiểm soát và versioned namespace. Việc giữ nguyên tên field rồi đổi kiểu từ số nguyên sang chuỗi JSON sẽ làm `HINCRBY` hỏng.

## 9. Java Jedis: tăng số nguyên và số thực

Ví dụ sau dùng `JedisPool` đã được cấu hình và quản lý theo vòng đời ứng dụng. Trong thực tế, cấu hình host, ACL/TLS, connect timeout, command timeout và pool size phải đến từ môi trường triển khai, không hard-code secrets.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class MetricsService {
    private final JedisPool pool;

    public MetricsService(JedisPool pool) {
        this.pool = pool;
    }

    public long countPageView(long userId) {
        String key = "metrics:user:" + userId;
        try (Jedis jedis = pool.getResource()) {
            // HINCRBY được Redis thực thi nguyên tử.
            return jedis.hincrBy(key, "page_views", 1L);
        }
    }

    public double addSensorReading(long deviceId, double delta) {
        if (!Double.isFinite(delta)) {
            throw new IllegalArgumentException("delta must be finite");
        }

        String key = "metrics:device:" + deviceId;
        try (Jedis jedis = pool.getResource()) {
            // Phản hồi Redis là chuỗi; Jedis giải mã sang Double.
            return jedis.hincrByFloat(key, "offset", delta);
        }
    }

    public long decreasePending(long userId) {
        String key = "metrics:user:" + userId;
        try (Jedis jedis = pool.getResource()) {
            return jedis.hincrBy(key, "pending", -1L);
        }
    }
}
```

Trong Jedis, `hincrBy` thường trả `long`/`Long` và `hincrByFloat` trả `double`/`Double`; kiểu cụ thể phụ thuộc phiên bản API. Ví dụ không tạo connection cho mỗi request HTTP và dùng try-with-resources để **trả connection lại pool**.

Hàm `decreasePending` chỉ minh họa delta âm; nó **không kiểm tra giới hạn 0**. Nếu trạng thái `pending` không được âm, cần cơ chế kiểm tra và trừ nguyên tử như mục quota, đồng thời bảo vệ khỏi lệnh retry lặp lại.

### 9.1. Phân biệt lỗi dữ liệu với lỗi mạng

Phía Java nên xử lý riêng:

- **Lỗi dữ liệu:** field không phải số nguyên/số thực, sai kiểu key, tràn số. Việc retry nguyên lệnh với cùng dữ liệu thường không sửa được.
- **Lỗi hạ tầng:** timeout, mất kết nối, failover, pool cạn. Có thể cần backoff và retry theo chính sách, nhưng với increment phải phân tích nguy cơ thực thi lặp.
- **Lỗi nghiệp vụ:** quota không đủ, sự kiện đã xử lý, field không thuộc schema. Nên trả lỗi rõ cho caller mà không tự ý tăng/trừ thêm.

Không log password hay toàn bộ dữ liệu nhạy cảm của Hash khi gặp lỗi. Cần metric đếm lỗi theo loại lệnh, tần suất retry và latency end-to-end.

## 10. Hiệu năng và quan sát trong hệ thống Redis

Hai lệnh có độ phức tạp mô tả `O(1)` theo số field, nhưng việc tăng một hot key rất nhiều lần vẫn đi qua Redis node chủ quản. Nếu mỗi HTTP request gọi 20 lần `HINCRBY` tuần tự, **round-trip** có thể chiếm phần lớn độ trễ. Dùng pipeline cho các thao tác độc lập có thể giảm thời gian chờ, nhưng pipeline không biến 20 lần tăng thành một transaction và không đảm bảo đúng một lần khi retry.

| Cần biết | Lệnh/chỉ số | Cách diễn giải |
| --- | --- | --- |
| Hash có bao nhiêu field? | `HLEN key` | Số field, không cho biết tổng byte |
| Field hiện có giá trị gì? | `HGET key field` | Một field cụ thể |
| Có cần đọc nhiều field? | `HMGET key field...` | Chỉ lấy phần cần |
| Cần duyệt Hash lớn? | `HSCAN key cursor ...` | Duyệt từng phần; `COUNT` chỉ là gợi ý |
| Dung lượng ước tính của Hash? | `MEMORY USAGE key` | Có overhead; lấy mẫu tùy cấu hình |
| Lệnh tăng có chậm trên server? | `INFO commandstats`, `SLOWLOG GET` | Slowlog không gồm round-trip network |
| Hệ thống có spike latency? | `LATENCY DOCTOR`, p95/p99 client | Kết hợp Redis và metrics Java |
| Key/field có TTL? | `TTL key`, `HTTL ...` trên Redis phù hợp | Phân biệt TTL key và TTL field |

Lấy toàn bộ bằng `HGETALL` thường có độ phức tạp `O(N)`, với `N` là số field; đừng dùng nó trong mọi request chỉ để đọc một bộ đếm. `HINCRBY` trên một field có độ phức tạp khác hoàn toàn `HGETALL` trên Hash có hàng triệu field.

### 10.1. Mẫu chẩn đoán trên môi trường thử nghiệm

```redis
TYPE lab:hash:005:stats
HLEN lab:hash:005:stats
HGET lab:hash:005:stats views
MEMORY USAGE lab:hash:005:stats
INFO commandstats
SLOWLOG GET 10
```

Kết hợp số liệu phía ứng dụng: tốc độ increment/giây, thời gian chờ mượn connection, số lệnh in-flight, RTT, tỷ lệ lỗi `WRONGTYPE`/overflow, timeout và số sự kiện bị xử lý trùng. Một lần chạy nhanh không đủ để kết luận hệ thống chịu được nhiều user đồng thời.

## 11. Các ca sử dụng và lựa chọn tương ứng

| Yêu cầu | Lựa chọn phù hợp | Ràng buộc |
| --- | --- | --- |
| Lượt xem theo user | `HINCRBY metrics:user:17 views 1` | Có chấp nhận đếm dư khi retry không? |
| Đếm số lỗi và thành công | Hai field integer trong Hash | Hai lần tăng không tự tạo snapshot nhất quán |
| Số tiền theo cent | `HINCRBY ... revenue_cents delta` | Đơn vị số nguyên, kiểm tra overflow và idempotency |
| Nhiệt độ bù offset | `HINCRBYFLOAT ... offset delta` | Chấp nhận sai số/định dạng float |
| Kho hàng không được âm | Script/Function kiểm tra rồi `HINCRBY` | Phải giữ invariant và chống xử lý trùng |
| Đếm request theo phút | Hash theo timestamp + TTL | TTL toàn key; phải xử lý cửa sổ và tạo key nguyên tử |
| Đếm toàn hệ thống tải cực cao | Chia key/shard nếu có bottleneck | Tổng hợp read side và tính nhất quán |
| Các chỉ số có lifecycle riêng | Tách key hoặc field TTL Redis 7.4+ | Kiểm tra độ tương thích và trường hợp key hết hạn trước |

Với Redis dùng làm cache hoặc lớp đếm tạm, việc mất một số increment sau sự cố có thể được chấp nhận nếu số liệu có thể tái tính từ nguồn dữ liệu sự thật. Với sổ cái, hạn mức giao dịch hoặc dữ liệu cần độ bền tuyệt đối, không nên chỉ dựa vào một Hash Redis mà không thiết kế ghi bền, tái đối soát và ngữ nghĩa retry/failover.

## 12. Bài thực hành trên Redis riêng

Thực hiện trên Redis test, chỉ với các key có prefix `lab:hash:005:`. Không chạy lệnh xóa toàn database.

### 12.1. Bộ đếm nguyên

```redis
HINCRBY lab:hash:005:practice visits 1
HINCRBY lab:hash:005:practice visits 4
HINCRBY lab:hash:005:practice visits -2
HGET lab:hash:005:practice visits
TYPE lab:hash:005:practice
```

Kỳ vọng ba lần tăng lần lượt trả `1`, `5`, `3`; field cuối có giá trị chuỗi `"3"` và key có kiểu `hash`.

### 12.2. Bộ đếm số thực

```redis
HINCRBYFLOAT lab:hash:005:practice temperature 0.5
HINCRBYFLOAT lab:hash:005:practice temperature 1.25
HINCRBYFLOAT lab:hash:005:practice temperature -0.25
HGET lab:hash:005:practice temperature
```

Kỳ vọng về giá trị là `0.5`, `1.75`, `1.5`; chú ý `HINCRBYFLOAT` trả chuỗi còn `HINCRBY` trả integer. Không dùng kết quả này để suy ra độ chính xác tuyệt đối cho mọi phép toán thập phân.

### 12.3. Thử lỗi có kiểm soát

```redis
HSET lab:hash:005:errors non_integer "1.5"
HINCRBY lab:hash:005:errors non_integer 1
SET lab:hash:005:not_hash "hello"
HINCRBY lab:hash:005:not_hash visits 1
HSET lab:hash:005:limits v 9223372036854775807
HINCRBY lab:hash:005:limits v 1
```

Ghi lại ba loại lỗi: field không phải integer, key sai kiểu, overflow. Sau đó đọc các giá trị cũ để xem lệnh lỗi có tự ý sửa dữ liệu không.

### 12.4. TTL key và field

```redis
HINCRBY lab:hash:005:expiring requests 1
TTL lab:hash:005:expiring
EXPIRE lab:hash:005:expiring 120
HINCRBY lab:hash:005:expiring requests 1
TTL lab:hash:005:expiring
```

Nếu Redis hỗ trợ hash field expiration (Redis 7.4+), kiểm tra thêm:

```redis
HSET lab:hash:005:fieldttl count 2
HEXPIRE lab:hash:005:fieldttl 120 FIELDS 1 count
HTTL lab:hash:005:fieldttl FIELDS 1 count
HINCRBY lab:hash:005:fieldttl count 1
HTTL lab:hash:005:fieldttl FIELDS 1 count
```

Kỳ vọng `HTTL` còn dương sau tăng và giảm dần theo thời gian, trừ khi field đã hết hạn hoặc môi trường có chính sách khác. Không thử các lệnh `HEXPIRE`/`HTTL` nếu Redis chạy phiên bản chưa hỗ trợ.

### 12.5. Dọn bài thực hành

```redis
UNLINK lab:hash:005:stats lab:hash:005:fresh lab:hash:005:bounds
UNLINK lab:hash:005:invalid lab:hash:005:measure lab:hash:005:badfloat
UNLINK lab:hash:005:window lab:hash:005:new_window lab:hash:005:fieldttl
UNLINK lab:hash:005:practice lab:hash:005:errors lab:hash:005:not_hash
UNLINK lab:hash:005:limits lab:hash:005:expiring
```

Các ví dụ phân tích khác không cần tạo key thật. Không dùng `FLUSHDB`, `FLUSHALL` hoặc truy vấn `KEYS *` trên Redis dùng chung để dọn bài.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng giải quyết |
| --- | --- | --- |
| `HGET → cộng trong Java → HSET` khi nhiều request cùng tăng | Mất cập nhật | Dùng `HINCRBY` hoặc `HINCRBYFLOAT` trực tiếp |
| Dùng `HINCRBY` trên field có giá trị `"10.25"` | Lỗi không phải integer | Chuẩn hóa schema hoặc dùng lệnh float theo yêu cầu |
| Dùng float để cộng tiền chính xác | Sai số làm tròn | Lưu đơn vị tiền nhỏ nhất bằng integer |
| Không kiểm tra overflow | Lỗi khi counter tăng rất lớn | Giới hạn nghiệp vụ và giám sát ngưỡng |
| Hiểu `HINCRBY ... -1` là trừ không âm | Counter có thể xuống dưới 0 | Cập nhật có điều kiện bằng script/transaction |
| Retry nguyên lệnh sau timeout | Có thể tăng hai lần | Idempotency/dedup theo event/request |
| Tăng counter key mới nhưng quên TTL | Tích tụ key vĩnh viễn | Đặt TTL khi tạo; xử lý cửa sổ trong thao tác nguyên tử |
| Nghĩ HINCRBY tự gia hạn TTL key | Key hết hạn dù đang có hoạt động | Quy định fixed/sliding TTL rõ ràng |
| Xem mọi field có TTL độc lập trên mọi bản Redis | Hành vi khác bản/không được hỗ trợ | Kiểm tra Redis 7.4+ và đúng lệnh TTL field |
| Tập trung mọi counter vào một Hash toàn hệ thống | Hot key, khối lượng đọc lớn | Chia theo user/tenant/cửa sổ hoặc shard khi cần |
| Dùng `HGETALL` để đọc một chỉ số | Phản hồi và CPU tăng theo số field | Dùng `HGET`/`HMGET` |
| Tưởng lệnh tăng là transaction với database ngoài Redis | Sai lệch khi một bước thất bại | Xây dựng idempotency và cơ chế đồng bộ/đối soát |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Điều gì xảy ra khi `HINCRBY new:hash views 3` chạy trên một Redis key chưa tồn tại? Giá trị trả về là gì, key có TTL không?

**Câu 2.** `HINCRBY stats views -10` có tự đảm bảo `views` không âm không? Khi nào cần thêm điều kiện nghiệp vụ?

**Câu 3.** Vì sao `HINCRBYFLOAT` trả bulk string trong giao thức Redis còn `HINCRBY` trả integer? Ứng dụng Java cần lưu ý gì?

**Câu 4.** Hai request cùng đọc 10 rồi dùng `HSET` để ghi 11. Vì sao kết quả cuối có thể là 11 thay vì 12, và lệnh nào khắc phục được race này?

**Câu 5.** Một client timeout sau `HINCRBY`. Có chắc Redis chưa thực thi lệnh? Tại sao retry vô điều kiện nguy hiểm với bộ đếm thanh toán?

**Câu 6.** Hash có TTL 60 giây. Mỗi lần gọi `HINCRBY` có làm TTL tự reset về 60 giây không? Nếu key đã hết hạn trước lần tăng tiếp theo thì sao?

**Câu 7.** Redis 7.4+ hỗ trợ TTL trên field. `HEXPIRE` và `HTTL` khác gì `EXPIRE` và `TTL`? Điều gì xảy ra nếu TTL của toàn Hash hết trước?

**Câu 8.** Vì sao một Hash `metrics:global` với nhiều field có thể thành điểm nóng trong Redis Cluster? Có thể chia field của một Hash sang nhiều node không?

**Câu 9.** Khi nào nên chọn `HINCRBY` và khi nào chọn `HINCRBYFLOAT`? Nêu một ví dụ tuyệt đối không nên dùng float vì yêu cầu chính xác.

**Gợi ý đáp án:** (1) Tạo Hash và field giá trị 3; không có TTL mặc định. (2) Không; cần script/Function hoặc quy trình điều kiện nguyên tử. (3) Lệnh số thực trả chuỗi biểu diễn kết quả; client phải giải mã theo API, kiểm soát sai số. (4) Lost update do đọc–ghi tách rời; dùng HINCRBY. (5) Không; có thể đã xử lý và mất phản hồi, cần idempotency. (6) Không; key có thể hết hạn rồi được tạo lại không TTL. (7) TTL field so với TTL key; key hết hạn thì mọi field mất. (8) Một key thuộc một slot/node; chia theo key hoặc shard. (9) Integer cho lượt đếm/tiền đơn vị nhỏ, float cho phép đo có sai số chấp nhận được.

## Tài liệu tham khảo

- [Redis HINCRBY — cú pháp, số nguyên 64 bit, phản hồi và độ phức tạp](https://redis.io/docs/latest/commands/hincrby/)
- [Redis HINCRBYFLOAT — định dạng số thực, kết quả và replication/AOF](https://redis.io/docs/latest/commands/hincrbyfloat/)
- [Redis Hashes — kiểu dữ liệu và hash field expiration](https://redis.io/docs/latest/develop/data-types/hashes/)
- [Redis HEXPIRE — thời hạn trên field và những thao tác giữ/xóa field TTL](https://redis.io/docs/latest/commands/hexpire/)
- [Redis HTTL — đọc thời hạn còn lại của field](https://redis.io/docs/latest/commands/httl/)
- [Redis EXPIRE — thời hạn của key](https://redis.io/docs/latest/commands/expire/)
- [Redis Transactions — MULTI, EXEC, WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis Scripting — thực hiện điều kiện atomically trên server](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO — commandstats và metrics](https://redis.io/docs/latest/commands/info/)
- [Redis SLOWLOG — đo thời gian lệnh trên server](https://redis.io/docs/latest/commands/slowlog/)

**Ghi nhớ:** `HINCRBY` và `HINCRBYFLOAT` giúp cập nhật một field có tính nguyên tử và chi phí thấp, nhưng lựa chọn đúng kiểu số, key/field TTL, giới hạn độ lớn, kiểm soát cạnh tranh ở cấp nghiệp vụ và xử lý retry mới quyết định hệ thống bộ đếm có vận hành chính xác, ổn định hay không.
