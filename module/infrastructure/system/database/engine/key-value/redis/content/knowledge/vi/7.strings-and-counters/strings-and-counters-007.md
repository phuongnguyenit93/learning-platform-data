# APPEND, STRLEN, GETRANGE và SETRANGE trong Redis

Redis String là kiểu dữ liệu khóa–giá trị cơ bản nhưng không chỉ lưu văn bản. Giá trị String là một **chuỗi byte an toàn với dữ liệu nhị phân** (*binary-safe*): có thể chứa ký tự UTF-8, dữ liệu đã mã hóa, byte `0x00` và số nguyên biểu diễn dưới dạng chuỗi. Bốn lệnh **`APPEND`, `STRLEN`, `GETRANGE` và `SETRANGE`** giúp nối dữ liệu, đo kích thước, lấy một đoạn và thay một đoạn **theo vị trí byte** mà không phải lấy toàn bộ giá trị về ứng dụng.

Bài học nằm trong chương **Chuỗi và bộ đếm**, thuộc mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Các thao tác trên String là nền tảng cho thiết kế khóa, TTL/cache, xử lý đồng thời từ nhiều Java instance và chẩn đoán bộ nhớ/hiệu năng. Mục tiêu là hiểu đúng **đơn vị byte, điểm bắt đầu/kết thúc, tác động lên TTL và ranh giới nguyên tử** trước khi áp dụng các lệnh cho dữ liệu thực.

## 1. Mô hình String và bốn lệnh cần nắm

Một key Redis có đúng một kiểu giá trị tại một thời điểm. Với String, hãy hình dung các byte được đánh số từ **0**:

```text
Giá trị ASCII:  "H e l l o   R e d i s"
Byte index:     0 1 2 3 4 5 6 7 8 9 10
Độ dài:         11 byte

GETRANGE 0 4  -> "Hello"
GETRANGE 6 10 -> "Redis"
GETRANGE -5 -1 -> "Redis"
SETRANGE 6 "World" -> "Hello World"
```

| Lệnh | Cú pháp | Mục đích | Giá trị trả về |
| --- | --- | --- | --- |
| `APPEND` | `APPEND key value` | Nối các byte `value` vào cuối String | Độ dài mới **theo byte** |
| `STRLEN` | `STRLEN key` | Đo số byte của String | Độ dài **theo byte** |
| `GETRANGE` | `GETRANGE key start end` | Đọc đoạn byte từ `start` đến `end`, **bao gồm cả hai đầu** | Dữ liệu đoạn đã lấy |
| `SETRANGE` | `SETRANGE key offset value` | Ghi đè byte từ vị trí `offset`, có thể kéo dài String | Độ dài mới **theo byte** |

Các lệnh trên thao tác với String; nếu key đang chứa Hash, List, Set, Sorted Set hoặc Stream, Redis trả lỗi `WRONGTYPE`. Đối với key không tồn tại, từng lệnh có hành vi cụ thể được mô tả bên dưới. Không dùng `APPEND` để tăng một bộ đếm số học: lệnh đó **nối chữ số**, trong khi `INCR`/`INCRBY` mới thực hiện phép cộng.

## 2. APPEND — nối vào cuối giá trị String

### Cú pháp và trường hợp khóa tồn tại

```redis
SET lab:string:message "Hello"
APPEND lab:string:message " Redis"
GET lab:string:message
STRLEN lab:string:message
```

Kết quả mong đợi:

- `SET` trả `OK`.
- `APPEND` trả `11` vì `Hello Redis` dài 11 byte ASCII.
- `GET` trả `Hello Redis` và `STRLEN` trả `11`.

`APPEND` nối chính xác các byte mà client gửi, **không tự chèn dấu cách hoặc dấu xuống dòng**. Nếu muốn phân tách các phần, ứng dụng phải chủ động thêm ký tự phân cách, hoặc chọn một cấu trúc dữ liệu giữ ranh giới bản ghi như List/Stream.

### Nếu khóa chưa tồn tại

```redis
DEL lab:string:new
APPEND lab:string:new "first"
GET lab:string:new
STRLEN lab:string:new
TTL lab:string:new
```

Khi khóa không tồn tại, `APPEND` hành xử như tạo một String mới chứa `first`: giá trị trả về là `5`. `TTL` là `-1` vì lệnh **không tự đặt hạn hết hạn**. Lệnh `DEL` ban đầu có thể trả 0 nếu chưa có khóa; đó không phải lỗi.

### Phân biệt nối chuỗi và tăng số

