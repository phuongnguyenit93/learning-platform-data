# BITFIELD_RO và truy vấn trường bit chỉ đọc trong Redis

## 1. Mục tiêu bài học

Redis có kiểu dữ liệu **String** lưu một dãy byte. Các lệnh bitmap như `SETBIT`, `GETBIT` và `BITCOUNT` cho phép xem dãy byte đó như tập bit. Khi ứng dụng cần nhiều giá trị số nhỏ nằm trong các đoạn bit liên tiếp, lệnh `BITFIELD` cho phép đọc hoặc cập nhật những **trường bit** (*bit fields*) có độ rộng do ứng dụng quy định.

Trong chương **Bitmap và Bitfield**, lệnh **`BITFIELD_RO`** giải quyết một nhu cầu cụ thể: **đọc một hoặc nhiều trường bit trong một Redis String mà không có khả năng ghi thay đổi dữ liệu**. Đây là biến thể chỉ đọc của `BITFIELD`, hữu ích cho dịch vụ truy vấn trạng thái, API chỉ đọc, client có quyền đọc giới hạn và một số trường hợp đọc từ Redis replica.

Sau bài này, bạn có thể:

1. Phân biệt một **bit** với một **trường gồm nhiều bit**, và hiểu thứ tự bit trong Redis.
2. Viết đúng lệnh `BITFIELD_RO key GET encoding offset`, đọc nhiều trường trong một lần gọi.
3. Phân biệt `iN` và `uN`, offset tuyệt đối theo bit với offset `#index` theo độ rộng trường.
4. Giải thích kết quả trên key chưa tồn tại, khi đọc vượt kích thước String và khi key sai kiểu.
5. Hiểu giới hạn của “chỉ đọc”: không thay đổi dữ liệu nhưng cũng không tự bảo đảm dữ liệu mới nhất, bảo mật hoặc snapshot xuyên nhiều key.
6. Áp dụng trong Java, thiết kế layout bit rõ ràng và kiểm tra bất biến bằng các bài thực hành.

> `BITFIELD_RO` thuộc Redis **6.0 trở lên**. Nếu Redis server hoặc client đang dùng không nhận diện lệnh, hãy kiểm tra phiên bản và quyền lệnh trước khi triển khai; không tự động thay bằng một thao tác có quyền ghi rộng hơn.

## 2. Bitfield thực chất được lưu như thế nào?

Redis không có kiểu key riêng tên là “Bitfield”. Dữ liệu vẫn nằm trong **Redis String**; ứng dụng định nghĩa từng phần của dãy byte biểu diễn gì.

Giả sử một String gồm hai byte:

```text
Key: demo:bitfield:header          TYPE = string

                Byte 0                  Byte 1
Bit offset   0 1 2 3 4 5 6 7       8 9 10 11 12 13 14 15
             +---------------+     +----------------------+
Bits         0 0 0 1 0 0 1 0       0 0 1 1 0 1 0 0
             +---------------+     +----------------------+
Hex                0x12                    0x34
Decimal             18                      52

GET u8 0      -> 18       (bits 0..7)
GET u8 8      -> 52       (bits 8..15)
GET u16 0     -> 4660     (0x1234)
GET u12 4     -> 564      (0x234)
```

**Quy tắc quan trọng:**

- Bit offset bắt đầu từ **0**.
- Redis đánh số bit từ bit có trọng số cao nhất (**MSB**) của byte đầu tiên. Vì thế bit offset 0 là bit bên trái của byte đầu tiên.
- Một trường `u8` dài 8 bit, `u16` dài 16 bit, `i8` dài 8 bit, v.v.
- Trường có thể bắt đầu ở vị trí **không chia hết cho 8**, tức có thể trải qua ranh giới giữa hai byte.
- Cùng các byte đó, ứng dụng có thể diễn giải thành nhiều trường khác nhau. Redis **không lưu schema field** trong value; kiểu và offset phải được hai phía thống nhất.

### 2.1. Không nhầm key, byte và bit

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Key Redis | `demo:bitfield:header` | Tên key chứa toàn bộ dãy byte |
| Redis type | `string` | Kiểu dữ liệu của key; không phải `hash` hay một kiểu `bitfield` riêng |
| Byte offset | Byte 0, byte 1 | Vị trí tính theo 8 bit mỗi byte |
| Bit offset | `0`, `8`, `12` | Vị trí tuyệt đối tính theo **bit** từ đầu value |
| Field width | `u3`, `i8`, `u16` | Số bit và cách diễn giải số |
| Giá trị đọc | `18`, `52`, `4660` | Kết quả sau khi giải mã các bit theo encoding được yêu cầu |

`STRLEN key` đo chiều dài String theo **byte**; không đo số trường bit. Hai byte chứa 16 bit, nhưng có thể được diễn giải thành một trường `u16`, hai trường `u8`, bốn trường `u4` hoặc một số trường nằm chồng lên nhau.

### 2.2. Vì sao nên dùng bitfield?

Giả sử mỗi thiết bị có ba thuộc tính nhỏ: phiên bản giao thức 3 bit, trạng thái 5 bit và chỉ số chất lượng 8 bit. Nếu lưu riêng ba Redis key cho mỗi thiết bị, số lượng key và overhead có thể đáng kể ở quy mô lớn. Bitfield gộp dữ liệu vào **hai byte** của một String (chưa tính overhead của key).

Đổi lại, bitfield yêu cầu **hợp đồng layout chặt chẽ**: vị trí từng field, độ rộng, tính có dấu, version schema và cách xử lý giá trị vượt giới hạn. Không nên chọn bitfield chỉ vì tiết kiệm một ít byte nếu tính dễ hiểu, khả năng mở rộng hoặc nhu cầu cập nhật theo field quan trọng hơn.

## 3. Cú pháp và tính chỉ đọc của BITFIELD_RO

### 3.1. Cú pháp

```redis
BITFIELD_RO key GET encoding offset [GET encoding offset ...]
```

Mỗi bộ ba `GET encoding offset` mô tả **một trường** cần đọc:

- `key`: Redis String đang chứa dữ liệu bit.
- `GET`: chỉ thị đọc một trường.
- `encoding`: kiểu số có dấu hoặc không dấu và độ rộng bit, ví dụ `u8`, `i16`.
- `offset`: vị trí bắt đầu của trường, tính theo bit hoặc viết dưới dạng `#index`.
- Có thể nối nhiều bộ ba `GET ...` để đọc nhiều trường **trong cùng một lệnh**.

