# RESP2, RESP3 và cách biểu diễn yêu cầu–phản hồi trong Redis

Ứng dụng Java gọi `GET`, `SET`, `HGETALL` hay `XADD` thông qua Redis client, nhưng bên dưới là một cuộc trao đổi byte giữa client và Redis server. Giao thức dùng cho cuộc trao đổi đó là **RESP (REdis Serialization Protocol)**. Redis hỗ trợ **RESP2** và **RESP3**: cả hai mô tả cách đóng gói lệnh, giá trị, lỗi và phản hồi trên kết nối; RESP3 bổ sung nhiều kiểu dữ liệu để biểu diễn kết quả rõ nghĩa hơn.

Trong chương **Giao thức và kết nối** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, hiểu RESP là nền tảng để đọc lưu lượng Redis, giải thích hành vi client Java, chẩn đoán lỗi giao thức, pipelining và Pub/Sub. RESP không quy định cách key được lưu trong RAM hoặc cách RDB/AOF ghi dữ liệu xuống ổ đĩa.

**Sau bài này, bạn cần làm được:**

1. Phân biệt RESP2 và RESP3, xác định ý nghĩa các byte đánh dấu kiểu dữ liệu.
2. Tự đọc được thông điệp `GET`, `SET` và phản hồi có giá trị, rỗng, `null` hoặc lỗi.
3. Giải thích khác biệt giữa chuỗi byte truyền qua TCP và cách `redis-cli` hoặc thư viện Java hiển thị kết quả.
4. Hiểu việc chọn RESP phiên bản nào diễn ra **theo từng kết nối**, cùng ảnh hưởng tới pipelining và thông điệp chủ động từ server.

## 1. RESP nằm ở đâu trong kiến trúc Redis?

Redis giữ các cấu trúc String, Hash, Set, Sorted Set và Streams trong bộ nhớ để thực thi lệnh nhanh. Client phải gửi tên lệnh và các đối số cho server; Redis cần trả lại dữ liệu hoặc thông báo lỗi. RESP giải quyết phần **định dạng thông điệp** này.

```mermaid
sequenceDiagram
    participant App as Ứng dụng Java
    participant Lib as Redis client
    participant Net as TCP/TLS
    participant Redis as Redis server
    App->>Lib: get("product:42")
    Lib->>Net: Mã hóa GET product:42 theo RESP
    Net->>Redis: Chuyển chuỗi byte
    Redis->>Redis: Thực thi GET trên keyspace
    Redis-->>Net: Phản hồi RESP
    Net-->>Lib: Chuỗi byte phản hồi
    Lib-->>App: Giá trị Java / null / exception
```

Từ sơ đồ này có ba điều đáng nhớ:

- **TCP là một luồng byte**, không giữ ranh giới giữa các lệnh Redis. Một khung RESP có thể đến trong nhiều lần đọc socket; nhiều khung cũng có thể đến trong cùng một lần đọc.
- **RESP là giao thức biểu diễn dữ liệu**, không phải giao thức lưu bền. Bật AOF, RDB, TTL hoặc replication không thay đổi cấu trúc cơ bản của lệnh `GET` trên dây.
- **Redis client là bộ mã hóa/giải mã**. Một thư viện Java có thể chuyển phản hồi map, số nguyên hoặc lỗi Redis sang kiểu dữ liệu Java, khiến người dùng không nhìn thấy byte RESP trực tiếp.

Redis có thể nhận lệnh dạng *inline* đơn giản trong một số tình huống tương tác, nhưng dạng chuẩn để client gửi lệnh một cách an toàn với dữ liệu chứa dấu cách, xuống dòng hoặc byte nhị phân là **mảng chứa các chuỗi có độ dài xác định**.

## 2. Quy tắc chung: byte đầu tiên, độ dài và CRLF

Trong RESP, byte mở đầu của một phần tử cho biết **kiểu dữ liệu**. Nhiều phần tử theo sau bằng nội dung và cặp kết thúc dòng **CRLF**:

- `\r` là carriage return, byte `0x0D`.
- `\n` là line feed, byte `0x0A`.
- Kết hợp `\r\n` là **hai byte kết thúc dòng**, không phải ký tự xuống dòng đơn `\n`.