```redis
SET lab:string:counter "9"
APPEND lab:string:counter "1"
GET lab:string:counter
INCR lab:string:counter
GET lab:string:counter
```

`APPEND` biến `9` thành chuỗi `91`, rồi `INCR` mới biến `91` thành `92`. Nếu mục tiêu là tăng bộ đếm từ 9 lên 10, hãy dùng `INCR` ngay từ đầu. Với counter có nhiều người dùng ghi đồng thời, một lệnh `INCR` bảo vệ thao tác tăng tốt hơn vòng `GET` → cộng tại Java → `SET`.

### Không dùng một String nối mãi như kho log không giới hạn

Mỗi lần `APPEND`, khóa lớn lên và tiêu tốn thêm bộ nhớ. Nếu nối log hoặc sự kiện liên tục vào một String, ứng dụng còn phải tự quản lý vị trí, ranh giới bản ghi, kích thước, retention và khả năng đọc song song. Với sự kiện có ID cần đọc lại và consumer group, **Redis Streams** thường phù hợp hơn; với một danh sách công việc có thứ tự, List có thể là lựa chọn. `APPEND` hữu ích cho chuỗi nhỏ và có giới hạn rõ ràng, không mặc định là kiến trúc ghi log sản xuất.

## 3. STRLEN — số byte, không phải số ký tự người nhìn thấy

### Đo chuỗi ASCII

```redis
SET lab:string:ascii "Redis"
STRLEN lab:string:ascii
STRLEN lab:string:does-not-exist
```

`STRLEN lab:string:ascii` trả `5`. Với key không tồn tại, `STRLEN` trả **0**; muốn phân biệt key rỗng với key không tồn tại, dùng thêm `EXISTS` hoặc `TYPE`.

```redis
SET lab:string:empty ""
STRLEN lab:string:empty
EXISTS lab:string:empty
EXISTS lab:string:does-not-exist
```

Chuỗi rỗng có độ dài 0 nhưng **vẫn là một khóa tồn tại**: `EXISTS lab:string:empty` trả 1; `EXISTS` đối với khóa chưa được tạo trả 0.

### Unicode và UTF-8: bẫy rất phổ biến

Nếu client gửi văn bản bằng **UTF-8**, một ký tự có thể dùng nhiều byte:

```text
Văn bản:       A é B
Unicode:       U+0041 U+00E9 U+0042
Byte UTF-8:    41 C3 A9 42
Byte index:     0  1  2  3

Số ký tự Unicode (code point): 3
STRLEN Redis:                 4 byte
```

Vì vậy:

```redis
SET lab:string:utf8 "AéB"
STRLEN lab:string:utf8
```

Khi client thực sự gửi chuỗi trên dưới dạng UTF-8, kết quả `STRLEN` là **4**. Nếu hệ điều hành/terminal dùng cách mã hóa khác, byte được gửi và kết quả có thể khác; trong ứng dụng Java nên chuẩn hóa `UTF-8` tại ranh giới mã hóa.

**Lưu ý:** “số ký tự người nhìn thấy” còn phức tạp hơn số Unicode code point; một biểu tượng có thể gồm nhiều code point, dấu tổ hợp hoặc emoji sequence. `STRLEN` không đếm ký tự hiển thị, cũng không kiểm tra văn bản có UTF-8 hợp lệ hay không. Nó đếm byte dữ liệu.

### Tại sao STRLEN có ích trong vận hành?

`STRLEN` là thao tác kiểm tra kích thước String mà không phải trả toàn bộ payload qua mạng. Nó hữu ích để:

- kiểm tra payload có vượt giới hạn ứng dụng trước khi xử lý;
- phát hiện String cache hoặc buffer tăng bất thường;
- kiểm tra `APPEND`/`SETRANGE` có làm giá trị dài ra như dự đoán không.

Tuy nhiên, `STRLEN` chỉ đo dữ liệu của **một String**, không đại diện cho tất cả overhead lưu trữ của key trong Redis. Khi điều tra RAM, kết hợp `MEMORY USAGE key` và `INFO memory`.

## 4. GETRANGE — lấy một đoạn byte theo chỉ số

Cú pháp:

```text
GETRANGE key start end
```

**`start` và `end` đều là vị trí byte, bắt đầu từ 0; `end` là vị trí được lấy vào kết quả (inclusive).** Đây là điểm khác với nhiều API substring có tham số kết thúc *exclusive*.

Giả sử giá trị hiện tại là `Hello Redis` (11 byte ASCII):

