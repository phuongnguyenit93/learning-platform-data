# SET với EX, PX, EXAT, PXAT và KEEPTTL trong Redis

Redis lưu dữ liệu khóa–giá trị trong RAM và hỗ trợ đặt **thời hạn tồn tại (TTL, Time To Live)** cho khóa. Thay vì chạy lệnh `SET` để ghi dữ liệu rồi thực hiện `EXPIRE` trong một bước riêng, Redis cho phép khai báo thời hạn ngay khi ghi bằng các tùy chọn **`EX`, `PX`, `EXAT`, `PXAT`**. Tùy chọn **`KEEPTTL`** giải quyết nhu cầu khác: cập nhật giá trị nhưng giữ thời điểm hết hạn đã có.

Trong chương **Thời hạn dữ liệu** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, hiểu đúng các tùy chọn này giúp thiết kế cache, session, token tạm thời, rate limiting và các cấu trúc dựa trên khóa một cách nhất quán. Những nguyên tắc TTL cũng ảnh hưởng bộ nhớ, persistence, replication và cách ứng dụng Java sử dụng Redis.

Sau bài học, bạn có thể giải thích khi nào nên dùng thời gian **tương đối** hay **tuyệt đối**, phân biệt đơn vị **giây** và **mili giây**, dự đoán chính xác TTL sau mỗi lệnh `SET`, và kiểm tra kết quả bằng `TTL`/`PTTL`.

## 1. TTL trong Redis là gì?

Một khóa Redis có thể ở một trong ba trạng thái:

1. **Không tồn tại**: khóa đã bị xóa, bị eviction hoặc đã hết hạn.
2. **Tồn tại và không có thời hạn**: khóa còn đó cho đến khi bị ghi đè, xóa, eviction hoặc thay đổi theo thao tác khác.
3. **Tồn tại và có thời hạn**: Redis lưu thời điểm hết hạn và sẽ xem khóa không còn hợp lệ khi thời điểm đó đến.

Ví dụ một bản ghi cache:

```redis
SET cache:product:42 '{"name":"Bàn làm việc"}' EX 60
GET cache:product:42
TTL cache:product:42
```

Lệnh `SET` trên ghi giá trị kèm TTL 60 giây. Khi đọc lại ngay, `TTL` thường trả khoảng 60 giây và giảm dần. Sau khi hết hạn, `GET` trả về giá trị null, trừ khi một thao tác khác đã tạo lại khóa.

**TTL áp dụng cho toàn bộ khóa, không cho từng field của một Hash hoặc từng phần tử của Set theo cùng cú pháp `SET`.** Redis có những lệnh/tính năng khác liên quan hạn dùng theo trường trong các phiên bản mới; bài này chỉ xét TTL của **khóa** được thiết lập bằng các tùy chọn của `SET`.

## 2. Cú pháp tổng quát của SET

Cú pháp các tùy chọn liên quan:

```text
SET key value [NX | XX] [GET] [EX seconds | PX milliseconds |
                         EXAT unix-time-seconds | PXAT unix-time-milliseconds | KEEPTTL]
```

Trong đó:

| Tùy chọn | Giá trị đầu vào | Ý nghĩa | Cách hiểu nhanh |
| --- | --- | --- | --- |
| `EX seconds` | Số giây nguyên dương | Hết hạn **sau** số giây chỉ định | Thời hạn tương đối, đơn vị giây |
| `PX milliseconds` | Số mili giây nguyên dương | Hết hạn **sau** số mili giây chỉ định | Thời hạn tương đối, đơn vị ms |
| `EXAT unix-time-seconds` | Unix timestamp, đơn vị giây | Hết hạn **tại** mốc thời gian tuyệt đối | Thời hạn tuyệt đối, đơn vị giây |
| `PXAT unix-time-milliseconds` | Unix timestamp, đơn vị mili giây | Hết hạn **tại** mốc thời gian tuyệt đối | Thời hạn tuyệt đối, đơn vị ms |
| `KEEPTTL` | Không có đối số | Giữ thời điểm hết hạn hiện có khi ghi đè khóa | Không gia hạn hoặc đặt lại TTL |

