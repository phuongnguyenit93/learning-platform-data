# SETBIT, GETBIT và BITCOUNT trong Redis Bitmap

## 1. Bài toán và mục tiêu

Giả sử hệ thống học trực tuyến cần ghi nhận **người dùng nào đã hoàn thành một bài học trong ngày**. Một lựa chọn là lưu các user ID trong Redis Set và đếm bằng `SCARD`. Tuy nhiên, nếu mỗi người dùng đã có một **mã số nguyên liên tục, không âm và ổn định**, ta còn có thể dành **một bit cho một người dùng**: bit `1` nghĩa là đã hoàn thành, bit `0` nghĩa là chưa được đánh dấu. Mỗi bit chỉ chiếm một phần tám byte, nên cách này đặc biệt hấp dẫn khi miền ID rộng nhưng không quá thưa và chỉ cần trạng thái có/không.

Redis hỗ trợ thao tác bit trực tiếp trên giá trị **String**, không cần tạo một kiểu dữ liệu Bitmap độc lập. Ba lệnh trọng tâm của bài học là:

- `SETBIT`: đặt giá trị bit ở một vị trí, đồng thời trả về **giá trị cũ** của bit đó.
- `GETBIT`: đọc một bit ở vị trí chỉ định.
- `BITCOUNT`: đếm số bit đang bằng `1` trên toàn String hoặc trong một khoảng.

Trong mô-đun Redis, chúng bổ sung cho kiến thức String, Set, Sorted Set, TTL, thiết kế key và Java client. Bitmap có thể hữu ích cho cờ tính năng, đánh dấu ngày hoạt động, trạng thái hoàn thành, tập chỉ mục ID và các phép thống kê nhanh; nhưng **không thay thế tự động** Redis Set, HyperLogLog, database hay một hệ thống phân tích dữ liệu khi yêu cầu khác đi.

Sau bài này, bạn có thể:

1. Giải thích cách ánh xạ **offset của bit** vào byte và vị trí bit bên trong byte.
2. Viết đúng lệnh `SETBIT`, `GETBIT`, `BITCOUNT`, hiểu phản hồi trên key mới, key thiếu và key sai kiểu.
3. Đọc đúng khoảng đếm theo **BYTE** và **BIT**, các biên bao gồm và cách xử lý offset âm.
4. Thiết kế ánh xạ user ID → offset không gây va chạm, kiểm soát kích thước và TTL.
5. Phân biệt thao tác bit nguyên tử với transaction nghiệp vụ, idempotency và độ bền dữ liệu.
6. Dùng Java/Jedis để đánh dấu và đếm, đồng thời nhận diện những rủi ro về bộ nhớ và độ trễ.

## 2. Redis Bitmap thực chất là một String

Một bitmap trong Redis thường là một **Redis String chứa dãy byte**, nhưng ứng dụng diễn giải từng bit của dãy byte đó thành một cờ Boolean. Vì vậy:

- `TYPE bitmap-key` trả về `string`, **không trả về `bitmap`**.
- `STRLEN bitmap-key` trả số **byte** hiện đang được lưu.
- `GETBIT` và `SETBIT` thao tác trên các bit của String.
- `BITCOUNT` đếm số bit `1` trong byte của String.
- `GET` có thể trả dữ liệu byte chứa ký tự không in được; không nên dùng màn hình terminal để xem bitmap như văn bản thông thường.

Một byte gồm 8 bit, nên `N` bit liên tiếp cần khoảng `ceil(N/8)` byte dữ liệu thuần, chưa kể metadata/cấp phát Redis. Ví dụ, một triệu cờ cần khoảng **125.000 byte**, tương đương khoảng **122 KiB** payload khi tất cả offset từ 0 đến 999.999 được dùng.

Đây là **kích thước lý thuyết của payload**, không phải số RAM chính xác mà `MEMORY USAGE` trả về. Redis còn phải quản lý key, object, bộ cấp phát và các cơ chế khác.

### 2.1. Cách đánh số bit trong byte

Redis đánh số offset từ **0**, tính từ **bit có trọng số cao nhất (MSB) của byte đầu tiên**. Sau offset 7 sẽ đến bit có trọng số cao nhất của byte thứ hai, tức offset 8.

| Offset | Byte index | Bit bên trong byte | Mặt nạ hex |
|---:|---:|---|---|
| 0 | 0 | Bit 7 (MSB) | `0x80` |
| 1 | 0 | Bit 6 | `0x40` |
| 2 | 0 | Bit 5 | `0x20` |
| 3 | 0 | Bit 4 | `0x10` |
| 4 | 0 | Bit 3 | `0x08` |
| 5 | 0 | Bit 2 | `0x04` |
| 6 | 0 | Bit 1 | `0x02` |
| 7 | 0 | Bit 0 (LSB) | `0x01` |
| 8 | 1 | Bit 7 (MSB) | `0x80` |
| 15 | 1 | Bit 0 (LSB) | `0x01` |

Công thức dùng trong chương trình:

~~~text
byteIndex = floor(offset / 8)
bitIndexInByte = 7 - (offset % 8)
bitMask = 1 << bitIndexInByte
~~~

Ví dụ khi các bit ở offset `0`, `7` và `8` bằng 1, dãy byte là:

~~~text
                     byte 0                  byte 1
Offset:        0 1 2 3 4 5 6 7         8 9 10 11 12 13 14 15
Bits:          1 0 0 0 0 0 0 1         1 0  0  0  0  0  0  0
Hex:                 0x81                        0x80
~~~

Đây là một chi tiết quan trọng khi Java cần tự kiểm tra nội dung byte, khi trao đổi bitmap với hệ thống khác hoặc khi dùng `BITFIELD`. Đừng mặc định offset 0 là bit có trọng số thấp nhất của byte đầu tiên.

### 2.2. Sơ đồ một thao tác Bitmap

~~~mermaid
flowchart LR
    A["Ứng dụng có ID số nguyên"] --> B["Kiểm tra miền ID và offset"]
    B --> C["SETBIT key offset 1"]
    C --> D[("Redis String chứa bitmap")]
    E["GETBIT key offset"] --> D
    F["BITCOUNT key"] --> D
    D --> G["Trạng thái bit và số bit 1"]
~~~

Redis lưu byte, **không lưu ánh xạ nghiệp vụ** từ offset 42 tới user `u42`. Tên key, phạm vi offset, đơn vị thời gian và quy tắc giải mã phải được các producer/consumer thống nhất.

## 3. SETBIT — đặt giá trị bit và nhận giá trị cũ

