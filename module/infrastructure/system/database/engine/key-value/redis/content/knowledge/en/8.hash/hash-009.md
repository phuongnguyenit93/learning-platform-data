# Thời hạn từng trường: kiểm tra hỗ trợ và phân biệt TTL của khóa

**Redis Hash** lưu nhiều cặp *field–value* dưới một khóa. Ví dụ, khóa `user:7:state` có thể chứa các field `name`, `last_seen` và `temporary_code`. Nếu mỗi field cần vòng đời khác nhau, việc đặt `EXPIRE user:7:state 60` là quá thô: lệnh này đặt thời hạn cho **cả khóa**, nghĩa là đến lúc hết hạn, toàn bộ các field biến mất.

Từ **Redis Open Source 7.4**, Redis hỗ trợ **Hash Field Expiration (HFE)**: đặt và theo dõi thời hạn cho từng field bằng các lệnh như `HEXPIRE`, `HTTL` và `HPERSIST`. Từ **Redis 8.0**, thêm `HSETEX` và `HGETEX` để kết hợp ghi/đọc field với thao tác thời hạn trong một lệnh. Tuy nhiên, không thể mặc định mọi Redis hoặc mọi Java client đều hỗ trợ các lệnh này; phải **kiểm tra đúng server đang kết nối** trước khi sử dụng.

Bài học nằm trong chương **Hash**, mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Sau bài này, bạn cần phân biệt TTL của key với TTL của field; biết kiểm tra phiên bản, cú pháp, mã trả về; hiểu điều gì xảy ra khi field bị cập nhật, bị hết hạn hoặc khi key hết hạn trước; và lựa chọn phương án thiết kế cho cache, session, bộ đếm, Java client và hệ thống Redis replication/Cluster.

## 1. Hai lớp thời hạn khác nhau

Trong Redis 7.4 trở lên, một Hash có thể tồn tại đồng thời:

- **TTL cấp khóa (key TTL):** do `EXPIRE`, `PEXPIRE`, `EXPIREAT` hoặc `PEXPIREAT` thiết lập. Khi key hết hạn, **toàn bộ Hash cùng các field** không còn tồn tại.
- **TTL cấp trường (field TTL):** do `HEXPIRE`, `HPEXPIRE`, `HEXPIREAT` hoặc `HPEXPIREAT` thiết lập cho **những field được chỉ định**. Field hết hạn sẽ không còn xuất hiện trong Hash; những field khác có thể tiếp tục tồn tại.

```mermaid
flowchart TD
    H["Hash: user:7:state"] --> K{"TTL cấp key?"}
    K -->|"EXPIRE key 120"| KH["Tất cả field bị xóa khi key hết hạn"]
    K -->|"Không TTL key"| F["Mỗi field có vòng đời riêng"]
    F --> A["name: An / không TTL"]
    F --> B["last_seen: 1700000000 / HEXPIRE 60"]
    F --> C["temporary_code: 123456 / HEXPIRE 30"]
    B -->|"60 giây"| BE["Chỉ field last_seen hết hạn"]
    C -->|"30 giây"| CE["Chỉ field temporary_code hết hạn"]
```

Sơ đồ minh họa **hai cơ chế độc lập**. Nếu đặt hạn cho cả key và từng field, **thời hạn xảy ra trước chi phối khả năng truy cập field**. Ví dụ:

| Trạng thái | Kết quả dự kiến |
| --- | --- |
| Key không có TTL, field `otp` còn 30 giây | Chỉ `otp` hết hạn sau 30 giây; các field khác vẫn còn |
| Key còn 20 giây, field `otp` còn 90 giây | Sau 20 giây, key hết hạn nên `otp` cũng biến mất |
| Key còn 90 giây, field `otp` còn 20 giây | `otp` mất sau 20 giây; key có thể giữ các field khác thêm tới 90 giây |
| Key không có TTL, tất cả field đều không có TTL | Hash không tự hết hạn theo thời gian, trừ tác động khác như xóa hoặc eviction |
| Field cuối cùng bị xóa hoặc hết hạn | Redis không giữ một Hash rỗng; key cũng không còn |

**Đừng nhầm “field sống 90 giây” với “field được bảo đảm tồn tại 90 giây”.** Nó vẫn có thể biến mất sớm nếu key bị `DEL`, key hết hạn, dữ liệu bị eviction, bị ghi đè hoặc server gặp sự cố. TTL không thay thế persistence, replication hay backup.

## 2. Kiểm tra Redis có hỗ trợ TTL cấp field không

### 2.1. Kiểm tra phiên bản server, không chỉ phiên bản redis-cli

Chạy trên **đúng server** mà ứng dụng sẽ sử dụng:

```redis
PING
INFO server
COMMAND INFO HEXPIRE
COMMAND INFO HTTL
COMMAND INFO HPERSIST
COMMAND INFO HSETEX
COMMAND INFO HGETEX
```

`INFO server` có trường `redis_version`, là phiên bản **server**, còn `redis-cli --version` chỉ cho biết phiên bản chương trình CLI trên máy gọi. `COMMAND INFO` cho biết lệnh có mặt trong server hay không; lệnh không được hỗ trợ có thể có kết quả `nil`/null tại phần tương ứng. Một số user Redis bị ACL hạn chế `COMMAND INFO`; khi đó kiểm tra quyền hoặc dùng tài khoản lab được phép, **không tự ý mở quyền quản trị của production**.