Các tùy chọn trong cột cuối của cú pháp (**`EX`, `PX`, `EXAT`, `PXAT`, `KEEPTTL`**) là **những lựa chọn thay thế nhau**: một lệnh `SET` chỉ chọn tối đa một trong số này. `NX` và `XX` cũng là hai điều kiện loại trừ nhau. `GET` yêu cầu trả về giá trị cũ của khóa, nếu thao tác hợp lệ; không phải tùy chọn đặt thời hạn.

**Điểm dễ sai:** `EX 30` và `PX 30` không giống nhau. Lệnh đầu tạo thời hạn 30 **giây**, lệnh sau chỉ tạo thời hạn 30 **mili giây**.

### Tương thích phiên bản

Các tùy chọn có lịch sử hỗ trợ khác nhau: `EX`/`PX` được hỗ trợ từ những phiên bản Redis cũ; `KEEPTTL` có từ Redis 6.0, còn `EXAT`, `PXAT` và tùy chọn `GET` của `SET` có từ Redis 6.2. Các lệnh kiểm tra deadline `EXPIRETIME`/`PEXPIRETIME` xuất hiện từ Redis 7.0. Khi hệ thống có nhiều node hoặc dùng Redis managed với phiên bản khác nhau, cần xác minh hỗ trợ trước khi đưa lệnh vào client hoặc automation; `TTL`/`PTTL` là cách kiểm tra thời gian còn lại phổ biến trên các phiên bản cũ hơn.

## 3. EX: hết hạn sau một số giây

`EX` phù hợp khi yêu cầu về thời hạn được diễn đạt bằng giây hoặc phút, ví dụ cache 5 phút hay session tạm 30 phút.

```redis
SET cache:article:17 "article-data" EX 300
TTL cache:article:17
PTTL cache:article:17
```

Giải thích:

- Redis tạo/cập nhật khóa `cache:article:17` và đặt hạn dùng tương đối **300 giây** kể từ lúc server xử lý lệnh.
- `TTL` trả thời gian còn lại theo giây; `PTTL` trả theo mili giây.
- Dùng một lệnh `SET ... EX 300` giúp thao tác ghi dữ liệu và thiết lập TTL diễn ra **nguyên tử ở cấp lệnh Redis**.

Ví dụ chuỗi thao tác tách rời:

```redis
SET cache:article:17 "article-data"
EXPIRE cache:article:17 300
```

Hai lệnh riêng có **khoảng trống giữa các lệnh**: nếu client mất kết nối hoặc ứng dụng gặp lỗi ngay sau `SET`, khóa có thể tồn tại **không TTL**. Với mục tiêu “giá trị mới luôn có hạn dùng”, hãy ưu tiên:

```redis
SET cache:article:17 "article-data" EX 300
```

Đây là tính nguyên tử trong một lệnh Redis; không phải cam kết dữ liệu đã được đồng bộ xuống đĩa trước khi server phản hồi, vì lưu bền còn phụ thuộc RDB/AOF.

### Khi nào EX là lựa chọn tốt?

| Nhu cầu | Ví dụ | Lý do |
| --- | --- | --- |
| Cache sản phẩm 10 phút | `SET cache:product:42 data EX 600` | Thời hạn tương đối đơn giản |
| Mã xác thực tồn tại 2 phút | `SET verify:token:abc value EX 120` | Sau một khoảng thời gian xác định, khóa không còn hợp lệ |
| Session tạm 30 phút | `SET session:42 payload EX 1800` | Dễ biểu diễn bằng giây |

Thời gian hết hạn tính theo đồng hồ của **server Redis** khi xử lý lệnh, nên có thể chênh so với thời điểm client chuẩn bị/gửi request do mạng, hàng chờ và đồng hồ.

## 4. PX: hết hạn sau một số mili giây

`PX` cùng bản chất với `EX` nhưng có đơn vị mili giây. Nó phù hợp cho thời hạn ngắn hoặc cần tinh chỉnh dưới một giây.

```redis
SET token:temporary:42 "abc" PX 1500
PTTL token:temporary:42
TTL token:temporary:42
```

Khóa này có thời hạn ban đầu **1,5 giây**. `PTTL` cho phép quan sát chính xác hơn `TTL` khi thời gian còn lại dưới một giây.

Một số ví dụ quy đổi:

| Mong muốn | Dùng EX | Dùng PX |
| --- | --- | --- |
| 5 giây | `EX 5` | `PX 5000` |
| 90 giây | `EX 90` | `PX 90000` |
| 250 mili giây | Không biểu diễn chính xác bằng EX nguyên giây | `PX 250` |
| 1,5 giây | Không biểu diễn chính xác bằng EX nguyên giây | `PX 1500` |

Lưu ý: việc đặt `PX 250` không đồng nghĩa Redis thực hiện callback nghiệp vụ chính xác sau 250 ms. Nó chỉ đặt **mốc thời điểm khóa không còn được xem là hợp lệ**. Thời gian mạng, lập lịch và cơ chế dọn khóa có thể khiến thời điểm ta quan sát kết quả chênh lệch.

### Ví dụ về khóa kiểm soát cạnh tranh

```redis
SET lock:daily-report "request-8f21" NX PX 30000
```

Ý nghĩa: chỉ ghi khóa nếu **chưa tồn tại** (`NX`), cùng lúc đặt thời hạn tối đa **30 giây**. Mẫu này được dùng cho một số khóa phối hợp đơn giản, nhưng **không tự bảo đảm distributed locking đúng trong mọi sự cố/failover**.

Nếu sử dụng làm lock, giá trị nên là token duy nhất và thao tác giải phóng phải kiểm tra token vẫn thuộc về chính mình, thay vì `DEL` vô điều kiện một khóa có thể đã hết hạn và được tiến trình khác tạo lại. Với thao tác nghiệp vụ cần bảo đảm mạnh, còn phải xem xét fencing token, ngữ nghĩa failover và khả năng xử lý lặp.

## 5. EXAT: hết hạn tại một Unix timestamp tính bằng giây

`EXAT` dùng **mốc thời gian tuyệt đối**, tính bằng số giây từ Unix epoch (`1970-01-01T00:00:00Z`). Khác với `EX 600` (“10 phút sau lúc ghi”), `EXAT 1893456000` có nghĩa “hết hạn lúc **00:00:00 UTC ngày 01/01/2030**” bất kể lệnh được thực thi lúc nào trước mốc đó.

```redis
SET campaign:offer:2029 "active" EXAT 1893456000
TTL campaign:offer:2029
EXPIRETIME campaign:offer:2029
```

Ý nghĩa:

- `EXAT 1893456000` là timestamp **theo giây**.
- `EXPIRETIME` (trên phiên bản hỗ trợ) trả về thời điểm hết hạn Unix **giây**.
- `TTL` cho biết thời gian còn lại **từ hiện tại**, không phải timestamp cố định.

Một ứng dụng có thể dùng EXAT cho sự kiện kết thúc đúng giờ (hạn ưu đãi, hạn vé, token hết hiệu lực tại thời điểm đã ghi trong hệ thống nghiệp vụ).

**Không dùng `EXAT 600` nếu muốn TTL 10 phút.** Giá trị 600 là một mốc thời gian rất xa trong quá khứ, nên khóa sẽ hết hạn ngay theo ngữ nghĩa thời điểm tuyệt đối.

### Chú ý UTC và múi giờ

Unix timestamp không “chứa múi giờ Việt Nam”. Chẳng hạn một chương trình nhận hạn dùng `2030-01-01T07:00:00+07:00` có thể đổi thành `2030-01-01T00:00:00Z`, tương ứng timestamp `1893456000`.

Việc chuyển một ngày/giờ địa phương sang Unix timestamp nên diễn ra bằng thư viện thời gian có hỗ trợ múi giờ. Không nên tự cộng/trừ thủ công bảy giờ trong mọi luồng xử lý, đặc biệt khi hệ thống phục vụ người dùng ở nhiều múi giờ hoặc vùng có daylight saving.

## 6. PXAT: hết hạn tại một Unix timestamp tính bằng mili giây

`PXAT` cũng đặt mốc thời gian tuyệt đối nhưng dùng **mili giây**. Cùng thời điểm 00:00:00 UTC ngày 01/01/2030:

```redis
SET campaign:offer:2029 "active" PXAT 1893456000000
PTTL campaign:offer:2029
PEXPIRETIME campaign:offer:2029
```

