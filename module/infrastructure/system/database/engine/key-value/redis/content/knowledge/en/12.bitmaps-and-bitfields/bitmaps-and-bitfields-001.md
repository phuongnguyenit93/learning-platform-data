# Bitmap trên String và cách chọn chỉ số bit trong Redis

## 1. Vì sao Redis có Bitmap dù không có kiểu dữ liệu `bitmap` riêng?

Redis là cơ sở dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams và nhiều thao tác chuyên biệt. Khi ứng dụng cần ghi nhận một tập trạng thái **có/không**, chẳng hạn người dùng đã điểm danh hôm nay chưa, một phút trong ngày có phát sinh lỗi không, hoặc một tính năng đã được bật cho một định danh chưa, lưu nguyên một String hay một Set cho mỗi trạng thái đôi khi tạo chi phí bộ nhớ không cần thiết.

**Bitmap trong Redis là cách diễn giải một Redis String dưới dạng dãy bit.** Mỗi bit có hai trạng thái: `0` và `1`. Redis cung cấp lệnh như `SETBIT`, `GETBIT`, `BITCOUNT`, `BITPOS` và `BITOP` để thao tác trực tiếp trên bit của giá trị String. Không có một kiểu Redis độc lập tên `bitmap`; `TYPE` của một khóa bitmap vẫn là `string`.

Ví dụ, thay vì lưu 1.000.000 giá trị Boolean dưới dạng các khóa riêng, một bitmap có 1.000.000 vị trí bit cần tối thiểu khoảng **125.000 byte payload** (khoảng 122 KiB) nếu đánh chỉ số liên tục từ 0. Con số thực dùng còn phụ thuộc tên khóa, metadata, cấp phát bộ nhớ và cấu hình Redis. Khi chỉ số bit thưa hoặc quá lớn, ưu điểm bộ nhớ có thể biến mất.

**Mục tiêu học tập**

- Hiểu Bitmap được lưu trên String, cách đánh offset 0-based và thứ tự bit bên trong byte.
- Thao tác chính xác với `SETBIT`, `GETBIT`, `BITCOUNT`, `BITPOS` và `BITOP`.
- Thiết kế ánh xạ từ định danh nghiệp vụ sang **chỉ số bit ổn định, đủ nhỏ và không va chạm**.
- Tính dung lượng từ offset lớn nhất, nhận biết rủi ro cấp phát khi viết một bit rất xa.
- Thiết kế namespace theo ngày/tenant/shard, TTL, quyền truy cập và trường hợp dùng Redis Cluster.
- Phân biệt bitmap một bit với `BITFIELD` nhiều bit, và chọn cấu trúc dữ liệu phù hợp cho ứng dụng Java.

## 2. Bitmap là String nhị phân: khác với chuỗi ký tự `0` và `1`

Redis String có thể chứa dữ liệu nhị phân, không chỉ văn bản UTF-8. Với bitmap, mỗi byte vật lý chứa **8 trạng thái**.

```text
Một byte trong Redis String:

Bit offset:      0   1   2   3   4   5   6   7
Bit value:       1   0   0   0   0   0   0   1
                 └──────── 0x81 ─────────────┘

Byte tiếp theo:
Bit offset:      8   9  10  11  12  13  14  15
Bit value:       1   0   0   0   0   0   0   0
                 └──────── 0x80 ─────────────┘
```

Redis đánh offset từ **0**. Trong một byte, offset thấp tương ứng với bit có trọng số cao trước (*most significant bit first*): offset `0` là bit cao nhất của byte đầu; offset `7` là bit thấp nhất; offset `8` bắt đầu ở bit cao nhất của byte thứ hai.

**Ví dụ có thể thực hành:**

```redis
SETBIT lab:bitmap:layout 0 1
SETBIT lab:bitmap:layout 7 1
SETBIT lab:bitmap:layout 8 1
GETBIT lab:bitmap:layout 0
GETBIT lab:bitmap:layout 1
GETBIT lab:bitmap:layout 7
GETBIT lab:bitmap:layout 8
STRLEN lab:bitmap:layout
BITCOUNT lab:bitmap:layout
TYPE lab:bitmap:layout
```

Nếu khóa chưa tồn tại và không có thay đổi đồng thời, ba bit được bật ở vị trí 0, 7, 8. Hai byte đầu có giá trị nhị phân `10000001 10000000`; `STRLEN` trả **2 byte**, `BITCOUNT` trả **3 bit bằng 1**, và `TYPE` trả `string`.

Không dùng `GET lab:bitmap:layout` rồi mặc định đọc được văn bản `1000000110000000`. `GET` trả **hai byte nhị phân**, không phải 16 ký tự `0`/`1`. Các byte có thể không in được hoặc bị phần mềm hiển thị dưới dạng ký tự lạ. Để kiểm tra bit, ưu tiên `GETBIT`, `BITCOUNT` hoặc một bộ giải mã byte phù hợp.

### Công thức ánh xạ offset sang byte

Với offset nguyên không âm `i`:

```text
byteIndex = floor(i / 8)
bitIndexWithinByte = i % 8
bitMask = 1 << (7 - bitIndexWithinByte)
```