| Server Redis Open Source | TTL cấp toàn key | TTL cấp field với `HEXPIRE`/`HTTL` | `HGETEX`/`HSETEX` |
| --- | --- | --- | --- |
| 7.2 hoặc cũ hơn | Có | **Không có** | **Không có** |
| 7.4.x | Có | **Có** | **Không có** |
| 8.0 trở lên | Có | **Có** | **Có** |

Đây là mốc cho **Redis Open Source**; với Redis Cloud, Redis Software, bản phân phối được đóng gói hoặc môi trường được quản lý, cần kiểm tra phiên bản và quyền thực tế. Client Java cũng phải hỗ trợ lệnh hoặc có khả năng gửi lệnh Redis phù hợp. Một server 8.x không tự nâng cấp API của Jedis/Lettuce đang dùng trong ứng dụng.

### 2.2. Xác minh bằng một thử nghiệm không phá dữ liệu

Trên Redis lab riêng:

```redis
HSET lab:hfe:probe field "value"
HEXPIRE lab:hfe:probe 60 FIELDS 1 field
HTTL lab:hfe:probe FIELDS 1 field
DEL lab:hfe:probe
```

Nếu server hỗ trợ, `HEXPIRE` trả một mảng chứa mã `1` khi đặt hạn thành công; `HTTL` trả TTL của field trong một mảng. Nếu Redis trả `ERR unknown command 'HEXPIRE'`, không có HFE trên instance này: cần phiên bản phù hợp hoặc cách biểu diễn dữ liệu khác. Đừng dùng “gọi lệnh rồi bắt lỗi” như cơ chế duy nhất trên mọi request; hãy kiểm tra capability lúc triển khai/khởi động và có nhánh xử lý rõ ràng.

## 3. Bộ lệnh thời hạn từng field từ Redis 7.4

Các lệnh HFE yêu cầu tên key kiểu Hash và danh sách field đi cùng phần `FIELDS numfields`; **`numfields` là số tên field được liệt kê**, không phải tổng số field đang có trong Hash.

| Lệnh | Đơn vị / ý nghĩa | Cú pháp rút gọn |
| --- | --- | --- |
| `HEXPIRE` | Đặt TTL tương đối, giây | `HEXPIRE key seconds [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HPEXPIRE` | Đặt TTL tương đối, mili giây | `HPEXPIRE key milliseconds [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HEXPIREAT` | Đặt hạn tuyệt đối, Unix timestamp giây | `HEXPIREAT key timestamp [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HPEXPIREAT` | Đặt hạn tuyệt đối, Unix timestamp mili giây | `HPEXPIREAT key timestamp [NX\|XX\|GT\|LT] FIELDS n f1 ... fn` |
| `HTTL` | Xem số giây còn lại | `HTTL key FIELDS n f1 ... fn` |
| `HPTTL` | Xem số mili giây còn lại | `HPTTL key FIELDS n f1 ... fn` |
| `HEXPIRETIME` | Xem timestamp hết hạn, giây | `HEXPIRETIME key FIELDS n f1 ... fn` |
| `HPEXPIRETIME` | Xem timestamp hết hạn, mili giây | `HPEXPIRETIME key FIELDS n f1 ... fn` |
| `HPERSIST` | Bỏ thời hạn field, giữ lại field | `HPERSIST key FIELDS n f1 ... fn` |

Ký hiệu `[NX\|XX\|GT\|LT]` trong bảng nghĩa là **chọn tối đa một tùy chọn**, không phải chuỗi để nhập nguyên xi vào CLI. Tất cả ví dụ ở các phần tiếp theo nhập những lệnh cụ thể.

### Ví dụ: ba field, chỉ hai field có hạn

```redis
DEL lab:hfe:course:42
HSET lab:hfe:course:42 title "Redis" progress "50" otp "123456"
HEXPIRE lab:hfe:course:42 120 FIELDS 2 progress otp
HTTL lab:hfe:course:42 FIELDS 4 title progress otp unknown
TTL lab:hfe:course:42
```

Các kết quả cần hiểu:

- `HEXPIRE` trả hai mã `1` nếu đặt hạn cho `progress` và `otp` thành công.
- `HTTL` trả bốn phần tử tương ứng **đúng thứ tự field**: `-1` cho `title` (không có field TTL), một số gần 120 cho `progress` và `otp`, `-2` cho `unknown` (field không tồn tại).
- `TTL lab:hfe:course:42` trả `-1` vì **bản thân key chưa có TTL**, dù hai field của nó đang có hạn.
- `HGET lab:hfe:course:42 title` trả `Redis`. Sau khi `otp` hết hạn, `HGET ... otp` trả nil/null nhưng `title` vẫn còn.

Các con số TTL là **thời gian còn lại**, vì thế có thể đã giảm sau khi lệnh được thực hiện; không kiểm thử bằng cách đòi chính xác 120 trong mọi điều kiện. `HPEXPIRE`/`HPTTL` phù hợp khi cần mili giây, nhưng không tự tạo độ chính xác nghiệp vụ tuyệt đối trước độ trễ mạng và scheduler.

