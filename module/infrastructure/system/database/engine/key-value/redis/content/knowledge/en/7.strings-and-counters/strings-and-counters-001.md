# Biểu diễn chuỗi, số và dữ liệu nhị phân bằng String trong Redis

## 1. String là gì và vì sao cần hiểu cách biểu diễn?

Trong Redis, **String** là một kiểu giá trị cơ bản có thể lưu **một dãy byte** dưới một key. Tên “String” dễ khiến người mới học nghĩ rằng giá trị chỉ được chứa văn bản. Thực tế, cùng một kiểu Redis String có thể biểu diễn:

- Văn bản: tên hiển thị, mã trạng thái, nội dung cache dạng text hoặc JSON đã tuần tự hóa.
- Số nguyên: số lượt xem, số lần thử đăng nhập, lượng tồn kho tạm thời hoặc một bộ đếm.
- Số thập phân: giá trị dạng chuỗi số để các lệnh số thực của Redis xử lý trong những tình huống phù hợp.
- Dữ liệu nhị phân: byte có giá trị bất kỳ, bao gồm byte `0x00`, dữ liệu đã nén, mã hóa hoặc một blob nhỏ.
- Bit flags/bitmap: nhiều cờ bật/tắt được mã hóa vào các bit của cùng một giá trị String.

Điều này hữu ích cho module **Redis — hệ thống dữ liệu khóa–giá trị**: trước khi thiết kế cache, counter, TTL hay giao tiếp với Java client, cần biết **Redis lưu dữ liệu gì**, **lệnh nào diễn giải dữ liệu theo kiểu số**, và **khi nào client phải tự mã hóa hoặc giải mã**.

Ví dụ ba key sau đều có `TYPE` là `string`:

```redis
SET demo:string:message "Xin chào Redis"
SET demo:string:views "41"
SET demo:string:json "{\"id\":\"p104\",\"name\":\"Áo thun\"}"

TYPE demo:string:message
TYPE demo:string:views
TYPE demo:string:json
```

Redis **không có kiểu key riêng tên là “Integer” hay “JSON”** trong Redis String của lõi Redis. Nội dung có thể trông giống số hoặc JSON, nhưng ý nghĩa và cách giải mã phụ thuộc vào ứng dụng và lệnh truy cập.

## 2. Mô hình dữ liệu: key, value và byte

Mỗi key trong Redis có một kiểu dữ liệu. Khi key có kiểu String, giá trị của nó là một **chuỗi byte an toàn với dữ liệu nhị phân** (*binary-safe*). Redis không yêu cầu nội dung là UTF-8 hợp lệ, cũng không tự thêm dấu kết thúc chuỗi kiểu C.

```text
Redis key                           Redis value (type = string)
---------------------------------   -----------------------------------
demo:string:greeting              ->  [58 69 6E 20 63 68 C3 A0 6F]
demo:string:counter               ->  [34 32]
demo:string:blob                  ->  [00 FF 41 7F]

                                  Giá trị là byte; diễn giải do
                                  lệnh Redis và client quyết định.
```

Trong hình trên, các cặp ký tự là **byte ở hệ thập lục phân**:

- `58 69 6E 20 63 68 C3 A0 6F` tương ứng văn bản UTF-8 `Xin chào`.
- `34 32` là hai byte của ký tự `4` và `2`, nên có thể được diễn giải thành số nguyên 42.
- `00 FF 41 7F` là bốn byte bất kỳ; không nhất thiết tạo thành văn bản UTF-8 hợp lệ.

**Binary-safe** có nghĩa Redis có thể lưu và trả về byte `0x00` hoặc byte không phải ký tự in được mà không cắt dữ liệu theo dấu kết thúc chuỗi. Nó **không có nghĩa** mọi chương trình hoặc terminal khi hiển thị giá trị đều giải mã được dữ liệu đó. Redis client phải chọn đúng kiểu dữ liệu đầu vào/đầu ra.

### 2.1. Dữ liệu và cách diễn giải là hai tầng khác nhau

Một key String có thể chứa `"42"`. Khi gọi `GET`, Redis trả về dữ liệu của chuỗi; khi gọi `INCR`, Redis thử **phân tích cùng nội dung** như một số nguyên có dấu. Nếu dữ liệu chứa `"abc"`, lệnh `GET` vẫn hợp lệ nhưng `INCR` báo lỗi.

Tương tự, Redis không kiểm tra cú pháp JSON khi `SET` một chuỗi JSON, và `GET` không chuyển JSON thành object Java. Việc tuần tự hóa/giải tuần tự hóa là trách nhiệm của client hoặc một cơ chế dữ liệu khác được chọn rõ ràng.

### 2.2. Giới hạn và chi phí bộ nhớ

Theo giới hạn mặc định thông dụng của Redis, một giá trị String có kích thước tối đa khoảng **512 MiB**; giới hạn thực tế phụ thuộc phiên bản và cấu hình máy chủ. Đây là **giới hạn kỹ thuật**, không phải kích thước payload được khuyến khích. Với cache có hàng triệu key, mỗi tên key, giá trị và cấu trúc quản lý đều tiêu thụ bộ nhớ; một String lớn còn tăng chi phí truyền mạng, đọc/ghi và sao chép dữ liệu.