- `PXAT 1893456000000` có **13 chữ số** vì đơn vị là mili giây.
- `PEXPIRETIME` (trên phiên bản hỗ trợ) trả Unix timestamp **mili giây**.
- `EXAT 1893456000` và `PXAT 1893456000000` chỉ tới cùng một thời điểm; độ chính xác thể hiện khác nhau.

Khi cần hạn dùng ở thời điểm có phần mili giây, `PXAT` thể hiện chính xác hơn `EXAT`. Nhưng thời điểm khóa được dọn khỏi bộ nhớ vẫn có thể chậm hơn mốc hết hạn; về mặt đọc khóa, Redis phải xử lý dữ liệu đã hết hạn như không còn hợp lệ.

**Lỗi phổ biến:** truyền Unix timestamp giây vào `PXAT` hoặc milliseconds vào `EXAT`. Hai lỗi này có thể làm khóa hết hạn ngay hoặc kéo dài vô lý. Đừng dựa vào số chữ số như một kiểm tra duy nhất; hãy gắn tên biến/kiểu rõ đơn vị.

## 7. KEEPTTL: thay giá trị nhưng giữ thời hạn đã có

Theo mặc định, **`SET key new-value` ghi đè giá trị và xóa TTL trước đó của khóa**, biến khóa thành không có thời hạn. Điều này là nguồn gây rò rỉ cache/session nếu ứng dụng cập nhật thường xuyên mà quên đặt lại TTL.

Ví dụ thao tác mặc định:

```redis
SET session:42 "version-1" EX 120
TTL session:42
SET session:42 "version-2"
TTL session:42
```

Sau lệnh `SET` thứ hai, `TTL session:42` thường trả **-1**, nghĩa là khóa **tồn tại nhưng không còn thời hạn hết hạn**.

Nếu muốn sửa payload mà **không thay ngày/giờ hết hạn**, dùng:

```redis
SET session:42 "version-1" EX 120
TTL session:42
SET session:42 "version-2" KEEPTTL
TTL session:42
```

Lúc này thời hạn còn lại tiếp tục giảm. `KEEPTTL` **không kéo dài TTL thêm 120 giây** và **không khởi động lại đồng hồ**. Nó giữ nguyên deadline đang có tại thời điểm cập nhật.

### Hai tình huống đối lập

| Trạng thái trước SET | Lệnh | Trạng thái sau SET thành công |
| --- | --- | --- |
| Khóa có TTL 120 giây | `SET k v2` | Giá trị mới, **mất TTL** |
| Khóa có TTL 120 giây | `SET k v2 EX 120` | Giá trị mới, **đặt lại TTL 120 giây** |
| Khóa có TTL 120 giây | `SET k v2 KEEPTTL` | Giá trị mới, **giữ deadline cũ** |
| Khóa không có TTL | `SET k v2 KEEPTTL` | Giá trị mới, **vẫn không có TTL** |
| Khóa chưa tồn tại | `SET k v KEEPTTL` | Tạo khóa mới **không có TTL** |

**KEEPTTL không có nghĩa “khóa sẽ luôn có TTL”.** Nếu khóa ban đầu không có thời hạn hoặc chưa tồn tại, không có deadline nào để giữ.

```mermaid
flowchart TD
    S["Khóa k đang có TTL 120 giây"] --> A{"Cập nhật bằng SET k v2"}
    A -->|Không tùy chọn hạn dùng| B["TTL bị xóa; khóa trở thành persistent"]
    A -->|EX 120 / PX 120000| C["Deadline mới, tính từ lúc SET"]
    A -->|KEEPTTL| D["Giữ deadline cũ; TTL tiếp tục giảm"]
    A -->|EXAT / PXAT| E["Deadline mới ở thời điểm tuyệt đối"]
```

### Khi nào nên chọn KEEPTTL?

- **Token có ngày hết hạn cố định:** sửa metadata mà không gia hạn thời gian sống.
- **Session có absolute timeout:** cập nhật payload nhưng không cho người dùng kéo dài thời hạn tuyệt đối chỉ nhờ thao tác cập nhật.
- **Cache đã định hạn theo dữ liệu nguồn:** thay nội dung cache nhưng không thay thời điểm đồng loạt hết hạn.