## 4. Đọc kết quả lệnh và phân biệt trường hợp không tồn tại

Các lệnh quản lý nhiều field thường trả **mảng kết quả theo từng field**. Cần phân biệt mã trạng thái khi đặt hạn với giá trị TTL khi đọc.

| Lệnh | Giá trị theo field | Ý nghĩa |
| --- | --- | --- |
| `HEXPIRE` / `HPEXPIRE` / biến thể thời điểm | `1` | Đã đặt hoặc cập nhật thời hạn cho field |
| Các lệnh đặt hạn trên | `0` | Điều kiện `NX`/`XX`/`GT`/`LT` không thỏa |
| Các lệnh đặt hạn trên | `-2` | Field không tồn tại (hoặc Hash key không tồn tại theo kết quả tương ứng) |
| Các lệnh đặt hạn trên | `2` | Field bị xóa ngay do thời hạn 0 hoặc timestamp đã qua |
| `HTTL` / `HPTTL` | `-1` | Field tồn tại nhưng **không có field TTL** |
| `HTTL` / `HPTTL` | `-2` | Field không tồn tại |
| `HTTL` / `HPTTL` | Số không âm | Thời gian còn lại theo giây/mili giây |
| `HPERSIST` | `1` | Đã gỡ thời hạn của field |
| `HPERSIST` | `-1` | Field tồn tại nhưng không có TTL để gỡ |
| `HPERSIST` | `-2` | Field không tồn tại |

Với **Hash key hoàn toàn không tồn tại**, một số trường hợp/lệnh hoặc SDK có thể biểu diễn kết quả bằng null/nil thay vì mảng thông thường. Vì thế, khi code xử lý khóa vắng mặt, cần kiểm tra contract của Redis version/client và thử `EXISTS`, `TYPE`, `HEXISTS`/`HGET` để phân biệt tình huống; đừng lấy mã `-2` rồi suy ra chính xác nguyên nhân “field chưa từng được tạo”.

Trạng thái `-2` cũng có thể có nghĩa **field đã hết hạn hoặc đã bị xóa trước khi đọc**. TTL không phải lịch sử sự kiện: từ kết quả một lệnh đọc hiện tại không thể xác định chắc field biến mất do hết hạn hay một client đã gọi `HDEL`.

## 5. TTL cấp key có thể xóa tất cả field trước hạn

Tiếp tục tạo dữ liệu mới để thấy hai loại TTL cùng hoạt động. Các bước dưới đây phải thực hiện liên tiếp nếu muốn quan sát đủ trước khi key hết hạn:

```redis
DEL lab:hfe:dual
HSET lab:hfe:dual stable "always" temp "temporary"
HEXPIRE lab:hfe:dual 300 FIELDS 1 temp
EXPIRE lab:hfe:dual 30
TTL lab:hfe:dual
HTTL lab:hfe:dual FIELDS 2 stable temp
HGETALL lab:hfe:dual
```

Khi thao tác nhanh:

- `TTL lab:hfe:dual` gần **30 giây**: đây là hạn của **toàn key**.
- `HTTL ... stable temp` trả `-1` cho `stable` và số gần **300 giây** cho `temp`: đây là **field TTL**, không bao gồm deadline của cả key.
- Sau khoảng 30 giây, khi key hết hạn, **cả `stable` lẫn `temp` đều không còn**, kể cả `temp` còn gần 270 giây theo hạn riêng trước đó.

Nếu bỏ key TTL bằng `PERSIST` trước khi hết hạn, thời hạn riêng của `temp` vẫn tồn tại:

```redis
PERSIST lab:hfe:dual
TTL lab:hfe:dual
HTTL lab:hfe:dual FIELDS 2 stable temp
```

`TTL` khi đó là `-1`, nhưng `HTTL` vẫn cho thấy `temp` đang đếm xuống. **`PERSIST key` khác `HPERSIST key FIELDS ...`**: lệnh đầu chỉ xóa thời hạn **key**, lệnh sau chỉ xóa thời hạn **field được chọn**.

### Một cách mô tả thời gian tồn tại thực tế

Khi cả hai lớp đều đặt hạn, có thể hiểu:

```text
thời điểm một field không còn truy cập được
  = thời điểm sớm hơn giữa:
    1) hạn của toàn Hash key;
    2) hạn riêng của field.

Nếu một trong hai lớp không có TTL, coi hạn của lớp đó là không giới hạn.
```

Đây là cách diễn giải để **thiết kế và kiểm thử**, không phải bảo đảm khóa sẽ sống tới chính xác thời điểm đó: `DEL`/`HDEL`, eviction, failover hoặc ghi đè vẫn có thể khiến dữ liệu mất sớm hơn.

## 6. Điều gì xảy ra khi field cuối cùng hết hạn?

Redis không duy trì một Hash rỗng. Một field hết hạn sẽ bị coi là không tồn tại; nếu đó là field cuối cùng thì key Hash cũng bị loại bỏ.

```redis
DEL lab:hfe:single
HSET lab:hfe:single otp "999999"
HEXPIRE lab:hfe:single 2 FIELDS 1 otp
HTTL lab:hfe:single FIELDS 1 otp
```

Sau khi chờ đủ hơn 2 giây:

```redis
HGET lab:hfe:single otp
HEXISTS lab:hfe:single otp
HLEN lab:hfe:single
EXISTS lab:hfe:single
TTL lab:hfe:single
```

Kết quả dự kiến: `HGET` nil, `HEXISTS` = 0, `HLEN` = 0, `EXISTS` = 0, `TTL` = `-2`. Lúc này không phải chỉ “field thiếu”, mà **không còn Hash key**.

Các lệnh `HGETALL`, `HLEN`, `HSCAN` thường chỉ nhìn thấy những field còn hiệu lực. Vì expiration có thể diễn ra trong lúc hệ thống đang hoạt động, khi kiểm thử không nên mặc định số field cố định nếu TTL đang chạy.

## 7. Điều kiện NX, XX, GT, LT ở cấp field

Giống ý tưởng của `EXPIRE` cấp key, `HEXPIRE` có các tùy chọn điều kiện áp dụng **cho từng field**:

| Tùy chọn | Ý nghĩa khi đặt TTL cho field |
| --- | --- |
| `NX` | Chỉ đặt hạn nếu field **chưa có** hạn |
| `XX` | Chỉ đặt hạn nếu field **đã có** hạn |
| `GT` | Chỉ đặt nếu hạn mới **muộn hơn** hạn hiện có |
| `LT` | Chỉ đặt nếu hạn mới **sớm hơn** hạn hiện có |

Chỉ chọn **một** điều kiện trong một lệnh. Field chưa có hạn được xem như có hạn **vô hạn** khi đánh giá `GT`/`LT`: vì vậy `GT` sẽ không tự đặt một hạn hữu hạn lên field vĩnh viễn, còn `LT` có thể đặt.

```redis
DEL lab:hfe:conditional
HSET lab:hfe:conditional a "A" b "B"
HEXPIRE lab:hfe:conditional 90 NX FIELDS 1 a
HEXPIRE lab:hfe:conditional 120 NX FIELDS 1 a
HEXPIRE lab:hfe:conditional 120 GT FIELDS 1 a
HEXPIRE lab:hfe:conditional 30 LT FIELDS 1 a
HEXPIRE lab:hfe:conditional 30 GT FIELDS 1 b
HTTL lab:hfe:conditional FIELDS 2 a b
```

Với thao tác nhanh, các lệnh đặt hạn lần lượt cho kết quả `[1]`, `[0]`, `[1]`, `[1]`, `[0]`. Field `a` còn khoảng 30 giây; field `b` vẫn không có hạn (`-1`). Ví dụ này minh họa việc điều kiện không thỏa **không làm thay đổi TTL**.

Nếu đặt `HEXPIRE key 0 FIELDS 1 field` trên field đang tồn tại, Redis xóa field ngay và trả `[2]`. Tương tự, `HEXPIREAT` với timestamp trong quá khứ cũng dẫn đến xóa ngay; đây không phải “TTL âm có thể quan sát được”. Tránh ghép timestamp từ các đồng hồ khác đơn vị: Unix timestamp tính bằng **giây** khác timestamp tính bằng **mili giây**.

## 8. Các thao tác Hash nào giữ hoặc xóa field TTL?

Một điểm dễ gây sai thiết kế là việc **cập nhật field có thể xóa hạn của field**, trong khi TTL của **cả key** không đổi. Phải phân biệt:

| Thao tác | Ảnh hưởng thường gặp lên **field TTL** | Ảnh hưởng lên **key TTL** |
| --- | --- | --- |
| `HGET`, `HMGET`, `HGETALL`, `HEXISTS` | Chỉ đọc, không tự gia hạn field | Không tự gia hạn key |
| `HSET` ghi đè field đang tồn tại | **Xóa field TTL của field bị ghi đè** | Giữ key TTL đang có |
| `HDEL` field | Xóa field và hạn của field đó | Nếu Hash vẫn còn field khác, key TTL không bị đặt lại |
| `HINCRBY`/`HINCRBYFLOAT` cập nhật giá trị field | Thao tác biến đổi tại chỗ, thông thường **giữ field TTL** hiện có | Giữ key TTL |
| `HEXPIRE` | Đặt/thay hạn của field được chỉ định | Không tự đặt hoặc gia hạn key TTL |
| `HPERSIST` | **Bỏ field TTL** của field được chỉ định | Không bỏ key TTL |
| `EXPIRE` key | Không đặt hạn riêng cho field | Đặt/thay TTL toàn key |
| `PERSIST` key | Không bỏ các field TTL riêng | **Bỏ TTL toàn key** |
| `DEL`/`UNLINK` key | Xóa tất cả field cùng metadata | Xóa key |

**Ví dụ kiểm chứng trường hợp HSET ghi đè:**

```redis
DEL lab:hfe:overwrite
HSET lab:hfe:overwrite otp "111111" attempts "0"
HEXPIRE lab:hfe:overwrite 120 FIELDS 2 otp attempts
HTTL lab:hfe:overwrite FIELDS 2 otp attempts
HSET lab:hfe:overwrite otp "222222"
HINCRBY lab:hfe:overwrite attempts 1
HTTL lab:hfe:overwrite FIELDS 2 otp attempts
```