Redis có những **encoding nội bộ** tối ưu cho một số giá trị String như `int`, `embstr` hoặc `raw`, có thể quan sát bằng `OBJECT ENCODING` trong môi trường học tập. Những encoding này có thể thay đổi theo phiên bản và cách Redis xử lý giá trị. Hợp đồng của ứng dụng vẫn là **Redis type = string**; không nên phụ thuộc vào encoding nội bộ để quyết định tên key hay logic nghiệp vụ.

## 3. Biểu diễn văn bản: UTF-8, ký tự và byte

### 3.1. Lưu và đọc một chuỗi

```redis
SET demo:string:text "Xin chào"
GET demo:string:text
TYPE demo:string:text
STRLEN demo:string:text
```

Nếu terminal và client gửi văn bản theo **UTF-8**, `GET` hiển thị `Xin chào`, `TYPE` trả về `string` và `STRLEN` trả về **9**, dù chuỗi hiển thị có **8 ký tự Unicode**. Lý do: chữ `à` chiếm 2 byte trong UTF-8, còn các ký tự ASCII ở ví dụ chiếm 1 byte.

| Khái niệm | Ví dụ `Xin chào` | Điều đo |
| --- | --- | --- |
| Chuỗi ký tự người dùng nhìn thấy | `Xin chào` | Văn bản hiển thị |
| Số Unicode code point | 8 | Các điểm mã Unicode trong chuỗi ví dụ |
| Số byte UTF-8 | 9 | Kích thước byte mà Redis lưu |
| `STRLEN key` | 9 | **Số byte** trong giá trị Redis String |

Với emoji, ký tự ghép hoặc dấu Unicode kết hợp, số ký tự người dùng cảm nhận cũng có thể khác số code point. Redis String không định nghĩa các thao tác cắt theo “ký tự” hay “grapheme”; những lệnh thao tác đoạn dữ liệu vận hành theo **vị trí byte**.

### 3.2. GETRANGE lấy byte, không lấy ký tự Unicode

```redis
GETRANGE demo:string:text 0 2
```

Lệnh trên lấy ba byte đầu, tương ứng `Xin`. Trong Redis, `GETRANGE key start end` dùng chỉ số byte bắt đầu từ 0, và **bao gồm cả vị trí `end`**. Lệnh hỗ trợ chỉ số âm tính từ cuối giá trị.

Với văn bản UTF-8 có ký tự đa byte, việc cắt giữa ký tự có thể trả về chuỗi byte không giải mã UTF-8 được. Không dùng `GETRANGE` để “lấy 10 chữ đầu” của văn bản tiếng Việt. Hãy lấy toàn bộ giá trị rồi xử lý Unicode ở ứng dụng, hoặc lưu nội dung theo cấu trúc phù hợp với nhu cầu truy vấn.

### 3.3. Chuẩn hóa dữ liệu văn bản

Để hai client Java, JavaScript hoặc Python cùng đọc được một key String:

1. Thống nhất **UTF-8** cho giá trị văn bản.
2. Thống nhất cấu trúc nội dung: văn bản thuần, JSON, CSV hoặc định dạng khác.
3. Quy định cách xử lý giá trị rỗng, ký tự xuống dòng và Unicode normalization nếu chuỗi được so sánh hoặc làm định danh.
4. Không giả định một giá trị chứa byte bất kỳ là văn bản hợp lệ.
5. Với JSON, xác định version schema và chiến lược cập nhật vì Redis không tự hiểu từng field của JSON lưu trong String.

## 4. Biểu diễn số nguyên bằng Redis String

Redis String có thể lưu chuỗi biểu diễn số nguyên ở hệ thập phân. Các lệnh `INCR`, `DECR`, `INCRBY` và `DECRBY` biến String thành **bộ đếm nguyên tử** rất tiện dụng.

### 4.1. Lưu số và tăng/giảm

```redis
SET demo:string:counter 41
GET demo:string:counter
TYPE demo:string:counter
INCR demo:string:counter
INCRBY demo:string:counter 8
DECR demo:string:counter
DECRBY demo:string:counter 10
GET demo:string:counter
```

Diễn biến giá trị:

| Thao tác | Giá trị sau thao tác |
| --- | ---: |
| `SET ... 41` | 41 |
| `INCR` | 42 |
| `INCRBY ... 8` | 50 |
| `DECR` | 49 |
| `DECRBY ... 10` | 39 |

Toàn bộ thời gian này, `TYPE demo:string:counter` vẫn là `string`. Kết quả của các lệnh tăng/giảm là giá trị số mới; khi gọi `GET`, giá trị tiếp tục được truyền như nội dung của Redis String.

### 4.2. Giới hạn miền giá trị và lỗi chuyển kiểu

Các phép tăng/giảm số nguyên yêu cầu giá trị hiện có là một **số nguyên có dấu 64 bit hợp lệ**, trong khoảng:

\[
-2^{63} \leq n \leq 2^{63}-1
\]