Trong mọi khối minh họa wire format của bài này, chuỗi `\r\n` được **viết dưới dạng ký hiệu dễ đọc cho hai byte thực tế**. Mỗi dòng trong các khối minh họa chỉ được tách ra để dễ quan sát; dấu xuống dòng hiển thị giữa các dòng **không phải byte bổ sung** của thông điệp. Khi tạo gói tin, client phải gửi byte `0x0D 0x0A`; không gửi nguyên bốn ký tự dấu gạch chéo, `r`, dấu gạch chéo, `n`.

Đối với chuỗi có chiều dài định trước:

```text
$5\r\n
hello\r\n
```

Đây là **một** giá trị kiểu Bulk String có nội dung `hello` dài 5 byte:

1. `$` cho biết một chuỗi có chiều dài.
2. `5\r\n` thông báo server/client cần đọc đúng 5 byte dữ liệu.
3. `hello` là nội dung.
4. `\r\n` kết thúc phần dữ liệu của chuỗi.

Không được đọc chuỗi Bulk String bằng cách “tìm CRLF đầu tiên trong nội dung”: dữ liệu có thể **tự chứa CR, LF, byte `0x00` hoặc bất kỳ byte nhị phân nào**. Bộ giải mã phải dựa vào con số chiều dài.

**Chiều dài là số byte, không phải số ký tự Unicode.** Ví dụ từ `cà` trong UTF-8 thường chiếm 3 byte (chữ `c` một byte, `à` hai byte), nên nếu gửi dưới dạng Bulk String UTF-8 thì chiều dài là `$3`.

## 3. RESP2: năm kiểu cơ bản

RESP2 dùng năm kiểu dữ liệu với byte đánh dấu như sau:

| Byte đầu | Tên kiểu | Ví dụ biểu diễn trên dây | Ý nghĩa |
| --- | --- | --- | --- |
| `+` | Simple String | `+OK\r\n` | Chuỗi ngắn, không chứa CR/LF bên trong |
| `-` | Simple Error | `-ERR invalid argument\r\n` | Phản hồi lỗi Redis |
| `:` | Integer | `:42\r\n` | Số nguyên có dấu, biểu diễn dưới dạng ASCII |
| `$` | Bulk String | `$3\r\nhey\r\n` | Chuỗi byte có độ dài xác định |
| `*` | Array | `*2\r\n...` | Dãy gồm nhiều phần tử RESP, có thể lồng nhau |

Chú ý: dấu `+` trong `+OK` chỉ là byte mở đầu của Simple String; nó **không phải** toán tử nối chuỗi. Dấu `-` mở đầu khung lỗi, còn số nguyên có dấu dùng `:` (ví dụ `:-1\r\n`).

### 3.1. Simple String, Error và Integer

Ba phản hồi minh họa:

```text
+PONG\r\n
-WRONGTYPE Operation against a key holding the wrong kind of value\r\n
:3\r\n
```

- `PING` thường trả Simple String `PONG`.
- Dùng sai kiểu dữ liệu có thể nhận một Error mang mã `WRONGTYPE`.
- `INCR` trả về một Integer chứa giá trị mới.

**Lỗi RESP là phản hồi có cấu trúc**, không mặc định là kết nối TCP bị đóng. Client thường chuyển nó thành exception hoặc kết quả báo lỗi. Tên, nội dung và hình thức thông báo lỗi chi tiết có thể khác theo lệnh hoặc phiên bản Redis.

### 3.2. Bulk String và ba trường hợp dễ nhầm

```text
$3\r\n
Lan\r\n

$0\r\n
\r\n

$-1\r\n
```

Đây lần lượt là:

1. Chuỗi chứa ba byte `Lan`.
2. **Chuỗi rỗng** dài 0 byte; vẫn có CRLF kết thúc phần nội dung.
3. **Null Bulk String**, thường dùng cho khóa hoặc trường không tồn tại.

`$-1\r\n` hoàn toàn khác với `$0\r\n\r\n`. Với `GET`, một key có giá trị chuỗi rỗng và một key không tồn tại không phải một trạng thái.

### 3.3. Array, mảng rỗng và mảng null

```text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
user:42\r\n
```

Array này có hai phần tử: `GET` và `user:42`. RESP array có thể chứa những kiểu RESP khác, bao gồm các array lồng nhau trong **phản hồi**.

```text
*0\r\n
*-1\r\n
```