Kỳ vọng sau cùng: field `otp` đã được `HSET` thay giá trị nên **không còn field TTL** (mã `-1`); field `attempts` vẫn còn hạn khoảng 120 giây sau `HINCRBY`. Đây là lý do không nên giả định “đã đặt TTL một lần thì mọi lệnh cập nhật sau sẽ giữ TTL”.

Với Redis 8.0+, có thể dùng `HSETEX ... KEEPTTL` nếu mục tiêu là **ghi đè field nhưng giữ hạn đang có**; hoặc `HSETEX ... EX seconds` khi muốn gắn hạn mới trong cùng một lệnh. Bản Redis 7.4 không có `HSETEX`, vì vậy cần thiết kế cách ghi với độ nguyên tử phù hợp thay vì thực hiện `HSET` rồi `HEXPIRE` một cách mù quáng trong tình huống cạnh tranh.

## 9. Redis 8.0: HGETEX và HSETEX giúp gộp thao tác

Redis 8.0 bổ sung hai lệnh rất tiện khi ứng dụng cần **đọc/ghi đồng thời điều chỉnh TTL của field**.

### 9.1. HSETEX — ghi field và đặt hạn cùng lúc

```text
HSETEX key [FNX | FXX]
  [EX seconds | PX milliseconds | EXAT timestamp | PXAT timestamp | KEEPTTL]
  FIELDS numfields field value [field value ...]
```

Ví dụ:

```redis
DEL lab:hfe:v8:set
HSETEX lab:hfe:v8:set EX 60 FIELDS 2 code "123456" state "pending"
HTTL lab:hfe:v8:set FIELDS 2 code state
HSETEX lab:hfe:v8:set KEEPTTL FIELDS 1 code "654321"
HTTL lab:hfe:v8:set FIELDS 1 code
```

Lệnh đầu đặt hai field có TTL gần 60 giây. Lệnh ghi tiếp thay `code` nhưng dùng `KEEPTTL` để giữ hạn còn lại. `FNX` chỉ ghi nếu **không field nào** trong nhóm được chỉ định tồn tại; `FXX` chỉ ghi nếu **tất cả field** đã tồn tại. Các tùy chọn `FNX` và `FXX` không dùng cùng nhau. `EX`, `PX`, `EXAT`, `PXAT` và `KEEPTTL` cũng loại trừ nhau.

`HSETEX` trả `1` nếu toàn bộ nhóm field được ghi, `0` nếu không ghi do điều kiện. **Đừng nhầm giá trị này với số field mới được thêm** như cách trả về của `HSET` thông thường.

### 9.2. HGETEX — đọc field và gia hạn/hủy hạn riêng

```text
HGETEX key [EX seconds | PX milliseconds | EXAT timestamp | PXAT timestamp | PERSIST]
  FIELDS numfields field [field ...]
```

Ví dụ:

```redis
HSETEX lab:hfe:v8:session EX 120 FIELDS 2 access "allowed" last_action "view"
HGETEX lab:hfe:v8:session EX 120 FIELDS 1 access
HTTL lab:hfe:v8:session FIELDS 2 access last_action
HGETEX lab:hfe:v8:session PERSIST FIELDS 1 last_action
HTTL lab:hfe:v8:session FIELDS 2 access last_action
```

`HGETEX ... EX 120` đọc giá trị và **làm mới hạn field được đọc** trong một lệnh; `PERSIST` loại bỏ hạn field được chỉ định. Tên tùy chọn `PERSIST` ở đây là **bên trong HGETEX**, không phải lệnh `PERSIST key` bên ngoài. Field còn lại không được gia hạn theo các lệnh tác động tới field khác.

**Chú ý ranh giới nghiệp vụ:** sliding expiration có thể phù hợp với phiên hoạt động nhưng không nên kéo dài vô hạn khi chính sách còn yêu cầu thời gian sống tuyệt đối. Đối với cache, đọc thường xuyên không đồng nghĩa dữ liệu có thể cũ mãi. Nếu key cũng có TTL ngắn hơn, `HGETEX` gia hạn field không ngăn toàn key hết hạn.

## 10. Thiết kế ứng dụng khi không có Hash Field Expiration

Redis 7.2 hoặc cũ hơn **chỉ có TTL cấp key** cho Hash. `HSET user:7 a x b y` và `EXPIRE user:7 60` không có nghĩa từng field có TTL riêng; sau 60 giây **cả Hash biến mất**.

Nếu phải hỗ trợ một server không có HFE, cân nhắc ba phương án:

| Thiết kế | Cách làm | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Tách thành các String key** | `SET user:7:otp 123456 EX 60`, `SET user:7:name An` | TTL độc lập, tương thích nhiều phiên bản | Nhiều key hơn, overhead RAM và truy cập nhiều khóa |
| **Hash + timestamp ở value** | `HSET user:7 otp "123456" otp_expire_at "..."` | Dữ liệu nhóm theo một key | Ứng dụng phải tự kiểm tra hạn và dọn; dễ race hoặc đọc nhầm dữ liệu đã hết hạn |
| **Hash + chỉ mục dọn dẹp** | Lưu deadline trong Sorted Set/job dọn | Cho phép kiểm soát batch/retention | Tăng hạ tầng, yêu cầu đối soát và xử lý lỗi |