Nếu key chưa tồn tại, `INCR key` coi giá trị ban đầu là 0 rồi tạo key mới có giá trị 1. Nếu key chứa văn bản không phải số nguyên, giá trị có phần thập phân hoặc kết quả vượt giới hạn 64 bit, Redis báo lỗi và không hoàn tất phép tăng/giảm đó.

```redis
SET demo:string:not-number "hello"
INCR demo:string:not-number

SET demo:string:decimal "1.5"
INCR demo:string:decimal
```

Hai lệnh `INCR` này đều phải được xem là **ca lỗi có chủ đích**, không phải dữ liệu đầu vào hợp lệ. Không dùng `INCR` cho ID có chữ/số trộn lẫn, số có dấu phân tách hàng nghìn hoặc số thực.

### 4.3. Tính nguyên tử của lệnh INCR

Giả sử hai request cùng đọc key `views` có giá trị 10 và muốn tăng lên 11. Nếu client triển khai như sau:

```text
Client A: GET views -> 10
Client B: GET views -> 10
Client A: SET views 11
Client B: SET views 11
```

Kết quả cuối là 11, làm mất một lượt tăng. Nếu cả hai gọi `INCR views`, Redis thực thi từng lệnh một cách nguyên tử, nên sau hai lần tăng thành công giá trị là 12.

```redis
SET demo:string:views 10
INCR demo:string:views
INCR demo:string:views
GET demo:string:views
```

Kết quả cuối trong ví dụ này là `12`.

**Giới hạn của tính nguyên tử:** mỗi lệnh `INCR` là nguyên tử trên một Redis instance thực thi nó, nhưng một quy trình nhiều lệnh như “INCR rồi EXPIRE” chưa tự động nguyên tử. Nếu phải cập nhật đồng thời nhiều key, kiểm tra điều kiện hoặc gắn TTL không có khoảng trống, cần thiết kế transaction, Lua script hoặc cơ chế phù hợp. `INCR` cũng không tự mang ý nghĩa idempotent: gửi lại cùng một yêu cầu sau lỗi mạng có thể tăng thêm lần nữa.

## 5. Biểu diễn số thực và tiền tệ

### 5.1. INCRBYFLOAT

Redis hỗ trợ tăng một giá trị số thực được biểu diễn trong String bằng `INCRBYFLOAT`:

```redis
SET demo:string:measurement "1.5"
INCRBYFLOAT demo:string:measurement 0.25
GET demo:string:measurement
```

Trong ví dụ, kết quả có thể đọc là `1.75`. Khác với `INCR`, lệnh `INCRBYFLOAT` phân tích đầu vào như số thực; nó không tạo ra một “Redis Float type” riêng.

Phép tính số thực **không phù hợp cho những bài toán đòi hỏi số thập phân chính xác tuyệt đối**, đặc biệt là kế toán và tiền tệ, do vấn đề biểu diễn/làm tròn số thực và cách ứng dụng diễn giải kết quả. Đừng dùng Redis String với số thực để thay thế hệ thống sổ cái hay giao dịch tài chính.

### 5.2. Lưu tiền bằng số nguyên theo đơn vị nhỏ nhất

Với các phép tính đơn giản cần tránh phần lẻ số thực, có thể biểu diễn số tiền dưới dạng **số nguyên theo đơn vị nhỏ nhất mà nghiệp vụ quy định**, chẳng hạn số đồng Việt Nam hoặc số cent:

```redis
SET demo:string:cart:total-vnd 250000
INCRBY demo:string:cart:total-vnd 15000
GET demo:string:cart:total-vnd
```

Kết quả là `265000`, tức 265.000 VND nếu hợp đồng dữ liệu quy định đơn vị là đồng. Với số tiền nhiều loại tiền tệ, cần đưa currency và quy tắc làm tròn vào hợp đồng rõ ràng. Không áp dụng cách này để thay thế kiểm soát tính nhất quán khi có hoàn tiền, đồng thời cập nhật nhiều khoản hoặc yêu cầu audit.

## 6. Biểu diễn dữ liệu nhị phân (binary)

### 6.1. Giá trị String không bắt buộc là text

Một Redis String có thể chứa các byte như:

```text
00 FF 41 7F C0
```

Đây là 5 byte, bao gồm `00` (*NUL*) và `FF` không phải byte UTF-8 đơn lẻ hợp lệ. Redis vẫn lưu, đọc và đếm độ dài đúng như dữ liệu đầu vào. Tuy nhiên, nếu client ép các byte này sang UTF-8 `String` của Java, có thể xảy ra ký tự thay thế hoặc mất khả năng khôi phục byte gốc.

**Nguyên tắc:** dữ liệu là văn bản thì dùng codec văn bản với UTF-8; dữ liệu nhị phân thì dùng API **`byte[]` → `byte[]`** hoặc codec nhị phân tương ứng trong Redis client. Khi cần hiển thị dữ liệu nhị phân trong log, có thể mã hóa để hiển thị bằng Base64 hoặc hex; đây chỉ là cách biểu diễn phục vụ truyền/hiển thị, không phải yêu cầu của Redis.