Nếu nghiệp vụ là **sliding expiration** (mỗi lần truy cập hợp lệ gia hạn thời gian sống), `KEEPTTL` **không** đáp ứng yêu cầu đó. Khi ghi giá trị mới, dùng `SET ... EX/PX ...` để gia hạn; khi chỉ đọc muốn gia hạn TTL, cân nhắc `GETEX` và thiết kế session phù hợp.

## 8. Tương tác với NX, XX, GET và các thao tác khác

`NX` và `XX` là điều kiện ghi:

- `NX`: chỉ ghi khi khóa **chưa tồn tại**.
- `XX`: chỉ ghi khi khóa **đã tồn tại**.
- Khi điều kiện không đạt, Redis **không thay đổi giá trị hay TTL** vì thao tác SET không được thực hiện.

Ví dụ tạo token chỉ một lần:

```redis
SET otp:phone:42 "code-123" NX EX 120
SET otp:phone:42 "code-456" NX EX 120
TTL otp:phone:42
```

Lệnh đầu có thể thành công nếu key chưa có; lệnh thứ hai bị từ chối theo điều kiện NX, nên TTL không bị gia hạn và mã không bị ghi đè. Nếu key đã tồn tại trước lệnh đầu tiên, chính lệnh đầu cũng không ghi.

Ví dụ cập nhật chỉ khi đang còn khóa, đồng thời giữ hạn cũ:

```redis
SET session:42 "version-1" EX 120
SET session:42 "version-2" XX KEEPTTL
TTL session:42
```

Trong ví dụ này, `XX` tránh tạo một session mới nếu session đã hết hạn; `KEEPTTL` giữ deadline nếu cập nhật thành công. Hai tùy chọn giải quyết **hai vấn đề khác nhau**: điều kiện tồn tại và thời điểm hết hạn.

`GET` là tùy chọn của `SET` để lấy giá trị cũ của khóa, ví dụ:

```redis
SET config:mode "old" EX 90
SET config:mode "new" GET KEEPTTL
TTL config:mode
```

Kết quả `SET ... GET ...` là giá trị cũ `old` (nếu có và là String), trong khi giá trị trong Redis đã đổi thành `new` và hạn cũ được giữ. Phản hồi thành công có thể khác `OK` vì `GET` thay đổi loại dữ liệu trả về. Khi giá trị cũ không phải kiểu String, Redis có thể báo lỗi `WRONGTYPE`.

**Không gộp hai tùy chọn đặt hạn dùng trong một SET**, chẳng hạn:

```redis
# Sai: hai lựa chọn expiration loại trừ nhau
SET cache:x value EX 60 PX 60000

# Sai: vừa yêu cầu TTL mới, vừa yêu cầu giữ TTL cũ
SET cache:x value EX 60 KEEPTTL
```

### Những thao tác có thể thay đổi TTL dù không dùng SET

`EXPIRE`/`PEXPIRE` đặt hạn tương đối, `EXPIREAT`/`PEXPIREAT` đặt hạn tuyệt đối; `PERSIST` xóa thời hạn. Một số thao tác sửa giá trị **không phải SET** như `INCR` hoặc `HSET` thường giữ TTL hiện có của khóa. Vì vậy không nên suy rằng “hễ thay đổi bất kỳ giá trị nào thì TTL bị xóa”: đặc điểm này cần kiểm tra theo từng lệnh.

## 9. Cách Redis kiểm soát hạn dùng và các ranh giới cần biết

Redis lưu thông tin hết hạn và dùng cả **kiểm tra khi truy cập (lazy expiration)** lẫn **dọn định kỳ (active expiration)** để loại bỏ key đã hết hạn. Do đó:

- Khi client đọc một khóa đã qua hạn, Redis phải coi khóa như không tồn tại, ngay cả khi bộ nhớ chưa kịp được thu hồi hoàn toàn.
- Không được dựa vào thời điểm thực tế key bị dọn khỏi RAM như một lịch hẹn chính xác tuyệt đối.
- Việc đồng bộ thời gian của máy chủ rất quan trọng, nhất là với `EXAT` và `PXAT`. Redis ghi nhận mốc hết hạn theo thời gian tuyệt đối; điều chỉnh đồng hồ hệ thống có thể ảnh hưởng thời điểm hết hạn.
- Khi lưu bền RDB/AOF và sau restart, TTL được phục hồi cùng dữ liệu theo cơ chế tương ứng; một key đã qua hạn vào lúc khôi phục sẽ không trở thành hợp lệ chỉ vì máy vừa khởi động lại.