Ví dụ với `i = 13`: `byteIndex = 1`, `bitIndexWithinByte = 5`, mask là `00000100` (`0x04`). Tức offset 13 nằm ở byte thứ hai, không phải byte thứ mười ba. Công thức giúp bạn đối chiếu khi tự thiết kế mã hóa bit bằng Java, nhưng trong ứng dụng nên để các lệnh Redis xử lý vị trí.

## 3. `SETBIT` và `GETBIT`: hai thao tác nền tảng

### Đặt một bit

```redis
SETBIT key offset value
```

- `offset`: số nguyên không âm tính bằng **bit**, bắt đầu từ `0`.
- `value`: chỉ chấp nhận `0` hoặc `1`.
- Giá trị trả về: **giá trị cũ** của bit tại offset đó, không phải kết quả Boolean “đã ghi thành công”.

```redis
SETBIT lab:bitmap:flag 5 1
SETBIT lab:bitmap:flag 5 1
SETBIT lab:bitmap:flag 5 0
GETBIT lab:bitmap:flag 5
```

Khi khóa ban đầu rỗng, hai `SETBIT ... 1` trả lần lượt `0` rồi `1`; lệnh ghi `0` trả `1` vì đó là **bit cũ**. `GETBIT` cuối trả `0`.

Điều này đặc biệt hữu ích khi ghi nhận lần đầu tham gia hoạt động: kết quả `SETBIT key userIndex 1` bằng `0` cho biết ngay trước lệnh, vị trí ấy chưa được bật. Tuy nhiên, nếu khóa chưa từng tồn tại, điều đó cũng được xem như bit `0`; ứng dụng phải tự xác định ý nghĩa của “chưa có dữ liệu”.

### Đọc một bit

```redis
GETBIT key offset
```

`GETBIT` trả `0` hoặc `1`. Nếu khóa không tồn tại, hoặc offset nằm ngoài phần String đã được cấp phát, Redis coi vị trí đó là `0`. Vì vậy:

```redis
GETBIT lab:bitmap:not-created 500
EXISTS lab:bitmap:not-created
```

`GETBIT` có thể trả `0` trong khi `EXISTS` cũng trả `0`. **Không thể dùng `GETBIT = 0` để kết luận key đang tồn tại nhưng chưa bật bit.** Nếu cần phân biệt “vắng dữ liệu” với “false”, phải thiết kế thêm trạng thái hoặc quy ước khởi tạo.

### Một lệnh nguyên tử nhưng không phải một giao dịch nghiệp vụ

Mỗi lệnh `SETBIT` thực thi nguyên tử trên server Redis đối với khóa đang thao tác. Hai client cùng đặt bit `1` không làm hỏng byte chứa bit đó; kết quả cũ có thể giúp phân biệt ai chuyển trạng thái `0 -> 1` trước. Song việc ghi bitmap **và** ghi SQL, phát sự kiện, kiểm tra quyền hay đặt TTL bằng lệnh khác không tự động trở thành một giao dịch nguyên tử. Nếu xử lý nhiều bước hoặc cần tránh retry làm sai trạng thái, phải bổ sung cơ chế phù hợp.

## 4. Tính toán kích thước: offset lớn nhất quan trọng hơn số bit được bật

Bitmap trên String được lưu theo **độ dài byte của String**, không phải theo số vị trí bằng `1`. Khi ghi bit ở offset rất xa, Redis phải mở rộng String để chứa tới vị trí đó; các byte ở giữa mặc định bằng `0`.

Với một bitmap mới có bit cao nhất từng được ghi tại offset `p`, payload cần ít nhất:

```text
lengthBytes = ceil((p + 1) / 8)
            = floor(p / 8) + 1
```

| Bit cao nhất từng ghi | Payload tối thiểu | Diễn giải |
| ---: | ---: | --- |
| `7` | 1 byte | Tám vị trí 0–7. |
| `8` | 2 byte | Vị trí đầu tiên của byte thứ hai. |
| `999` | 125 byte | Một nghìn vị trí bit. |
| `999999` | 125.000 byte (~122 KiB) | Một triệu vị trí bit. |
| `999999999` | 125.000.000 byte (~119 MiB) | Một tỷ vị trí bit. |

Đây là payload lý thuyết. `MEMORY USAGE key` có thể báo nhiều hơn vì Redis còn chi phí metadata và cấp phát. **Ghi `0` ở một offset mới rất xa vẫn có thể buộc Redis mở rộng String**, dù bạn không bật thêm bit nào. Khi đặt một bit từ `1` về `0`, Redis cũng không tự co ngắn String để trả lại byte cuối.

Ví dụ:

```redis
SETBIT lab:bitmap:size 0 1
STRLEN lab:bitmap:size
SETBIT lab:bitmap:size 1000 0
STRLEN lab:bitmap:size
BITCOUNT lab:bitmap:size
```

Ban đầu `STRLEN` là `1`. Sau khi ghi bit 0 tại offset `1000`, String có thể dài **126 byte** nhưng `BITCOUNT` vẫn là `1`, vì chỉ offset 0 được bật. `BITCOUNT` không đo dung lượng hoặc số offset đã từng được ghi; nó đếm các bit đang bằng 1.

### Giới hạn offset không đồng nghĩa giới hạn dữ liệu nghiệp vụ