`*0` là **mảng có 0 phần tử**; `*-1` là **null array** trong RESP2. Không được tự coi chúng là cùng một giá trị.

## 4. Yêu cầu Redis được mã hóa như thế nào?

Đối với các client thông dụng, lệnh gửi đi dưới dạng:

```text
*<số_đối_số_tính_cả_tên_lệnh>\r\n
$<độ_dài_tên_lệnh>\r\n
<tên_lệnh>\r\n
$<độ_dài_đối_số_1>\r\n
<đối_số_1>\r\n
...
```

Đó là **Array gồm các Bulk String**. Tên lệnh là phần tử đầu tiên. Cách mã hóa này hoạt động tốt khi value là dữ liệu nhị phân và không phụ thuộc vào việc tách bằng dấu cách.

### 4.1. Ví dụ `SET cart:42 ok`

Lệnh ở giao diện CLI:

```redis
SET cart:42 ok
```

Thông điệp RESP (trình bày ký hiệu CRLF):

```text
*3\r\n
$3\r\n
SET\r\n
$7\r\n
cart:42\r\n
$2\r\n
ok\r\n
```

Mảng có **3 phần tử**: `SET` dài 3 byte, `cart:42` dài 7 byte và `ok` dài 2 byte. Nếu thành công, phản hồi thường là:

```text
+OK\r\n
```

### 4.2. Ví dụ `GET cart:42`

```text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
cart:42\r\n
```

Nếu key chứa `ok`, phản hồi:

```text
$2\r\n
ok\r\n
```

Nếu key không tồn tại, RESP2 thường trả:

```text
$-1\r\n
```

Nếu key tồn tại nhưng không phải kiểu String phù hợp với `GET`, Redis trả khung Error tương ứng, ví dụ `-WRONGTYPE ...\r\n`.

### 4.3. Ví dụ số nguyên và nhiều kết quả

Gửi `INCR views:42`:

```text
*2\r\n
$4\r\n
INCR\r\n
$8\r\n
views:42\r\n
```

`views:42` dài 8 byte. Nếu kết quả sau tăng là 12, server trả:

```text
:12\r\n
```

Với `MGET`, Redis trả mảng và có thể chứa cả giá trị lẫn null:

```text
*3\r\n
$1\r\n
A\r\n
$-1\r\n
$0\r\n
\r\n
```

Array trên biểu diễn ba kết quả theo thứ tự: `"A"`, `null` và chuỗi rỗng. Chỉ nhìn số phần tử không đủ để biết giá trị của từng phần tử; cần đọc **byte kiểu** ở từng vị trí.

## 5. RESP3 mở rộng hệ kiểu dữ liệu

RESP3 ra đời để server diễn đạt những khái niệm mà RESP2 phải mô phỏng bằng array hoặc quy ước của từng lệnh. Các kiểu RESP2 quen thuộc như Simple String, Error, Integer, Bulk String và Array vẫn được sử dụng trong RESP3.

| Byte đầu RESP3 | Kiểu | Minh họa ngắn | Ý nghĩa |
| --- | --- | --- | --- |
| `_` | Null | `_\r\n` | Giá trị null riêng biệt |
| `#` | Boolean | `#t\r\n`, `#f\r\n` | Đúng hoặc sai |
| `,` | Double | `,3.14\r\n` | Số thực |
| `(` | Big Number | `(349289032840923850932485\r\n` | Số nguyên có thể vượt phạm vi integer 64-bit |
| `%` | Map | `%2\r\n...` | Tập cặp khóa–giá trị |
| `~` | Set | `~2\r\n...` | Tập phần tử |
| `>` | Push | `>3\r\n...` | Thông điệp server chủ động gửi |
| `\|` | Attribute | `\|1\r\n...` | Metadata gắn với phản hồi tiếp theo |
| `!` | Blob Error | `!<len>\r\n...\r\n` | Thông báo lỗi có độ dài |
| `=` | Verbatim String | `=<len>\r\nfmt:...\r\n` | Chuỗi đi kèm dấu định dạng, chẳng hạn `txt:` |

RESP3 còn mô tả **chunked/streamed string** và **streamed aggregate** cho những dữ liệu không khai báo trước tổng độ dài/số phần tử. Đây là cơ chế của đặc tả RESP3, không có nghĩa mọi lệnh Redis thông thường đều phát ra dạng streaming.