Redis không phải bộ lập lịch thực thi công việc. Nếu muốn *chắc chắn* gửi email đúng một thời điểm, cần hệ thống xử lý lịch/sự kiện và cơ chế retry; key expiration chỉ giúp biểu diễn thời hạn dữ liệu.

### TTL, PTTL và mã kết quả đặc biệt

```redis
SET lab:ttl:present "ok"
TTL lab:ttl:present
PTTL lab:ttl:present

SET lab:ttl:short "ok" PX 5000
PTTL lab:ttl:short

TTL lab:ttl:missing
PTTL lab:ttl:missing
```

| Kết quả | `TTL` / `PTTL` có nghĩa |
| --- | --- |
| Số không âm | Thời gian còn lại (giây hoặc mili giây) |
| `-1` | Khóa **còn tồn tại**, nhưng **không có expire** |
| `-2` | Khóa **không tồn tại** hoặc đã hết hạn |

`TTL` trả giá trị theo giây và `PTTL` theo mili giây, nên kết quả có thể bị làm tròn/hiển thị khác nhau gần thời điểm hết hạn. Để kiểm tra ngưỡng thời gian ngắn, ưu tiên `PTTL`. Không nên viết bài kiểm tra chỉ mong đợi một số TTL cố định tại thời điểm đọc vì thời gian luôn trôi giữa các lệnh.

## 10. Cách chọn tùy chọn phù hợp với nghiệp vụ

| Trường hợp | Tùy chọn gợi ý | Vì sao |
| --- | --- | --- |
| Cache kết quả truy vấn giữ 5 phút kể từ lúc làm mới | `EX 300` | Mỗi lần tạo giá trị mới có TTL tương đối |
| Khóa điều phối đơn giản dưới một phút | `NX PX 30000` | Cấp phát nếu chưa có và đặt thời hạn mili giây cùng một lệnh |
| Voucher kết thúc tại một mốc UTC công bố trước | `EXAT timestamp` | Nhiều lần cập nhật vẫn có thể dùng cùng deadline |
| Token hết hạn ở mốc có phần mili giây | `PXAT timestamp_ms` | Chính xác về định dạng timestamp tới mili giây |
| Cập nhật payload session nhưng không gia hạn thời hạn tối đa | `KEEPTTL` | Giữ deadline cũ |
| Session trượt 30 phút sau mỗi lần cập nhật | `EX 1800` | Mỗi lần ghi có deadline mới |
| Chỉ sửa session khi session chưa hết hạn | `XX KEEPTTL` | Không tạo lại khóa đã mất và không kéo dài hạn |

**Lựa chọn giữa EX và EXAT** phụ thuộc ý nghĩa thời gian nghiệp vụ:

- “Dữ liệu hợp lệ trong 15 phút kể từ **lúc ghi**” → `EX 900`.
- “Dữ liệu chỉ hợp lệ đến **12:00 UTC ngày X**” → `EXAT <Unix timestamp>`.

Dùng `EX` liên tục để ghi lại một token vốn phải hết hạn tại mốc tuyệt đối có thể vô tình kéo dài thời gian sống của token. Ngược lại, dùng `KEEPTTL` cho một cache cần TTL mới mỗi lần cập nhật có thể khiến giá trị vừa được cập nhật hết hạn ngay sau đó.

## 11. Kết hợp với ứng dụng Java

Với Redis client Java (Jedis/Lettuce/Spring Data Redis), các API thường nhận `Duration` cho thời hạn tương đối hoặc có khả năng chuyển timestamp tuyệt đối thành đối số của lệnh Redis. Tên phương thức cụ thể phụ thuộc phiên bản thư viện; cần kiểm tra API tương ứng thay vì giả định mọi client có cùng tên method.

### 11.1. Duration cho EX/PX

```java
import java.time.Duration;

Duration cacheTtl = Duration.ofMinutes(5);
long seconds = cacheTtl.getSeconds();      // 300 -> EX 300
long milliseconds = cacheTtl.toMillis();  // 300000 -> PX 300000
```