Ở nhiều phiên bản Redis thông dụng, String có giới hạn kích thước mặc định khoảng **512 MiB**, tương ứng tối đa `2^32` vị trí bit và offset `2^32 - 1`. Khả năng thực tế, thông báo lỗi và cấu hình cần được kiểm tra theo phiên bản và dịch vụ Redis đang dùng. Dù offset còn trong giới hạn lệnh, việc tạo bitmap hàng trăm MiB có thể gây cấp phát đột ngột, tăng độ trễ, ảnh hưởng replication, persistence và eviction.

**Không dùng ID có giá trị lớn trực tiếp làm offset** chỉ vì ID là số. Chẳng hạn ID kiểu Snowflake hoặc timestamp mili giây có thể lớn đến hàng nghìn tỷ: chúng không phải chỉ số bit hợp lý, thậm chí vượt xa giới hạn mà server chấp nhận. Một bitmap rất thưa không giống một tập sparse có bộ nhớ tỷ lệ với số member.

## 5. Chọn chỉ số bit: bài toán quan trọng nhất của mô hình

Bitmap chỉ biết **vị trí bit**, không tự biết người dùng hay đối tượng nào tương ứng. Mô hình nghiệp vụ phải cung cấp hàm ánh xạ:

```text
businessEntity -> stableDenseBitIndex
```

Một thiết kế tốt thường thỏa mãn đồng thời:

1. **Xác định duy nhất:** hai thực thể khác nhau không được vô tình dùng cùng một offset trong cùng phạm vi bitmap.
2. **Ổn định:** cùng một thực thể phải nhận cùng offset trong mọi bitmap cần so sánh tương ứng.
3. **Không âm:** offset là số nguyên không âm, không lấy giá trị âm hoặc chuỗi làm offset trực tiếp.
4. **Đủ nhỏ:** offset tối đa nằm trong ngân sách bộ nhớ, không phải chỉ nằm dưới giới hạn kỹ thuật tối đa của Redis.
5. **Có phạm vi rõ:** chỉ số `42` trong bitmap tenant A không có nghĩa tự động là cùng người với chỉ số `42` của tenant B.
6. **Không tái sử dụng sai:** nếu ID được cấp lại cho người khác trong dữ liệu lịch sử, các bitmap cũ có thể bị hiểu nhầm.

### Chiến lược A — ID tuần tự đã đủ nhỏ

Nếu hệ thống cấp `userIndex` trong khoảng 0 đến 999.999, có thể dùng chính giá trị này:

```redis
SETBIT attendance:2026-11-29 42 1
GETBIT attendance:2026-11-29 42
BITCOUNT attendance:2026-11-29
```

Khi userIndex `42` được gán ổn định cho một người, bit 42 thể hiện trạng thái điểm danh của người đó trong ngày. `BITCOUNT` đếm số người có bit 1 **nếu quy tắc một người/một offset là đúng**. Ghi lại bit 1 lần nữa không làm tăng số lượng người được đếm.

**Lưu ý:** lấy ID từ database SQL không có nghĩa ID bắt đầu từ 0 hoặc đủ nhỏ. Nếu ID đã tăng tới 2 tỷ do lịch sử cấp phát, bitmap có thể cần khoảng 250 MB dù hiện chỉ có vài trăm nghìn người dùng còn hoạt động.

### Chiến lược B — Bảng ánh xạ từ ID nghiệp vụ sang chỉ số đặc

Khi định danh bên ngoài là UUID, mã chuỗi hoặc số rất lớn:

```text
externalUserId                  bitmapIndex
------------------------------------------------
"a8d3-..."                       0
"user-XYZ-001"                   1
"snowflake:..."                  2
...
```

Ứng dụng quản lý ánh xạ ổn định ở nguồn dữ liệu phù hợp, ví dụ database chính hoặc bảng ánh xạ riêng có chính sách cấp phát/khôi phục rõ ràng. Một lần điểm danh phải **tra cứu index**, rồi mới gửi `SETBIT`. Nếu ánh xạ bị mất hoặc thay đổi, cùng một bitmap không còn diễn giải đúng được nữa.

Không lấy `hash(userId) % N` làm phép biến đổi “không trùng” nếu không có cơ chế giải quyết va chạm: **hai ID khác nhau có thể ra cùng offset**. Nếu chấp nhận xác suất dương tính giả, đó là mô hình xác suất như Bloom filter, không còn là bitmap membership chính xác.

### Chiến lược C — Chỉ số cho miền thời gian cố định

Nếu mỗi bit biểu thị một phút trong ngày **UTC**, có thể chọn:

```text
minuteOfDay = hourUTC * 60 + minuteUTC
0 <= minuteOfDay <= 1439
```

Ví dụ 09:30 UTC ứng với offset `9 * 60 + 30 = 570`:

```redis
SETBIT monitor:errors:2026-11-29 570 1
GETBIT monitor:errors:2026-11-29 570
```

Một bitmap 1.440 bit cần **180 byte payload**. Việc dùng UTC tránh nhập nhằng ngày đổi giờ mùa hè ở một số múi giờ. Nếu nghiệp vụ tính ngày theo giờ địa phương, cần chuẩn hóa ngày, timezone và số phút của từng ngày đúng theo quy tắc địa phương; không giả định mọi ngày địa phương trên toàn cầu đều có đúng 1.440 phút.

## 6. Thiết kế key và vòng đời dữ liệu

Khi đặt chỉ số bit, phải xác định **phạm vi của key**. Một mẫu phổ biến:

```text
<application>:<domain>:<tenant-or-shard>:<period>
```

Ví dụ:

```text
learning:attendance:tenant42:2026-11-29
monitor:error-minutes:serviceA:2026-11-29
campaign:seen:segment7:2026-w48
```

Khi làm việc với dữ liệu nhiều ngày, có thể dùng **một key mỗi ngày**, mỗi key dùng cùng hệ thống ánh xạ userIndex. Nhờ vậy:

- `SETBIT key index 1`: ghi nhận đã hoạt động trong ngày.
- `GETBIT key index`: kiểm tra hoạt động trong ngày.
- `BITCOUNT key`: đếm số index được bật trong ngày.
- `BITOP AND` hoặc `OR` giữa các ngày: tìm giao/hợp **nếu hai bitmap có cùng ánh xạ index**.
- `EXPIRE key seconds`: hết hạn cả bitmap của ngày, không phải từng bit riêng lẻ.

### TTL thuộc toàn bộ String, không thuộc từng bit

```redis
SETBIT lab:attendance:2026-11-29 42 1
EXPIRE lab:attendance:2026-11-29 172800
TTL lab:attendance:2026-11-29
```

TTL 172.800 giây ở đây chỉ là **minh họa 48 giờ**. Thực tế cần chọn thời gian lưu giữ theo nghiệp vụ, lịch chốt số liệu và chính sách dữ liệu. Nếu cần hết hạn tại mốc cố định sau khi kết thúc ngày, có thể đặt hạn tuyệt đối bằng `EXPIREAT`/`PEXPIREAT` trên key, tính đúng múi giờ.

`SETBIT` trên một key đang tồn tại không được hiểu là tự làm mới TTL sau mỗi lần ghi. Phải thiết kế cách đặt TTL lúc tạo key và duy trì deadline. Hai lệnh `SETBIT` rồi `EXPIRE` cũng không tự động tạo thành một thao tác nguyên tử; khi lỗi giữa các lệnh, key có thể chưa được đặt hạn. Trong hệ thống production, cân nhắc logic tạo và gắn TTL nguyên tử bằng transaction/script khi yêu cầu, hoặc quy trình khởi tạo key rõ ràng. `EXPIRE key seconds NX` có điều kiện “chỉ đặt TTL nếu chưa có hạn” trên các bản Redis hỗ trợ tùy chọn `NX`, nhưng vẫn cần xem xét atomicity của **toàn bộ** chuỗi thao tác.

Khi cần lịch sử dài, không gom tất cả ngày vào một bitmap vô hạn nếu offset thời gian tăng mãi; key theo chu kỳ giúp giới hạn độ dài String và dễ đặt chính sách lưu giữ.

## 7. Đếm bit và tìm vị trí: `BITCOUNT` và `BITPOS`

### `BITCOUNT` đếm số bit bằng 1

```redis
SETBIT lab:bitmap:count 0 1
SETBIT lab:bitmap:count 7 1
SETBIT lab:bitmap:count 8 1
BITCOUNT lab:bitmap:count
```

Kết quả là `3`. `BITCOUNT` không đếm số lần gọi `SETBIT`; lặp lại `SETBIT` ở một offset đã bật không làm số bit bằng 1 tăng.

Có thể yêu cầu đếm trong một khoảng:

```redis
BITCOUNT lab:bitmap:count 0 1
```

Khi không có tùy chọn đơn vị, `start` và `end` của `BITCOUNT` là **chỉ số byte**, hai đầu khoảng được tính. Ở ví dụ, byte 0 và byte 1 chứa đủ ba bit nên kết quả vẫn là `3`. Từ Redis 7.0, cú pháp cho phép chỉ rõ đơn vị `BYTE` hoặc `BIT`:

```redis
BITCOUNT lab:bitmap:count 0 7 BIT
BITCOUNT lab:bitmap:count 0 15 BIT
```

Lệnh đầu đếm trong **8 bit đầu**, trả `2`; lệnh thứ hai đếm 16 bit đầu, trả `3`. Không tự dùng `BIT` trên Redis cũ chưa hỗ trợ; có thể dùng khoảng byte phù hợp hoặc cơ chế tính toán khác được kiểm thử.

**Chi phí:** đếm bit trên một chuỗi lớn cần quét dữ liệu trong phạm vi được yêu cầu. `BITCOUNT key` trên bitmap lớn không có nghĩa luôn là `O(1)`. Tránh gọi đếm toàn bộ một bitmap hàng trăm MB sau mỗi request chỉ để cập nhật một chỉ số thống kê hiển thị.

### `BITPOS` tìm bit đầu tiên có giá trị mong muốn

```redis
BITPOS lab:bitmap:count 1
BITPOS lab:bitmap:count 0
```

Với bitmap đã bật offset 0, 7 và 8 ở trên, bit đầu tiên bằng 1 nằm ở offset `0`; bit đầu tiên bằng 0 nằm ở offset `1`. `BITPOS` tìm kiếm tuyến tính theo vùng được quét, không phải phép tra cứu trực tiếp một offset đã biết như `GETBIT`.