```redis
SET lab:string:range "Hello Redis"
GETRANGE lab:string:range 0 4
GETRANGE lab:string:range 6 10
GETRANGE lab:string:range -5 -1
GETRANGE lab:string:range 0 -1
GETRANGE lab:string:range 100 120
GETRANGE lab:string:range 5 4
```

| Khoảng | Kết quả | Giải thích |
| --- | --- | --- |
| `0 4` | `Hello` | Năm byte đầu tiên |
| `6 10` | `Redis` | Bắt đầu từ byte 6, kết thúc tại byte 10 |
| `-5 -1` | `Redis` | Đếm ngược từ cuối: `-1` là byte cuối |
| `0 -1` | `Hello Redis` | Đọc từ đầu tới cuối |
| `100 120` | Chuỗi rỗng | Bắt đầu vượt quá độ dài |
| `5 4` | Chuỗi rỗng | Vị trí bắt đầu sau vị trí kết thúc |

Chỉ số âm được hiểu từ cuối chuỗi; vị trí nằm ngoài phạm vi được xử lý theo quy tắc giới hạn hợp lệ, không buộc ứng dụng phải biết trước chính xác độ dài để lấy phần đuôi. Với khóa **không tồn tại**, `GETRANGE` trả chuỗi rỗng. Chuỗi rỗng không đủ để phân biệt “key không tồn tại” với “đoạn yêu cầu rỗng”; nếu cần, kiểm tra `EXISTS`.

### GETRANGE cắt byte, không cắt ký tự

Với chuỗi UTF-8 `AéB`, các byte là `41 C3 A9 42`:

- `GETRANGE key 0 0` trả byte `41`, là chữ `A`.
- `GETRANGE key 1 2` trả hai byte `C3 A9`, có thể giải mã thành `é`.
- `GETRANGE key 1 1` chỉ trả byte `C3`, **không phải một chuỗi UTF-8 hoàn chỉnh**.

Một client tự giải mã đoạn không đầy đủ có thể hiển thị ký tự thay thế hoặc báo lỗi tùy cách giải mã. Khi cần cắt theo ký tự, nên lấy dữ liệu và dùng thư viện xử lý Unicode phía ứng dụng, hoặc chỉ thực hiện `GETRANGE` ở những ranh giới byte đã biết. Đặc biệt tránh cắt JSON hoặc văn bản UTF-8 theo offset tùy ý rồi dùng như tài liệu văn bản hợp lệ.

### Khi nào nên dùng GETRANGE?

Lệnh này hữu ích nếu giá trị đã có **định dạng byte biết trước** và ứng dụng chỉ cần một phần nhỏ. Nhưng khi lưu JSON hoặc thực thể với các thuộc tính, `HGET`/`HMGET` thường rõ nghĩa hơn so với suy ra offset byte bằng tay. Với file lớn hoặc nội dung cần đọc theo đoạn, cân nhắc object storage/hệ thống chuyên dụng thay vì đặt một blob khổng lồ vào Redis.

## 5. SETRANGE — ghi đè từ một offset, không phải chèn vào chuỗi

Cú pháp:

```text
SETRANGE key offset value
```

`offset` là **vị trí byte không âm** để bắt đầu ghi. Redis thay thế các byte kể từ vị trí đó bằng byte của `value`; nó **không chèn** các byte mới vào giữa rồi đẩy phần đuôi sang phải. Lệnh trả về độ dài mới của String tính theo byte.

### Thay đoạn mà không đổi độ dài

```redis
SET lab:string:patch "Hello Redis"
SETRANGE lab:string:patch 6 "World"
GET lab:string:patch
STRLEN lab:string:patch
```

`Redis` dài 5 byte ASCII và bắt đầu tại byte 6. `SETRANGE` trả `11`; `GET` trả `Hello World`, vẫn dài 11 byte. Không có thao tác tự chèn hoặc tự cắt bớt phần đuôi.

### Ghi ít byte hơn đoạn cũ: phần đuôi vẫn còn

```redis
SET lab:string:patch "Hello Redis"
SETRANGE lab:string:patch 6 "Go"
GET lab:string:patch
```

Kết quả là `Hello Godis`: hai byte `Go` thay hai byte `Re`, phần `dis` **còn nguyên**. Nếu mục tiêu là thay toàn bộ chuỗi bằng `Hello Go`, dùng `SET` hoặc thiết kế một thao tác xây giá trị mới; `SETRANGE` không có chức năng cắt bỏ đuôi.

### Ghi từ đúng cuối chuỗi: kéo dài String

```redis
SET lab:string:patch "Hello"
SETRANGE lab:string:patch 5 " World"
GET lab:string:patch
STRLEN lab:string:patch
```