Chỉ dùng `getSeconds()` khi việc bỏ phần mili giây là chấp nhận được. Chẳng hạn `Duration.ofMillis(1500).getSeconds()` là 1, không phải 1,5; để biểu diễn đủ 1,5 giây hãy dùng `PX 1500`. Một số API client nhận Duration trực tiếp và tự chuyển sang đơn vị phù hợp.

### 11.2. Instant cho EXAT/PXAT

```java
import java.time.Instant;

Instant expiresAt = Instant.parse("2030-01-01T00:00:00Z");
long unixSeconds = expiresAt.getEpochSecond(); // 1893456000 -> EXAT
long unixMillis = expiresAt.toEpochMilli();    // 1893456000000 -> PXAT
```

Nếu nghiệp vụ lưu thời điểm theo `ZonedDateTime` hoặc `OffsetDateTime`, hãy chuyển sang `Instant` rồi lấy Unix timestamp. Tránh nhầm `Instant.getEpochSecond()` với `Instant.toEpochMilli()`.

### 11.3. Nguyên tắc chọn API khi viết Java client

Ứng dụng nên coi `SET` cùng tùy chọn expiration là một thao tác logic. Ví dụ với Spring Data Redis, nhiều API `ValueOperations.set(key, value, Duration)` cho phép đặt TTL ngay khi ghi, nhưng những tùy chọn như `KEEPTTL` hoặc `EXAT` có thể cần API khác hoặc phiên bản client phù hợp.

Không nên thay thế một API `SET ... EX` bằng hai thao tác `set` và `expire` không được nhóm đúng cách nếu dữ liệu bắt buộc phải có thời hạn ngay sau khi tạo. Đồng thời hãy xác định hành vi khi Redis tạm thời không sẵn sàng: retry có thể tạo mốc `EX` mới, trong khi `EXAT` giúp dùng lại một deadline cố định.

## 12. Bài thực hành có thể chạy lại trên Redis lab

Các bước sau dành cho **instance thử nghiệm riêng**, sử dụng tiền tố `lab:expiration:` để hạn chế đụng độ với khóa khác. Quan sát TTL gần đúng; độ trễ giữa các lệnh sẽ làm con số thực tế thay đổi.

### Thí nghiệm A — Phân biệt EX và PX

```bash
redis-cli SET lab:expiration:ex "a" EX 10
redis-cli SET lab:expiration:px "b" PX 1500
redis-cli TTL lab:expiration:ex
redis-cli PTTL lab:expiration:px
redis-cli GET lab:expiration:ex
redis-cli GET lab:expiration:px
```

Sau hơn 1,5 giây, key `lab:expiration:px` sẽ hết hạn, trong khi `lab:expiration:ex` có thể vẫn tồn tại nếu chưa đủ 10 giây.

### Thí nghiệm B — SET thường xóa TTL, KEEPTTL giữ deadline

```bash
redis-cli SET lab:expiration:keep "v1" EX 60
redis-cli TTL lab:expiration:keep
redis-cli SET lab:expiration:keep "v2" KEEPTTL
redis-cli TTL lab:expiration:keep
redis-cli SET lab:expiration:keep "v3"
redis-cli TTL lab:expiration:keep
```

Dự đoán: sau `KEEPTTL`, TTL còn khoảng dưới 60; sau `SET ... "v3"` không có tùy chọn, TTL là `-1`.

### Thí nghiệm C — EXAT và PXAT dùng timestamp tương lai

```bash
# Mốc ví dụ: 2030-01-01T00:00:00Z
redis-cli SET lab:expiration:exat "v" EXAT 1893456000
redis-cli SET lab:expiration:pxat "v" PXAT 1893456000000

# Chạy trên Redis có hỗ trợ EXPIRETIME/PEXPIRETIME
redis-cli EXPIRETIME lab:expiration:exat
redis-cli PEXPIRETIME lab:expiration:pxat
redis-cli TTL lab:expiration:exat
redis-cli PTTL lab:expiration:pxat
```

Hai lệnh tạo cùng deadline. Nếu bạn thực hành **sau mốc 01/01/2030 UTC**, hãy đổi ví dụ sang một timestamp tương lai mới; các mốc tuyệt đối trong quá khứ không còn dùng để quan sát TTL dương.

### Thí nghiệm D — Điều kiện XX và KEEPTTL