Kết quả của `BITPOS` với bit bằng 0 và các biên `start`/`end` có **đặc điểm xử lý bit 0 đệm bên ngoài độ dài String**. Vì vậy, nếu dùng lệnh để tìm vị trí trống trong một cửa sổ hữu hạn, phải xác định ranh giới truy vấn và kiểm thử theo phiên bản thay vì mặc định một `BITPOS 0` không giới hạn luôn trả vị trí trống trong miền nghiệp vụ.

## 8. Kết hợp bitmap bằng `BITOP`

Khi các key sử dụng **cùng một cách đánh chỉ số**, ta có thể thực hiện phép toán logic trên toàn bộ dãy bit.

| Lệnh | Ý nghĩa | Ví dụ nghiệp vụ |
| --- | --- | --- |
| `BITOP AND dest a b` | Bit bằng 1 nếu cùng bật ở cả hai nguồn. | Người hoạt động **cả hai ngày**. |
| `BITOP OR dest a b` | Bit bằng 1 nếu bật ở ít nhất một nguồn. | Người hoạt động **ít nhất một ngày**. |
| `BITOP XOR dest a b` | Bit bằng 1 nếu trạng thái khác nhau. | Người chỉ hoạt động ở **đúng một** trong hai ngày. |
| `BITOP NOT dest source` | Đảo bit trên vùng byte của nguồn. | Tìm trạng thái đảo trong miền bit đã được giới hạn rõ. |

Ví dụ:

```redis
SETBIT lab:day1 2 1
SETBIT lab:day1 5 1
SETBIT lab:day2 5 1
SETBIT lab:day2 8 1

BITOP AND lab:both-days lab:day1 lab:day2
BITCOUNT lab:both-days
GETBIT lab:both-days 5

BITOP OR lab:either-day lab:day1 lab:day2
BITCOUNT lab:either-day
```

Kết quả: giao có đúng **1 bit** (offset 5), còn hợp có **3 bit** (2, 5 và 8). Các key kết quả là **String mới/được ghi đè**, chiếm thêm bộ nhớ và cần chính sách TTL/dọn riêng. `BITOP` trả về **độ dài String kết quả tính bằng byte**, không phải tổng số bit 1.

Để kết quả có ý nghĩa, offset `5` phải đại diện **cùng một thực thể** trong cả `lab:day1` và `lab:day2`. Nếu hai key dùng hai bảng ánh xạ khác nhau, phép AND vẫn trả dữ liệu hợp lệ ở tầng bit nhưng **sai về nghiệp vụ**.

Khi nguồn có độ dài khác nhau, Redis coi phần thiếu ở phía nguồn ngắn hơn là các bit 0 trong quá trình kết hợp. Cần thận trọng với `NOT`: nó đảo cả những bit 0 chưa dùng trong những byte hiện có, có thể tạo các bit 1 ứng với offset **không có thực thể nào** nếu miền hợp lệ nhỏ hơn 8 lần độ dài byte.

`BITOP` xử lý dữ liệu theo chiều dài byte của nguồn, vì thế chi phí thường tỷ lệ với độ dài bitmap; không nên chạy các phép toán trên hàng trăm MB trong đường xử lý cần độ trễ thấp.

## 9. Bitmap khác `BITFIELD` ra sao?

Bitmap thường gán **một bit cho một trạng thái Boolean**. `BITFIELD` là nhóm thao tác cho phép diễn giải những đoạn bit của **String** thành các **số nguyên có dấu hoặc không dấu** có chiều rộng xác định, rồi đọc, ghi hoặc tăng giảm chúng.

Ví dụ dùng một byte đầu làm hai giá trị số nguyên không dấu 4 bit:

```redis
BITFIELD lab:packed SET u4 0 9 SET u4 4 3
BITFIELD lab:packed GET u4 0 GET u4 4
GETBIT lab:packed 0
STRLEN lab:packed
```

Trong một byte, hai nhóm 4 bit đại diện các số `9` (`1001`) và `3` (`0011`). `BITFIELD ... GET u4 0 GET u4 4` trả lần lượt 9 và 3. Lệnh `GETBIT` chỉ xem **một bit** ở offset được hỏi, không diễn giải cả nhóm thành số 9 hay 3.

`BITFIELD` hỗ trợ các dạng `GET`, `SET`, `INCRBY` cùng tùy chọn xử lý tràn số `OVERFLOW` trong những trường hợp phù hợp; trên các máy chủ hỗ trợ còn có `BITFIELD_RO` để chỉ đọc. Nó không biến String thành kiểu dữ liệu có schema tự mô tả: ứng dụng vẫn phải lưu hoặc biết trước **offset, số bit và kiểu số** cho mỗi trường.

Không lạm dụng `BITFIELD` chỉ để biểu diễn cờ Boolean: `SETBIT`/`GETBIT` đơn giản và dễ hiểu hơn. Ngược lại, nếu cần lưu nhiều bộ đếm nhỏ (ví dụ trạng thái 2–4 bit) trong cùng một vùng nhớ, có thể cân nhắc `BITFIELD` với quy ước rõ về tràn số và đồng thời.

## 10. Hiệu năng, Redis Cluster và an toàn vận hành

### Độ phức tạp theo loại thao tác