### 3.1. Cú pháp

~~~redis
SETBIT key offset value
~~~

Trong đó:

- `key`: tên Redis String dùng làm bitmap.
- `offset`: vị trí bit nguyên không âm, bắt đầu từ 0.
- `value`: chỉ nhận `0` hoặc `1`.
- Kết quả trả về: **giá trị trước khi thay đổi** của bit tại offset, là `0` hoặc `1`.

Nếu key chưa tồn tại, Redis xem vùng bit ban đầu là toàn `0`. Lần `SETBIT` đầu tiên tạo String đủ dài để chứa offset được chỉ định, các bit nằm giữa được điền `0`.

### 3.2. Thực hành ba bit đầu tiên

Trên một Redis dành riêng cho học tập, chạy:

~~~redis
DEL app:lab:bitmap:flags
SETBIT app:lab:bitmap:flags 0 1
SETBIT app:lab:bitmap:flags 7 1
SETBIT app:lab:bitmap:flags 8 1
GETBIT app:lab:bitmap:flags 0
GETBIT app:lab:bitmap:flags 7
GETBIT app:lab:bitmap:flags 8
STRLEN app:lab:bitmap:flags
BITCOUNT app:lab:bitmap:flags
TYPE app:lab:bitmap:flags
~~~

Kết quả kỳ vọng khi bắt đầu từ key chưa tồn tại:

| Lệnh | Giá trị thường trả | Giải thích |
|---|---|---|
| `SETBIT ... 0 1` | `0` | Bit cũ ở offset 0 là 0 |
| `SETBIT ... 7 1` | `0` | Bit cũ ở offset 7 là 0 |
| `SETBIT ... 8 1` | `0` | Bit cũ ở offset 8 là 0 |
| `GETBIT ... 0` | `1` | Bit đã bật |
| `GETBIT ... 7` | `1` | Bit đã bật |
| `GETBIT ... 8` | `1` | Bit đã bật |
| `STRLEN` | `2` | Offset 8 cần hai byte |
| `BITCOUNT` | `3` | Có ba bit bằng 1 |
| `TYPE` | `string` | Bitmap nằm trong Redis String |

Đầu ra `DEL` có thể là 0 hoặc 1 tùy key có tồn tại trước thí nghiệm hay không.

### 3.3. SETBIT trả bit cũ, không trả “đã thành công”

Thử thêm lần nữa:

~~~redis
SETBIT app:lab:bitmap:flags 0 1
GETBIT app:lab:bitmap:flags 0
BITCOUNT app:lab:bitmap:flags
~~~

`SETBIT ... 0 1` trả **1** vì bit này đã bằng 1 trước lời gọi; `BITCOUNT` vẫn là 3. Redis không tạo thêm một “bản ghi hoàn thành” khi đặt lại cùng bit.

Nếu tắt bit:

~~~redis
SETBIT app:lab:bitmap:flags 7 0
GETBIT app:lab:bitmap:flags 7
BITCOUNT app:lab:bitmap:flags
~~~

`SETBIT ... 7 0` trả **1** (giá trị cũ), `GETBIT` trả 0, và số bit đang bật giảm xuống 2. Đặt lại cùng offset thành 0 lần nữa sẽ trả giá trị cũ là 0.

**Phân biệt rõ:** với `SADD`, kết quả phản ánh số member mới; với `SETBIT`, kết quả phản ánh **bit cũ**. Giá trị trả về 0 không có nghĩa lệnh thất bại.

### 3.4. SETBIT tạo khoảng trống bằng 0

Giả sử key chưa tồn tại:

~~~redis
DEL app:lab:bitmap:sparse
SETBIT app:lab:bitmap:sparse 80 1
STRLEN app:lab:bitmap:sparse
BITCOUNT app:lab:bitmap:sparse
GETBIT app:lab:bitmap:sparse 79
~~~

Offset 80 nằm ở byte index 10, vì vậy String có **11 byte**. Chỉ một bit được bật, nên `BITCOUNT` là 1; các bit trước offset 80 mặc định là 0.

Chính đặc điểm này dẫn tới một bẫy thiết kế: Redis Bitmap **không phải cấu trúc sparse tự động**. Nếu ứng dụng dùng trực tiếp một ID có giá trị rất lớn làm offset, Redis phải mở rộng String để bao phủ từ offset 0 đến ID đó, kể cả khi chỉ duy nhất một cờ được bật.

## 4. GETBIT — kiểm tra cờ tại một offset

### 4.1. Cú pháp và trường hợp không tồn tại

~~~redis
GETBIT key offset
~~~

`GETBIT` trả `0` hoặc `1` tại offset, không thay đổi dữ liệu. Nếu key **không tồn tại**, hoặc offset vượt quá phần String đã lưu, Redis trả `0`.

~~~redis
GETBIT app:lab:bitmap:flags 0
GETBIT app:lab:bitmap:flags 1
GETBIT app:lab:bitmap:flags 1000
GETBIT app:lab:bitmap:key-does-not-exist 0
~~~

Với trạng thái sau phần 3.3, các giá trị mong đợi lần lượt là `1`, `0`, `0`, `0`. Việc đọc offset 1000 không làm String dài thêm.

### 4.2. GETBIT = 0 chưa chắc nghĩa là “đối tượng có trạng thái false”

Nếu `GETBIT key 42` trả 0, có thể là:

1. Key chưa từng được tạo.
2. Key có tồn tại nhưng bit 42 chưa được bật.
3. Bit 42 đã từng bằng 1 nhưng bị đặt lại thành 0.
4. Key bitmap đã hết TTL hoặc bị xóa.
5. Ứng dụng đang đọc sai namespace/ngày/offset.

Nếu nghiệp vụ phải phân biệt “chưa có dữ liệu” với “đã xác nhận chưa hoàn thành”, **một bit Boolean không đủ ba trạng thái**. Có thể cần key metadata, trạng thái riêng ở database hoặc nhiều bit biểu diễn trạng thái theo hợp đồng rõ ràng.

Ví dụ, một user chưa tạo tài khoản không được phép được xem là “đã tồn tại và chưa hoàn thành” chỉ vì `GETBIT` trả 0. Hãy kiểm tra sự tồn tại của user từ nguồn dữ liệu có thẩm quyền.

### 4.3. GETBIT và byte order

Giả sử một Redis String chứa chữ ASCII `A`, có giá trị hex `0x41`, nhị phân `01000001`. Nếu chạy trên key String này:

~~~redis
SET app:lab:bitmap:ascii A
GETBIT app:lab:bitmap:ascii 0
GETBIT app:lab:bitmap:ascii 1
GETBIT app:lab:bitmap:ascii 7
BITCOUNT app:lab:bitmap:ascii
~~~

Kết quả tương ứng là `0`, `1`, `1` và `2`. Ví dụ này chứng minh rằng các lệnh bit hoạt động trên **dữ liệu byte của Redis String**, kể cả khi String vốn đang chứa văn bản.

Tuy Redis cho phép làm vậy, **không nên trộn mục đích**: một key dùng làm bitmap thì đừng đồng thời dùng nó để chứa JSON hoặc text thông thường. Thay `SET key "hello"` lên key bitmap có thể làm toàn bộ các bit membership cũ biến mất.

## 5. BITCOUNT — đếm số bit có giá trị 1

### 5.1. Đếm toàn bộ String

Cú pháp đơn giản nhất:

~~~redis
BITCOUNT key
~~~

Lệnh đếm tổng số bit đang bằng `1` trong byte của String. Với key không tồn tại, kết quả là `0`. Với key tồn tại nhưng không có bit nào bằng 1, kết quả cũng là 0.

Ví dụ:

~~~redis
DEL app:lab:bitmap:count
SETBIT app:lab:bitmap:count 0 1
SETBIT app:lab:bitmap:count 7 1
SETBIT app:lab:bitmap:count 8 1
BITCOUNT app:lab:bitmap:count
~~~

Kết quả là `3`. `BITCOUNT` không đếm số lần gọi `SETBIT`, cũng không đếm số byte, mà đếm **số bit đang bật**.

Nếu muốn biết key chiếm bao nhiêu byte nội dung, dùng `STRLEN`, còn nếu muốn xem bộ nhớ Redis ước lượng cho key, dùng `MEMORY USAGE`.

### 5.2. Đếm theo khoảng byte (mặc định)

Cú pháp phổ biến:

~~~redis
BITCOUNT key start end
~~~

Mặc định, `start` và `end` biểu diễn **vị trí BYTE**, bắt đầu từ 0, và **cả hai biên đều được tính vào**. Phạm vi `0 0` có nghĩa chỉ **byte đầu tiên**, không phải chỉ bit đầu tiên.

Với key ở phần 5.1 có:

~~~text
Byte 0: 10000001 = 0x81  → 2 bit 1
Byte 1: 10000000 = 0x80  → 1 bit 1
~~~

Các lệnh:

~~~redis
BITCOUNT app:lab:bitmap:count 0 0
BITCOUNT app:lab:bitmap:count 1 1
BITCOUNT app:lab:bitmap:count 0 1
BITCOUNT app:lab:bitmap:count 0 -1
~~~

Kết quả lần lượt là **2**, **1**, **3**, **3**. Tham số `-1` trong chế độ BYTE chỉ byte cuối cùng; vì vậy `0 -1` bao phủ toàn bộ giá trị String ở thời điểm đó.

Đây là lỗi phổ biến nhất: gọi `BITCOUNT key 0 7` với ý định đếm **tám bit đầu tiên**, trong khi lệnh ở chế độ mặc định đang đếm **tám byte đầu tiên**. Phải xác định đơn vị của offset.

### 5.3. Đếm theo khoảng bit trên Redis hỗ trợ chế độ BIT

Từ Redis **7.0**, cú pháp `BITCOUNT` hỗ trợ chọn đơn vị `BYTE` hoặc `BIT`:

~~~redis
BITCOUNT key start end BYTE
BITCOUNT key start end BIT
~~~

`BYTE` có hành vi giống mặc định; `BIT` cho phép `start` và `end` được hiểu là **offset bit**, vẫn bắt đầu từ 0 và bao gồm hai biên.

Với dữ liệu ở phần 5.1:

~~~redis
BITCOUNT app:lab:bitmap:count 0 7 BIT
BITCOUNT app:lab:bitmap:count 8 15 BIT
BITCOUNT app:lab:bitmap:count 7 8 BIT
BITCOUNT app:lab:bitmap:count 0 0 BIT
~~~

Kết quả:

| Phạm vi bit | Kết quả | Giải thích |
|---|---:|---|
| `0 7 BIT` | 2 | Cả byte đầu tiên có hai bit 1 |
| `8 15 BIT` | 1 | Byte thứ hai có một bit 1 |
| `7 8 BIT` | 2 | Hai bit ở cuối byte 0 và đầu byte 1 đều bằng 1 |
| `0 0 BIT` | 1 | Chỉ bit đầu tiên |

Nếu Redis đang chạy phiên bản cũ **không hỗ trợ đơn vị BIT**, không dùng `BITCOUNT ... BIT` mà giả định server hiểu. Khi đó có thể dùng khoảng byte để đếm cả byte hoặc thực hiện xử lý bit ranh giới ở ứng dụng; cần kiểm chứng đúng phiên bản triển khai.

### 5.4. Offset âm, khoảng vượt kích thước và biên

Trong chế độ đếm theo BYTE, có thể dùng offset âm để tính từ **cuối String**: `-1` là byte cuối, `-2` là byte áp cuối. Khi sử dụng chế độ BIT, đơn vị vị trí tương ứng là **bit**. Cần phân biệt rõ hai loại đơn vị trước khi viết logic cửa sổ thời gian.

Với bitmap dài 2 byte:

~~~redis
BITCOUNT app:lab:bitmap:count -1 -1 BYTE
BITCOUNT app:lab:bitmap:count -1 -1 BIT
~~~

- Lệnh thứ nhất đếm byte cuối, kết quả **1**.
- Lệnh thứ hai chỉ đếm bit cuối cùng ở offset 15, vốn đang bằng 0, kết quả **0**.

Các khoảng nằm hoàn toàn ngoài miền bit/byte thực có thể cho số đếm 0; các khoảng đếm chồng một phần lên nội dung String chỉ đếm phần có dữ liệu. Khi thiết kế một API “từ vị trí A đến B”, nên tự **kiểm tra `A ≤ B`, phạm vi và đơn vị** để tránh nhầm việc dữ liệu không tồn tại với input sai.

Đừng sử dụng offset âm cho `SETBIT` hoặc `GETBIT`: hai lệnh này nhận **offset không âm**. Offset âm ở đây là tính năng của các tham số chọn khoảng trong `BITCOUNT`.

### 5.5. BITCOUNT trên dữ liệu String bất kỳ