Vì offset `5` bằng độ dài cũ, thao tác này nối thêm ` World` và kết quả là `Hello World` dài 11 byte. Về ý nghĩa, `APPEND` diễn đạt mục đích “nối cuối chuỗi” rõ ràng hơn; `SETRANGE` phù hợp khi ứng dụng có offset cụ thể.

### Ghi vượt qua cuối chuỗi: vùng trống được lấp bằng byte 0

```redis
SET lab:string:gap "abc"
SETRANGE lab:string:gap 5 "Z"
STRLEN lab:string:gap
```

Kết quả độ dài là **6 byte**:

```text
Index:          0    1    2     3     4    5
Byte:          'a'  'b'  'c'  0x00  0x00  'Z'
STRLEN: 6
```

Redis điền hai byte `0x00` vào khoảng trống giữa `abc` và `Z`. Byte 0 **không phải** ký tự `0` và không phải dấu cách; khi in ra terminal, nó có thể bị escape hoặc không hiển thị rõ. Nếu khóa chưa tồn tại, `SETRANGE` cũng có thể tạo String và lấp các byte từ offset 0 tới trước vị trí ghi bằng `0x00`.

Điều này có hai hệ quả:

1. `SETRANGE` với offset rất lớn có thể cấp phát một String lớn chỉ để lấp khoảng trống bằng byte 0, gây áp lực RAM hoặc lỗi giới hạn bộ nhớ.
2. Một String có `0x00` không tự động là văn bản UTF-8/JSON đúng với định dạng ứng dụng; đừng giả định có thể hiển thị hoặc parse nó như dữ liệu văn bản thông thường.

**Không dùng offset âm** với `SETRANGE`. Nếu cần tính offset từ cuối, hãy xác định độ dài và chuyển sang vị trí không âm; tuy vậy `STRLEN` rồi `SETRANGE` là **hai lệnh riêng**, nên có nguy cơ giá trị bị client khác thay đổi giữa hai bước.

## 6. Tổng hợp: nối, đo, đọc đoạn và cập nhật byte

Một ví dụ tuyến tính để nhớ hành vi của cả bốn lệnh:

```redis
DEL lab:string:workflow
SET lab:string:workflow "Hello"
APPEND lab:string:workflow " Redis"
STRLEN lab:string:workflow
GETRANGE lab:string:workflow -5 -1
SETRANGE lab:string:workflow 6 "World"
GET lab:string:workflow
APPEND lab:string:workflow "!"
STRLEN lab:string:workflow
GETRANGE lab:string:workflow -6 -1
```

| Bước | Giá trị sau thao tác | Giá trị trả về cần chú ý |
| --- | --- | --- |
| `SET` | `Hello` | `OK` |
| `APPEND ... " Redis"` | `Hello Redis` | `11` (độ dài mới) |
| `STRLEN` | Không đổi | `11` |
| `GETRANGE -5 -1` | Không đổi | `Redis` |
| `SETRANGE 6 "World"` | `Hello World` | `11` (độ dài mới) |
| `APPEND ... "!"` | `Hello World!` | `12` |
| `GETRANGE -6 -1` | Không đổi | `World!` |

Đây là ví dụ ASCII để có thể đối chiếu trực tiếp từng chỉ số byte. Khi làm với nội dung UTF-8 nhiều byte hoặc chuỗi nhị phân, các offset phải tính theo **byte thật** chứ không phải vị trí ký tự do Java String cung cấp.

## 7. Ảnh hưởng đến TTL, trạng thái key và kiểu dữ liệu

`APPEND` và `SETRANGE` sửa nội dung String **tại khóa hiện có** nên thông thường **giữ nguyên thời điểm hết hạn** đã đặt. Chúng không tự gia hạn TTL. `STRLEN` và `GETRANGE` chỉ đọc, cũng không làm mới hạn. Nếu `APPEND` hoặc `SETRANGE` tạo một khóa mới từ trạng thái không tồn tại, khóa mới **không có TTL**, trừ khi ứng dụng đặt hạn riêng sau đó.

```redis
SET lab:string:ttl "Hi" EX 120
TTL lab:string:ttl
APPEND lab:string:ttl "!"
TTL lab:string:ttl
SETRANGE lab:string:ttl 0 "Yo"
GET lab:string:ttl
TTL lab:string:ttl
STRLEN lab:string:ttl
GETRANGE lab:string:ttl 0 -1
TTL lab:string:ttl
```