| Thao tác | Đặc trưng hiệu năng | Điểm cần lưu ý |
| --- | --- | --- |
| `GETBIT key offset` | Tra cứu một bit, thường `O(1)`. | Offset ngoài chuỗi trả 0. |
| `SETBIT key offset value` | Truy cập một bit, thường `O(1)` nếu byte đã tồn tại. | Mở rộng String tới offset xa có thể tốn cấp phát và zero-fill đáng kể. |
| `STRLEN key` | Lấy số byte, thường `O(1)`. | Không bằng số lượng bit 1. |
| `BITCOUNT key` | Quét vùng byte/bit, tỷ lệ với lượng dữ liệu được đếm. | Tránh đếm toàn bitmap lớn quá thường xuyên. |
| `BITPOS key bit` | Quét cho tới khi tìm thấy bit cần. | Vị trí xa hoặc không tìm thấy có thể tốn chi phí. |
| `BITOP` | Xử lý từng byte của nguồn, tỷ lệ với bitmap được kết hợp. | Ghi ra một key kết quả mới/ghi đè. |

Khi muốn khảo sát, có thể dùng `STRLEN`, `BITCOUNT` và `MEMORY USAGE` trên khóa thử nghiệm; các công cụ như `INFO memory` và `INFO commandstats` giúp theo dõi nguồn lực cấp server. Không đo `BITCOUNT` trên một key rất lớn liên tục chỉ để khảo sát, vì việc đo cũng tạo tải.

### Redis Cluster chỉ phân vùng theo key

Mọi bit của **một key String** thuộc **một hash slot** do một primary xử lý. Redis Cluster **không tự chia** một bitmap rất lớn sang nhiều primary. Để giảm hot key, có thể phân vùng theo tenant, ngày hoặc shard, nhưng lúc đó:

- `BITCOUNT` từng shard cần được tổng hợp nếu cần số toàn hệ thống.
- Phép `BITOP` nhiều key trên Cluster có thể yêu cầu **các key nguồn và đích cùng hash slot**, theo giới hạn của lệnh nhiều khóa.
- Nếu cố gộp mọi key vào một hash tag để `BITOP` dễ chạy, rất dễ tạo hot slot và làm mất lợi ích phân phối tải.

Ví dụ các key cần thao tác cùng slot theo một nhóm được chủ đích lựa chọn:

```text
attendance:{tenant42-shard0}:2026-11-28
attendance:{tenant42-shard0}:2026-11-29
attendance:{tenant42-shard0}:both
```

Hash tag giống nhau giúp đặt các key trên cùng slot, nhưng chỉ nên dùng cho nhóm cần phép toán trực tiếp và vẫn phải cân nhắc phân phối tải.

### Giới hạn đầu vào để tránh cấp phát không mong muốn

Trong ứng dụng Java, **không** chuyển thẳng một số do client gửi thành bit offset mà thiếu kiểm tra. Một offset quá lớn có thể buộc Redis cấp phát nhiều bộ nhớ, ảnh hưởng đến độ trễ hoặc bị từ chối. Nên kiểm tra:

- Tenant/nhóm và quyền truy cập vào bitmap tương ứng.
- Offset đã được cấp phát trong hệ thống ánh xạ, thuộc phạm vi hợp lệ.
- Giới hạn offset theo ngân sách bộ nhớ của **ứng dụng**, thường thấp hơn rất nhiều giới hạn tối đa của Redis.
- Key được tạo từ các thành phần đã chuẩn hóa và có giới hạn chiều dài; không để dữ liệu không đáng tin cậy tự chọn namespace hay key đích.

ACL của Redis có thể giúp giới hạn key pattern, nhưng không mặc nhiên kiểm soát quyền của một user nghiệp vụ đối với **từng bit** bên trong String. Phân quyền theo tenant/user phải được thiết kế tại tầng ứng dụng.

## 11. Java Lettuce: ghi nhận trạng thái bằng chỉ số bit