### 5.1. Null, Boolean và Double

```text
_\r\n
#t\r\n
#f\r\n
,3.14\r\n
```

Trong RESP2, một kết quả không tồn tại có thể dùng `$-1\r\n` hoặc `*-1\r\n` tùy ngữ cảnh. RESP3 có kiểu Null riêng `_\r\n`. Tuy nhiên, **kiểu mà một lệnh cụ thể trả về vẫn được quy định bởi lệnh đó**: không phải cứ kết quả có ý nghĩa đúng/sai là server tự trả RESP3 Boolean; ví dụ `EXISTS` vẫn thường trả Integer đếm số key tồn tại.

### 5.2. Map: khác biệt rõ nhất khi đọc Hash

Giả sử Hash `user:42` có hai field:

```redis
HSET user:42 name Lan age 29
HGETALL user:42
```

RESP2 biểu diễn kết quả `HGETALL` như một mảng phẳng gồm các cặp field/value:

```text
*4\r\n
$4\r\n
name\r\n
$3\r\n
Lan\r\n
$3\r\n
age\r\n
$2\r\n
29\r\n
```

RESP3 có thể biểu diễn cùng nội dung bằng **Map**, thể hiện rõ quan hệ key–value:

```text
%2\r\n
$4\r\n
name\r\n
$3\r\n
Lan\r\n
$3\r\n
age\r\n
$2\r\n
29\r\n
```

`%2` có nghĩa **2 cặp** key–value, tức có 4 phần tử con cần giải mã. Với RESP2 `*4`, client phải biết theo ngữ nghĩa `HGETALL` rằng phần tử chẵn là field và phần tử lẻ là value. Không nên giả định tất cả array RESP2 đều chứa cặp.

### 5.3. Set và Push

Một tập hai phần tử biểu diễn theo RESP3 có dạng:

```text
~2\r\n
$1\r\n
x\r\n
$1\r\n
y\r\n
```

Trong các lệnh phù hợp, RESP3 có thể dùng Set thay vì Array để diễn đạt tập phần tử. Thứ tự phần tử của tập không phải hợp đồng dữ liệu mà ứng dụng nên phụ thuộc.

**Push** khác với phản hồi thông thường: server có thể gửi thông điệp chủ động, chẳng hạn khi client nhận sự kiện Pub/Sub, mà không tương ứng trực tiếp với lệnh mới đang chờ một câu trả lời. Bộ giải mã RESP3 phải nhận ra byte `>` và điều phối message đó tới subscriber hoặc listener thích hợp.

### 5.4. Attribute, Verbatim String và Blob Error

Các kiểu bổ sung phục vụ trường hợp cần truyền metadata, dữ liệu gắn định dạng hoặc lỗi chứa nội dung có độ dài:

```text
|1\r\n
+source\r\n
+cache\r\n
+OK\r\n
```

Ví dụ minh họa này có một **Attribute** gồm metadata `source=cache`, theo sau là một phản hồi Simple String `OK`. Attribute bổ sung thông tin cho phản hồi đi sau; nó không phải phản hồi hoàn chỉnh độc lập với dữ liệu tiếp theo. Không nên trông đợi mỗi lệnh Redis sẽ có attribute.

```text
=9\r\n
txt:hello\r\n
```

`=` là Verbatim String, trong đó `txt:` là tiền tố định dạng; độ dài 9 byte tính cả `txt:`.

```text
!21\r\n
SYNTAX invalid option\r\n
```

`!` là Blob Error. Nội dung minh họa dài 21 byte. Các kiểu này có thể không xuất hiện trong kịch bản dùng `GET`/`SET` thông thường nhưng quan trọng đối với bộ giải mã RESP3 đầy đủ.

## 6. So sánh yêu cầu và phản hồi giữa RESP2 với RESP3