Kết quả dữ liệu sau `SETRANGE` là `Yo!`, độ dài 3 byte; TTL vẫn đang đếm xuống từ hạn 120 giây ban đầu. Nó **không trở về 120** sau mỗi lệnh ghi hoặc đọc. Nếu đã quá 120 giây và khóa hết hạn trước một thao tác sửa đổi, Redis xử lý theo trạng thái khóa không tồn tại ở thời điểm lệnh chạy.

Đối chiếu với `SET`:

```redis
SET lab:string:ttl "updated"
TTL lab:string:ttl
SET lab:string:ttl "updated-again" EX 60
TTL lab:string:ttl
```

`SET` thông thường thay thế String **và xóa hạn cũ**, vì vậy `TTL` trở thành `-1`; `SET ... EX 60` tạo hạn mới gần 60 giây. Nếu muốn thay toàn bộ giá trị mà giữ hạn, có thể dùng `SET ... KEEPTTL` (khi được phiên bản Redis hỗ trợ).

| Lệnh | Khóa không tồn tại | TTL đang có trên String |
| --- | --- | --- |
| `APPEND` | Tạo String mới từ dữ liệu nối | Giữ |
| `STRLEN` | Trả 0 | Không thay đổi |
| `GETRANGE` | Trả chuỗi rỗng | Không thay đổi |
| `SETRANGE` | Tạo String, có thể lấp byte 0 nếu offset lớn hơn 0 | Giữ |
| `SET` thông thường | Tạo String mới | Xóa TTL cũ khi ghi |

Nếu key có kiểu **khác String**, cả bốn lệnh String đều có thể trả lỗi `WRONGTYPE` thay vì tự chuyển đổi kiểu. Không “sửa lỗi” bằng cách xóa một khóa của ứng dụng khác; trước hết kiểm tra `TYPE key` và xem quy ước thiết kế key có đang bị xung đột không.

## 8. Nguyên tử ở mức lệnh và rủi ro đồng thời

Trên một Redis primary, một lời gọi `APPEND` hoặc `SETRANGE` được thực thi như **một lệnh nguyên tử** đối với các lệnh khác. Tuy nhiên, nguyên tử một lệnh không đồng nghĩa **chuỗi nhiều lệnh ở phía ứng dụng là nguyên tử**.

### Hai client cùng APPEND

Nếu client A gửi `APPEND key "A"` và client B gửi `APPEND key "B"` gần cùng lúc, cả hai phần nối có thể được ghi mà không có vòng `GET`/`SET` gây mất cập nhật. Nhưng **thứ tự** trong giá trị cuối có thể là `AB` hoặc `BA` tùy thứ tự server xử lý. Nếu cần trật tự nghiệp vụ hoặc ID/timestamp cho từng bản ghi, nên dùng Stream/List hoặc cơ chế ghi có thứ tự phù hợp.

### Hai client cùng SETRANGE

Nếu A ghi `SETRANGE key 0 "ABC"` và B ghi `SETRANGE key 1 "xy"`, các vùng byte ghi chồng nhau. Kết quả phụ thuộc thứ tự thực thi và ứng dụng không nên giả định hai phiên bản nội dung sẽ tự được hợp nhất theo quy tắc nghiệp vụ. Với cập nhật có điều kiện hoặc “chỉ ghi nếu chưa ai thay đổi”, có thể cân nhắc `WATCH` với `MULTI`/`EXEC`, một Redis script/Function hoặc thiết kế lại cấu trúc dữ liệu.

### Bẫy đọc chiều dài rồi ghi ở cuối

```text
Client A: STRLEN key -> 10
Client B: STRLEN key -> 10
Client A: SETRANGE key 10 "A"
Client B: SETRANGE key 10 "B"
```

Hai client cùng nhìn thấy offset 10 rồi ghi chồng lên cùng vị trí, nên một byte có thể bị thay thế. **Nếu mục tiêu chỉ là nối cuối**, dùng `APPEND` thay cho chuỗi `STRLEN` → `SETRANGE`. Nếu cần bảo đảm kích thước tối đa trước khi nối, phải đưa logic kiểm tra và nối vào một thao tác nguyên tử (ví dụ Lua script), hoặc áp dụng cơ chế đồng thời khác.

Ví dụ ý tưởng script giới hạn String không vượt `maxBytes` (mã Lua chạy trên Redis, **không phải Java**):

```lua
-- KEYS[1]: khóa String
-- ARGV[1]: nội dung cần nối
-- ARGV[2]: giới hạn byte cho phép
local current = redis.call('STRLEN', KEYS[1])
local incoming = string.len(ARGV[1])
local maxBytes = tonumber(ARGV[2])
if not maxBytes or maxBytes < 0 then
    return redis.error_reply('invalid maxBytes')
end
if current + incoming > maxBytes then
    return -1
end
return redis.call('APPEND', KEYS[1], ARGV[1])
```