### 6.2. STRLEN, GETRANGE, SETRANGE và APPEND

Redis cung cấp một số thao tác trên byte của String:

| Lệnh | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `STRLEN key` | Độ dài **byte** của giá trị String | Không đếm Unicode character |
| `GETRANGE key start end` | Đọc đoạn byte, gồm cả hai đầu | Có thể cắt giữa mã UTF-8 |
| `SETRANGE key offset value` | Ghi đè byte từ vị trí `offset` | Có thể phá cấu trúc văn bản/mã hóa |
| `APPEND key value` | Nối thêm byte vào cuối | Trả về độ dài byte mới |

Ví dụ với giá trị chỉ dùng ASCII:

```redis
SET demo:string:bytes "ABCD"
STRLEN demo:string:bytes
GETRANGE demo:string:bytes 1 2
SETRANGE demo:string:bytes 2 "xy"
GET demo:string:bytes
APPEND demo:string:bytes "!"
GET demo:string:bytes
```

Diễn biến:

1. `STRLEN` trả về 4.
2. `GETRANGE ... 1 2` trả về `BC`.
3. `SETRANGE ... 2 "xy"` đổi giá trị thành `ABxy`.
4. `APPEND ... "!"` đổi giá trị thành `ABxy!` và trả về độ dài mới 5.

Nếu `SETRANGE` ghi bắt đầu tại offset vượt xa độ dài hiện có, Redis có thể phải lấp các byte ở giữa bằng byte 0. Một offset rất lớn có thể tạo giá trị lớn ngoài ý muốn, tiêu tốn bộ nhớ. Không coi `SETRANGE` là API ghép chuỗi theo vị trí ký tự.

### 6.3. Bitmap trên nền Redis String

Các lệnh thao tác bit như `SETBIT`, `GETBIT` và `BITCOUNT` làm việc trên các bit trong giá trị String. Điều này giúp lưu cờ nhỏ gọn, chẳng hạn đánh dấu hoạt động theo chỉ số đã biết.

```redis
SETBIT demo:string:flags 0 1
SETBIT demo:string:flags 7 1
GETBIT demo:string:flags 0
GETBIT demo:string:flags 7
BITCOUNT demo:string:flags
STRLEN demo:string:flags
```

Trong ví dụ này:

- Offset bit bắt đầu từ 0; bit 0 là bit có trọng số cao nhất của byte đầu tiên.
- Hai bit được bật nên `BITCOUNT` trả về 2.
- Vì cả hai bit nằm trong byte đầu tiên, `STRLEN` trả về 1.
- Giá trị String lúc này chứa byte `0x81`, **không phải** văn bản `"10000001"` gồm 8 byte.

Bitmap tiết kiệm dung lượng khi các chỉ số có phạm vi rõ ràng. Nhưng nếu đặt một bit ở offset cực lớn, Redis có thể cần cấp phát nhiều byte nằm giữa, khiến bộ nhớ tăng đột ngột. Bitmap cũng không tự quản lý mapping từ user ID rời rạc sang offset; ứng dụng cần thiết kế phần đó.

## 7. Nhóm lệnh thao tác String quan trọng

| Lệnh | Nhiệm vụ | Giá trị trả về / đặc điểm |
| --- | --- | --- |
| `SET key value` | Tạo hoặc thay thế toàn bộ giá trị | Thông thường trả về `OK`; thay nội dung bất kể dữ liệu cũ |
| `GET key` | Đọc giá trị String | Giá trị nếu tồn tại; nil nếu thiếu key |
| `MSET key value [key value ...]` | Ghi nhiều cặp key/giá trị | Từng giá trị là String; có quy tắc về multi-key trong Cluster |
| `MGET key [key ...]` | Đọc nhiều giá trị | Trả về danh sách theo thứ tự key yêu cầu |
| `STRLEN key` | Đếm byte | Trả về độ dài theo byte |
| `APPEND key value` | Nối thêm nội dung | Trả về độ dài mới theo byte |
| `GETRANGE key start end` | Đọc một dải byte | Vị trí `end` được bao gồm |
| `SETRANGE key offset value` | Ghi đè byte trong giá trị | Có thể mở rộng nội dung bằng byte 0 |
| `INCR` / `DECR` | Tăng/giảm 1 | Chỉ dành cho biểu diễn số nguyên hợp lệ |
| `INCRBY` / `DECRBY` | Tăng/giảm theo lượng nguyên | Phép tăng giảm nguyên tử cho một key |
| `INCRBYFLOAT` | Tăng số thực | Thận trọng với yêu cầu chính xác thập phân |
| `SETBIT` / `GETBIT` / `BITCOUNT` | Thao tác bit | Các offset biểu thị vị trí bit trong String |
| `TYPE key` | Kiểm tra kiểu Redis của key | Trả về `string`, `hash`, `none`, v.v. |

Các lệnh `GET`, `APPEND` và lệnh thao tác byte kỳ vọng kiểu String; nếu key đang chứa Hash, List hoặc kiểu khác, Redis có thể báo `WRONGTYPE`. Lệnh `SET` có khả năng thay thế toàn bộ giá trị và cả kiểu cũ của key, nên cần đặc biệt chú ý khi nhiều phần ứng dụng dùng chung tên.