Phương án tách thành các key String là cách đơn giản khi cần **thời hạn độc lập, rõ ràng** và số field không quá lớn:

```redis
SET lab:legacy:user:7:otp "123456" EX 60
SET lab:legacy:user:7:name "An"
TTL lab:legacy:user:7:otp
TTL lab:legacy:user:7:name
```

Kết quả: OTP có TTL giảm dần, tên không có TTL (`-1`), dù chúng là **hai key khác nhau**. Trong Redis Cluster, các key này có thể nằm ở slot khác nhau, khiến giao dịch nhiều key không tùy ý thực hiện được; nếu cần cập nhật nguyên tử nhiều key, phải xem xét mô hình dữ liệu hoặc hash tag phù hợp.

**Không dùng giải pháp giả HFE bằng cách chỉ gọi `EXPIRE` cho Hash**: thao tác đó xóa toàn bộ Hash khi hết hạn, không phải một field. Đồng thời, nếu Redis 7.4 có HFE, việc dùng nó vẫn cần kế hoạch migration và xác nhận client tương thích trước khi thay đổi cấu trúc production.

## 11. Tích hợp Java: kiểm tra capability và xử lý phản hồi

Khi xây API Java với **Jedis**, **Lettuce** hoặc **Spring Data Redis**, cần kiểm tra cả ba lớp:

1. Server hỗ trợ lệnh nào (`INFO server`, `COMMAND INFO`).
2. Phiên bản client có phương thức tương ứng hay cần giao diện gửi lệnh thô.
3. User Redis có ACL cho phép thao tác đó hay không.

Ví dụ minh họa API **Jedis** có hỗ trợ HFE (phiên bản thư viện phải cung cấp những phương thức dưới đây):

```java
import redis.clients.jedis.JedisPooled;
import java.util.List;
import java.util.Map;

public class HashFieldExpiryDemo {
    public static void main(String[] args) {
        String key = "lab:hfe:java:7";
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.hset(key, Map.of("nickname", "An", "otp", "123456"));

            // Redis >= 7.4; client Jedis phải hỗ trợ các API này.
            List<Long> changed = redis.hexpire(key, 60, "otp");
            List<Long> fieldTtl = redis.httl(key, "nickname", "otp");

            System.out.println(changed);  // thường [1]
            System.out.println(fieldTtl); // [-1, x] với x khoảng 60
            System.out.println(redis.ttl(key)); // -1: key chưa có TTL
            redis.del(key);
        }
    }
}
```

Đây là ví dụ chạy khi có dependency tương thích và một Redis server tại `127.0.0.1:6379`; nó **không tự cài Jedis hay khởi chạy Redis**. Tùy phiên bản Java/SDK, chữ ký phương thức hoặc kiểu kết quả có thể khác; ví dụ yêu cầu Java có `Map.of`. Với Lettuce, có thể dùng API đồng bộ/bất đồng bộ tùy hệ thống. Nếu server chưa hỗ trợ `HEXPIRE`, **nâng cấp client một mình không giải quyết được**.

Khi tích hợp vào service:

- Không để lệnh `HSET` ngẫu nhiên xóa field TTL mà thiết kế đang phụ thuộc. Dùng API ghi có chính sách rõ ràng, hoặc `HSETEX ... KEEPTTL` trên Redis 8.0+.
- Xử lý mảng kết quả theo đúng **vị trí của từng field**, phân biệt `-1`/`-2` và mã không thỏa điều kiện.
- Không gọi lại một chuỗi `HSET` → `HEXPIRE` riêng rẽ rồi giả định không có race khi nhiều instance Java cùng ghi.
- Kiểm tra hành vi khi replica/failover, timeout, mất kết nối và cache miss; field TTL không thay thế quy trình khôi phục dữ liệu.
- Tránh lưu mã xác thực, token bí mật dưới dạng plaintext không bảo vệ trên Redis chia sẻ; đặt ACL, mạng và TLS theo yêu cầu bảo mật.

## 12. Bộ lab cô lập: thao tác cấp field và cấp key

Những lệnh dưới đây là **ví dụ để người học tự chạy**, không phải thao tác thực hiện trong quá trình viết tài liệu. Chỉ dùng Redis thực hành riêng. Nếu có Docker, có thể tạo container Redis 8.0 với cổng không publish ra host:

```bash
docker pull redis:8.0
docker run --name redis-hfe-lab --rm -d redis:8.0
docker exec redis-hfe-lab redis-cli PING
docker exec -it redis-hfe-lab redis-cli
```

Sau lệnh cuối, bạn đang ở `redis-cli` tương tác trong container. Container dùng `--rm` và không mount volume chia sẻ; không kết nối trực tiếp tới Redis production. Nếu tên container đã tồn tại, xác minh quyền sở hữu trước khi dừng nó; không xóa container của người khác.

### Bài A — Phân biệt TTL cấp key và field

```redis
DEL lab:hfe:lab:two-level
HSET lab:hfe:lab:two-level name "An" code "135790" login_count "4"
HEXPIRE lab:hfe:lab:two-level 120 FIELDS 1 code
TTL lab:hfe:lab:two-level
HTTL lab:hfe:lab:two-level FIELDS 3 name code login_count
EXPIRE lab:hfe:lab:two-level 30
TTL lab:hfe:lab:two-level
HTTL lab:hfe:lab:two-level FIELDS 1 code
```