`string.len` của Lua đếm byte. Script ngăn client khác chen giữa kiểm tra và nối; `-1` ở ví dụ là giá trị do ứng dụng quy ước nghĩa là vượt giới hạn. Script **không tự đặt TTL** cho key mới. Trong Redis Cluster, khóa mà script truy cập phải được khai báo phù hợp và các thao tác nhiều khóa phải tuân thủ ràng buộc hash slot.

## 9. Hiệu năng, bộ nhớ và lựa chọn cấu trúc thích hợp

Cả bốn lệnh đều làm việc trên dữ liệu theo khóa, nhưng độ trễ phụ thuộc **số byte được chuyển và số byte cần ghi** chứ không chỉ số lần gọi:

| Lệnh | Điểm có lợi | Giới hạn cần nghĩ tới |
| --- | --- | --- |
| `STRLEN` | Kiểm tra độ dài mà không truyền payload về client | Không biết số ký tự Unicode hay overhead bộ nhớ Redis |
| `GETRANGE` | Truyền chỉ đoạn byte cần đọc | Đoạn quá lớn vẫn tốn băng thông; cắt ở giữa UTF-8/JSON có thể sai định dạng |
| `APPEND` | Nối bằng một lệnh, tránh read–modify–write tại client | Giá trị lớn dần, có thể gây cấp phát/reallocation và hot key |
| `SETRANGE` | Cập nhật một vùng byte biết trước | Offset quá xa tạo khoảng byte 0 và tốn RAM; ghi chồng vùng gây tranh chấp |

Redis String thường có giới hạn kích thước tối đa **512 MiB** trong cấu hình phổ biến; không nên coi mức giới hạn lý thuyết là kích thước mục tiêu cho một cache entry. Với String rất lớn, chi phí phân bổ bộ nhớ, thời gian truyền dữ liệu, persistence/replication và độ trễ đuôi có thể trở thành vấn đề đáng kể.

Chọn cấu trúc theo ý nghĩa dữ liệu:

- **Counter:** dùng `INCR`/`INCRBY`, không `APPEND` để ghép chữ số.
- **Thuộc tính đối tượng:** Hash với `HGET`/`HSET` giúp cập nhật field theo tên; không phải tự tính byte offset của JSON.
- **Các phần tử có ranh giới:** List hoặc Stream để giữ từng mục, thay vì nối vô hạn vào một String.
- **Cache một DTO đầy đủ:** `SET key json EX seconds` thường rõ ràng hơn việc sửa trực tiếp các byte trong JSON bằng `SETRANGE`.
- **Dữ liệu nhị phân dạng block với offset cố định:** `GETRANGE`/`SETRANGE` có thể phù hợp nếu ứng dụng kiểm soát chặt giao thức dữ liệu, chiều dài và quyền truy cập.

Khi chẩn đoán, kết hợp `STRLEN`, `MEMORY USAGE key`, `INFO memory` và `SLOWLOG GET`; theo dõi thêm p95/p99 ở phía Java client và kích thước request/response. `SLOWLOG` không đo toàn bộ thời gian mạng, còn `STRLEN` không phản ánh toàn bộ memory overhead.

## 10. Ví dụ dùng bốn lệnh từ Java

Ứng dụng Java có thể sử dụng **Jedis**, **Lettuce** hoặc **Spring Data Redis**. Ví dụ sau minh họa API String của Jedis với phiên bản client có hỗ trợ `JedisPooled`; cần thêm dependency Jedis phù hợp với JDK và môi trường build của dự án, đồng thời có Redis test chạy tại `127.0.0.1:6379`:

```java
import redis.clients.jedis.JedisPooled;

public class RedisStringRangesDemo {
    public static void main(String[] args) {
        String key = "lab:string:java:demo";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.set(key, "Hello");

            long newLength = redis.append(key, " Redis");
            long byteLength = redis.strlen(key);
            String firstWord = redis.getrange(key, 0, 4);

            long patchedLength = redis.setrange(key, 6, "World");
            String finalValue = redis.get(key);

            System.out.println("APPEND length: " + newLength);   // 11
            System.out.println("STRLEN: " + byteLength);         // 11
            System.out.println("GETRANGE: " + firstWord);        // Hello
            System.out.println("SETRANGE length: " + patchedLength); // 11
            System.out.println("Final: " + finalValue);          // Hello World

            redis.del(key);
        }
    }
}
```