`BITCOUNT` có thể đếm bit 1 trong một Redis String bất kỳ. Với ASCII `A` (`0x41`), lệnh `BITCOUNT` trả 2, không phải “số ký tự 1”. Nếu dữ liệu là JSON text, số bit 1 mà `BITCOUNT` trả không mang ý nghĩa nghiệp vụ gì trừ khi ứng dụng đã định nghĩa rõ như vậy.

**BITCOUNT không phải hàm đếm số từ, số ký tự Unicode, số member Set hay số byte đã ghi.**

## 6. Bảng đối chiếu ba lệnh

| Lệnh | Đối tượng | Trả về | Khi key không tồn tại | Độ phức tạp thông dụng |
|---|---|---|---|---|
| `SETBIT key offset 0/1` | Một bit | **Bit cũ** (0/1) | Coi giá trị cũ là 0; có thể tạo key mới | O(1) khi không phải mở rộng lớn; cấp phát khi mở rộng có chi phí |
| `GETBIT key offset` | Một bit | Bit hiện tại (0/1) | 0; không tạo key | O(1) |
| `BITCOUNT key` | Toàn bộ String | Số bit bằng 1 | 0 | O(N) theo số byte phải kiểm tra |
| `BITCOUNT key start end` | Khoảng **byte** | Số bit 1 trong khoảng | 0 | O(N) theo khoảng |
| `BITCOUNT key start end BIT` | Khoảng **bit** (Redis 7.0+) | Số bit 1 trong khoảng | 0 | Phụ thuộc số byte bao phủ khoảng |

Trong bảng, `N` là số byte thuộc phạm vi được quét; chi phí thực tế còn phụ thuộc phiên bản, môi trường, chi phí mạng và tác vụ khác đang chạy.

### 6.1. Đừng nhầm BITCOUNT với BITPOS

`BITCOUNT` đếm số bit 1. Nếu cần tìm **vị trí đầu tiên của bit 0 hoặc 1** trong một khoảng, Redis có `BITPOS` với cú pháp và điều kiện biên riêng. Còn nếu cần phối hợp nhiều bitmap bằng AND/OR/XOR/NOT, Redis có `BITOP`. Đây là các lệnh liên quan, nhưng chúng giải quyết bài toán khác với ba lệnh của bài học.

### 6.2. Bitmap khác BITFIELD

`BITFIELD` và `BITFIELD_RO` cho phép đọc/ghi các trường số nguyên gồm **nhiều bit liên tiếp** với các định dạng như `u8`, `i16`, thay vì dùng một bit làm Boolean. Bitmap với `SETBIT`/`GETBIT` là lựa chọn đơn giản khi mỗi vị trí chỉ nhận 0/1. Không dùng hai mô hình trên cùng key nếu không có sơ đồ phân bổ bit và phiên bản dữ liệu rõ ràng.

## 7. Thiết kế ánh xạ offset: điều kiện quyết định tính đúng

### 7.1. Một user phải ánh xạ ổn định vào một offset

Ví dụ mỗi tài khoản có một `numericUserId` liên tục từ 0:

~~~text
key    = "activity:2026-11-29"
offset = numericUserId
bit 1  = user đã hoạt động trong ngày
bit 0  = user chưa được đánh dấu hoạt động
~~~

Khi đăng nhập thành công, ứng dụng gọi:

~~~redis
SETBIT app:lab:activity:day-1 42 1
GETBIT app:lab:activity:day-1 42
BITCOUNT app:lab:activity:day-1
~~~

Giá trị `BITCOUNT` là số **ID khác nhau có bit 1** trong phạm vi bitmap của ngày đó, với điều kiện **mỗi ID người dùng ánh xạ một-một tới một offset**, offset không bị tái sử dụng cho người khác, và dữ liệu không bị xóa/đặt lại sai.

Không dùng số điện thoại, email, UUID hoặc ID hash tùy ý trực tiếp làm offset. Nếu lấy hash(UUID) modulo N, **hai user có thể va chạm vào cùng một bit**, làm membership và số đếm không còn chính xác. Muốn dùng bitmap chính xác với UUID, cần một lớp ánh xạ UUID → số nguyên ổn định, không va chạm, và phải bảo vệ vòng đời của ánh xạ đó.

### 7.2. Offset lớn làm tăng bộ nhớ dù có ít bit 1

Một bitmap không nén có kích thước payload xấp xỉ:

\[
\text{bytes} = \left\lfloor \frac{\text{maxOffset}}{8} \right\rfloor + 1
\]

với `maxOffset` là offset cao nhất đã được **ghi** bằng `SETBIT`, nếu offset ≥ 0.

| Offset cao nhất được ghi | Byte tối thiểu cần lưu | Nhận xét |
|---:|---:|---|
| 7 | 1 | Tám cờ đầu tiên |
| 999 | 125 | Một nghìn cờ |
| 999.999 | 125.000 | Khoảng 122 KiB payload |
| 99.999.999 | 12.500.000 | Khoảng 11,9 MiB payload |
| 999.999.999 | 125.000.000 | Khoảng 119,2 MiB payload |

Dù chỉ bật **một bit** tại offset 999.999.999, Redis vẫn phải lưu khoảng 125 MB byte của String nếu thao tác được cho phép. Điều này khác với Redis Set chứa một member, vốn không cần cấp phát một vùng biểu diễn liên tục đến ID lớn đó.

**Không dùng offset từ dữ liệu người dùng chưa được xác thực** trong `SETBIT`. Cần kiểm tra offset không âm, nằm trong miền ID hợp lệ và không vượt ngân sách tài nguyên của key.

### 7.3. Giới hạn offset và kích thước String

Với các phiên bản Redis phổ biến, Bitmap dựa trên String có giới hạn tối đa thường được mô tả là **512 MiB** cho một String; tương ứng offset bit tối đa truyền thống là `2^32 - 1`. Các giới hạn thực tế còn có thể chịu ảnh hưởng của phiên bản, cấu hình và tài nguyên máy chủ. Không nên thiết kế theo đúng mức trần lý thuyết.

Một lần `SETBIT` ở offset rất lớn trên key nhỏ có thể khiến Redis phải **cấp phát và khởi tạo nhiều byte bằng 0**. Chi phí đó có thể gây trễ và ảnh hưởng các client khác, dù độ phức tạp danh nghĩa của lệnh là gần O(1) khi String đã có đủ dung lượng.

Nếu miền ID cực lớn và thưa, cân nhắc Redis Set, một cấu trúc sparse chuyên dụng, chia phân đoạn bitmap theo nhóm ID, hoặc một chỉ mục ở database. Nếu chia bitmap theo phân đoạn, phải xác định rõ:

~~~text
segment = floor(userId / segmentSize)
offset  = userId % segmentSize
key     = "activity:<day>:segment:<segment>"
~~~

Đây là **quy ước do ứng dụng thiết kế**; `BITCOUNT` trên một segment không tự cho tổng của mọi segment. Cần kiểm soát số key, TTL, quá trình tổng hợp và ranh giới Redis Cluster.

## 8. Tính nguyên tử và bài toán đếm người dùng duy nhất

### 8.1. SETBIT là một thao tác nguyên tử trên một bit

Một lời gọi `SETBIT key offset 1` thay đổi bit và trả **bit trước đó** trong cùng một lệnh Redis. Khi hai client đồng thời cố bật **cùng bit** chưa được bật, một lệnh sẽ thấy giá trị cũ `0`, lệnh sau sẽ thấy giá trị cũ `1` (theo thứ tự Redis thực thi chúng).

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: SETBIT activity 42 1
    R-->>A: 0 (bit cũ)
    B->>R: SETBIT activity 42 1
    R-->>B: 1 (bit cũ)
    Note over R: Bit 42 bằng 1, dù có hai request
~~~

Nếu thứ tự thực thi đảo lại, client được trả 0 và 1 cũng có thể đổi; điều được bảo đảm là **không xuất hiện hai bit 42** và mỗi lệnh thấy một trạng thái trước khi cập nhật.

Điều này có thể dùng để phát hiện “đánh dấu lần đầu trong ngày”: `oldBit == 0` nghĩa là trước lời gọi đó bit chưa được bật trong bitmap hiện tại. Nó không chứng minh người dùng **chưa từng** hoạt động nếu key đã bị xóa hoặc hết hạn.

### 8.2. Idempotency ở trạng thái bitmap không đồng nghĩa exactly-once

Gửi `SETBIT key 42 1` nhiều lần vẫn để bit 42 ở giá trị 1. Vì vậy cập nhật **trạng thái bit** theo hướng bật là idempotent.

Tuy nhiên, nếu ứng dụng thực hiện:

~~~text
SETBIT activity 42 1
Nếu oldBit == 0:
    gửi email thưởng +1
~~~

và client bị timeout sau khi Redis đã cập nhật bit nhưng trước khi ứng dụng nhận phản hồi, việc retry sẽ thấy `oldBit == 1`. Hoạt động thưởng có thể **bị bỏ lỡ**; hoặc ở một thiết kế khác, có thể xử lý trùng. Một bit nguyên tử không tự tạo transaction giữa Redis với email, database, thanh toán hay hệ thống sự kiện.

Với sự kiện cần bảo đảm xử lý chính xác và có audit, dùng event ID, nguồn dữ liệu có thẩm quyền, cơ chế outbox/inbox hoặc deduplication phù hợp. Redis Bitmap có thể đóng vai trò **chỉ mục hoặc cache**, không tự thay thế quy trình giao dịch nghiệp vụ.

### 8.3. GETBIT rồi SETBIT không nguyên tử như một giao dịch

Nếu code gọi:

~~~text
if GETBIT(key, id) == 0:
    SETBIT(key, id, 1)
    incrementCountInAnotherKey()
~~~

thì hai client có thể cùng thấy `GETBIT == 0` và cùng tăng counter ngoài ý muốn. Với yêu cầu chỉ đánh dấu lần đầu, **dùng ngay giá trị trả về của `SETBIT`** sẽ tránh khoảng race của read-then-write trên cùng bit.

Nhưng nếu muốn vừa bật bit vừa cập nhật **một key counter khác** trong một transaction Redis, cần script Lua ngắn hoặc transaction đúng điều kiện; Redis Cluster đòi hỏi các key liên quan nằm cùng hash slot. Tính toán `BITCOUNT` sau mỗi lần ghi có thể cũng gây chi phí lớn nếu bitmap dài.

## 9. TTL, lưu bền và dữ liệu theo ngày

### 9.1. TTL nằm ở cấp key, không phải từng bit

~~~redis
DEL app:lab:bitmap:temporary
SETBIT app:lab:bitmap:temporary 10 1
EXPIRE app:lab:bitmap:temporary 300
TTL app:lab:bitmap:temporary
SETBIT app:lab:bitmap:temporary 11 1
TTL app:lab:bitmap:temporary
~~~

Với một String bitmap đang tồn tại và có expiration, `SETBIT` thao tác tại bit mà **không tự xóa hay gia hạn TTL của key**. Khi key hết hạn, toàn bộ bitmap biến mất, không phải từng bit tự hết hạn độc lập.

Nếu sau khi key hết hạn, ứng dụng tiếp tục gọi `SETBIT`, Redis có thể tạo một String mới **chưa có TTL**. Cần bảo đảm quy tắc đặt TTL khi khởi tạo mới.

### 9.2. Hai lệnh SETBIT + EXPIRE có khoảng lỗi

~~~redis
SETBIT app:lab:bitmap:temporary 10 1
EXPIRE app:lab:bitmap:temporary 300
~~~

Hai lệnh tách rời có thể gặp tình huống Redis đã nhận `SETBIT` nhưng client chết trước `EXPIRE`, khiến key tồn tại vô hạn. Pipeline gửi nhiều lệnh gần nhau **không làm chúng trở thành giao dịch nguyên tử**.

Nếu bài toán bắt buộc “tạo/đánh dấu và đặt hạn hết hiệu lực cùng nhau”, có thể dùng script hoặc transaction phù hợp để đặt TTL nguyên tử. Cần xác định rõ **fixed TTL** (không làm mới mỗi lần đánh dấu) hay **sliding TTL** (cố ý gia hạn).

Ví dụ script Lua chỉ minh họa logic **đặt TTL cho key mới chưa có expiration**:

~~~lua
-- KEYS[1] = tên bitmap
-- ARGV[1] = offset (số nguyên không âm đã kiểm tra ở ứng dụng)
-- ARGV[2] = thời gian sống bằng giây, ví dụ 86400
local old = redis.call('SETBIT', KEYS[1], tonumber(ARGV[1]), 1)
if redis.call('TTL', KEYS[1]) == -1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
end
return old
~~~

Script thể hiện cách gộp thao tác Redis trong một lần thực thi, **không mặc nhiên phù hợp với mọi chính sách TTL**. Nếu key đang có TTL, script không làm mới. Nếu key bị tái tạo sau expiration, hạn sẽ tính từ thời điểm tạo lại, có thể vượt mốc cuối ngày mà nghiệp vụ mong muốn. Với dữ liệu theo ngày, nên tính **mốc hết hạn tuyệt đối** từ nguồn thời gian tin cậy và có chính sách retention rõ ràng, thay vì mặc định 86.400 giây cho mọi request.