Giải thích vì sao `TTL` đầu tiên là `-1`, `HTTL code` ban đầu gần 120, rồi sau `EXPIRE` cả key chỉ còn gần 30 giây. **Đừng chờ key tự hết hạn rồi mong `code` vẫn còn 90 giây**.

### Bài B — HPERSIST và PERSIST không giống nhau

```redis
HPERSIST lab:hfe:lab:two-level FIELDS 1 code
HTTL lab:hfe:lab:two-level FIELDS 1 code
TTL lab:hfe:lab:two-level
PERSIST lab:hfe:lab:two-level
TTL lab:hfe:lab:two-level
```

Chạy tiếp **trước khi 30 giây của key trôi qua**. `HPERSIST` gỡ TTL của `code` nhưng không gỡ TTL của key; `PERSIST` gỡ TTL của key nhưng không thay đổi trạng thái TTL từng field. Vì đã gỡ field TTL trước đó, `HTTL code` ở ví dụ này là `-1`. Để chứng minh rõ tính độc lập theo chiều ngược, đặt lại field TTL **sau** `HPERSIST`, rồi gọi `PERSIST` và `HTTL`.

### Bài C — Ghi đè field và giữ TTL bằng HSETEX

```redis
DEL lab:hfe:lab:overwrite
HSET lab:hfe:lab:overwrite code "111111" retries "0"
HEXPIRE lab:hfe:lab:overwrite 120 FIELDS 2 code retries
HSET lab:hfe:lab:overwrite code "222222"
HINCRBY lab:hfe:lab:overwrite retries 1
HTTL lab:hfe:lab:overwrite FIELDS 2 code retries
HSETEX lab:hfe:lab:overwrite EX 60 FIELDS 1 code "333333"
HSETEX lab:hfe:lab:overwrite KEEPTTL FIELDS 1 code "444444"
HTTL lab:hfe:lab:overwrite FIELDS 2 code retries
```

Quan sát `code` mất hạn sau `HSET`, trong khi `retries` vẫn còn hạn sau `HINCRBY`. Tiếp đó `HSETEX EX 60` đặt hạn mới và `HSETEX KEEPTTL` giữ hạn còn lại của `code`. Hai lệnh cuối yêu cầu **Redis 8.0+**.

### Bài D — Dọn đúng key của lab

```redis
UNLINK lab:hfe:probe lab:hfe:course:42 lab:hfe:dual lab:hfe:single lab:hfe:conditional lab:hfe:overwrite lab:hfe:v8:set lab:hfe:v8:session lab:hfe:lab:two-level lab:hfe:lab:overwrite lab:hfe:java:7 lab:legacy:user:7:otp lab:legacy:user:7:name
```

`UNLINK` chỉ gỡ những key được chỉ định. Không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung. Rời `redis-cli` bằng `exit`; dừng container lab bằng `docker stop redis-hfe-lab` trên terminal host.

## 13. Hiệu năng, tính nhất quán và xử lý sự cố

### 13.1. Vì sao HFE không phải phép tối ưu miễn phí?

Mỗi field có hạn yêu cầu Redis lưu thêm metadata thời gian và quản lý quá trình loại bỏ field hết hạn. HFE có thể giảm số lượng **key độc lập** cần tạo, nhưng không phải lúc nào cũng dùng ít RAM hoặc nhanh hơn mô hình khác. Phần lớn lệnh đặt/đọc hạn trên nhiều field có chi phí phụ thuộc số field chỉ định; Hash lớn, số field thay đổi nhanh và lệnh `HGETALL` thường xuyên có thể làm tăng CPU, băng thông và độ trễ.

Redis có cơ chế xử lý expired field, nhưng **đừng dựa vào đúng khoảnh khắc giải phóng RAM vật lý** để làm đồng hồ nghiệp vụ. Nếu cần đếm field đang còn hiệu lực, hãy sử dụng hành vi truy vấn của Redis và kiểm thử theo phiên bản được triển khai. Với dữ liệu có độ tin cậy cao, cần xem xét persistence/backup và yêu cầu recovery thay vì mặc định TTL bảo vệ dữ liệu.