Đối với giá trị UTF-8 hoặc binary, API nhận/trả `String` có thể ẩn quá trình encode/decode. Ví dụ, Java `String.length()` đếm **UTF-16 code unit**, không phải số byte UTF-8 và cũng không hẳn là số ký tự hiển thị. Để tính byte trước khi gửi:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = "AéB".getBytes(StandardCharsets.UTF_8);
System.out.println(bytes.length);  // 4 byte UTF-8
```

Nếu ứng dụng thao tác trên byte không phải UTF-8 hợp lệ, hãy dùng API byte-array của client và xử lý dữ liệu nhị phân tương ứng. Trong service thật, quản lý client/pool theo vòng đời, đặt timeout, giới hạn payload và không retry lệnh ghi kiểu `APPEND` một cách mù quáng: khi mất kết nối sau khi server đã thực thi lệnh, retry có thể **nối trùng dữ liệu**.

## 11. Bài lab tự kiểm tra với redis-cli

Để tránh ảnh hưởng dữ liệu thật, chỉ chạy trên Redis dành riêng cho thực hành. Các ví dụ dưới đây dùng namespace `lab:string:`. Lệnh xóa chỉ nhắm đến các khóa tạo trong bài; không dùng `FLUSHALL` hoặc `FLUSHDB` trên Redis đang được chia sẻ.

### Bài A — Nối rồi thay đoạn ASCII

```redis
DEL lab:string:exercise:a
APPEND lab:string:exercise:a "One"
APPEND lab:string:exercise:a "-Two"
STRLEN lab:string:exercise:a
GETRANGE lab:string:exercise:a 0 2
GETRANGE lab:string:exercise:a -3 -1
SETRANGE lab:string:exercise:a 4 "SIX"
GET lab:string:exercise:a
```

Kết quả cần dự đoán: sau hai `APPEND`, dữ liệu là `One-Two` dài **7** byte; `GETRANGE 0 2` là `One` và `GETRANGE -3 -1` là `Two`. `SETRANGE 4 "SIX"` ghi đè ba byte `Two` thành `SIX`, nên giá trị cuối là `One-SIX`.

### Bài B — Kiểm tra offset nằm ngoài độ dài

```redis
SET lab:string:exercise:b "abc"
SETRANGE lab:string:exercise:b 5 "Z"
STRLEN lab:string:exercise:b
GETRANGE lab:string:exercise:b 0 2
GETRANGE lab:string:exercise:b 3 4
```

`STRLEN` trả **6**; `GETRANGE 0 2` là `abc`; đoạn `3 4` chứa **hai byte `0x00`**. Cách hiển thị trên terminal phụ thuộc chế độ của `redis-cli`, vì thế đừng dùng khả năng nhìn thấy ký tự trên màn hình để suy ra byte rỗng hay byte 0.

### Bài C — Dữ liệu rỗng, không tồn tại và sai kiểu

```redis
DEL lab:string:exercise:missing
STRLEN lab:string:exercise:missing
GETRANGE lab:string:exercise:missing 0 -1
APPEND lab:string:exercise:missing "x"
TYPE lab:string:exercise:missing
STRLEN lab:string:exercise:missing