### 9.3. Bitmap theo ngày cần định nghĩa timezone

Một key như `activity:2026-11-29` không tự nói ngày đó thuộc timezone nào. Nếu người dùng truy cập lúc 23:59 UTC nhưng dịch vụ khác dùng giờ Việt Nam, hai producer có thể ghi vào **khác key ngày**.

Hãy định nghĩa rõ:

- Ngày được tính theo **UTC**, theo timezone của doanh nghiệp hay timezone riêng của mỗi user?
- Khi nào một ngày bắt đầu/kết thúc? Xử lý daylight saving time nếu timezone có áp dụng thế nào?
- Retention sau ngày đó là bao lâu và có được phép ghi dữ liệu muộn không?
- Nếu late event đến sau TTL, hệ thống có thể tái tạo key không, hay phải gửi tới kho dữ liệu nguồn?

Nếu cần số người dùng hoạt động hàng ngày có thể kiểm toán hoặc tính lại, nên lưu các sự kiện gốc ở hệ thống thích hợp; Redis Bitmap là tập kết quả/đánh dấu phục vụ truy vấn nhanh.

### 9.4. Persistence và replication không tự bảo đảm không mất dữ liệu

Redis hỗ trợ RDB, AOF, replication và failover theo cấu hình. Bitmap là String nên tham gia vào các cơ chế đó như những key String khác. Nhưng `SETBIT` trả thành công không có nghĩa một sự kiện đã được lưu bền vĩnh viễn theo mọi kiểu sự cố.

Nếu dữ liệu bitmap là nguồn sự thật không thể tái dựng, phải thiết kế mức độ bền, sao lưu, quyền truy cập và khôi phục theo yêu cầu thực tế. Với cache, có thể cho phép xóa/rebuild khi xảy ra sự cố; với thống kê có audit thì nên giữ dữ liệu nguồn.

## 10. Java/Jedis: bật, đọc và đếm bit

Ví dụ sử dụng Jedis và Redis dành cho học tập ở `127.0.0.1:6379`. Chữ ký API có thể thay đổi theo phiên bản thư viện; đoạn dưới minh họa các overload điển hình của Jedis.

~~~java
import redis.clients.jedis.Jedis;

public class BitmapAttendanceDemo {
    private static final String KEY = "app:lab:bitmap:java-attendance";
    private static final long MAX_OFFSET = 1_000_000L;

    static long checkedOffset(long numericUserId) {
        if (numericUserId < 0 || numericUserId > MAX_OFFSET) {
            throw new IllegalArgumentException("User ID ngoài miền bitmap");
        }
        return numericUserId;
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(KEY); // Chỉ dọn key thử nghiệm.

            long userA = checkedOffset(42);
            long userB = checkedOffset(99);

            Boolean previousA = jedis.setbit(KEY, userA, true);
            Boolean previousB = jedis.setbit(KEY, userB, true);
            Boolean previousAgain = jedis.setbit(KEY, userA, true);

            Boolean isAActive = jedis.getbit(KEY, userA);
            Boolean isMissing = jedis.getbit(KEY, checkedOffset(100));
            Long activeCount = jedis.bitcount(KEY);

            System.out.println("A trước khi ghi: " + previousA);       // false
            System.out.println("B trước khi ghi: " + previousB);       // false
            System.out.println("A khi ghi lại: " + previousAgain);     // true
            System.out.println("A hiện tại: " + isAActive);           // true
            System.out.println("User 100: " + isMissing);             // false
            System.out.println("Số bit 1: " + activeCount);           // 2

            jedis.del(KEY);
        }
    }
}
~~~

Cần nắm các điểm sau:

1. `setbit` thường trả `Boolean` biểu diễn **bit cũ**, không phải một cờ “request thành công”. Client khác phiên bản có thể dùng kiểu trả về khác; đọc API tương ứng.
2. `getbit` chỉ đọc cờ, không tạo key hoặc kéo dài String.
3. `bitcount` đếm tất cả bit 1 của String, không tự loại bỏ những ID đã bị xóa ở database.
4. Trước khi truyền offset từ request, cần xác thực quyền của người dùng, ánh xạ ID và **giới hạn offset hợp lệ**.
5. Khi chạy production, cần kết nối qua pool, timeout, ACL/TLS và retry được thiết kế; Redis ở loopback không có auth chỉ dành cho môi trường được phép.

### 10.1. Ánh xạ String ID sang offset: không hash modulo tùy tiện

Ví dụ một service có `userId = "550e8400-e29b-41d4-a716-446655440000"`. Không nên làm:

~~~java
long offset = Math.abs(userId.hashCode()) % 1_000_000L;
~~~

và coi kết quả là ánh xạ duy nhất. Hai user có thể rơi vào cùng offset, làm bit bị chia sẻ, đánh dấu nhầm hoặc đếm thiếu. `Math.abs` trên một số nguyên âm cực tiểu cũng có rủi ro nếu xử lý không đúng kiểu.

Thay vào đó, sử dụng một **dense ID** duy nhất do hệ thống quản lý, không tái sử dụng trong vòng đời bitmap, hoặc chọn Redis Set nếu không có ánh xạ ổn định. Với dữ liệu danh tính nhạy cảm, lưu key/offset tối thiểu và thực thi chính sách quyền dữ liệu.

### 10.2. Đếm theo byte và theo bit trong Java

Nếu Java cần đếm **chỉ một phạm vi bit**, `BITCOUNT key start end BIT` là lựa chọn khi Redis hỗ trợ cú pháp BIT (Redis 7.0+). Cần kiểm tra overload của Jedis phiên bản được dùng hoặc gọi qua API command tương ứng. Không mặc định overload `bitcount(key, start, end)` dùng đơn vị bit; nhiều API truyền thống dùng **byte offsets**.

Ví dụ nếu có bit ở 0, 7, 8:

~~~text
BITCOUNT key 0 0       -> 2 (byte đầu tiên)
BITCOUNT key 0 7 BIT   -> 2 (8 bit đầu tiên)
BITCOUNT key 7 8 BIT   -> 2 (hai bit ở ranh giới hai byte)
~~~

Để tránh bug xuyên ngôn ngữ, nên đặt tên biến như `startBit`/`endBit` hoặc `startByte`/`endByte` thay vì gọi chung chung là `start`/`end`.