### 13.2. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng chẩn đoán |
| --- | --- | --- |
| `ERR unknown command 'HEXPIRE'` | Server cũ hơn 7.4 hoặc sản phẩm không hỗ trợ | Xem `INFO server` và `COMMAND INFO HEXPIRE` |
| Redis 7.4 chạy `HSETEX` thất bại | `HSETEX` chỉ có từ 8.0 | Nâng cấp đúng cả server/client hoặc dùng `HSET` + `HEXPIRE` với cơ chế phối hợp thích hợp |
| `TTL key` trả `-1` nhưng `HTTL field` còn số dương | Key không có hạn, field có hạn | Đây là hành vi đúng, không phải lỗi |
| `HTTL field` trả `-1` sau khi ghi | `HSET` vừa ghi đè và xóa field TTL hoặc field chưa từng có hạn | Kiểm tra đường ghi, dùng `HSETEX` khi phù hợp |
| `HTTL field` trả `-2` | Field không tồn tại, đã hết hạn hoặc đã bị xóa | Kiểm tra `HEXISTS`, `HGET`, trạng thái key |
| Nhiều field biến mất cùng lúc | TTL **cấp key** hết hạn hoặc key bị xóa | Kiểm tra `TTL key`, `EXPIRE`, đường `DEL` |
| Chỉ có một field biến mất | Field hết hạn hoặc bị `HDEL` | Kiểm tra cấu hình HFE và các thao tác ghi/xóa |
| `HEXPIRE` trả `[0]` | Điều kiện `NX`/`XX`/`GT`/`LT` không thỏa | Đọc `HTTL` trước và sau, xác nhận deadline |
| Lệnh trên Hash báo `WRONGTYPE` | Key hiện có kiểu khác Hash | Kiểm tra `TYPE key`; sửa thiết kế tên key |
| SDK Java không có hàm `httl` | Client chưa hỗ trợ API hoặc dùng phiên bản cũ | Kiểm tra dependency, client compatibility, cân nhắc raw command nếu được hỗ trợ |
| Field không giữ dữ liệu qua sự cố | Persistence/replication/recovery không đúng yêu cầu | Kiểm tra RDB/AOF, failover, backup; TTL không phải lưu bền |

### 13.3. Những chỉ số nên quan sát

Với Hash có field expiration, theo dõi **số field đang còn**, bộ nhớ của key, độ trễ đọc/ghi, cache hit/miss, thay đổi field TTL bất thường và tác động khi nhiều key/field cùng hết hạn. Một số lệnh kiểm tra trong lab:

```redis
TYPE lab:hfe:lab:two-level
HLEN lab:hfe:lab:two-level
HGETALL lab:hfe:lab:two-level
MEMORY USAGE lab:hfe:lab:two-level
INFO memory
INFO stats
```

`MEMORY USAGE` cung cấp ước lượng bộ nhớ của key, không phải tổng chi phí của toàn server. `HGETALL` trả tất cả field, nên cân nhắc khi Hash rất lớn; `HSCAN` giúp duyệt theo lượt thay vì lấy tất cả dữ liệu trong một response. `SLOWLOG` không đo thời gian truyền mạng và Redis Cluster vẫn phân bố **theo key**: các field trong một Hash nằm cùng một key/slot, nên một Hash quá nóng có thể tập trung tải vào một shard.

## 14. Tự kiểm tra hiểu bài

1. Redis 7.2 và 7.4 khác nhau ra sao về TTL của **field trong Hash**? Lệnh nào cho biết Redis server đang hỗ trợ?
2. Cho Hash `user:7` có `name` không TTL và `otp` có field TTL 120 giây. `TTL user:7` trả `-1` có mâu thuẫn với `HTTL user:7 FIELDS 1 otp` hay không?
3. Nếu cả key còn 20 giây, field `otp` còn 100 giây, sau 20 giây field có còn không? Vì sao?
4. `HPERSIST hash FIELDS 1 otp` và `PERSIST hash` khác nhau ở cấp nào?
5. Khi field cuối của Hash hết hạn, `EXISTS hash` và `HLEN hash` sẽ có giá trị nào?
6. `HEXPIRE hash 30 NX FIELDS 1 field` trả `[0]` biểu thị điều gì? `-2` và `2` khác nhau ra sao?
7. Vì sao `HSET` có thể khiến field mất TTL, trong khi `HINCRBY` thường giữ TTL?
8. Khi dùng `HSETEX ... KEEPTTL` trên Redis 8.0, điều gì khác với `HSETEX ... EX 60`?
9. Vì sao chỉ gọi `EXPIRE user:7 60` không phải giải pháp thay thế HFE trên Redis 7.2?
10. Java service cần làm gì khi phát hiện server hỗ trợ `HEXPIRE` nhưng phiên bản SDK chưa có API tương ứng?

**Ghi nhớ:** TTL **của Hash key** và TTL **của từng Hash field** là hai lớp khác nhau. `EXPIRE`/`TTL`/`PERSIST` làm việc ở **cấp key**; `HEXPIRE`/`HTTL`/`HPERSIST` (Redis 7.4+) làm việc ở **cấp field**; `HSETEX`/`HGETEX` (Redis 8.0+) kết hợp giá trị với việc quản lý field TTL. Khi key hết hạn, **tất cả field mất theo** bất kể hạn riêng còn bao lâu. Cần kiểm tra phiên bản server/client, hiểu hành vi ghi đè field, chọn chiến lược phục hồi và đo chi phí vận hành trước khi dùng HFE trong hệ thống production.

### Tham khảo chính thức

- [Redis hashes — Field expiration](https://redis.io/docs/latest/data-types/hashes/): danh mục lệnh, phiên bản hỗ trợ và ví dụ TTL cấp field.
- [HEXPIRE](https://redis.io/docs/latest/commands/hexpire/), [HTTL](https://redis.io/docs/latest/commands/httl/), [HPERSIST](https://redis.io/docs/latest/commands/hpersist/): cú pháp, mã trả về và các tùy chọn điều kiện.
- [HSETEX](https://redis.io/docs/latest/commands/hsetex/) và [HGETEX](https://redis.io/docs/latest/commands/hgetex/): chức năng bổ sung từ Redis 8.0.