```bash
redis-cli DEL lab:expiration:session
redis-cli SET lab:expiration:session "v2" XX KEEPTTL
redis-cli EXISTS lab:expiration:session

redis-cli SET lab:expiration:session "v1" EX 60
redis-cli SET lab:expiration:session "v2" XX KEEPTTL
redis-cli GET lab:expiration:session
redis-cli TTL lab:expiration:session
```

Dự đoán: `XX` không tạo key ở lần đầu khi key chưa tồn tại; sau khi tạo bằng `EX 60`, lệnh cập nhật `XX KEEPTTL` thành công và không gia hạn deadline.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `SET key value` cập nhật cache đang có TTL | Xóa TTL, cache có thể tồn tại lâu hơn dự kiến | Dùng `SET ... EX/PX` hoặc `KEEPTTL` theo yêu cầu |
| Dùng `KEEPTTL` để gia hạn session | Deadline không đổi; session vẫn sắp hết hạn | Dùng `EX/PX` mới nếu chính sách là sliding TTL |
| Nhầm `EX 1500` với `PX 1500` | TTL lệch 1000 lần | Đặt tên biến và ghi rõ đơn vị |
| Nhầm Unix timestamp seconds/milliseconds | Khóa hết hạn ngay hoặc sống quá lâu | `getEpochSecond()` vs `toEpochMilli()` |
| Ghi `SET` rồi `EXPIRE` thành hai thao tác rời | Lỗi giữa chừng tạo khóa không TTL | Dùng tùy chọn expiration ngay trong SET |
| Vừa khai báo `EX` vừa `KEEPTTL` | Lệnh không hợp lệ | Chọn giữ deadline cũ hoặc thay bằng deadline mới |
| Cho rằng TTL mất khi Redis restart | Dữ liệu phục hồi có thể mang thời điểm hết hạn cũ | Đánh giá RDB/AOF và thời gian tuyệt đối |
| Trông đợi key biến mất khỏi RAM đúng từng mili giây | Hiểu sai lazy/active expiration | Dựa vào ngữ nghĩa đọc khóa và đo TTL, không dùng TTL như scheduler |
| Ghi lại token dùng EX ở mỗi lần retry | Vô tình gia hạn token vượt hạn tuyệt đối | Lưu deadline gốc và dùng EXAT/PXAT hoặc giữ TTL hợp lý |

## 14. Câu hỏi tự kiểm tra

1. `SET key value EX 15` và `SET key value PX 15` khác nhau như thế nào về thời hạn?
2. Vì sao `SET k v EX 30` an toàn hơn chuỗi `SET k v` rồi `EXPIRE k 30` khi key bắt buộc phải có TTL?
3. Một key đang còn 50 giây. Sau `SET k new` thì `TTL k` trả gì? Sau `SET k new KEEPTTL` thì sao?
4. Khi nào cần `EXAT` thay cho `EX`? Mốc Unix timestamp có chứa thông tin múi giờ địa phương không?
5. `PXAT 1893456000000` và `EXAT 1893456000` có cùng deadline không? Vì sao?
6. `SET k v XX KEEPTTL` thực hiện điều gì nếu `k` vừa hết hạn trước khi lệnh chạy?
7. `TTL` trả `-1` và `-2` phân biệt hai trạng thái nào?
8. Vì sao đọc khóa đã hết hạn không nhất thiết kéo theo RAM được thu hồi vào đúng mili giây đó?
9. Một token phải kết thúc đúng 18:00 UTC, nhưng ứng dụng retry ghi nhiều lần. Bạn chọn `EX`, `EXAT` hay `KEEPTTL` ở mỗi tình huống nào?

**Ghi nhớ:** `EX` và `PX` khai báo **thời hạn tương đối**; `EXAT` và `PXAT` khai báo **thời điểm tuyệt đối**; `KEEPTTL` **giữ lại deadline hiện có** khi cập nhật giá trị. Lệnh `SET` không có tùy chọn expiration sẽ xóa TTL cũ của key được ghi đè. Hãy chọn phương án theo ý nghĩa nghiệp vụ, xác minh bằng `TTL`/`PTTL`, và luôn phân biệt giây với mili giây để tránh cache, session hoặc token tồn tại sai thời hạn.