## 11. So sánh Bitmap, Set, Sorted Set và HyperLogLog

| Nhu cầu | Bitmap | Redis Set | Sorted Set | HyperLogLog |
|---|---|---|---|---|
| Membership chính xác theo ID | Có nếu ánh xạ offset **không va chạm** | Có theo member bytes | Có theo member | Không cung cấp kiểm tra membership chính xác |
| Đếm ID khác nhau hiện được đánh dấu | `BITCOUNT` | `SCARD` | `ZCARD` | `PFCOUNT`, **ước lượng** |
| ID là UUID ngẫu nhiên | Cần lớp ánh xạ sang offset | Tự nhiên | Tự nhiên | Thích hợp nếu chỉ cần cardinality gần đúng |
| Có thứ tự hoặc score | Không | Không | Có | Không |
| Hết hạn riêng cho phần tử | Không trực tiếp | Không trực tiếp | Có thể lưu thời điểm expiry ở score và cleanup | Không |
| Miền ID rộng, thưa | Có thể lãng phí RAM nghiêm trọng | Thường phù hợp hơn | Phù hợp nếu cần score | Hữu ích cho đếm gần đúng |
| Miền ID gọn, đông | Tiềm năng tiết kiệm bộ nhớ | Dễ dùng, nhưng mỗi member có overhead | Có overhead score/thứ tự | Tiết kiệm nếu không cần danh sách |
| Lấy lại danh sách ID | Phải duyệt bit 1 theo thiết kế | `SMEMBERS`/`SSCAN` | `ZRANGE`/`ZSCAN` | Không |

**Chọn Bitmap khi** miền offset đã được kiểm soát, việc đánh dấu/kiểm tra một bit là thao tác chính và có thể chấp nhận xử lý `BITCOUNT` theo độ dài bitmap.

**Chọn Set khi** ID khó ánh xạ thành số nguyên gọn, cần tập member chính xác hoặc cần giao/hợp/hiệu theo ID.

**Chọn Sorted Set khi** cần score, thứ tự, thời gian hoạt động, deadline hoặc truy vấn theo mốc.

**Chọn HyperLogLog khi** chỉ cần ước lượng số lượng ID khác nhau trên luồng dữ liệu lớn, có thể chấp nhận sai số và không cần truy vấn member chính xác.

## 12. Quan sát hiệu năng và những lỗi thường gặp

### 12.1. Chi phí của BITCOUNT

`GETBIT` và `SETBIT` thao tác một offset. Ngược lại, `BITCOUNT` phải kiểm tra các byte trong phạm vi đếm. Với một bitmap có hàng trăm MB, gọi `BITCOUNT` liên tục trong đường request có thể làm tăng tải CPU và độ trễ các client khác, dù payload phản hồi chỉ là một con số.

Để tối ưu:

- Không gọi `BITCOUNT` sau **mỗi** `SETBIT` chỉ để cập nhật đồng hồ số liệu ở giao diện.
- Có thể tính/đồng bộ tổng theo lô với chiến lược chấp nhận eventual consistency.
- Khi có yêu cầu số đếm tức thời chính xác qua nhiều writer, thiết kế cập nhật bitmap và counter liên quan **nguyên tử**, tính tới retry và Redis Cluster.
- Đặt giới hạn kích thước bitmap, đo latency p95/p99 theo tải thực tế.
- Có thể chia bitmap theo phân đoạn để giảm độ dài khoảng quét, nhưng phải tính chi phí tổng hợp và nhiều key.

### 12.2. Các lệnh kiểm tra

~~~redis
TYPE app:lab:bitmap:flags
STRLEN app:lab:bitmap:flags
BITCOUNT app:lab:bitmap:flags
TTL app:lab:bitmap:flags
MEMORY USAGE app:lab:bitmap:flags
INFO memory
INFO commandstats
SLOWLOG GET 10
~~~

- `TYPE` xác định key có phải String hay không.
- `STRLEN` cho byte length; `MEMORY USAGE` ước lượng RAM Redis cần cho key.
- `BITCOUNT` cho số bit 1, không phải số sự kiện.
- `INFO`/`SLOWLOG` hỗ trợ điều tra tải khi người vận hành có quyền ACL tương ứng.
- `SLOWLOG` ghi nhận thời gian thực thi lệnh trên server, không bao gồm thời gian chờ pool hoặc network tại Java client.

### 12.3. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `GETBIT` trả 0 nhưng user “đã hoạt động” | Sai key theo ngày, sai offset, TTL hết, bit bị reset | Kiểm tra namespace, timezone, ánh xạ ID và key tồn tại |
| `BITCOUNT` nhỏ hơn số user thật | ID va chạm, dữ liệu mất, offset bị tái sử dụng, event chưa được ghi | Đối chiếu mapping và nguồn sự thật |
| `BITCOUNT` lớn hơn kỳ vọng | Ghi vào offset không hợp lệ, dữ liệu cũ còn sót, key bị dùng sai mục đích | Kiểm tra prefix, offset, quy trình reset |
| `SETBIT` trả 1 nhưng ứng dụng báo thất bại | Hiểu nhầm kết quả là cờ thành công | `1` là **bit cũ**; quan sát `GETBIT` |
| `BITCOUNT key 0 0` trả 2 thay vì 1 | Đang đếm **byte**, không phải bit | Dùng `BIT` nếu phiên bản hỗ trợ |
| Lệnh `BITCOUNT ... BIT` báo lỗi cú pháp | Redis quá cũ hoặc không hỗ trợ đơn vị `BIT` | Kiểm tra phiên bản/cú pháp hiện có |
| `WRONGTYPE` | Key đang chứa Hash, Set hoặc kiểu khác String | `TYPE key` và hợp đồng dữ liệu |
| SETBIT tại offset cao đột ngột gây chậm/RAM tăng | String phải mở rộng và điền byte 0 | Chặn offset ngoài miền, kiểm tra `STRLEN`/`MEMORY USAGE` |
| Một bitmap hết TTL rồi xuất hiện lại không TTL | `SETBIT` tạo key mới, không đặt expiration | Quy tắc tạo key + TTL nguyên tử |
| Client đọc String thấy byte lạ | Bitmap không phải văn bản UTF-8 | Dùng `GETBIT` hoặc API binary, tránh in raw binary |
| Hai request cùng xử lý một event | Quy trình nghiệp vụ không có idempotency/transaction | Dùng event ID và nguồn ghi có thẩm quyền |

## 13. Bài thực hành