Ví dụ:

```redis
BITFIELD_RO demo:bitfield:header GET u8 0 GET u8 8 GET u16 0
```

Với value hai byte `0x12 0x34`, kết quả là mảng số:

```text
1) (integer) 18
2) (integer) 52
3) (integer) 4660
```

Kết quả được trả theo **đúng thứ tự các truy vấn GET**. Lệnh trả các số nguyên (trong một mảng RESP), **không phải** các chuỗi gồm ký tự 0 và 1.

### 3.2. BITFIELD_RO chỉ hỗ trợ GET

Lệnh `BITFIELD` tổng quát có các thao tác:

```redis
BITFIELD key GET encoding offset
BITFIELD key SET encoding offset value
BITFIELD key INCRBY encoding offset increment
```

`BITFIELD_RO` cố ý **chỉ cho phép `GET`**. Bạn không thể dùng:

```redis
BITFIELD_RO demo:bitfield:header SET u8 0 255
BITFIELD_RO demo:bitfield:header INCRBY u8 0 1
BITFIELD_RO demo:bitfield:header OVERFLOW SAT GET u8 0
```

Các ví dụ trên là **cú pháp không hợp lệ** cho `BITFIELD_RO`. `OVERFLOW` điều khiển hành vi tràn số của những thao tác cập nhật trong `BITFIELD`; nó không phải một lựa chọn cần thiết khi chỉ đọc trường bit.

**Điểm phân biệt quan trọng:** `BITFIELD key GET ...` có thể không thay đổi dữ liệu khi chỉ chứa `GET`, nhưng **`BITFIELD` vẫn là lệnh tổng quát có khả năng ghi**. `BITFIELD_RO` là lệnh đọc được phân loại riêng, thích hợp hơn với quyền truy cập chỉ đọc và các Redis replica cho phép thực thi lệnh đọc.

### 3.3. Khi nào một lệnh nhiều GET có lợi?

Giả sử cần đọc ba trường từ cùng một String. Ba lời gọi Redis riêng rẽ:

```redis
BITFIELD_RO demo:bitfield:state GET u3 0
BITFIELD_RO demo:bitfield:state GET u5 3
BITFIELD_RO demo:bitfield:state GET u8 8
```

có thể bị một client khác cập nhật dữ liệu ở giữa các lần đọc. Một lệnh:

```redis
BITFIELD_RO demo:bitfield:state GET u3 0 GET u5 3 GET u8 8
```

đọc cả ba trường khi Redis thực thi **một lệnh nguyên tử**, không có lệnh ghi khác xen vào giữa các subcommand GET bên trong. Nó còn giảm số lượt trao đổi mạng. Tuy nhiên, kết quả này chỉ là một snapshot **của một key tại thời điểm đọc**, không phải transaction xuyên nhiều key Redis hoặc database bên ngoài.

## 4. Encoding: số không dấu uN và có dấu iN

Trong cú pháp `GET`, encoding xác định **độ rộng của trường** và **cách hiểu các bit như số nguyên**:

| Encoding | Độ rộng | Miền giá trị | Ví dụ sử dụng |
| --- | --- | --- | --- |
| `u1` | 1 bit, không dấu | 0 đến 1 | Cờ bật/tắt |
| `u3` | 3 bit, không dấu | 0 đến 7 | Mã trạng thái nhỏ |
| `u8` | 8 bit, không dấu | 0 đến 255 | Một byte |
| `u16` | 16 bit, không dấu | 0 đến 65.535 | Số nguyên nhỏ |
| `u63` | 63 bit, không dấu | 0 đến \(2^{63}-1\) | Trường không dấu lớn nhất được hỗ trợ |
| `i8` | 8 bit, có dấu | -128 đến 127 | Mã chênh lệch có thể âm |
| `i16` | 16 bit, có dấu | -32.768 đến 32.767 | Số có dấu |
| `i64` | 64 bit, có dấu | \(-2^{63}\) đến \(2^{63}-1\) | Trường có dấu lớn nhất |

Đối với dữ liệu không dấu, Redis hỗ trợ độ rộng từ **`u1` đến `u63`**. Với số có dấu, Redis hỗ trợ **`i1` đến `i64`**. `u64` **không phải encoding hợp lệ** cho BITFIELD/BITFIELD_RO: kết quả trả về được biểu diễn bằng số nguyên có dấu 64 bit của Redis.

Công thức cho N bit:

\[
\begin{aligned}
\text{unsigned }uN &: 0 \le x \le 2^N-1, \\
\text{signed }iN &: -2^{N-1} \le x \le 2^{N-1}-1.
\end{aligned}
\]

### 4.1. Cùng một byte, hai cách hiểu

Byte có bit `11111110` tương ứng:

- `u8`: số **254**.
- `i8`: số **-2**, theo biểu diễn bù hai (*two's complement*).

Trong môi trường học tập, tạo dữ liệu bằng `BITFIELD` có quyền ghi:

```redis
DEL demo:bitfield:signed
BITFIELD demo:bitfield:signed SET i8 0 -2
BITFIELD_RO demo:bitfield:signed GET i8 0 GET u8 0 GET u4 0 GET u4 4
```

Kết quả của `BITFIELD_RO` theo thứ tự:

```text
-2
254
15
14
```

Hai trường `u4` lần lượt đọc bốn bit `1111` và `1110`. Lệnh chỉ đọc không đổi byte gốc, dù bạn giải mã nó theo nhiều encoding.

**Không nhập nhằng kiểu số trong nghiệp vụ:** nếu một field lưu trạng thái không âm từ 0 đến 255, dùng `u8`. Nếu field có thể âm, dùng encoding `iN` tương ứng. Hai client cùng đọc một dãy byte với encoding khác nhau sẽ có thể nhận **hai giá trị khác nhau mà không có lỗi Redis**.

## 5. Offset tuyệt đối và offset dạng #index

### 5.1. Offset tính bằng bit

`GET u8 8` đọc 8 bit bắt đầu tại **bit số 8**, tức byte thứ hai. `GET u16 8` đọc 16 bit bắt đầu ở bit số 8, cần tổng cộng hai byte từ vị trí đó.

Ví dụ:

```redis
BITFIELD_RO demo:bitfield:header GET u4 0 GET u4 4 GET u8 8
```

Với byte `0x12 0x34`, kết quả là `1`, `2` và `52`.

### 5.2. Offset có tiền tố # theo chỉ số field

Cú pháp `#index` biểu diễn offset = **index × độ rộng của encoding**:

```text
GET u8 #0   -> offset 0  bit
GET u8 #1   -> offset 8  bit
GET u8 #2   -> offset 16 bit

GET u4 #0   -> offset 0  bit
GET u4 #1   -> offset 4  bit
GET u4 #2   -> offset 8  bit

GET u16 #1  -> offset 16 bit
```

Điểm dễ nhầm: `#2` **không phải** “byte số 2” trong mọi trường hợp. Với `u4`, `#2` bắt đầu ở bit 8; với `u16`, `#2` bắt đầu ở bit 32.

Ví dụ hai cách truy vấn tương đương:

```redis
BITFIELD_RO demo:bitfield:header GET u8 8
BITFIELD_RO demo:bitfield:header GET u8 #1
```

Cả hai đọc một byte ở offset 8 và trả cùng giá trị khi không có cập nhật xen giữa.

### 5.3. Không bắt buộc căn theo ranh giới byte

Giả sử String chứa byte `0x12 0x34`. Trường 12 bit bắt đầu từ bit 4 sẽ đọc:

```text
Byte 0        Byte 1
0001 | 0010  0011 0100
       \___________/
        12 bit: 0010 0011 0100
             = 0x234 = 564
```

```redis
BITFIELD_RO demo:bitfield:header GET u12 4
```

Lệnh trả **564**. Redis hỗ trợ trường bit trải qua nhiều byte; ứng dụng cần quản lý layout chính xác thay vì giả định mọi field phải bắt đầu ở byte mới.

### 5.4. Các trường chồng lên nhau

Không có rào cản tự động ngăn hai `GET` đọc các vùng bit chồng nhau:

```redis
BITFIELD_RO demo:bitfield:header GET u16 0 GET u8 0 GET u8 8
```

Ở đây `u16 0` đọc cả hai byte, còn hai truy vấn `u8` đọc từng phần. Kết quả đều hợp lệ. Nếu layout nghiệp vụ cần các trường độc lập, hãy **tài liệu hóa offset và độ rộng** để tránh cập nhật một field làm thay đổi field khác ngoài ý muốn.

## 6. Ví dụ đầy đủ: gói ba trường vào hai byte

Giả sử một thiết bị lưu một header gồm:

| Trường | Encoding | Bit bắt đầu | Miền cho phép | Giá trị mẫu |
| --- | --- | --- | --- | --- |
| `protocolVersion` | `u3` | 0 | 0 đến 7 | 5 |
| `statusCode` | `u5` | 3 | 0 đến 31 | 17 |
| `qualityIndex` | `u8` | 8 | 0 đến 255 | 200 |

Tổng độ rộng = 3 + 5 + 8 = **16 bit = 2 byte**. Trên Redis CLI, tạo dữ liệu trong môi trường demo:

```redis
DEL demo:bitfield:device:header
BITFIELD demo:bitfield:device:header SET u3 0 5 SET u5 3 17 SET u8 #1 200
TYPE demo:bitfield:device:header
STRLEN demo:bitfield:device:header
```

Ở đây `BITFIELD` chỉ dùng để **tạo dữ liệu thử nghiệm**; lệnh đọc chính của bài vẫn là `BITFIELD_RO`. Sau khi tạo, `TYPE` trả `string` và `STRLEN` trả `2` (hai byte).

Dãy bit kết quả:

```text
protocolVersion     statusCode         qualityIndex
u3 = 5              u5 = 17            u8 = 200
101                  10001             11001000
  \____________________/                 |
       10110001                         11001000
        0xB1                              0xC8

2 bytes: B1 C8
GET u16 0 -> 0xB1C8 = 45512
```

Đọc bằng một lệnh:

```redis
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1 GET u16 0
```

Kết quả:

```text
1) (integer) 5
2) (integer) 17
3) (integer) 200
4) (integer) 45512
```

Lệnh đọc vừa truy vấn riêng ba trường, vừa đọc gộp toàn bộ 16 bit để kiểm tra layout. `GET u8 #1` ở ví dụ tương đương `GET u8 8`.

### 6.1. Kiểm tra với GETBIT

Có thể quan sát một vài bit bằng:

```redis
GETBIT demo:bitfield:device:header 0
GETBIT demo:bitfield:device:header 7
GETBIT demo:bitfield:device:header 8
GETBIT demo:bitfield:device:header 15
```

Với byte `0xB1 0xC8`, kết quả lần lượt là **1, 1, 1, 0**. `GETBIT` đọc từng bit riêng; `BITFIELD_RO` giải mã một hoặc nhiều **trường nhiều bit** thành số nguyên.

### 6.2. Đọc lại có làm thay đổi giá trị không?

```redis
STRLEN demo:bitfield:device:header
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1
STRLEN demo:bitfield:device:header
```

`STRLEN` trước và sau đều bằng **2**, vì `BITFIELD_RO` không sửa giá trị. Đây cũng là lý do lệnh phù hợp khi dịch vụ chỉ cần xem trạng thái nhưng không được cập nhật trạng thái thiết bị.

## 7. Key không tồn tại, đọc vượt kích thước và lỗi kiểu

### 7.1. Key chưa tồn tại

`BITFIELD_RO` **không tạo key** khi đọc một key chưa tồn tại. Các bit chưa được lưu được diễn giải là bit 0 khi đọc:

```redis
DEL demo:bitfield:missing
BITFIELD_RO demo:bitfield:missing GET u8 0 GET i16 16
EXISTS demo:bitfield:missing
TYPE demo:bitfield:missing
```

Kết quả các trường đọc là **0, 0**; `EXISTS` trả `0` và `TYPE` trả `none`. Điều này khác với một thao tác ghi như `SETBIT` hoặc `BITFIELD ... SET` vốn có thể tạo key.

**Quan trọng về nghiệp vụ:** đọc ra `0` **không chứng minh** key đã được khởi tạo và field thực sự được lưu là 0. Muốn phân biệt “chưa có dữ liệu” và “giá trị hợp lệ bằng 0”, cần thêm cách xác định sự tồn tại như `EXISTS`, metadata/version hoặc hợp đồng dữ liệu rõ ràng. Nếu dùng hai lệnh `EXISTS` và `BITFIELD_RO` riêng, một client khác vẫn có thể sửa key ở giữa.

### 7.2. Đọc vượt độ dài String

```redis
DEL demo:bitfield:short
BITFIELD demo:bitfield:short SET u8 0 18
STRLEN demo:bitfield:short
BITFIELD_RO demo:bitfield:short GET u8 0 GET u8 8 GET u16 0
STRLEN demo:bitfield:short
```

Ở đây value chỉ có **một byte `0x12`**. Redis xem những bit chưa được lưu ở phía sau là **0** khi đọc:

- `GET u8 0` trả `18`.
- `GET u8 8` trả `0`.
- `GET u16 0` trả `4608` vì đọc dãy `0x12 0x00`, tức `0x1200`.
- `STRLEN` trước và sau đều bằng `1`.

Như vậy, một `GET` vượt qua cuối String không tự mở rộng dữ liệu. Trái lại, **thao tác ghi** tới offset rất lớn có thể buộc Redis cấp phát thêm nhiều byte. Bởi thế, cần xác thực offset khi thiết kế API cập nhật bitfield.

### 7.3. Key tồn tại nhưng sai kiểu

```redis
SET demo:bitfield:valid-string "abc"
TYPE demo:bitfield:valid-string
BITFIELD_RO demo:bitfield:valid-string GET u8 0
```

Redis type là `string`, nên lệnh đọc bitfield **hợp lệ**: byte đầu tiên của ASCII `a` là 97 và kết quả `GET u8 0` là 97. Lệnh không biết dữ liệu này thực chất là văn bản.

Ngược lại:

```redis
HSET demo:bitfield:wrongtype field "value"
TYPE demo:bitfield:wrongtype
BITFIELD_RO demo:bitfield:wrongtype GET u8 0
```

`TYPE` trả `hash` và `BITFIELD_RO` báo `WRONGTYPE`. Key sai kiểu khác với key không tồn tại. Khi gặp `WRONGTYPE`, cần xem lại nguồn ghi dữ liệu hoặc quy ước namespace, không tự xóa dữ liệu chưa rõ nguồn sở hữu.

### 7.4. Cú pháp encoding hoặc offset sai

Các lệnh sau được đưa ra để minh họa **lỗi**, không phải thao tác hợp lệ:

```redis
BITFIELD_RO demo:bitfield:short GET u64 0
BITFIELD_RO demo:bitfield:short SET u8 0 12
BITFIELD_RO demo:bitfield:short GET u8 invalid-offset
```

`u64` không thuộc các encoding được phép, `SET` không thuộc tập subcommand chỉ đọc, và `invalid-offset` không phải một offset hợp lệ. Nếu offset được cung cấp từ request người dùng, hãy kiểm tra số nguyên không âm, giới hạn và quy ước layout **trước khi gửi lệnh**.

## 8. So sánh BITFIELD_RO với GETBIT, GETRANGE và BITFIELD

| Lệnh | Mức dữ liệu | Chỉ đọc? | Dạng kết quả | Khi nên dùng |
| --- | --- | --- | --- | --- |
| `GETBIT key offset` | Một bit | Có | `0` hoặc `1` | Kiểm tra cờ boolean đơn |
| `GETRANGE key start end` | Dải byte | Có | Chuỗi byte | Đọc một đoạn blob/byte rồi tự giải mã ở client |
| `BITFIELD key GET ...` | Một/nhiều trường bit | Subcommand chỉ đọc, nhưng lệnh tổng quát có thể ghi | Mảng số | Chỉ khi quyền/kết nối cho phép `BITFIELD` |
| `BITFIELD_RO key GET ...` | Một/nhiều trường bit | **Có, ở cấp lệnh** | Mảng số | Đọc nhiều trường với quyền đọc thích hợp |
| `BITFIELD key SET/INCRBY ...` | Một/nhiều trường bit | Không | Mảng kết quả thao tác | Cập nhật trường theo quy tắc nghiệp vụ |

### 8.1. Khi nào GETBIT đủ?

Nếu chỉ cần biết “thiết bị có bật cờ lỗi không?” và mỗi cờ có offset riêng, `GETBIT key offset` ngắn gọn và có thể trực quan hơn. Với ba giá trị đa bit có width khác nhau, `BITFIELD_RO` thường rõ ràng và giảm số lượt gọi Redis.

### 8.2. Khi nào GETRANGE phù hợp hơn?

Nếu ứng dụng có codec nhị phân riêng và cần một đoạn payload nguyên vẹn, `GETRANGE` cho phép lấy dữ liệu theo **byte** và giải mã ở Java. `BITFIELD_RO` là lựa chọn hợp lý khi định dạng chính là các **trường số nguyên với width biết trước** và bạn muốn Redis thực hiện việc bóc bit.

### 8.3. Không dùng các lệnh bitmap thay cho schema dữ liệu

`BITFIELD_RO` không hiểu tên trường `protocolVersion` hoặc `statusCode`. Trong một schema đóng gói, ứng dụng phải truyền đúng `u3 0` hay `u5 3`; nếu đổi layout mà client cũ vẫn truy vấn offset cũ, Redis có thể trả về **một số hợp lệ nhưng sai nghĩa** mà không phát hiện lỗi.

Vì thế, nếu header có thể thay đổi định dạng, nên lưu version schema ở vị trí được thỏa thuận hoặc có metadata riêng để chọn bộ parser thích hợp.

## 9. Truy vấn chỉ đọc trên Redis replica và phạm vi bảo đảm

Redis có các cấu hình replication, clustering và ACL cho phép phân chia đường đọc/ghi. `BITFIELD_RO` hữu ích vì được phân loại là **lệnh chỉ đọc**, còn `BITFIELD` là lệnh tổng quát có thể ghi.

### 9.1. Quyền read-only

Ứng dụng chỉ thực hiện phân tích hoặc hiển thị trạng thái nên được cấp quyền lệnh đọc phù hợp, thay vì cho toàn bộ client quyền sửa byte. `BITFIELD_RO` phù hợp với nguyên tắc **least privilege**: API đọc bitfield không cần dùng một lệnh còn bao gồm `SET` và `INCRBY`.

Tuy nhiên, chỉ đổi tên lệnh không tự tạo chính sách bảo mật. Cần cấu hình **Redis ACL**, bảo vệ kết nối, giới hạn namespace/key được truy cập và kiểm tra quyền người dùng ở ứng dụng. Nếu key chứa thông tin nhạy cảm, khả năng đọc chính giá trị đó vẫn cần được bảo vệ.

### 9.2. Đọc từ replica có thể cũ

Một Redis replica cho phép lệnh đọc có thể phục vụ `BITFIELD_RO`, nhưng replication thường **bất đồng bộ**. Nếu primary vừa cập nhật các bit mà replica chưa nhận bản cập nhật, client đọc replica có thể thấy trạng thái cũ.

Ví dụ:

```text
Primary:  SET trạng thái thiết bị = 5
Replica:  chưa nhận cập nhật, vẫn thấy trạng thái = 4
Client:   BITFIELD_RO trên replica -> 4
```

**Chỉ đọc không đồng nghĩa với nhất quán tức thời.** Nếu nghiệp vụ yêu cầu đọc dữ liệu vừa ghi hoặc quyết định có ảnh hưởng tài chính/bảo mật, hãy xem xét consistency model, routing đến primary hoặc cơ chế xác thực trạng thái phù hợp.

### 9.3. Một key là một đơn vị phân phối trong Cluster

Mỗi Redis String chứa bitfield là **một key tại một hash slot** trong Redis Cluster. `BITFIELD_RO` chỉ dùng một key, nên không gặp bài toán ghép nhiều slot trong cùng lệnh. Nhưng nếu một key bitfield cực lớn bị hàng nghìn client truy cập liên tục, có thể trở thành **hot key** trên shard đó. Không có cơ chế tự chia các trường bên trong một String qua nhiều slot.

## 10. Thiết kế layout bitfield dễ bảo trì

Trước khi triển khai, nhóm nên định nghĩa một **hợp đồng bit layout**. Ví dụ:

| Tên trường | Encoding | Offset | Số bit | Quy tắc |
| --- | --- | --- | --- | --- |
| `protocolVersion` | `u3` | 0 | 3 | Giá trị 0..7; tăng version khi layout đổi |
| `statusCode` | `u5` | 3 | 5 | Giá trị 0..31; ánh xạ mã trạng thái trong enum |
| `qualityIndex` | `u8` | 8 | 8 | Giá trị 0..255; không phải số có dấu |
| `reserved` | (không có trong mẫu hai byte) | — | — | Muốn mở rộng thì phải xác định vị trí trước |

Một số nguyên tắc:

1. **Công bố đơn vị offset là bit**, không dùng lẫn với byte.
2. **Thống nhất signedness:** một field `u8` không thể tự mang ý nghĩa số âm; nếu cần âm, dùng `i8` và schema mới hoặc chuyển đổi đúng quy tắc.
3. **Không chồng lấn field có thể cập nhật** trừ khi đó là chủ ý thiết kế rõ ràng.
4. **Xác định endianness/bit order** theo quy ước Redis: bit 0 là MSB byte đầu; client không đảo bit theo giả định little-endian một cách tùy tiện.
5. **Giới hạn width và offset** để tránh một câu lệnh ghi ở vị trí cực lớn gây tăng bộ nhớ đột biến.
6. **Quy định schema version** và cách chuyển đổi từ layout cũ. Không đổi encoding từ `u5` sang `u8` ở cùng offset mà bỏ qua các trường phía sau.
7. **Không coi đóng gói bit là mã hóa bảo mật**. Byte vẫn có thể được đọc bằng `GET` hoặc các lệnh khác nếu ACL cho phép.
8. **Kiểm tra trạng thái thiếu key**: `BITFIELD_RO` trả giá trị 0 cho bit vắng mặt; nếu “chưa có dữ liệu” khác “0”, cần metadata phù hợp.

### 10.1. Đặt tên key

Ví dụ namespace dành cho thiết bị:

```text
prod:shop:devices:dev-42:state:v1
prod:shop:devices:dev-43:state:v1
```

Hậu tố `v1` là phiên bản **định dạng dữ liệu** trong ví dụ, không phải yêu cầu bắt buộc của Redis. Prefix giúp tách chức năng và môi trường, nhưng không tự tạo cơ chế phân quyền. Đừng đặt token bí mật, email hoặc dữ liệu cá nhân nhạy cảm vào tên key.

## 11. Java: gọi BITFIELD_RO qua Spring Data Redis

Các thư viện Redis cho Java có API mức cao khác nhau theo phiên bản. Nếu client có phương thức gọi lệnh `BITFIELD_RO` trực tiếp, nên dùng API chính thức đó. Trong trường hợp cần gửi một lệnh Redis bằng tên và tham số, **Spring Data Redis** cung cấp phương thức thực thi lệnh ở mức kết nối.

Ví dụ dưới đây minh họa một thành phần đọc ba trường cho layout ở mục 6. Nó giả định dự án Java đã cấu hình `StringRedisTemplate` kết nối tới Redis hỗ trợ `BITFIELD_RO`. API và cách giải mã phản hồi cần được kiểm thử với phiên bản Spring Data Redis cùng driver (Lettuce/Jedis) thực tế.

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class DeviceStateReader {
    private final StringRedisTemplate redis;

    public DeviceStateReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * Tra ve [protocolVersion, statusCode, qualityIndex].
     * Can mot Redis String da duoc ma hoa theo schema v1.
     */
    public List<Long> readV1(String redisKey) {
        Object reply = redis.execute((RedisCallback<Object>) connection ->
            connection.execute("BITFIELD_RO",
                utf8(redisKey),
                utf8("GET"), utf8("u3"), utf8("0"),
                utf8("GET"), utf8("u5"), utf8("3"),
                utf8("GET"), utf8("u8"), utf8("#1")
            )
        );

        if (!(reply instanceof List<?>)) {
            throw new IllegalStateException("Unexpected BITFIELD_RO reply");
        }

        List<?> raw = (List<?>) reply;
        if (raw.size() != 3) {
            throw new IllegalStateException("Expected three bitfield values");
        }

        List<Long> values = new ArrayList<>(3);
        for (Object value : raw) {
            if (!(value instanceof Number)) {
                throw new IllegalStateException("Expected integer reply");
            }
            values.add(((Number) value).longValue());
        }
        return values;
    }
}
```

Trong cách triển khai này:

- `connection.execute("BITFIELD_RO", ...)` gửi chính lệnh chỉ đọc tới Redis.
- Các đối số được chuyển thành byte UTF-8; `GET`, `u3` và `#1` là **token của lệnh**, không phải value Redis.
- Kết quả là một dãy số theo thứ tự `protocolVersion`, `statusCode`, `qualityIndex`.
- Lớp ví dụ giả định driver trả các kết quả integer dưới dạng `Number`. Nếu API/serializer của phiên bản thư viện khác trả dạng phản hồi khác, phải sử dụng bộ giải mã phù hợp và kiểm thử tích hợp; không ép kiểu một cách mù quáng.

Ví dụ đọc sau khi dữ liệu demo `5, 17, 200` được tạo:

```java
DeviceStateReader reader = new DeviceStateReader(stringRedisTemplate);
List<Long> fields = reader.readV1("demo:bitfield:device:header");

long protocolVersion = fields.get(0); // 5
long statusCode = fields.get(1);      // 17
long qualityIndex = fields.get(2);    // 200
```

Đoạn sử dụng trên giả định `stringRedisTemplate` là một bean hoặc biến đã được cung cấp bởi ứng dụng Spring; không phải toàn bộ chương trình chạy độc lập.

### 11.1. Vì sao dùng long trong Java?

Redis trả kết quả trường bit dạng số nguyên. Với `i64`, giá trị có thể lớn hơn miền `int` 32 bit, nên `long` thích hợp. `u63` vẫn nằm trong miền dương của `long`. Nếu hệ thống chuyển kết quả sang JavaScript `Number`, cần chú ý giới hạn biểu diễn số nguyên chính xác của JavaScript (không nên tự chuyển các giá trị lớn thành số dấu phẩy động mà không kiểm soát).

### 11.2. Thiết kế DTO thay vì trả List<Long> trực tiếp

Trong code production, nên ánh xạ dãy số sang kiểu dữ liệu có tên trường:

```java
public final class DeviceStateV1 {
    public final int protocolVersion;
    public final int statusCode;
    public final int qualityIndex;

    public DeviceStateV1(List<Long> values) {
        if (values.size() != 3) {
            throw new IllegalArgumentException("Invalid bitfield reply size");
        }
        this.protocolVersion = Math.toIntExact(values.get(0));
        this.statusCode = Math.toIntExact(values.get(1));
        this.qualityIndex = Math.toIntExact(values.get(2));
    }
}
```

Sau khi giải mã, ứng dụng cần kiểm tra `protocolVersion` có được hỗ trợ hay không, và liệu `statusCode` là mã hợp lệ. `BITFIELD_RO` chỉ trả về số, **không tự kiểm tra enum hoặc ý nghĩa nghiệp vụ**.

## 12. TTL, tính nguyên tử và dữ liệu đồng thời

### 12.1. BITFIELD_RO không gia hạn TTL

Với một key String có expiration:

```redis
DEL demo:bitfield:ttl
BITFIELD demo:bitfield:ttl SET u8 0 42
EXPIRE demo:bitfield:ttl 120
TTL demo:bitfield:ttl
BITFIELD_RO demo:bitfield:ttl GET u8 0
TTL demo:bitfield:ttl
```

`BITFIELD_RO` trả **42**. TTL còn lại tiếp tục giảm theo thời gian; thao tác đọc **không tự làm mới thời hạn** của key. Nếu key đã hết hạn trước khi đọc, các bit được xem là không tồn tại và truy vấn có thể trả 0.

Đừng suy luận rằng kết quả 0 chứng minh key chưa từng tồn tại hoặc chưa bao giờ có dữ liệu: key có thể bị xóa, hết hạn hoặc các bit của trường đang thực sự bằng 0.

### 12.2. Một lệnh nhiều GET là nhất quán tại thời điểm thực thi

Các `GET` trong cùng `BITFIELD_RO` chạy như một lệnh Redis, giúp tránh quan sát nửa trạng thái cũ, nửa trạng thái mới do hai lệnh ghi khác xen vào. Nhưng nếu **người ghi** lại cập nhật hai trường qua hai lệnh riêng, một lần đọc có thể bắt gặp trạng thái sau lệnh ghi thứ nhất và trước lệnh ghi thứ hai.

```text
Writer: BITFIELD key SET u3 0 6
Reader: BITFIELD_RO key GET u3 0 GET u5 3
Writer: BITFIELD key SET u5 3 20
```

Reader có thể nhận `protocolVersion = 6` và `statusCode` cũ, vì ở thời điểm đọc writer mới cập nhật một trong hai trường. Nếu nhiều trường tạo thành **một trạng thái phải chuyển đổi cùng nhau**, writer nên gộp thao tác ghi vào một lệnh `BITFIELD` hoặc cơ chế nguyên tử tương ứng:

```redis
BITFIELD demo:bitfield:device:header SET u3 0 6 SET u5 3 20
```

Đây là thao tác ghi chỉ để minh họa yêu cầu atomicity ở phía writer, **không phải** công dụng của `BITFIELD_RO`. Thực tế còn cần kiểm soát các trường hợp cạnh tranh và version schema.

### 12.3. Không có snapshot xuyên nhiều key

`BITFIELD_RO keyA ...` và `BITFIELD_RO keyB ...` là hai lệnh khác nhau. Redis không tự gắn chúng thành một snapshot toàn hệ thống. Nếu cần kiểm tra trạng thái phối hợp của nhiều đối tượng, phải dùng transaction/script hoặc kiến trúc có mô hình nhất quán được xác định rõ (và trên Cluster phải tuân thủ hash slot khi truy cập nhiều key).

## 13. Hiệu năng và an toàn vận hành

### 13.1. Chi phí đọc nhiều field

Với `BITFIELD_RO`, mỗi `GET` có chi phí truy cập trường tương đối nhỏ; thời gian thao tác tăng theo **số subcommand GET**. Gộp vài trường liên quan trong một lệnh giúp giảm số lượt mạng, nhưng không có nghĩa nên yêu cầu hàng chục nghìn field trong một lệnh từ API công khai.

Khi thiết kế endpoint:

- Giới hạn số lượng trường được đọc trong mỗi request.
- Sử dụng layout cố định thay vì cho client tự chỉ định width/offset tùy ý.
- Đo độ trễ, kích thước response và tần suất truy cập key nóng.
- Dùng key khác nhau theo thiết bị hoặc partition phù hợp, tránh tập trung dữ liệu mọi thiết bị vào một String lớn duy nhất.
- Phân biệt request đọc giá trị bitfield với việc đọc toàn bộ blob bằng `GET` khi lượng dữ liệu không cần thiết rất lớn.

### 13.2. Không tạo dữ liệu lớn chỉ để đọc

`BITFIELD_RO` không cấp phát thêm byte trong String khi đọc offset vượt giới hạn. Ngược lại, `BITFIELD ... SET` hoặc `SETBIT` tại một offset rất xa có thể làm String phình ra để lấp khoảng trống bằng bit 0. Redis String có giới hạn kích thước theo cấu hình và phiên bản; việc ghi xa có thể lỗi hoặc tăng tiêu thụ bộ nhớ đáng kể.

Tương tự, không lưu một bitmap toàn cục với offset lấy trực tiếp từ ID người dùng rất lớn nếu chưa thiết kế mapping và giới hạn offset.

### 13.3. Giám sát đúng mức

Các lệnh quan sát hữu ích trong môi trường phát triển:

```redis
TYPE demo:bitfield:device:header
STRLEN demo:bitfield:device:header
BITFIELD_RO demo:bitfield:device:header GET u3 0 GET u5 3 GET u8 #1
TTL demo:bitfield:device:header
MEMORY USAGE demo:bitfield:device:header
```

`TYPE` xác nhận key là `string`; `STRLEN` cho số byte; `TTL` phân biệt key có expiration và không có expiration; `MEMORY USAGE` giúp quan sát chi phí bộ nhớ nếu quyền máy chủ cho phép. Không đưa dữ liệu nhạy cảm từ bitfield vào log chỉ vì cần chẩn đoán.

## 14. Những lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tưởng Redis có key type `bitfield` | Dùng sai lệnh, xử lý sai kiểu | Bitfield được lưu trong Redis `string` |
| Dùng `BITFIELD` thay `BITFIELD_RO` trên kết nối chỉ đọc | Có thể bị từ chối do lệnh tổng quát có khả năng ghi | Dùng lệnh `BITFIELD_RO` và cấu hình quyền đúng |
| Dùng `SET` hoặc `INCRBY` bên trong `BITFIELD_RO` | Lỗi cú pháp | `BITFIELD_RO` chỉ nhận `GET` |
| Nhầm offset tính bằng byte | Đọc nhầm vùng dữ liệu | Offset thông thường tính **bit**; `u8 8` là byte thứ hai |
| Nghĩ `#2` luôn là byte thứ hai | Bị lệch vị trí tùy encoding | `#index` nhân index với **width** của trường |
| Đọc `u8` nhưng dữ liệu được ghi như `i8` | Giá trị âm thành số dương lớn, hoặc ngược lại | Thống nhất signedness trong schema |
| Dùng `u64` | Encoding không hợp lệ | Dùng tối đa `u63` hoặc `i64` theo nhu cầu |
| Nghĩ đọc vượt String sẽ tăng `STRLEN` | Hiểu sai mức sử dụng bộ nhớ | Đọc các bit chưa lưu ra 0, không mở rộng key |
| Xem kết quả 0 là bằng chứng dữ liệu đã tồn tại | Không phân biệt key thiếu và field bằng 0 | Quy định thêm metadata/trạng thái khởi tạo |
| Cắt field 12 bit theo byte bằng `GETRANGE` rồi giải mã tùy tiện | Sai endianness/offset | Dùng `BITFIELD_RO GET u12 offset` hoặc codec đã kiểm chứng |
| Dùng nhiều lời gọi GET và mong snapshot nhất quán | Có thể có cập nhật xen giữa | Gộp nhiều `GET` cùng key vào một `BITFIELD_RO` |
| Nghĩ đọc replica luôn mới nhất | Có thể đọc phiên bản trạng thái cũ | Chọn nguồn đọc theo consistency cần thiết |
| Dựa vào BITFIELD_RO như một cơ chế bảo mật dữ liệu | Dữ liệu vẫn là byte có thể đọc bởi quyền phù hợp | Dùng ACL, xác thực/ủy quyền và mã hóa khi cần |
| Đổi layout không nâng version | Client cũ đọc số hợp lệ nhưng sai nghĩa | Có hợp đồng version/schema và quy trình migration |

## 15. Bài thực hành Redis CLI

Chạy trên Redis phục vụ học tập, dùng prefix `demo:bitfield:lab:`. Các lệnh `BITFIELD ... SET` chỉ có tác dụng **chuẩn bị dữ liệu thử**; hoạt động truy vấn được yêu cầu trong bài dùng `BITFIELD_RO`.

### Bài 1. Đọc hai byte và một trường 16 bit

```redis
DEL demo:bitfield:lab:header
BITFIELD demo:bitfield:lab:header SET u8 0 18 SET u8 8 52
BITFIELD_RO demo:bitfield:lab:header GET u8 0 GET u8 #1 GET u16 0
STRLEN demo:bitfield:lab:header
```

**Kỳ vọng:** mảng kết quả `[18, 52, 4660]`; `STRLEN = 2`.

### Bài 2. Offset không căn theo byte

```redis
BITFIELD_RO demo:bitfield:lab:header GET u4 0 GET u4 4 GET u12 4
```

**Kỳ vọng:** `[1, 2, 564]`. Giải thích vì sao `GET u12 4` được phép đọc xuyên hai byte.

### Bài 3. Signed và unsigned

```redis
DEL demo:bitfield:lab:signed
BITFIELD demo:bitfield:lab:signed SET i8 0 -2
BITFIELD_RO demo:bitfield:lab:signed GET i8 0 GET u8 0 GET u4 0 GET u4 4
```

**Kỳ vọng:** `[-2, 254, 15, 14]`. Giải thích vì sao một dãy bit có thể cho hai số khác nhau.

### Bài 4. Đọc key chưa tồn tại

```redis
DEL demo:bitfield:lab:missing
BITFIELD_RO demo:bitfield:lab:missing GET u8 0 GET u8 #10
EXISTS demo:bitfield:lab:missing
```

**Kỳ vọng:** hai giá trị 0; key **không được tạo**; `EXISTS = 0`.

### Bài 5. Đọc vượt kích thước

```redis
DEL demo:bitfield:lab:short
BITFIELD demo:bitfield:lab:short SET u8 0 18
BITFIELD_RO demo:bitfield:lab:short GET u8 8 GET u16 0
STRLEN demo:bitfield:lab:short
```

**Kỳ vọng:** kết quả `[0, 4608]`, `STRLEN = 1`. Không có byte mới nào được tạo bởi `BITFIELD_RO`.

### Bài 6. So sánh trường bit và bit đơn

```redis
DEL demo:bitfield:lab:device
BITFIELD demo:bitfield:lab:device SET u3 0 5 SET u5 3 17 SET u8 #1 200
BITFIELD_RO demo:bitfield:lab:device GET u3 0 GET u5 3 GET u8 #1
GETBIT demo:bitfield:lab:device 0
GETBIT demo:bitfield:lab:device 15
```

**Kỳ vọng:** kết quả ba trường là `[5, 17, 200]`; bit 0 là `1`, bit 15 là `0`.

### Bài 7. TTL và quyền chỉ đọc

```redis
DEL demo:bitfield:lab:ttl
BITFIELD demo:bitfield:lab:ttl SET u8 0 42
EXPIRE demo:bitfield:lab:ttl 120
TTL demo:bitfield:lab:ttl
BITFIELD_RO demo:bitfield:lab:ttl GET u8 0
TTL demo:bitfield:lab:ttl
```

**Kỳ vọng:** `BITFIELD_RO` trả 42 và không đặt lại TTL thành 120. Thời gian còn lại có thể nhỏ hơn giữa hai lần kiểm tra do đồng hồ tiếp tục chạy.

Để kiểm tra quyền, có thể cấu hình một user Redis trong môi trường demo được cấp quyền chỉ đọc và quyền gọi `BITFIELD_RO` trên đúng prefix thử nghiệm; thao tác này liên quan Redis ACL nên cần người quản trị thực hiện theo chính sách hệ thống, **không** thử thay đổi quyền trên Redis production chỉ để chạy bài.

## 16. Tình huống thiết kế: đọc trạng thái hàng loạt thiết bị

Một dịch vụ `shop` theo dõi trạng thái từng thiết bị đầu cuối. Mỗi key:

```text
prod:shop:devices:<deviceId>:state:v1
```

chứa ba trường như layout ở mục 6: `protocolVersion` (`u3`), `statusCode` (`u5`) và `qualityIndex` (`u8`). API hiển thị không được phép thay đổi dữ liệu.

**Lựa chọn truy vấn:**

```redis
BITFIELD_RO prod:shop:devices:dev-42:state:v1 GET u3 0 GET u5 3 GET u8 8
```

Với mỗi thiết bị, chỉ cần một lệnh đọc để lấy ba trường. Tầng Java ánh xạ ba kết quả vào DTO có tên; sau đó áp dụng luật kiểm tra giá trị và quyền truy cập theo tenant.

**Những quyết định cần làm rõ:**

1. Nếu key chưa có, giá trị `[0, 0, 0]` có phải trạng thái khởi tạo hợp lệ hay phải được xem là dữ liệu thiếu?
2. Khi writer nâng layout lên v2, client v1 sẽ chọn key và giải mã thế nào? Có cần giai đoạn tương thích không?
3. API đọc từ primary hay replica? Độ trễ cập nhật trạng thái cho phép là bao nhiêu?
4. Nếu ba trường phải thay đổi đồng thời, writer đã gộp thao tác ghi nguyên tử chưa?
5. Nếu có hàng triệu thiết bị, một key cho mỗi thiết bị hay nhóm các thiết bị vào một String là phù hợp hơn về memory, hot key và khả năng truy cập?
6. Nếu `statusCode` là mã cần tra cứu, làm thế nào để ứng dụng từ chối mã không được công bố trong schema thay vì hiển thị nhầm?

Trong hệ thống thật, Redis có thể làm cache hoặc nơi lưu trạng thái tạm thời; yêu cầu lưu bền, replication, failover và chính sách eviction phải được xem xét riêng. `BITFIELD_RO` chỉ bảo đảm **cách đọc trường bit** trên một key, không bảo đảm toàn bộ trạng thái ứng dụng luôn còn tồn tại.

## 17. Checklist trước khi triển khai

1. **Có đúng Redis String không?** Bitfield nằm trong `string`; key Hash/Set/List sẽ gây `WRONGTYPE`.
2. **Đã xác định layout?** Ghi rõ tên trường, signedness, width, offset và schema version.
3. **Đã phân biệt byte với bit?** Offset thông thường tính bằng bit; `#index` nhân theo độ rộng encoding.
4. **Có dùng GET duy nhất?** `BITFIELD_RO` chỉ hỗ trợ `GET`, không hỗ trợ `SET`/`INCRBY`/`OVERFLOW`.
5. **Width có hợp lệ?** `u1`..`u63`, `i1`..`i64`; không dùng `u64`.
6. **Cần một snapshot cùng key?** Gộp các `GET` liên quan vào một lời gọi `BITFIELD_RO`.
7. **Đã xử lý key thiếu?** Truy vấn có thể trả 0 mà không tạo key; kiểm soát trạng thái “chưa khởi tạo”.
8. **Đã xử lý dữ liệu ký hiệu âm?** Kiểm tra uN/iN có đúng với cách writer mã hóa không.
9. **Có quyền đọc phù hợp?** Kiểm tra Redis ACL, namespace và quyền ứng dụng, không dựa vào tên lệnh như biện pháp bảo mật duy nhất.
10. **Replica có đủ mới?** Đọc chỉ đọc có thể vẫn trả bản sao cũ nếu replication chưa theo kịp.
11. **Đã kiểm thử Java client?** Xác minh hỗ trợ lệnh, loại phản hồi và kiểu số với phiên bản Jedis/Lettuce/Spring Data Redis thực tế.
12. **Đã theo dõi vận hành?** Đo hot key, kích thước String, TTL, giới hạn offset và độ trễ truy vấn.

**Kết luận:** `BITFIELD_RO` là công cụ đọc các **trường số nguyên đóng gói theo bit** từ Redis String bằng một lệnh không ghi. Muốn đọc đúng, phải thống nhất encoding, offset, thứ tự bit và version schema; muốn vận hành đúng, còn phải xử lý trạng thái key thiếu, dữ liệu đồng thời, quyền đọc và độ trễ replica. Khi được dùng với layout rõ ràng, lệnh này giúp các ứng dụng Java truy vấn bitmap/bitfield gọn và hiệu quả mà không mở rộng quyền sửa dữ liệu.