| Khía cạnh | RESP2 | RESP3 |
| --- | --- | --- |
| Đóng gói lệnh thông dụng từ client | Array các Bulk String | Vẫn thường dùng Array các Bulk String |
| Giá trị chuỗi | Simple/Bulk String | Tiếp tục hỗ trợ Simple/Bulk String |
| Không có giá trị | Thường là Null Bulk/Null Array | Có Null riêng `_` |
| Hash trả từ `HGETALL` | Mảng phẳng field/value | Map biểu diễn trực tiếp cặp field/value |
| Tập hợp trả từ một số lệnh | Thường dùng Array | Có kiểu Set |
| Số thực, Boolean, số nguyên rất lớn | Thường phải biểu diễn bằng kiểu khác hoặc dựa vào ngữ nghĩa lệnh | Có Double, Boolean, Big Number riêng |
| Thông điệp chủ động | Cách xử lý Pub/Sub riêng, thường dạng Array | Có Push frame tường minh |
| Metadata gắn với phản hồi | Không có kiểu Attribute chung | Có Attribute |
| Hỗ trợ thư viện/client | Rộng, phổ biến lâu năm | Cần client/phiên bản hỗ trợ và đàm phán tương ứng |

**Điều không đổi:** RESP3 không tự làm lệnh `GET` nhanh hơn hay thay đổi cấu trúc lưu trữ String/Hash/Stream bên trong Redis. Khác biệt chính là **cách dữ liệu được biểu diễn và giải mã**, từ đó có thể giảm nhu cầu suy đoán kiểu dựa vào ngữ nghĩa lệnh.

## 7. Chọn phiên bản RESP bằng HELLO

Một kết nối Redis thường bắt đầu với **RESP2** để tương thích. Client có thể yêu cầu chuyển sang RESP3 bằng lệnh:

```redis
HELLO 3
```

Lệnh này cũng có thể được gửi dưới dạng RESP array của Bulk String:

```text
*2\r\n
$5\r\n
HELLO\r\n
$1\r\n
3\r\n
```

Nếu server hỗ trợ và yêu cầu thành công, kết nối được chuyển sang RESP3; `HELLO` trả về thông tin về server và phiên bản giao thức, ở dạng Map trong RESP3. Có thể yêu cầu RESP2 bằng `HELLO 2`. Lệnh `HELLO` còn hỗ trợ một số tùy chọn xác thực/đặt tên client theo cú pháp của Redis.

**Đàm phán là theo kết nối.** Chạy `HELLO 3` trên kết nối A không chuyển kết nối B sang RESP3. Khi client reconnect hoặc pool tạo connection mới, thư viện cần thực hiện lại handshake theo cách nó hỗ trợ. Do đó:

- Một lệnh `redis-cli HELLO 3` chạy độc lập **không** làm cho lần gọi `redis-cli` tiếp theo tự dùng RESP3.
- Redis server không đổi toàn bộ cluster sang RESP3 chỉ vì một client đã gọi `HELLO 3`.
- Thư viện Java có thể tự đàm phán giao thức hoặc dùng mặc định riêng; kiểm tra cấu hình và phiên bản của client đang dùng.

### 7.1. Thực hành với redis-cli

```bash
# Kiểm tra kết nối RESP2, thực thi lệnh và hiển thị kết quả
redis-cli -2 PING
redis-cli -2 HGETALL user:42

# Tạo kết nối mới dùng RESP3
redis-cli -3 PING
redis-cli -3 HGETALL user:42

# Mở phiên tương tác; HELLO 3 và các lệnh sau dùng chung kết nối
redis-cli
```

Trong phiên tương tác trên, lần lượt nhập:

```redis
HELLO 3
HSET user:42 name Lan age 29
HGETALL user:42
HELLO 2
HGETALL user:42
```

Kết quả hiển thị của `redis-cli` phụ thuộc chế độ format, bản CLI và giao thức; các mục `HGETALL` có thể trông giống nhau khi đã được CLI format. **Khác biệt trên dây** nằm ở byte đầu `*` hoặc `%` của phản hồi, không nhất thiết lộ rõ trên màn hình.

Tùy chọn `--raw` yêu cầu CLI hiển thị giá trị đơn giản hơn, nhưng chính vì mất nhãn kiểu trong trình bày nên nó **không phải công cụ đáng tin cậy để phân biệt mọi RESP type**. Muốn kiểm chứng wire format chính xác, cần quan sát/giải mã giao thức bằng công cụ phù hợp trong môi trường test.

## 8. Pipelining và thứ tự phản hồi

RESP cho phép client gửi nhiều lệnh liên tiếp mà chưa cần chờ từng phản hồi. Đây là **pipelining**: giảm số lần chờ theo RTT và tận dụng tốt hơn một kết nối TCP.