HSET lab:string:exercise:hash field value
TYPE lab:string:exercise:hash
```

Giải thích vì sao `STRLEN` với key chưa tồn tại trả 0 và `GETRANGE` trả chuỗi rỗng, nhưng sau `APPEND` thì `TYPE` trả `string`. Thử gọi `STRLEN` hoặc `APPEND` trên khóa Hash **trong lab** để quan sát lỗi `WRONGTYPE`; không cần xóa Hash chỉ để dùng lệnh String.

### Bài D — TTL được giữ sau khi sửa nội dung

```redis
SET lab:string:exercise:ttl "abc" EX 90
APPEND lab:string:exercise:ttl "d"
SETRANGE lab:string:exercise:ttl 0 "A"
GET lab:string:exercise:ttl
TTL lab:string:exercise:ttl
SET lab:string:exercise:ttl "new"
TTL lab:string:exercise:ttl
```

Trong lần chạy nhanh, `GET` trước `SET` cuối trả `Abcd`, TTL trước `SET` cuối vẫn khoảng 90 giây (giảm dần), còn TTL sau `SET` cuối trả `-1`. Hãy đối chiếu với `SET ... KEEPTTL` hoặc `SET ... EX 90` để chọn chính sách phù hợp.

### Dọn đúng khóa đã tạo

```redis
UNLINK lab:string:message lab:string:new lab:string:counter lab:string:ascii lab:string:does-not-exist lab:string:empty lab:string:utf8 lab:string:range lab:string:patch lab:string:gap lab:string:workflow lab:string:ttl lab:string:exercise:a lab:string:exercise:b lab:string:exercise:missing lab:string:exercise:hash lab:string:exercise:ttl
```

`UNLINK` trả về số khóa thực sự tồn tại được gỡ khỏi keyspace, không bắt buộc bằng số tên khóa đã liệt kê. Mọi khóa dọn đều thuộc phạm vi ví dụ; nếu bạn đã tự tạo thêm khóa khác, hãy xác nhận chúng thuộc lab trước khi xóa.

## 12. Những lỗi thường gặp và câu hỏi vận dụng

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `APPEND` trả số không giống độ dài văn bản trên màn hình | UTF-8 dùng nhiều byte mỗi ký tự | Tính độ dài theo byte, chuẩn hóa encoding |
| `GETRANGE` cắt hỏng ký tự tiếng Việt | Offset rơi giữa các byte của một ký tự UTF-8 | Cắt tại ranh giới byte hợp lệ hoặc xử lý Unicode phía client |
| `SETRANGE` tạo ra các byte 0 khó hiển thị | Offset nằm ngoài cuối giá trị | Kiểm tra `STRLEN`, giới hạn offset, định dạng dữ liệu |
| `SETRANGE` thay `Re` bằng `Go` nhưng còn `dis` | Ghi đè thay vì chèn/xóa đoạn | Dùng `SET` toàn bộ giá trị nếu cần thay toàn chuỗi |
| Tăng “bộ đếm” thành `91` thay vì `10` | Dùng `APPEND "1"` trên `9` | Dùng `INCR` |
| Cache không tự hết hạn sau cập nhật | Ứng dụng dùng `SET` không kèm TTL | Dùng `SET ... EX` hoặc `KEEPTTL` tùy chính sách |
| Hai client ghi đè cùng vị trí | `STRLEN` rồi `SETRANGE` không nguyên tử như một khối | Dùng `APPEND` hoặc logic đồng bộ có kiểm soát |
| RAM tăng nhanh vì một key | Nối liên tục hoặc offset rất lớn | Giới hạn kích thước, giám sát `MEMORY USAGE`, cân nhắc cấu trúc khác |
| Lệnh báo `WRONGTYPE` | Key chứa kiểu khác String | Xem `TYPE` và sửa quy ước khóa hoặc lệnh truy cập |

Để tự kiểm tra mức độ hiểu bài, hãy trả lời:

1. `APPEND key "7"` trên String `"12"` trả giá trị gì và dữ liệu mới là gì? `INCR` sẽ khác thế nào?
2. Với `"Hello Redis"`, vì sao `GETRANGE 6 10` và `GETRANGE -5 -1` cùng trả `Redis`?
3. `STRLEN` của `"AéB"` bằng bao nhiêu khi client gửi UTF-8, và vì sao khác `String.length()` trong Java?
4. `SETRANGE key 5 "Z"` trên String `"abc"` tạo ra bao nhiêu byte? Các vị trí 3 và 4 chứa gì?
5. Những lệnh nào trong bốn lệnh có thể làm String dài ra, và lệnh nào chỉ đọc?
6. Vì sao `APPEND` và `SETRANGE` không tự gia hạn TTL cũ, còn `SET` thông thường có thể làm TTL biến mất?
7. Nếu hai Java instance cùng muốn nối cuối một String, vì sao `STRLEN` rồi `SETRANGE` có rủi ro mất dữ liệu hơn `APPEND`?
8. Khi dữ liệu là JSON chứa nhiều field và cần cập nhật một field, vì sao Hash hoặc ghi lại toàn bộ DTO có thể phù hợp hơn `SETRANGE`?

**Ghi nhớ:** `APPEND` nối byte vào cuối String; `STRLEN` đếm **byte**; `GETRANGE` đọc đoạn có **chỉ số kết thúc được bao gồm**, hỗ trợ chỉ số âm; `SETRANGE` **ghi đè** tại offset không âm và có thể lấp khoảng trống bằng byte `0x00`. Các lệnh sửa String hiện có thường **giữ TTL**, nhưng không tự gia hạn. Trong một hệ thống dùng Redis cho cache, dữ liệu tạm, bộ đếm và Java client, hiểu rõ sự khác biệt giữa **byte, ký tự, lệnh nguyên tử và chuỗi nhiều lệnh** là điều kiện để thiết kế an toàn và đo hiệu năng đúng.