**Lưu ý Redis Cluster:** một số lệnh đa key như `MGET`/`MSET` phải tuân thủ yêu cầu về hash slot của phiên bản/cluster. Không giả định mọi key có chung prefix sẽ cùng slot; nếu thật sự cần thao tác đa key, phải cân nhắc hash tag và phân bố tải. Với đường xử lý thông thường, thiết kế khóa theo thực thể và truy cập đúng key thường rõ ràng hơn.

## 8. Ghi String và quản lý TTL

String thường được dùng cho cache hoặc giá trị tạm thời; vì thế cách ghi giá trị liên quan trực tiếp đến thời hạn dữ liệu.

```redis
SET demo:string:cache:p104 "cached-product" EX 300
TTL demo:string:cache:p104
```

`EX 300` đặt thời hạn 300 giây **trong cùng một lệnh SET**, tránh tình huống ứng dụng ghi xong rồi lỗi trước khi gọi `EXPIRE`. Nếu cần mili giây, dùng `PX milliseconds`.

Các biến thể hữu ích:

```redis
SET demo:string:token:once "issued" NX EX 60
SET demo:string:cache:p104 "updated-product" KEEPTTL
```

| Tùy chọn `SET` | Ý nghĩa |
| --- | --- |
| `EX seconds` | Tạo thời hạn tương đối theo giây |
| `PX milliseconds` | Tạo thời hạn tương đối theo mili giây |
| `NX` | Chỉ ghi nếu key chưa tồn tại |
| `XX` | Chỉ ghi nếu key đã tồn tại |
| `KEEPTTL` | Giữ thời hạn đang có của key khi thay giá trị |

Một lệnh `SET key value` thông thường **xóa TTL hiện có** của key nếu không dùng tùy chọn đặt hoặc giữ TTL phù hợp. Trái lại, `INCR`, `APPEND` hay `SETRANGE` làm thay đổi nội dung key mà thông thường **giữ TTL đã có**. Ví dụ:

```redis
SET demo:string:counter:ttl 0 EX 60
INCR demo:string:counter:ttl
TTL demo:string:counter:ttl
SET demo:string:counter:ttl 10
TTL demo:string:counter:ttl
```

`TTL` sau `INCR` vẫn là số giây còn lại; sau lệnh `SET` cuối, nếu key tồn tại và không được gắn lại expiration, `TTL` trả về `-1`. Giá trị `-2` nghĩa là key không tồn tại. Đây là các trạng thái khác nhau.

Khi muốn đếm sự kiện trong cửa sổ 60 giây, một quy trình `INCR` rồi `EXPIRE` gửi thành hai lệnh có thể để lại key không TTL nếu client lỗi giữa chừng. Cần chọn giao dịch/script hoặc quy trình tạo key và đặt TTL có tính nguyên tử theo yêu cầu nghiệp vụ. Đừng mặc định rằng mọi lần tăng bộ đếm phải gia hạn TTL vì như vậy có thể biến cửa sổ cố định thành cửa sổ trượt.

## 9. Thiết kế biểu diễn nào cho từng bài toán?

String là lựa chọn phù hợp khi có một giá trị có thể đọc/ghi nguyên khối hoặc một counter/bitmap đơn giản. Nhưng việc lưu mọi thông tin thành một JSON String có thể gây chi phí cập nhật và tranh chấp không cần thiết.

| Bài toán | Cách biểu diễn String khả thi | Khi nào cân nhắc kiểu/cấu trúc khác? |
| --- | --- | --- |
| Cache mô tả sản phẩm | String chứa JSON đã được tuần tự hóa | Khi cần cập nhật từng trường thường xuyên, cân nhắc Hash hoặc khả năng JSON chuyên dụng |
| Số lượt xem | String chứa số nguyên, cập nhật bằng `INCR` | Khi cần tổng hợp phân tán/kiểm toán, bổ sung luồng sự kiện hoặc nguồn dữ liệu bền |
| Trạng thái bật/tắt một tính năng | String `"on"` / `"off"` hoặc `"1"` / `"0"` | Nhiều cờ theo ID có thể phù hợp bitmap |
| Mã phản hồi nhỏ dạng nhị phân | String chứa byte[] | Blob lớn nên cân nhắc object storage và chỉ cache metadata/định danh |
| Hồ sơ có nhiều trường cập nhật độc lập | JSON String nếu luôn cập nhật nguyên khối | Hash cho field riêng, hoặc giải pháp phù hợp với truy vấn |
| Danh sách sự kiện thay đổi liên tục | Có thể encode toàn bộ rồi `SET` nhưng kém hiệu quả | Stream/List thường phù hợp hơn |
| Tập ID cần thao tác membership | Có thể serialize vào String nhưng phải đọc/ghi cả tập | Set phù hợp hơn cho `SISMEMBER`/`SADD` |

### 9.1. JSON trong String không tự biến thành cấu trúc truy vấn

Ví dụ:

```redis
SET demo:string:product:p104 "{\"id\":\"p104\",\"price\":250000,\"stock\":7}"
GET demo:string:product:p104
```

Redis lõi coi đây là **một giá trị byte**. Muốn đổi `stock`, ứng dụng thường phải đọc JSON, phân tích cú pháp, sửa trường và ghi lại toàn bộ giá trị. Nếu hai client cùng đọc rồi ghi đè, cập nhật của một client có thể mất. Có thể dùng kiểm soát đồng thời như `WATCH`/`MULTI`/`EXEC` hoặc chọn Hash khi các field độc lập thực sự là trọng tâm. Không trộn lẫn mô hình “JSON String” với lệnh chuyên biệt của module RedisJSON nếu chưa xác định có dùng module đó.

### 9.2. Chọn kích thước phù hợp

Giá trị String quá lớn làm tăng lượng dữ liệu truyền trong một `GET` hoặc `SET`, có thể ảnh hưởng độ trễ, bộ nhớ tạm của client, replication và hoạt động persistence. Vì Redis chủ yếu phục vụ truy cập tốc độ cao trong bộ nhớ, một blob hàng trăm megabyte hiếm khi là cấu trúc cache tốt. Tách dữ liệu, chỉ lưu ID/URL đến object storage, hoặc chọn giải pháp lưu trữ thích hợp nếu ứng dụng phải xử lý file lớn.

## 10. Java: xử lý String văn bản, số và byte[] với Jedis

Trong Java, `String` là văn bản Unicode, còn `byte[]` là một mảng byte. Khi lưu binary vào Redis String, cần sử dụng đúng overload của thư viện Redis để không phải chuyển binary qua văn bản.

Ví dụ dưới đây dùng **Jedis** với Redis chạy cục bộ trong môi trường thực hành. Dự án cần có dependency Jedis phù hợp; khi kết nối tới hệ thống thật phải cấu hình địa chỉ, xác thực, TLS và pooling theo môi trường.

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import redis.clients.jedis.Jedis;

public class RedisStringExamples {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // 1. Van ban UTF-8
            String textKey = "demo:string:java:text";
            String greeting = "Xin chào Redis";
            jedis.set(textKey, greeting);

            String loaded = jedis.get(textKey);
            byte[] utf8 = greeting.getBytes(StandardCharsets.UTF_8);
            System.out.println(loaded);
            System.out.println("Java UTF-8 bytes = " + utf8.length);
            System.out.println("Redis byte length = " + jedis.strlen(textKey));

            // 2. So nguyen: Redis String duoc dien giai nhu counter
            String counterKey = "demo:string:java:counter";
            jedis.set(counterKey, "41");
            long next = jedis.incr(counterKey);
            System.out.println("Next = " + next); // 42

            // 3. Byte bat ky: giu nguyen byte 0x00 va 0xFF
            byte[] binaryKey =
                    "demo:string:java:binary".getBytes(StandardCharsets.UTF_8);
            byte[] payload = new byte[] {0x00, (byte) 0xFF, 0x41, 0x7F};

            jedis.set(binaryKey, payload);
            byte[] restored = jedis.get(binaryKey);
            if (!Arrays.equals(payload, restored)) {
                throw new IllegalStateException("Redis binary round trip failed");
            }
            System.out.println("Binary bytes = " + restored.length); // 4
        }
    }
}
```

Ở ví dụ trên, `jedis.set(String, String)` và `jedis.get(String)` phù hợp với văn bản; `jedis.set(byte[], byte[])` và `jedis.get(byte[])` phù hợp khi cần bảo toàn byte gốc. Các API cụ thể có thể khác nhau theo phiên bản Jedis và cấu hình codec; hãy đối chiếu phiên bản thư viện thực tế khi tích hợp.

### 10.1. Khác biệt giữa String.length() và byte length

```java
String message = "Xin chào";
System.out.println(message.length()); // 8 UTF-16 code units trong vi du nay
System.out.println(
    message.getBytes(StandardCharsets.UTF_8).length
); // 9 bytes
```

Java `String.length()` đo số **UTF-16 code unit**, không phải số byte UTF-8. Với một emoji nằm ngoài BMP, số UTF-16 code unit thường là 2 dù đó là một Unicode code point. Không lấy `String.length()` làm kích thước payload Redis nếu cần so sánh với `STRLEN`.

### 10.2. Vì sao không ép nhị phân sang UTF-8?

```java
byte[] raw = new byte[] {(byte) 0xFF, 0x00, 0x41};

// Tranh cach chuyen doi nay khi muc tieu la giu nguyen binary:
String decoded = new String(raw, StandardCharsets.UTF_8);