Ví dụ client gửi liên tiếp:

```redis
SET k:1 first
INCR counter
GET k:1
```

Trên một kết nối tuần tự thông thường, server trả phản hồi tương ứng theo thứ tự xử lý lệnh:

```text
+OK\r\n
:1\r\n
$5\r\n
first\r\n
```

Để đọc đúng, client phải biết `+OK` thuộc về `SET`, `:1` thuộc về `INCR` và Bulk String `first` thuộc về `GET`. Đây là minh họa với giả định `counter` trước đó chưa tồn tại và không có writer khác cập nhật nó.

**Pipelining khác giao dịch `MULTI`/`EXEC`**:

- Pipelining tối ưu việc gửi và nhận lệnh; nó **không tự biến nhiều lệnh thành một transaction**.
- `MULTI`/`EXEC` có ngữ nghĩa nhóm thực thi của Redis; khi dùng, nhiều lệnh được queue và kết quả nằm trong array của `EXEC`.
- Pipelining trên RESP3 còn phải xử lý **Push frames** có thể đến không theo quy tắc “mỗi lệnh ứng với đúng một frame tiếp theo”.

Ví dụ khái quát `EXEC` thành công có thể trả một array gồm các kết quả của những lệnh đã queue. Một parser không thể chỉ phân tách dữ liệu theo dòng `\n`; nó phải đọc đủ cấu trúc lồng nhau trước khi kết luận phản hồi đã hoàn thành.

### 8.1. TCP có thể cắt hoặc gộp khung dữ liệu

Giả sử server gửi `$5\r\nhello\r\n`. Trong một lần đọc socket, ứng dụng có thể chỉ nhận `$5\r\nhe`, sau đó nhận `llo\r\n` ở lần đọc khác. Cũng có thể một lần đọc nhận cả hai phản hồi liên tiếp `+OK\r\n:1\r\n`.

Một parser đúng cần duy trì **buffer và trạng thái giải mã**:

1. Đọc byte marker và phần metadata tới CRLF.
2. Với Bulk String, đọc đúng số byte đã khai báo và hai byte CRLF cuối.
3. Với Array/Map/Set, tiếp tục đọc đủ số phần tử hoặc cặp.
4. Giữ phần byte còn dư trong buffer để giải mã khung kế tiếp.
5. Khi gặp Push (RESP3), chuyển vào kênh xử lý thông điệp chủ động.

Không nên dùng một lần gọi `read()` hoặc một lần `readLine()` rồi giả định đã có nguyên một phản hồi.

## 9. Pub/Sub, thông điệp chủ động và kết nối dài

Khi client `SUBSCRIBE` một channel, Redis cần đẩy thông điệp đến client **khi có publisher**, không phải chỉ trả lời một lệnh `GET`. Điều này làm kết nối Pub/Sub khác kênh request–response đơn giản.

| Trường hợp | RESP2 | RESP3 |
| --- | --- | --- |
| Phản hồi cho lệnh bình thường | Thông thường một reply theo thứ tự lệnh | Reply theo lệnh, cùng kiểu phong phú hơn |
| Nhận sự kiện Pub/Sub | Thông điệp thường biểu diễn bằng Array; kết nối đã subscribe có hạn chế nhóm lệnh được phép | Có Push frame, rõ ràng với client |
| Client xử lý frame không thuộc yêu cầu đang chờ | Cần xử lý riêng chế độ Pub/Sub | Phải tách riêng Push khỏi reply của các lệnh |

Trên kết nối RESP2 đã vào chế độ subscribe, Redis giới hạn những lệnh thông thường được phép thực hiện. Với RESP3, client có thể gửi các lệnh thông thường trong khi vẫn nhận Push message trên kết nối đã subscribe, miễn là thư viện có cơ chế multiplex và điều phối đúng.

Điều đó **không có nghĩa Pub/Sub tự lưu thông điệp**. Subscriber ngắt kết nối thường không nhận lại những thông điệp đã phát trong lúc offline. Nếu cần lưu lịch sử, consumer group và xử lý lại, hãy đánh giá **Redis Streams** với các đặc tính retention và persistence riêng.

## 10. Từ RESP sang kiểu dữ liệu trong Java

Redis client cho Java như Lettuce hoặc Jedis giúp ứng dụng gọi API cấp cao. Thư viện thường thực hiện:

1. Kết nối TCP hoặc TLS, xác thực và chọn phiên bản giao thức nếu hỗ trợ.
2. Mã hóa tên lệnh và các đối số thành byte RESP.
3. Gửi lệnh, ghép phản hồi đúng với request/promise tương ứng.
4. Giải mã RESP thành `String`, `byte[]`, `Long`, `List`, `Map`, kết quả khác hoặc exception tùy API.
5. Quản lý timeout, reconnect, pipeline và Pub/Sub/Push.

**Bảng liên hệ gần đúng** (không phải hợp đồng kiểu Java của mọi API):

| Giá trị trên dây | Kiểu Java hay được client biểu diễn | Cần chú ý |
| --- | --- | --- |
| RESP Bulk String | `String` hoặc `byte[]` | Phụ thuộc codec và encoding |
| RESP Integer | `Long` hoặc số theo API | Không tự động là Java `boolean` |
| RESP Null | `null` hoặc Optional/trạng thái chuyên biệt | Phân biệt với chuỗi rỗng |
| RESP Array | `List`, mảng hoặc kiểu chuyên biệt | Array có thể lồng nhau |
| RESP3 Map | `Map` hoặc domain object | Key/value có thể là binary |
| RESP3 Set | `Set` hoặc collection tương ứng | Không phụ thuộc thứ tự phần tử |
| RESP Error | Exception / lỗi API | Không nên coi là giá trị String thông thường |
| RESP3 Push | Callback, listener, stream sự kiện | Không ghép vào hàng chờ response theo lệnh |

### 10.1. Minh họa encoder RESP cho lệnh Java

Ví dụ Java dưới đây chỉ minh họa **đóng gói lệnh dạng Array of Bulk Strings** từ các đối số UTF-8. Nó không thay thế một Redis client hoàn chỉnh:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

public final class RespCommandEncoder {
    private static void writeAscii(ByteArrayOutputStream out, String text) {
        byte[] bytes = text.getBytes(StandardCharsets.US_ASCII);
        out.write(bytes, 0, bytes.length);
    }

    public static byte[] encode(String... args) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        writeAscii(out, "*" + args.length + "\r\n");