Thực hiện trên Redis dùng cho học tập, dùng prefix `app:lab:bitmap:` và xóa đúng key của bài khi kết thúc. Không gửi offset lớn từ người dùng tới Redis production để thử nghiệm.

### Bài 1 — Xác nhận vị trí MSB và kích thước byte

~~~redis
DEL app:lab:bitmap:exercise-a
SETBIT app:lab:bitmap:exercise-a 0 1
SETBIT app:lab:bitmap:exercise-a 7 1
SETBIT app:lab:bitmap:exercise-a 8 1
GETBIT app:lab:bitmap:exercise-a 0
GETBIT app:lab:bitmap:exercise-a 7
GETBIT app:lab:bitmap:exercise-a 8
STRLEN app:lab:bitmap:exercise-a
BITCOUNT app:lab:bitmap:exercise-a
~~~

**Yêu cầu:** viết hai byte đầu bằng nhị phân và hex; giải thích vì sao `STRLEN` trả 2 nhưng `BITCOUNT` trả 3. Vẽ vị trí 0, 7, 8 trên hai byte.

### Bài 2 — Phân biệt bit cũ và bit mới

~~~redis
SETBIT app:lab:bitmap:exercise-a 0 1
SETBIT app:lab:bitmap:exercise-a 7 0
GETBIT app:lab:bitmap:exercise-a 7
BITCOUNT app:lab:bitmap:exercise-a
~~~

**Yêu cầu:** giải thích `SETBIT ... 0 1` trả giá trị gì khi bit đã bật, `SETBIT ... 7 0` trả giá trị gì khi bit cũ là 1; vì sao đây không phải mã lỗi.

### Bài 3 — Kiểm tra phạm vi đếm BYTE/BIT

Tạo dữ liệu ban đầu có bit 0, 7 và 8 bằng 1, rồi thực hiện:

~~~redis
BITCOUNT app:lab:bitmap:exercise-a 0 0
BITCOUNT app:lab:bitmap:exercise-a 1 1
BITCOUNT app:lab:bitmap:exercise-a 0 -1
BITCOUNT app:lab:bitmap:exercise-a 0 7 BIT
BITCOUNT app:lab:bitmap:exercise-a 7 8 BIT
~~~

**Yêu cầu:** so sánh kết quả, đặc biệt `0 0` trong BYTE và `0 7 BIT`. Nhớ reset key hoặc bật lại bit 7 nếu đã làm bài 2. Nếu Redis cũ không hỗ trợ `BIT`, ghi nhận giới hạn phiên bản.

### Bài 4 — Thiết kế daily active users

Giả sử hệ thống có user ID 0 đến 500.000 và cần thống kê unique active user theo UTC:

- Đặt mẫu tên key có ngày và chính sách TTL.
- Viết lệnh bật bit cho user 42, đọc trạng thái của user 42 và tính số user đã bật bit.
- Giải thích vì sao retry cùng một `SETBIT ... 42 1` không làm tăng `BITCOUNT`.
- Nêu cách chống lỗi khi các service có timezone hoặc quy tắc ngày khác nhau.
- Tính dung lượng payload tối đa nếu có thể ghi tới offset 500.000.

### Bài 5 — Khi nào Bitmap không phù hợp?

Các user có UUID ngẫu nhiên, ngày chỉ có khoảng 10.000 người hoạt động nhưng không có ánh xạ UUID sang số nguyên gọn. Hãy so sánh Bitmap, Redis Set và HyperLogLog theo các yêu cầu: kiểm tra chính xác membership, chỉ đếm unique gần đúng, dung lượng bộ nhớ và khả năng lấy lại danh sách ID.

**Yêu cầu:** giải thích vì sao dùng `hash(uuid) % 1_000_000` không thể bảo đảm membership chính xác tuyệt đối.

### Bài 6 — Race condition trong hệ thống thưởng điểm

Hai request đồng thời đánh dấu user đã học xong và muốn cộng thưởng một lần:

~~~text
Request A: GETBIT == 0
Request B: GETBIT == 0
Request A: SETBIT = 1, thưởng
Request B: SETBIT = 1, thưởng
~~~

Hãy phân tích lỗi read-then-write. Thử thay bằng `SETBIT` và kiểm tra bit trả về; sau đó giải thích vì sao vẫn cần một quy trình transaction/idempotency riêng để cộng tiền hoặc cấp quyền bên ngoài Redis.

## 14. Câu hỏi tự kiểm tra

1. Redis Bitmap là một Redis type độc lập hay thao tác bit trên String?
2. Offset 0 và offset 7 nằm ở những bit nào trong byte đầu tiên?
3. `SETBIT key 42 1` trả 0 hoặc 1 mang ý nghĩa gì?
4. Khi key không tồn tại, `GETBIT key 100` trả gì và có tạo String mới không?
5. `BITCOUNT key` khác `STRLEN key` ở đại lượng được đo như thế nào?
6. `BITCOUNT key 0 0` mặc định đếm một bit hay một byte?
7. Cú pháp nào dùng để đếm **chỉ** các bit từ offset 7 đến 8 trên Redis hỗ trợ chế độ BIT?
8. `BITCOUNT key -1 -1 BYTE` và `BITCOUNT key -1 -1 BIT` có nghĩa giống nhau không?
9. Tại sao bật bit tại offset rất lớn có thể làm tăng RAM đột ngột?
10. Khi nào `BITCOUNT` có thể được xem là số user duy nhất chính xác, và vì sao ánh xạ ID có va chạm phá vỡ giả định này?
11. Vì sao `SETBIT` có thể idempotent về trạng thái nhưng không đủ để đảm bảo “thưởng đúng một lần”?
12. TTL ở cấp key Bitmap tác động như thế nào tới mọi bit bên trong?
13. Vì sao `BITCOUNT` trên bitmap khổng lồ có thể gây độ trễ cho client khác?
14. Khi ID là UUID thưa, Redis Set hoặc HyperLogLog có lợi thế gì so với Bitmap?

**Ghi nhớ:** `SETBIT` **đặt bit và trả bit cũ**, `GETBIT` **đọc một bit**, còn `BITCOUNT` **đếm các bit bằng 1**. Bitmap hiệu quả khi có ánh xạ offset ổn định, không va chạm và được giới hạn kích thước. Luôn phân biệt **bit với byte**, **cờ chưa bật với dữ liệu chưa tồn tại**, **tính nguyên tử một lệnh với transaction nghiệp vụ**, và **TTL của key với vòng đời riêng từng thực thể**.