// Neu phai luu raw, gui truc tiep raw bang API nhan byte[].
```

Byte `0xFF` đứng riêng không hợp lệ trong UTF-8. Java có thể thay byte không hợp lệ bằng ký tự thay thế khi giải mã; mã hóa trở lại sẽ không khôi phục byte `0xFF` nguyên vẹn. Với binary, phải dùng byte[] end-to-end hoặc một cách mã hóa thuận nghịch như Base64 nếu hệ thống trung gian chỉ chấp nhận text.

## 11. Sai lầm thường gặp trong ứng dụng

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi `STRLEN` là số ký tự | Sai độ dài văn bản có dấu/emoji | Dùng thư viện Unicode của ngôn ngữ để đếm ký tự; `STRLEN` chỉ để đo byte |
| `GETRANGE` theo vị trí ký tự Unicode | Cắt giữa byte của một ký tự, dữ liệu khó giải mã | Cắt chuỗi trên client theo đúng quy tắc Unicode |
| Gửi binary thông qua Java String UTF-8 | Có thể mất byte gốc | Dùng API byte[] hoặc codec nhị phân |
| Dùng `INCR` trên `"1.5"` hoặc `"abc"` | Redis báo lỗi chuyển kiểu | Chọn lệnh/kiểu dữ liệu phù hợp |
| Dùng `GET` rồi `SET` để tăng counter | Mất cập nhật khi có nhiều client | Dùng `INCR` / `INCRBY` |
| Dùng `INCRBYFLOAT` để xử lý tiền cần chính xác | Có nguy cơ sai khác do biểu diễn số thực | Lưu đơn vị nguyên nhỏ nhất và thiết kế kiểm soát giao dịch |
| `SET` giá trị mới mà bỏ quên TTL | Key tồn tại lâu hơn dự kiến | `SET ... EX/PX` hoặc `KEEPTTL` theo chính sách |
| Lưu cả cấu trúc lớn dưới dạng JSON String và cập nhật liên tục | Phải ghi lại toàn bộ, dễ mất cập nhật | Xem xét Hash, transaction hoặc mô hình dữ liệu khác |
| Đặt một bit ở offset khổng lồ | Redis phải cấp phát một chuỗi byte lớn | Kiểm tra giới hạn chỉ số và mapping ID → offset |
| Tưởng String là văn bản UTF-8 bắt buộc | Truy vấn/hiển thị sai dữ liệu nhị phân | Phân biệt nội dung byte với codec của client |
| Đặt key thiếu namespace hoặc chứa thông tin nhạy cảm | Va chạm, khó vận hành và có thể lộ dữ liệu | Định nghĩa prefix theo dịch vụ và không đưa bí mật vào tên key |

**Lưu ý bảo mật:** binary-safe không đồng nghĩa với mã hóa. Nếu lưu token, session hoặc payload nhạy cảm trong Redis String, cần quản lý xác thực/ủy quyền, kết nối an toàn, cách ly dữ liệu và vòng đời phù hợp. Mã hóa dữ liệu nhạy cảm khi lưu trữ phải được quyết định theo mô hình đe dọa; chỉ đổi sang Base64 không bảo vệ bí mật.

## 12. Bài thực hành trên Redis CLI

Chạy trên Redis phục vụ học tập, dùng prefix `demo:string:lab:` để phân biệt với dữ liệu khác. Các kết quả dự kiến giả định không có client khác ghi đè vào các key này.

### Bài 1: so sánh byte và văn bản

```redis
SET demo:string:lab:text "Xin chào"
GET demo:string:lab:text
STRLEN demo:string:lab:text
GETRANGE demo:string:lab:text 0 2
```

**Kết quả mong đợi:** `GET` hiển thị `Xin chào` nếu môi trường dùng UTF-8; `STRLEN` trả 9; `GETRANGE` trả `Xin`. Nếu kết quả hiển thị khác, kiểm tra mã hóa ký tự của terminal và client.

### Bài 2: số nguyên và tính nguyên tử

```redis
SET demo:string:lab:counter 10
INCR demo:string:lab:counter
INCRBY demo:string:lab:counter 5
DECRBY demo:string:lab:counter 3
GET demo:string:lab:counter
TYPE demo:string:lab:counter
```

**Kết quả mong đợi:** giá trị cuối là `13`, kiểu vẫn là `string`. Hãy giải thích vì sao không cần gọi `GET` và `SET` giữa các lệnh tăng/giảm.

### Bài 3: phân biệt String số và String văn bản

```redis
SET demo:string:lab:word "hello"
GET demo:string:lab:word
INCR demo:string:lab:word
```

**Kết quả mong đợi:** `GET` hợp lệ; `INCR` trả lỗi vì `"hello"` không thể được hiểu là số nguyên 64 bit. Giá trị ban đầu không bị phép tăng thất bại thay thế.

### Bài 4: nối và sửa byte

```redis
SET demo:string:lab:ascii "ABCD"
GETRANGE demo:string:lab:ascii 1 2
SETRANGE demo:string:lab:ascii 2 "xy"
APPEND demo:string:lab:ascii "!"
GET demo:string:lab:ascii
STRLEN demo:string:lab:ascii
```

**Kết quả mong đợi:** `BC`, sau đó `ABxy!`, độ dài 5 byte. Hãy thử với văn bản có dấu ở một key khác và giải thích rủi ro khi chọn offset theo ký tự thay vì byte.

### Bài 5: thao tác bit

```redis
SETBIT demo:string:lab:bitmap 0 1
SETBIT demo:string:lab:bitmap 7 1
BITCOUNT demo:string:lab:bitmap
STRLEN demo:string:lab:bitmap
GETBIT demo:string:lab:bitmap 3
```

**Kết quả mong đợi:** số bit bật là 2, độ dài giá trị là 1 byte, bit số 3 có giá trị 0.

### Bài 6: ảnh hưởng của SET và INCR đến TTL

```redis
SET demo:string:lab:ttl 0 EX 120
INCR demo:string:lab:ttl
TTL demo:string:lab:ttl
SET demo:string:lab:ttl 10
TTL demo:string:lab:ttl
```

**Kết quả mong đợi:** lần đầu `TTL` là số giây dương xấp xỉ 120; lần sau trả `-1` vì `SET` thông thường đã bỏ expiration.

## 13. Bài tập thiết kế theo tình huống

Một dịch vụ thương mại điện tử cần:

1. Cache tên sản phẩm tiếng Việt trong 5 phút.
2. Đếm lượt xem của từng sản phẩm.
3. Lưu tổng giá trị đơn hàng theo đồng Việt Nam.
4. Lưu một mã phản hồi dạng nhị phân 4 byte có thể bao gồm `0x00`.
5. Theo dõi hai cờ trạng thái cho một đối tượng theo chỉ số bit 0 và 7.

**Đề xuất thiết kế:**

| Nhu cầu | Mẫu key | Cách biểu diễn / thao tác |
| --- | --- | --- |
| Cache tên | `prod:shop:catalog:product:p104:name` | String văn bản UTF-8, `SET ... EX 300` |
| Lượt xem | `prod:shop:metrics:product:p104:views` | String số nguyên, `INCR` |
| Tổng tiền | `prod:shop:order:o77:total-vnd` | String số nguyên theo đơn vị VND; cập nhật với quy tắc nghiệp vụ |
| Dữ liệu nhị phân | `prod:shop:integration:response:r55:payload` | String byte[], đọc/ghi bằng binary codec |
| Cờ trạng thái | `prod:shop:flags:object:o77` | String bitmap, `SETBIT` và `GETBIT` |

Với cache, TTL đã rõ; với bộ đếm, tổng tiền và payload, nhóm phát triển phải quy định có cần TTL không và đâu là nguồn dữ liệu bền. Trước khi dùng bitmap, phải xác định mapping giữa bit index và ý nghĩa cờ. Không tự cho rằng Redis String đảm bảo persistence tuyệt đối: khả năng mất dữ liệu còn phụ thuộc cấu hình persistence, replication, failover và chính sách eviction của hệ thống.

### Đánh giá giải pháp

Tự trả lời các câu hỏi:

- Vì sao tên sản phẩm `"Áo thun"` có thể có `STRLEN` lớn hơn số ký tự đang hiển thị?
- Vì sao một bộ đếm lưu trong String vẫn có thể tăng nguyên tử?
- Vì sao giá trị nhị phân có byte `0x00` phải được truyền bằng API byte[] thay vì ép sang UTF-8?
- Nếu tổng tiền tăng từ 250.000 lên 265.000 VND, nên dùng số nguyên hay `INCRBYFLOAT`, và phải tránh những vấn đề nghiệp vụ nào?
- Nếu cập nhật tên cache bằng `SET` mà quên `EX`, điều gì xảy ra với TTL?
- Một JSON String có thể cập nhật riêng field `stock` bằng `INCR` không? Vì sao?

## 14. Checklist trước khi đưa Redis String vào hệ thống

1. **Diễn giải dữ liệu:** giá trị được hiểu là văn bản UTF-8, số nguyên, số thực, JSON đã mã hóa hay dãy byte thô?
2. **Đơn vị và giới hạn:** với counter, số nằm trong miền nguyên 64 bit? Với tiền, đơn vị là đồng, cent hay đơn vị nội bộ nào?
3. **Codec client:** code Java dùng API String hay byte[]? Có phép giải mã nào làm mất byte?
4. **Kích thước:** payload và số lượng key có phù hợp bộ nhớ, độ trễ và băng thông Redis không?
5. **Đồng thời:** thao tác có thể làm nguyên tử bằng một lệnh, hay cần transaction/script?
6. **Vòng đời:** key có TTL không, việc ghi lại bằng `SET` có làm mất TTL ngoài ý muốn không?
7. **Mô hình truy cập:** toàn bộ giá trị luôn được đọc/ghi cùng lúc, hay cần Hash/Set/Stream cho thao tác riêng phần?
8. **Bảo mật và vận hành:** key được đặt tên có namespace rõ ràng, nội dung nhạy cảm được bảo vệ và có chiến lược khôi phục thích hợp không?

Redis String là **kiểu lưu byte linh hoạt**, cho phép cùng một giao diện lưu text, số và binary. Chọn đúng biểu diễn ở phía client, sử dụng lệnh tăng giảm nguyên tử cho số, tránh cắt byte trong văn bản Unicode và quản lý TTL nhất quán sẽ giúp hệ thống Java khai thác Redis hiệu quả mà vẫn giữ dữ liệu dễ hiểu và an toàn khi vận hành.