        for (String arg : args) {
            byte[] bytes = arg.getBytes(StandardCharsets.UTF_8);
            writeAscii(out, "$" + bytes.length + "\r\n");
            out.write(bytes, 0, bytes.length);
            writeAscii(out, "\r\n");
        }
        return out.toByteArray();
    }

    public static void main(String[] args) {
        byte[] request = encode("GET", "user:42");
        System.out.println(new String(request, StandardCharsets.UTF_8));
    }
}
```

Ý quan trọng là `bytes.length`, **không phải** `arg.length()`. Trong Java, `String.length()` đếm đơn vị UTF-16, có thể khác số byte UTF-8. Để hỗ trợ value nhị phân tùy ý, một encoder đầy đủ phải chấp nhận `byte[]` thay vì ép mọi dữ liệu qua `String`.

Mẫu trên chưa kết nối socket, giải mã phản hồi, xử lý byte thiếu, RESP3, timeout, Pub/Sub hoặc lỗi giao thức. Trong ứng dụng Java/Spring thực tế, hãy dùng một Redis client đã được kiểm thử thay vì tự viết parser, trừ khi mục tiêu là học tập hoặc xây thư viện giao thức.

## 11. Các lỗi giao thức thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Parser báo dữ liệu chưa hoàn chỉnh | TCP chỉ chuyển một phần frame, hoặc chưa nhận đủ số byte khai báo | Kiểm tra buffer và quy tắc đọc đúng length |
| Kết quả bị lệch sau một lệnh | Đếm sai byte UTF-8, thiếu CRLF hoặc sai độ dài Array | So sánh số byte thực gửi với metadata RESP |
| `GET` trả `null` nhưng app tưởng chuỗi rỗng | Không phân biệt `$-1`/`_` với `$0` | Kiểm tra giá trị key và parser null |
| Client mong Array nhưng nhận Map | Server/client đã đàm phán RESP3; lệnh như `HGETALL` trả kiểu mới | Kiểm tra `HELLO` và hỗ trợ RESP3 của client |
| Parser báo byte `>` không hợp lệ | Không hỗ trợ RESP3 Push nhưng kết nối nhận Pub/Sub/message | Cập nhật parser hoặc xử lý Push riêng |
| Lỗi `-NOAUTH`, `-NOPERM` hoặc `-WRONGTYPE` | Redis trả khung lỗi hợp lệ ở mức giao thức | Kiểm tra ACL/auth và lệnh/kiểu dữ liệu, không “sửa” RESP |
| Chậm dù parser hoạt động đúng | RTT, nhiều round trip, phản hồi lớn, lệnh nặng hoặc client blocking | Đo p95/p99, payload size, pipelining, `SLOWLOG` và network |
| Sau reconnect kiểu phản hồi thay đổi | Connection mới chưa đàm phán cùng RESP version | Kiểm tra handshake trên từng connection/pool |

Đặc biệt, dữ liệu Redis thường xuyên là chuỗi byte nhưng client có thể **tự giải mã thành UTF-8**. Nếu ứng dụng lưu ảnh, protobuf hay dữ liệu nén trong value, cần dùng codec binary-safe; không thể suy rằng mọi payload hợp lệ đều là văn bản.

## 12. Thực hành đọc và phân tích khung RESP

### Bài thực hành A — Đếm số byte

Hãy kiểm tra thông điệp:

```text
*3\r\n
$3\r\n
SET\r\n
$4\r\n
name\r\n
$3\r\n
cà\r\n
```

Giả định dùng UTF-8. `cà` có hai ký tự Unicode nhưng ba byte. Vì vậy `$3` là đúng; nếu ghi `$2`, parser sẽ đọc thiếu một byte rồi gặp dữ liệu sai tại phần CRLF, dẫn đến lỗi đồng bộ khung.

### Bài thực hành B — Đọc array kết quả

```text
*4\r\n
:7\r\n
$0\r\n
\r\n
$-1\r\n
+OK\r\n
```

Hãy liệt kê từng giá trị cùng kiểu: Integer 7, Bulk String rỗng, Null Bulk String, Simple String `OK`. Đây là ví dụ về một Array pha trộn các kiểu, thường gặp ở những phản hồi tổng hợp hoặc nested.

### Bài thực hành C — Chuyển từ RESP2 sang RESP3

Một người dùng chạy `HGETALL` và nhận mảng 4 phần tử ở RESP2. Khi chuyển kết nối sang RESP3, có thể nhận Map 2 cặp. Hãy giải thích vì sao **dữ liệu Redis không hề đổi**, nhưng parser và kiểu trả về ở thư viện cần hỗ trợ Map.

### Câu hỏi tự kiểm tra

1. Vì sao khi truyền giá trị nhị phân qua Redis, Bulk String an toàn hơn cách tự tách đối số theo khoảng trắng?
2. `$-1\r\n`, `$0\r\n\r\n` và `_\r\n` khác nhau như thế nào?
3. Khi gửi `GET user:42`, vì sao Array bắt đầu bằng `*2` và độ dài `user:42` phải là `$7`?
4. RESP3 Map giải quyết hạn chế nào của phản hồi `HGETALL` trên RESP2?
5. Tại sao một kết nối mới không tự dùng RESP3 chỉ vì một kết nối khác đã chạy `HELLO 3`?
6. Pipelining có làm các lệnh `SET`/`INCR`/`GET` trở thành một giao dịch nguyên tử không?
7. Parser xử lý RESP3 Push khác gì với parser chỉ ghép mỗi phản hồi vào một lệnh đã gửi?
8. Vì sao đọc một lần từ TCP socket có thể chưa đủ để giải mã hoàn chỉnh một RESP Bulk String?

**Ghi nhớ:** RESP là ngôn ngữ trao đổi byte giữa Redis client và server. RESP2 có năm kiểu cơ bản; RESP3 giữ khả năng biểu diễn quen thuộc và bổ sung Null, Boolean, Double, Map, Set, Push cùng các kiểu khác. Client thường gửi lệnh dưới dạng Array của Bulk String; server trả khung tương ứng với kết quả. Hiểu marker, CRLF, độ dài byte và cơ chế chọn giao thức theo kết nối sẽ giúp triển khai client Java, pipelining và Pub/Sub đúng cách, đồng thời chẩn đoán sự cố mà không nhầm lỗi giao thức với lỗi dữ liệu hoặc persistence.