Ví dụ sử dụng Lettuce với Redis thử nghiệm, trong đó một số nguyên ổn định `userIndex` được cấp riêng cho người dùng; key đại diện một ngày nhất định:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class DailyAttendanceBitmapExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            String key = "lab:attendance:2026-11-29";
            long userIndex = 42L; // Chỉ số đặc, ổn định, đã được cấp hợp lệ.
            long maxAllowedIndex = 999_999L;

            if (userIndex < 0 || userIndex > maxAllowedIndex) {
                throw new IllegalArgumentException("Invalid bitmap index");
            }

            Long previousBit = redis.setbit(key, userIndex, 1);
            Long currentBit = redis.getbit(key, userIndex);
            Long uniqueUsers = redis.bitcount(key);
            Long allocatedBytes = redis.strlen(key);

            System.out.println("previous=" + previousBit);
            System.out.println("current=" + currentBit);
            System.out.println("count=" + uniqueUsers);
            System.out.println("bytes=" + allocatedBytes);
        } finally {
            client.shutdown();
        }
    }
}
```

Trong ví dụ trên:

- Lần `setbit` đầu có thể trả `0`; nếu userIndex 42 đã được ghi `1` trước đó, nó trả `1`.
- `getbit` trả trạng thái sau khi lệnh ghi hoàn tất trên kết nối đó.
- `bitcount` đếm số offset đang bật trong key, không đếm số request hoặc số lần ghi.
- `strlen` đo byte của String, bao gồm các bit 0 đã cấp phát.

Ví dụ minh họa API đồng bộ của Lettuce, không phải cấu hình production. Ứng dụng thực tế cần xử lý xác thực/TLS, timeout, retry, giới hạn bộ nhớ, vòng đời kết nối và chính sách TTL. Việc khởi tạo và đặt TTL cho key, nếu là một yêu cầu nhất quán, cần được phối hợp đúng trong quy trình ghi. Khi dùng Redis Cluster, phải dùng client có khả năng định tuyến hash slot.

### Tránh nhầm byte trong Java

Khi Java đọc bitmap bằng `GET` như chuỗi văn bản, bộ giải mã UTF-8 có thể biến các byte không hợp lệ thành ký tự thay thế. Nếu cần xử lý bitmap như mảng byte, dùng codec nhị phân phù hợp và thao tác bit theo thứ tự MSB-first của Redis; không lấy `String.length()` làm số byte. Trong phần lớn tình huống chỉ cần kiểm tra trạng thái, **`GETBIT` là lựa chọn ít lỗi hơn**.

## 12. Bitmap, Set, Sorted Set hay HyperLogLog?

Không phải mọi bài toán membership hoặc đếm đều phù hợp với Bitmap.

| Nhu cầu | Bitmap trên String | Lựa chọn khác |
| --- | --- | --- |
| Biết chính xác một đối tượng có/không, ID có index đặc | Rất phù hợp. | Set nếu ID là chuỗi tùy ý và không muốn quản lý mapping. |
| Đếm số đối tượng đã bật | `BITCOUNT` đếm chính xác số bit 1. | `SCARD` cho Set; `PFCOUNT` cho HyperLogLog là **xấp xỉ**, không liệt kê member. |
| Truy vấn danh sách ID bằng chuỗi UUID | Bitmap cần bảng mapping hai chiều. | Redis Set thuận tiện hơn. |
| Xếp hạng, truy vấn theo thời gian hoặc score | Bit chỉ lưu 0/1, không lưu thứ tự theo score. | Sorted Set cho score hoặc Streams cho luồng sự kiện. |
| Mỗi thực thể có TTL riêng | Bitmap chỉ có TTL cấp key. | Key riêng hoặc mô hình khác có chính sách hạn phù hợp. |
| ID rất thưa, chỉ một số ít phần tử được bật | Dung lượng tăng theo **offset lớn nhất**, dễ lãng phí. | Set có bộ nhớ theo số member đang tồn tại. |
| Cần số lượng lớn các bộ đếm nhỏ trong một String | Một bit không đủ biểu diễn giá trị lớn hơn 1. | `BITFIELD` với độ rộng được quy định rõ. |
| Chỉ cần số lượng phần tử khác nhau, sai số nhỏ được chấp nhận | Bitmap cho số chính xác nếu mapping chính xác. | HyperLogLog tiết kiệm bộ nhớ cố định nhưng chỉ cho ước lượng. |

Nếu bài toán đòi phát hiện “đã thấy user X chưa?” với userIndex đặc, bitmap phù hợp. Nếu mọi user là UUID độc lập và chỉ có vài nghìn người trong một không gian ID khổng lồ, Set thường đơn giản hơn và tránh chi phí duy trì ánh xạ.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `TYPE` trả `string` thay vì `bitmap`. | Redis Bitmap là thao tác trên String. | Đây là hành vi đúng; kiểm tra bằng `GETBIT`. |
| `GET` hiện ký tự lạ. | Giá trị chứa byte nhị phân, không phải chuỗi `0`/`1`. | Dùng `GETBIT`, codec nhị phân hoặc công cụ xem hex. |
| Bit offset 0 tác động tới phía trái nhất của byte. | Redis tính offset theo bit MSB-first. | Dùng `byteIndex=floor(i/8)`, mask `1 << (7-i%8)`. |
| `GETBIT` trả 0 nhưng không biết key có tồn tại không. | Truy cập vượt độ dài hoặc key vắng mặt đều cho 0. | Dùng `EXISTS` hoặc metadata hiện diện riêng nếu nghiệp vụ cần. |
| `STRLEN` tăng mạnh sau một lần ghi 0. | Ghi offset xa khiến String mở rộng và zero-fill. | Chặn offset lớn, dùng mapping đặc hoặc chia shard. |
| `BITCOUNT` ít hơn số lần gọi `SETBIT`. | Nhiều lần ghi cùng offset 1; lần ghi 0 có thể xóa trạng thái. | Hiểu count là số bit hiện đang bật. |
| `BITCOUNT ... start end` cho phạm vi lạ. | Mặc định `start/end` theo byte, không phải bit. | Trên Redis hỗ trợ dùng đơn vị `BIT`, hoặc đổi khoảng byte đúng. |
| So sánh hai ngày bằng `BITOP AND` cho kết quả sai. | Ánh xạ userId-to-index không ổn định giữa các key. | Dùng mapping chung và kiểm tra tính nhất quán. |
| `BITOP NOT` cho nhiều bit 1 không mong đợi. | Đảo cả bit 0 đệm trong các byte hiện có. | Định nghĩa và cắt miền offset hợp lệ khi diễn giải kết quả. |
| Key vẫn chiếm nhiều bộ nhớ dù đã đặt lại bit cao thành 0. | String không tự co ngắn khi `SETBIT ... 0`. | Thiết kế lại phân vùng hoặc xây dựng lại dữ liệu có kiểm soát khi phù hợp. |
| Redis Cluster báo `CROSSSLOT` với `BITOP`. | Key nguồn và đích ở slot khác nhau. | Dùng hash tag có chủ đích hoặc thực hiện tổng hợp ngoài server. |
| Bitmap bị mất cả ngày dữ liệu sau TTL. | `EXPIRE` áp dụng cho **toàn key**, không phải từng bit. | Thiết kế lưu giữ theo chu kỳ và deadline. |

## 14. Bài thực hành có kiểm chứng

Chỉ chạy các ví dụ sau trên Redis thử nghiệm, sử dụng key có prefix `lab:`. Không dùng ID ngẫu nhiên rất lớn để thử xem server cấp phát được bao nhiêu bộ nhớ.

### Bài A — Quan sát thứ tự bit, byte và giá trị trả về

```redis
SETBIT lab:exercise:bits 0 1
SETBIT lab:exercise:bits 7 1
SETBIT lab:exercise:bits 8 1
GETBIT lab:exercise:bits 0
GETBIT lab:exercise:bits 6
BITCOUNT lab:exercise:bits
STRLEN lab:exercise:bits
SETBIT lab:exercise:bits 7 0
BITCOUNT lab:exercise:bits
```

Hãy dự đoán bit nào đổi sau lệnh cuối, vì sao `STRLEN` không giảm, và `BITCOUNT` thay đổi như thế nào.

### Bài B — Chỉ số đặc và chỉ số thưa

Tạo hai bitmap, một bitmap ghi các bit 0, 1, 2, bitmap còn lại chỉ ghi offset 100.000:

```redis
SETBIT lab:exercise:dense 0 1
SETBIT lab:exercise:dense 1 1
SETBIT lab:exercise:dense 2 1
SETBIT lab:exercise:sparse 100000 1
BITCOUNT lab:exercise:dense
BITCOUNT lab:exercise:sparse
STRLEN lab:exercise:dense
STRLEN lab:exercise:sparse
```

So sánh số bit 1 và số byte. Vì sao `BITCOUNT` của bitmap sparse chỉ là 1 nhưng `STRLEN` vẫn lớn? Dựa vào công thức, dự đoán `STRLEN` của bitmap sparse là **12.501 byte**.

### Bài C — Giao và hợp của hai ngày

```redis
SETBIT lab:exercise:day1 2 1
SETBIT lab:exercise:day1 5 1
SETBIT lab:exercise:day2 5 1
SETBIT lab:exercise:day2 8 1
BITOP AND lab:exercise:both lab:exercise:day1 lab:exercise:day2
BITCOUNT lab:exercise:both
BITOP OR lab:exercise:either lab:exercise:day1 lab:exercise:day2
BITCOUNT lab:exercise:either
```

Nêu các offset thuộc giao và hợp, giải thích vì sao có thể dùng hai phép toán đó để thống kê nhóm người hoạt động nhiều ngày **chỉ khi ánh xạ offset là thống nhất**.

### Bài D — Thiết kế hệ thống thực

Một hệ thống có 4 triệu tài khoản UUID, khoảng 300.000 người hoạt động mỗi ngày. Cần thống kê người dùng hoạt động hằng ngày và số người hoạt động trong cả hai ngày liên tiếp, giữ dữ liệu 30 ngày.

Hãy trả lời:

1. Có nên dùng UUID trực tiếp làm offset không? Nếu không, bạn cấp ánh xạ index ổn định thế nào?
2. Dung lượng payload xấp xỉ bao nhiêu nếu index được cấp đặc từ 0 tới 3.999.999? (Đáp án theo công thức: **500.000 byte cho một ngày**.)
3. Dùng key pattern nào để phân biệt ngày và tenant, và TTL nào để xóa cả key theo chính sách?
4. Khi nào dùng `BITCOUNT`, khi nào dùng `BITOP AND`? Vì sao `GETBIT = 0` không cho biết đây là tài khoản chưa từng được khởi tạo?
5. Nếu cần phân vùng các bitmap trên Redis Cluster, cần phối hợp hash slot và phép toán nhiều key ra sao?
6. Nếu chỉ còn 300.000 tài khoản có trạng thái cần theo dõi nhưng các index đã từng lên tới 200 triệu, liệu bitmap còn lợi thế bộ nhớ so với Set không? Cần đo gì?

## 15. Kết luận

**Redis Bitmap là dãy bit nằm trong một String**, không phải kiểu dữ liệu độc lập. Offset bắt đầu từ 0, đi từ bit cao xuống bit thấp trong từng byte; `SETBIT` trả bit cũ, `GETBIT` trả bit tại vị trí, `BITCOUNT` đếm số bit 1 và `BITOP` kết hợp các bitmap.

Trong thiết kế cache, thống kê hoạt động và ứng dụng Java, điều quyết định hiệu quả không chỉ là tốc độ thao tác bit mà là **cách chọn chỉ số**: phải duy nhất, ổn định, đủ đặc và có giới hạn. Dung lượng tăng theo **offset lớn nhất từng được ghi**, không theo số bit đang bật; TTL thuộc toàn bộ key; và Redis Cluster phân phối theo **key**, không theo từng bit. Cần kiểm tra mapping, chi phí bộ nhớ, tính đồng thời và chính sách lưu giữ trước khi dùng Bitmap trong hệ thống lớn.
