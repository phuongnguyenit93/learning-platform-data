# BITFIELD, độ rộng trường và số có dấu trong Redis

## 1. BITFIELD giải quyết bài toán gì?

Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams và các thao tác bit. Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, các cấu trúc này được dùng để thiết kế cache, bộ đếm, dữ liệu trạng thái, hệ thống có TTL, persistence, replication, clustering và ứng dụng Java.

Một Redis String không chỉ chứa văn bản: nó là **dãy byte**. Nếu một ứng dụng cần lưu nhiều số nhỏ, chẳng hạn trạng thái 0–3, số lần thử tối đa 15 hoặc chỉ số cảm biến 0–255, mỗi giá trị có thể được đặt trong một **trường gồm một số bit cố định** của cùng String. Lệnh `BITFIELD` cho phép **đọc, ghi, tăng/giảm** các trường như vậy mà không phải lấy toàn bộ String về Java rồi sửa thủ công.

Ví dụ một key chứa hai bộ đếm không dấu, mỗi bộ đếm rộng 8 bit:

```text
Redis key: device:42:metrics          TYPE = string

                  Byte 0           Byte 1
             +----------------+----------------+
Bit offset   | 0 .......... 7 | 8 ......... 15 |
             +----------------+----------------+
Trường       | attempts (u8)  | failures (u8)  |
Giá trị      |       12       |        3       |

Các phép:
  GET u8 #0             -> 12
  GET u8 #1             -> 3
  INCRBY u8 #1 1        -> 4
```

Nhờ vậy, nhiều trường nhỏ nằm trong cùng một String và có thể được thay đổi qua một Redis command. Nhưng việc tiết kiệm dung lượng byte không đồng nghĩa toàn hệ thống luôn tiết kiệm hơn: phải tính cả **overhead key**, tính phức tạp của schema, giới hạn miền giá trị và chi phí cập nhật đồng thời.

### Mục tiêu bài học

Sau khi học, bạn có thể:

1. Giải thích cú pháp `BITFIELD` và các thao tác `GET`, `SET`, `INCRBY`.
2. Phân biệt encoding `uN` (unsigned) với `iN` (signed), tính miền giá trị theo độ rộng bit.
3. Hiểu **bit offset** bắt đầu từ 0 và cú pháp `#index` theo kích thước trường.
4. Giải mã số âm bằng **bù hai** (*two's complement*) và phân biệt một dãy bit khi đọc theo kiểu có dấu/không dấu.
5. Dự đoán chính xác chế độ tràn `WRAP`, `SAT`, `FAIL`, cả giá trị trả về và trạng thái sau lệnh.
6. Dùng `BITFIELD_RO`, xử lý key thiếu, trường chồng lấp, memory allocation, atomicity và Redis Cluster.
7. Thiết kế schema packed fields và tích hợp an toàn với Java.

## 2. BITFIELD thao tác trên Redis String, không phải một kiểu dữ liệu riêng

Redis lưu dữ liệu `BITFIELD` bằng **Redis String nhị phân**. Nó không tạo kiểu `bitfield` riêng:

```redis
BITFIELD lab:bf:device SET u8 #0 12 SET u8 #1 3
TYPE lab:bf:device
STRLEN lab:bf:device
```

Nếu key chưa tồn tại, hai thao tác ghi ở trên tạo một String dài **2 byte**. Khi đọc `TYPE`, kết quả là `string`; `STRLEN` trả `2`, không phải số lượng field. Redis không lưu tên `attempts` hoặc `failures`, cũng không ghi metadata rằng byte 0 là u8: **ứng dụng chịu trách nhiệm lưu schema và giải thích các bit**.

Các lệnh bit liên quan:

| Lệnh | Phạm vi thao tác | Khi nào dùng |
|---|---|---|
| `GETBIT key offset` | Đọc **một bit** | Cờ đúng/sai, trạng thái bật/tắt |
| `SETBIT key offset value` | Đặt **một bit** | Bitmap presence/flags |
| `BITCOUNT key` | Đếm bit bằng 1 | Đếm số cờ đang bật trong một String |
| `BITFIELD key ...` | Đọc/ghi/tăng các **trường nhiều bit** | Bộ đếm nhỏ, trường trạng thái, dữ liệu compact |
| `BITFIELD_RO key GET ...` | Chỉ đọc trường nhiều bit | Đọc từ ứng dụng/replica theo giao diện read-only |

`BITFIELD` không phải công cụ nén tự động cho JSON, không tự hiểu số nguyên từ chuỗi text `"123"` và không có hệ thống field name như Hash. Nó nhìn toàn bộ String như một vùng bit theo offset được chỉ định.

## 3. Cú pháp và các thao tác con của BITFIELD

Cú pháp tổng quát:

```text
BITFIELD key
  [GET encoding offset]
  [[OVERFLOW WRAP|SAT|FAIL]
     <SET encoding offset value | INCRBY encoding offset increment> ...]
  ...
```

Trong cùng một lệnh có thể kết hợp nhiều thao tác con:

```redis
BITFIELD lab:bf:counter
  SET u8 #0 10
  SET i8 #1 -2
  GET u8 #0
  GET i8 #1
  INCRBY u8 #0 5
```

Ở đây mỗi dòng là phần của **một Redis command**; nếu chạy trong `redis-cli`, đặt đầy đủ trên một dòng, hoặc dùng chế độ nhập lệnh phù hợp:

```bash
redis-cli DEL lab:bf:counter
redis-cli BITFIELD lab:bf:counter SET u8 '#0' 10 SET i8 '#1' -2 GET u8 '#0' GET i8 '#1' INCRBY u8 '#0' 5
```

Kết quả logic trả về là một mảng:

```text
[0, 0, 10, -2, 15]
```

Ý nghĩa theo thứ tự:

1. `SET u8 #0 10` trả **giá trị cũ** của trường, ban đầu là 0.
2. `SET i8 #1 -2` trả giá trị cũ của trường thứ hai, ban đầu là 0.
3. `GET u8 #0` đọc lại 10.
4. `GET i8 #1` đọc lại -2.
5. `INCRBY u8 #0 5` trả **giá trị mới** là 15.

### 3.1. GET

```text
GET encoding offset
```

Đọc một trường có độ rộng và kiểu số được chỉ định, **không sửa dữ liệu**. Giá trị trả về là số nguyên trong phần tử tương ứng của mảng kết quả.

### 3.2. SET

```text
SET encoding offset value
```

Ghi value vào trường có độ rộng bit đã chỉ định, **trả lại giá trị cũ của trường** theo encoding đang sử dụng. Nếu key chưa có, Redis có thể tạo String mới với những bit chưa ghi được điền 0.

### 3.3. INCRBY

```text
INCRBY encoding offset increment
```

Đọc số hiện tại, cộng một số nguyên và ghi lại **trong cùng thao tác**, sau đó **trả giá trị mới**. Có thể truyền increment âm để giảm. Trường có độ rộng nhỏ sẽ nhanh chóng chạm giới hạn, vì vậy phải chọn và hiểu chế độ overflow.

### 3.4. Các thao tác chạy theo thứ tự được viết

Toàn bộ các thao tác con của một `BITFIELD` được Redis xử lý **tuần tự theo thứ tự xuất hiện**, và các thao tác ở cùng một command không bị command khác chen vào giữa.

```redis
BITFIELD lab:bf:order SET u8 #0 10 GET u8 #0 INCRBY u8 #0 2 GET u8 #0
```

Giả sử key ban đầu không có, mảng kết quả là `[0, 10, 12, 12]`. Nếu đảo thứ tự `GET` với `SET`, phần tử trả về của `GET` sẽ thay đổi. Đừng chỉ đếm số thao tác, phải đối chiếu từng phần tử kết quả với đúng thao tác con.

Redis document mô tả chi phí của từng thao tác con như các phép xử lý có độ phức tạp **O(1)** trong trường hợp thông thường. Tuy nhiên, chi phí tạo một String rất lớn khi ghi ở offset xa, hoặc chi phí truyền nhiều kết quả, vẫn phải được tính riêng.

## 4. Độ rộng trường: uN và iN

Encoding cho biết **cần đọc bao nhiêu bit** và **diễn giải các bit đó thành số nguyên như thế nào**:

- `uN`: *unsigned*, số nguyên **không dấu**, gồm `N` bit.
- `iN`: *signed*, số nguyên **có dấu**, gồm `N` bit, dùng **bù hai**.

Đối với các thao tác thông dụng, có thể dùng unsigned `u1` đến `u63` và signed `i1` đến `i64`. Một số trường hợp unsigned 64-bit có giới hạn lệnh/giá trị trả về, do đó **không giả định `u64` hoạt động giống `u8`** trong mọi thao tác. Khi cần số nguyên không âm lớn hơn giá trị có thể biểu diễn qua Redis Integer reply, nên chọn thiết kế khác hoặc kiểm tra hỗ trợ chính xác của bản phát hành.

### 4.1. Miền giá trị biểu diễn

Với độ rộng `N`:

\[
\text{uN}: 0 \le x \le 2^N-1
\]

\[
\text{iN}: -2^{N-1} \le x \le 2^{N-1}-1
\]

| Encoding | Số bit | Giá trị nhỏ nhất | Giá trị lớn nhất | Ví dụ phù hợp |
|---|---:|---:|---:|---|
| `u1` | 1 | 0 | 1 | Cờ boolean |
| `i1` | 1 | -1 | 0 | Hiếm dùng; bit 1 được hiểu là -1 |
| `u4` | 4 | 0 | 15 | Trạng thái hoặc bộ đếm 0–15 |
| `i4` | 4 | -8 | 7 | Độ lệch nhỏ có âm |
| `u8` | 8 | 0 | 255 | Bộ đếm 0–255, byte nguyên |
| `i8` | 8 | -128 | 127 | Giá trị signed byte |
| `u16` | 16 | 0 | 65.535 | Số không dấu vừa |
| `i16` | 16 | -32.768 | 32.767 | Số có dấu vừa |
| `u63` | 63 | 0 | 9.223.372.036.854.775.807 | Trường không dấu lớn trong miền signed 64-bit |
| `i64` | 64 | -9.223.372.036.854.775.808 | 9.223.372.036.854.775.807 | Số nguyên signed 64-bit |

**Không lưu giá trị số theo byte trùng độ rộng máy tính là bắt buộc.** Với BITFIELD có thể chọn `u3`, `i5`, `u12`, `i13`… để vừa đủ nhu cầu. Nhưng độ rộng càng nhỏ, biên overflow càng gần và việc sửa schema sau này càng phức tạp.

### 4.2. Công thức chọn độ rộng

Nếu trạng thái có 6 mã số khác nhau từ 0 đến 5, cần:

\[
\left\lceil\log_2(6)\right\rceil = 3 \text{ bit}
\]

Nghĩa là `u3` có thể biểu diễn 0–7 và còn hai mã dự phòng. Nếu một bộ đếm dự kiến tối đa 1.000, `u10` chỉ đạt tối đa 1.023. Nếu yêu cầu tăng tối đa 10.000 trong tương lai, nên chọn độ rộng lớn hơn hoặc có cơ chế nâng schema ngay từ đầu.

Với dữ liệu có âm, ví dụ từ -20 đến 20, `i5` chỉ đạt -16 đến 15 nên không đủ; `i6` đạt -32 đến 31 và phù hợp.

## 5. Số có dấu và biểu diễn bù hai

Đối với signed encoding, Redis diễn giải các bit bằng **two's complement**:

- Bit có trọng số lớn nhất trong trường là **bit dấu**.
- Nếu bit dấu = 0, giá trị thuộc nửa không âm của miền.
- Nếu bit dấu = 1, trường được hiểu là số âm theo bù hai.

Ví dụ với **4 bit**:

| Dãy bit | Đọc là `u4` | Đọc là `i4` |
|---|---:|---:|
| `0000` | 0 | 0 |
| `0001` | 1 | 1 |
| `0111` | 7 | 7 |
| `1000` | 8 | -8 |
| `1010` | 10 | -6 |
| `1101` | 13 | -3 |
| `1111` | 15 | -1 |

Cùng bốn bit `1101` có thể được đọc là 13 (unsigned) hoặc -3 (signed). **Dữ liệu byte không đổi**, chỉ cách diễn giải thay đổi.

### 5.1. Ví dụ cụ thể với hai cách đọc

```bash
redis-cli DEL lab:bf:signed
redis-cli BITFIELD lab:bf:signed SET i4 0 -3
redis-cli BITFIELD_RO lab:bf:signed GET i4 0 GET u4 0 GET u8 0
```

Đầu tiên Redis ghi `-3` vào 4 bit đầu dưới dạng `1101`. Vì String phải có số byte nguyên và phần còn lại điền 0, byte đầu là `11010000` (hex `D0`).

| Đọc | Kết quả | Giải thích |
|---|---:|---|
| `GET i4 0` | -3 | Dãy `1101` là signed 4-bit |
| `GET u4 0` | 13 | Dãy `1101` là unsigned 4-bit |
| `GET u8 0` | 208 | Toàn byte `11010000` = hex D0 |

Nếu thay encoding bằng `u4` mà **không ghi lại**, Redis không tự chuyển đổi nội dung: chỉ trả cách diễn giải khác của cùng những bit.

### 5.2. Vì sao i1 không phù hợp làm boolean?

```redis
SETBIT lab:bf:flag 0 1
BITFIELD_RO lab:bf:flag GET u1 0 GET i1 0
```

`u1` trả `1` nhưng `i1` trả `-1`. Với signed 1-bit, miền chỉ có -1 và 0, **không có giá trị +1**. Vì vậy nên dùng `u1` hoặc lệnh `GETBIT`/`SETBIT` cho các cờ nhị phân.

### 5.3. Công thức giải mã bù hai

Với mẫu bit có giá trị unsigned là `r` và trường rộng `N`:

\[
\operatorname{signed}(r,N)=
\begin{cases}
r, & r < 2^{N-1}\\
r-2^N, & r \ge 2^{N-1}
\end{cases}
\]

Ví dụ `r = 13`, `N = 4`, vì `13 ≥ 8` nên `signed = 13 - 16 = -3`.

Điều này cũng giải thích hiện tượng một byte `FF` có thể là `255` nếu đọc `u8` hoặc `-1` nếu đọc `i8`. Trong Java, `byte` mặc định có dấu; đọc dưới dạng không dấu có thể dùng `value & 0xff`.

## 6. Offset: vị trí bit khác vị trí byte

`BITFIELD` đánh địa chỉ theo **bit**, bắt đầu từ **0**:

```text
             Byte 0                         Byte 1
bit offset:  0  1  2  3  4  5  6  7        8  9 10 11 12 13 14 15
             |-- trường A u4 --|          |-- trường C u8 -----|
                         |-- trường B u4 --|
```

Bit offset `0` là bit trọng số lớn nhất (**MSB**) trong byte đầu tiên. Offset `7` là bit trọng số nhỏ nhất của byte đầu. Trường nhiều bit được đọc theo thứ tự bit từ trái sang phải của dòng dữ liệu.

Trong cú pháp `GET u8 8`, số `8` là **offset bit**, tức byte thứ hai; nó không phải “byte số 8”.

### 6.1. Offset tường minh

```redis
BITFIELD lab:bf:packed SET u4 0 10 SET u4 4 5
BITFIELD_RO lab:bf:packed GET u4 0 GET u4 4 GET u8 0
```

Hai trường không chồng lấp:

```text
u4 offset 0: 1010   (10)
u4 offset 4: 0101   (5)
byte gộp:    10100101 = 165 (0xA5)
```

Kết quả `GET` theo thứ tự là `[10, 5, 165]`. Ví dụ cho thấy ghép hai số `u4` thành một byte.

### 6.2. Cú pháp #index

`#index` cho phép chỉ định **chỉ số trường cùng độ rộng** thay vì số bit:

\[
\text{bitOffset} = \text{index} \times N
\]

Trong đó `N` là độ rộng của encoding hiện tại.

| Biểu thức | Bit offset thực | Ý nghĩa |
|---|---:|---|
| `u8 #0` | 0 | Trường 8 bit đầu tiên |
| `u8 #1` | 8 | Trường 8 bit thứ hai |
| `i16 #2` | 32 | Trường 16 bit thứ ba |
| `u4 #3` | 12 | Trường 4 bit thứ tư |
| `u3 #2` | 6 | Trường 3 bit thứ ba |

Ví dụ:

```redis
BITFIELD lab:bf:three SET u8 #0 5 SET u8 #1 9 SET u8 #2 12
BITFIELD_RO lab:bf:three GET u8 #0 GET u8 #1 GET u8 #2
```

Kết quả đọc là `[5, 9, 12]`.

**Cảnh báo:** `#index` nhân với **độ rộng của encoding được dùng trong chính thao tác ấy**. Vì thế `GET u8 #1` đọc từ bit 8, còn `GET u16 #1` đọc từ bit 16. Cùng “#1” không phải cùng vị trí nếu độ rộng khác nhau.

### 6.3. Trường có thể vượt ranh giới byte

Ví dụ một trường `u5` bắt đầu tại bit offset 6 sử dụng các bit 6–10, gồm hai bit cuối byte đầu và ba bit đầu byte sau. Redis vẫn đọc/ghi được vì BITFIELD làm việc trên dãy bit, không giới hạn trường phải khớp byte.

Thiết kế này có thể tiết kiệm bộ nhớ nhưng làm việc debug bằng `GET` hoặc hex dump khó hơn. Nên có **sơ đồ layout**, mã hóa phiên bản schema và kiểm thử encode/decode bằng cùng bộ dữ liệu chuẩn.

## 7. Trường chồng lấp: ghi một field có thể sửa field khác

Redis **không bảo vệ** các field do ứng dụng tự định nghĩa. Nếu hai thao tác dùng các phạm vi bit chồng lấp, một lần ghi sẽ thay đổi phần giao nhau.

Ví dụ:

```bash
redis-cli DEL lab:bf:overlap
redis-cli BITFIELD lab:bf:overlap SET u8 0 0 SET u4 4 15 GET u8 0
```

Ban đầu byte là `00000000`. `SET u4 4 15` ghi `1111` vào **nửa thấp của byte**, nên `GET u8 0` trả `15`. Việc ghi trường 4 bit đã thay đổi kết quả của trường 8 bit vì chúng chồng lấp.

Một layout an toàn nên có bảng:

| Field | Encoding | Offset | Các bit được dùng | Quy tắc |
|---|---|---:|---|---|
| `state` | `u3` | 0 | 0–2 | 0–5 dùng, 6–7 dự phòng |
| `attempts` | `u5` | 3 | 3–7 | Không vượt 31 |
| `temperatureDelta` | `i8` | 8 | 8–15 | -128 đến 127 |
| `flags` | `u8` | 16 | 16–23 | Mỗi bit có ý nghĩa riêng |

Các khoảng trên không giao nhau. Tổng layout rộng 24 bit = **3 byte**. Ở môi trường production, nên có schema version riêng vì đổi một field từ `u5` thành `u6` sẽ làm lệch các field phía sau nếu không có cơ chế chuyển đổi.

## 8. OVERFLOW: WRAP, SAT và FAIL

Độ rộng cố định luôn có giới hạn. Redis cung cấp ba cách xử lý khi `SET` hoặc `INCRBY` tạo giá trị nằm ngoài miền của encoding:

| Chế độ | Ý nghĩa | Ví dụ trường `i4` đang là 7, tăng 1 |
|---|---|---|
| `WRAP` | Quay vòng trong miền biểu diễn (modulo theo số bit) | 7 → **-8** |
| `SAT` | Bão hòa ở biên gần nhất | 7 → **7** |
| `FAIL` | Không thực hiện thao tác bị overflow | Trả **null** cho thao tác ấy, giá trị vẫn **7** |

**Mặc định là `WRAP`** nếu không chỉ định. `OVERFLOW` có hiệu lực cho các thao tác `SET`/`INCRBY` tiếp theo **trong cùng một lệnh BITFIELD**, cho đến khi có `OVERFLOW` khác; đây **không phải** cấu hình được lưu vào key. `GET` chỉ đọc dữ liệu nên không bị thay đổi bởi chính sách overflow.

### 8.1. WRAP: quay vòng, không phải lỗi

```bash
redis-cli DEL lab:bf:wrap
redis-cli BITFIELD lab:bf:wrap SET i4 '#0' 7
redis-cli BITFIELD lab:bf:wrap OVERFLOW WRAP INCRBY i4 '#0' 1 GET i4 '#0'
```

Kết quả lệnh cuối là `[-8, -8]`: `INCRBY` trả giá trị **mới** -8 và `GET` cũng đọc -8. Điều này tương ứng mẫu bit `0111` (7) cộng 1 thành `1000`, mà signed 4-bit diễn giải thành -8.

Ví dụ với unsigned:

```redis
BITFIELD lab:bf:unsigned SET u4 #0 15
BITFIELD lab:bf:unsigned OVERFLOW WRAP INCRBY u4 #0 1 GET u4 #0
```

Kết quả lệnh thứ hai là `[0, 0]`, vì `u4` chỉ có các giá trị 0–15 và 15 + 1 quay vòng về 0.

**Không dùng WRAP** cho bộ đếm lỗi/tồn kho nếu việc quay vòng sẽ khiến ứng dụng hiểu sai. Ví dụ `u8` từ 255 quay về 0 có thể biến tình huống “đã quá giới hạn” thành “chưa có lần thử nào”.

### 8.2. SAT: giữ trong biên an toàn

```bash
redis-cli BITFIELD lab:bf:sat SET i4 '#0' 7
redis-cli BITFIELD lab:bf:sat OVERFLOW SAT INCRBY i4 '#0' 1 GET i4 '#0'
```

Kết quả sau tăng là `[7, 7]`, vì 7 là giá trị lớn nhất của `i4`. Tương tự, khi `i4` đang là -8 mà tiếp tục trừ, SAT giữ lại -8.

SAT thường phù hợp cho một số **chỉ số xấp xỉ, trạng thái đã đầy, bộ đếm cảnh báo** khi nghiệp vụ cho phép bão hòa. Nhưng nó cũng có thể che khuất số lần vượt giới hạn: một biến đang ở 255 và bị tăng thêm 100 lần vẫn trả 255, nên không dùng SAT khi cần biết tổng thực tế.

### 8.3. FAIL: không ghi trường bị tràn

```bash
redis-cli BITFIELD lab:bf:fail SET i4 '#0' 7
redis-cli BITFIELD lab:bf:fail OVERFLOW FAIL INCRBY i4 '#0' 1 GET i4 '#0'
```

Kết quả logic là `[null, 7]`: thao tác tăng không diễn ra, còn `GET` đọc lại 7. **Null ở đây không có nghĩa key không tồn tại**; nó biểu thị một phép tính **không thực hiện được theo chế độ FAIL**.

Nếu ứng dụng Java nhận mảng kết quả có null, phải đối chiếu **vị trí phần tử** với thao tác con. Không tự thay null bằng 0 hoặc retry vô hạn vì giá trị vẫn có thể ở giới hạn trên.

### 8.4. SET cũng chịu overflow policy

Chế độ tràn **không chỉ áp dụng cho INCRBY**:

```redis
BITFIELD lab:bf:set-overflow OVERFLOW SAT SET i4 #0 10 GET i4 #0
```

Giả sử key chưa tồn tại, `SET i4 ... 10` theo SAT lưu 7, và kết quả logic là `[0, 7]`.

```redis
BITFIELD lab:bf:set-overflow OVERFLOW FAIL SET i4 #0 10 GET i4 #0
```

Kết quả logic là `[null, 7]`: lần `SET` thứ hai bị từ chối vì 10 không biểu diễn được trong `i4`, nhưng dữ liệu 7 trước đó vẫn giữ nguyên.

### 8.5. FAIL không rollback mọi thao tác trong cùng BITFIELD

Xem một lệnh có ba thao tác:

```redis
BITFIELD lab:bf:partial OVERFLOW FAIL SET i4 #0 100 SET u4 #1 3 GET u4 #1
```

Nếu key ban đầu chưa có, `SET i4 #0 100` thất bại theo FAIL; Redis vẫn **tiếp tục** `SET u4 #1 3` và `GET u4 #1`. Phản hồi logic là `[null, 0, 3]`.

Vì vậy:

- **Một lệnh BITFIELD được xử lý nguyên tử đối với các command khác**, nhưng không nhất thiết mang ngữ nghĩa “tất cả thành công hoặc tất cả thất bại”.
- Overflow FAIL chỉ từ chối **thao tác con** bị tràn; các thao tác con khác vẫn có thể cập nhật dữ liệu.
- Nếu nghiệp vụ yêu cầu **all-or-nothing** theo quy tắc nhiều field, cần xác thực trước trong một Lua script/Redis Function hoặc chọn cấu trúc khác phù hợp. Redis script cũng không tự rollback write khi lỗi runtime; phải thiết kế logic để không phát sinh lỗi sau khi đã ghi.

## 9. Key thiếu, GET mặc định 0 và các lỗi dữ liệu

Đối với thao tác đọc bit hoặc bitfield, phần dữ liệu **chưa tồn tại** được xem như những bit 0. Vì vậy:

```bash
redis-cli DEL lab:bf:missing
redis-cli BITFIELD_RO lab:bf:missing GET u8 '#0' GET i4 '#1'
redis-cli EXISTS lab:bf:missing
```

Kết quả logic của `BITFIELD_RO` là `[0, 0]` và `EXISTS` vẫn là `0`. Lệnh đọc **không tạo key**. Do đó, đọc ra 0 **không chứng minh** đã có field hoặc key được khởi tạo.

So sánh với Hash:

- `HGET hash field` có thể trả null nếu field hoặc Hash chưa có.
- `BITFIELD_RO key GET ...` đọc vùng bit không tồn tại như số 0. BITFIELD không giữ metadata cho biết field đã từng được viết hay chưa.

Nếu nghiệp vụ phải phân biệt “giá trị bằng 0” với “chưa được khởi tạo”, cần thêm **presence bit**, metadata riêng (Hash/Set), schema version hoặc nguồn dữ liệu khác. Presence bit cũng phải được cập nhật nhất quán với giá trị field.

### 9.1. Một String văn bản vẫn có thể bị BITFIELD đọc như dữ liệu bit

```redis
SET lab:bf:text "A"
BITFIELD_RO lab:bf:text GET u8 #0
```

Kết quả là `65` vì byte UTF-8 của ký tự `A` là hex `41`. Redis không kiểm tra đây là “chuỗi văn bản” hay “packed counters”; cả hai đều là kiểu String. Nếu gọi `BITFIELD ... SET ...` trên key ấy, bạn có thể **làm hỏng nội dung văn bản** mà không gặp `WRONGTYPE`.

Do đó phải dùng namespace và contract riêng, ví dụ `bf:device:42:metrics:v1`. Không cho cùng một key lúc thì lưu JSON/text, lúc thì ghi bitfields.

### 9.2. Key có kiểu không phải String

Nếu key đang là Hash, List, Set hay Sorted Set, `BITFIELD`/`BITFIELD_RO` không thể hiểu nó như String và sẽ trả lỗi kiểu dữ liệu, thường là `WRONGTYPE`. Ứng dụng Java cần xử lý đây là **lỗi schema hoặc lệnh**, không phải giá trị 0.

### 9.3. Truy cập ở offset xa: GET rẻ hơn SET về bộ nhớ

Redis String là dãy byte **liên tục**. Khi ghi một trường ở bit offset rất lớn, Redis phải mở rộng String đủ chứa bit cao nhất được viết và **điền 0** vào khoảng trước đó.

Ví dụ, trong môi trường lab có bộ nhớ phù hợp:

```bash
redis-cli DEL lab:bf:sparse
redis-cli BITFIELD_RO lab:bf:sparse GET u8 8000000
redis-cli EXISTS lab:bf:sparse
redis-cli BITFIELD lab:bf:sparse SET u8 8000000 1
redis-cli STRLEN lab:bf:sparse
```

Offset `8.000.000 bit` = `1.000.000 byte` từ đầu. Ghi một trường 8 bit ở đó làm String dài **1.000.001 byte**, dù chỉ có một trường được gán 1. Trước lệnh ghi, GET trả 0 và không tạo key.

**Nguy cơ:** nếu bit offset được tính trực tiếp từ user ID rất lớn hoặc số nhận từ API chưa kiểm tra, một thao tác nhỏ có thể cấp phát nhiều MB/GB và tạo big key/hot key. Luôn kiểm tra offset, số field, độ rộng, kích thước byte dự kiến và quota trước khi ghi.

Redis có giới hạn kích thước String theo phiên bản và cấu hình; không thiết kế theo giả định “có thể đặt bit tại offset bất kỳ” mà không gặp giới hạn tài nguyên.

## 10. BITFIELD_RO: đọc nhiều trường an toàn

`BITFIELD_RO` là biến thể **read-only** của BITFIELD, dành cho thao tác `GET`:

```text
BITFIELD_RO key GET encoding offset [GET encoding offset ...]
```

Ví dụ:

```redis
BITFIELD_RO lab:bf:device GET u8 #0 GET u8 #1 GET i8 #2
```

Ưu điểm:

- Nêu rõ ý định **chỉ đọc**, tránh vô tình chèn `SET` hoặc `INCRBY`.
- Cho phép đọc nhiều field qua **một command**, nên các kết quả tương ứng với cùng trạng thái key tại thời điểm lệnh được thực thi.
- Phù hợp khi cần sử dụng kết nối read-only/replica theo khả năng server và client.

`BITFIELD_RO` được hỗ trợ từ Redis 6.0; cần kiểm tra khả năng hỗ trợ nếu hệ thống chạy nhánh quá cũ hoặc managed service giới hạn lệnh. Nó **không** cho phép `SET`, `INCRBY` hay `OVERFLOW`.

Nếu dùng `BITFIELD key GET ...` cho thao tác chỉ đọc, server vẫn trả kết quả tương tự khi không ghi; tuy vậy dùng `BITFIELD_RO` giúp phân biệt đường đọc với đường ghi, đặc biệt trong kiến trúc phân quyền/replica.

## 11. Tính nguyên tử, concurrency và các giới hạn

### 11.1. Một BITFIELD command có nhiều thao tác là nguyên tử theo lịch thực thi

Giả sử hai worker Java muốn tăng hai bộ đếm trong cùng String:

```redis
BITFIELD bf:metrics:42 INCRBY u8 #0 1 INCRBY u8 #1 1
```

Redis thực hiện hai thao tác con theo thứ tự trong một command; client khác không thể chen một lệnh vào giữa hai thao tác ấy trên cùng primary. Vì vậy nếu cả hai giá trị có đủ miền biểu diễn và cùng overflow policy phù hợp, kết quả cập nhật theo thứ tự này được nhìn thấy nhất quán như một lệnh.

**Khác với** ứng dụng chạy:

```text
GET wholePackedString
decode field 0 và 1 trong Java
increment cả hai
SET wholePackedString
```

Hai instance có thể cùng đọc một giá trị cũ rồi ghi đè nhau (*lost update*). Dùng `BITFIELD INCRBY` cho thao tác tăng field tránh kiểu race này trên một server.

### 11.2. Trường chồng lấp làm đơn vị logic không còn độc lập

Nếu `fieldA` nằm ở bit 0–7, `fieldB` nằm ở bit 4–11, hai thao tác không có lỗi concurrency nhưng vẫn có thể **làm thay đổi giá trị đọc của nhau** do dùng chung bit. Đây là lỗi **thiết kế layout**, không phải lỗi Redis thực thi song song.

Với Packed String đang dùng bởi nhiều service, cần test tự động các khoảng bit không giao nhau và test đọc ngược qua cùng schema sau mỗi lần nâng cấp.

### 11.3. Overflow FAIL tạo kết quả từng phần

Đừng xem một BITFIELD có ba `INCRBY` là giao dịch “tăng được cả ba hoặc không tăng cái nào” nếu dùng `OVERFLOW FAIL`. Một thao tác overflow có thể trả null còn hai thao tác khác vẫn thay đổi, như phần 8.5.

Nếu domain yêu cầu ràng buộc đồng thời giữa nhiều field như “chỉ tăng attempts khi quota vẫn dưới max và phải tăng cả total”, cần script/transaction có logic kiểm tra đầy đủ và xử lý overflow nhất quán.

### 11.4. Redis Cluster và replication

Một String chỉ thuộc **một hash slot** và được xử lý bởi một primary. BITFIELD là thao tác trên **một key**, nên không gặp vấn đề CROSSSLOT ngay trong command. Nhưng nếu ứng dụng cần cập nhật nhiều packed String trên các primary khác nhau, không thể coi nhiều lệnh là một transaction nguyên tử xuyên cluster.

Tính nguyên tử lúc lệnh đang chạy **khác** với độ bền dữ liệu sau sự cố: AOF/RDB, replication và failover quyết định các thay đổi đã được lưu/nhân bản đến đâu. Với dữ liệu quan trọng, cần có nguồn dữ liệu chính, chính sách persistence và khả năng tái dựng phù hợp.

## 12. Chọn schema packed fields theo nhu cầu

Ví dụ mô hình một thiết bị có:

| Field | Ý nghĩa | Miền nghiệp vụ | Encoding | Offset |
|---|---|---|---|---|
| `state` | 0 = idle, 1 = active, 2 = error | 0–2 | `u2` | 0 |
| `flags` | Bốn cờ độc lập | 0–15 | `u4` | 2 |
| `attempts` | Số lần thử | 0–63 | `u6` | 6 |
| `temperatureDelta` | Chênh lệch nhiệt độ đã lượng tử hóa | -128 đến 127 | `i8` | 12 |
| `errorCode` | Mã lỗi | 0–4.095 | `u12` | 20 |

Tổng cộng `2 + 4 + 6 + 8 + 12 = 32 bit` = **4 byte** cho phần dữ liệu. Layout không cần căn chỉnh theo byte; các field không chồng lấp.

Để thực hành:

```bash
redis-cli DEL bf:device:42:v1
redis-cli BITFIELD bf:device:42:v1 SET u2 0 1 SET u4 2 5 SET u6 6 3 SET i8 12 -10 SET u12 20 1024
redis-cli BITFIELD_RO bf:device:42:v1 GET u2 0 GET u4 2 GET u6 6 GET i8 12 GET u12 20
redis-cli STRLEN bf:device:42:v1
```

Kết quả đọc lần lượt là `[1, 5, 3, -10, 1024]` và chiều dài String là **4 byte**.

### 12.1. Vì sao không phải lúc nào BITFIELD cũng tốt hơn Hash?

| Tiêu chí | BITFIELD trên String | Redis Hash / String counters |
|---|---|---|
| Dung lượng payload khi nhiều trường nhỏ | Có thể rất gọn theo bit | Có overhead field/key và biểu diễn giá trị |
| Trường có tên tự mô tả | Không, ứng dụng phải nhớ offset/schema | Có, field name của Hash rõ ràng |
| Tăng/giảm một số nhỏ | `BITFIELD INCRBY` và overflow policy | `HINCRBY` hoặc `INCRBY` với miền signed 64-bit |
| Thêm trường vào giữa schema | Khó, có thể phải chuyển layout | Tương đối dễ |
| Debug bằng redis-cli | Cần hiểu bit width, offset và signedness | `HGET`/`HGETALL` trực quan hơn |
| Cập nhật nhiều trường cùng key | Một command BITFIELD có nhiều suboperation | Lua, MULTI/EXEC hoặc lệnh phù hợp |
| TTL | Thông thường ở cấp key String | Hash/key có TTL cấp key; một số phiên bản còn hỗ trợ TTL field |
| Rủi ro tràn | Gần biên nếu field nhỏ, cần WRAP/SAT/FAIL | Số nguyên rộng hơn nhưng vẫn có giới hạn |
| Chia dữ liệu trên Redis Cluster | Một packed String ở một primary | Có thể phân vùng nhiều key theo entity/shard |

**Đừng chỉ so sánh 4 byte với “rất nhiều byte”**: bộ nhớ Redis còn có metadata và allocator overhead cho mỗi key, còn Java codec và chi phí vận hành cũng đáng kể. Cần benchmark với số field/key, pattern truy cập và memory thật.

### 12.2. Chọn chính sách overflow cho từng trường

Các trường có thể yêu cầu khác nhau:

- `attempts`: **SAT** nếu chỉ cần biết đã đạt ngưỡng 63; **FAIL** nếu mọi lần vượt phải được nhận diện là lỗi.
- `state`: nên **FAIL** khi mã trạng thái vượt quy ước, không WRAP thành một mã hợp lệ khác.
- `temperatureDelta`: **FAIL** hoặc SAT theo yêu cầu đo lường; không quay vòng từ 127 thành -128.
- `flags`: thường dùng `GETBIT`/`SETBIT` hoặc thao tác có kiểm tra, không tùy tiện tăng số cờ như một counter.

Trong cùng BITFIELD, có thể đổi chế độ giữa các thao tác:

```redis
BITFIELD bf:device:42:v1 OVERFLOW FAIL SET u2 0 2 OVERFLOW SAT INCRBY u6 6 1
```

Quy tắc này bảo vệ riêng `state` và bộ đếm `attempts` theo hai chính sách khác nhau. Phản hồi tương ứng gồm **giá trị cũ** của `SET` và **giá trị mới** của `INCRBY`.

## 13. Java: mô hình hóa field width và signedness

### 13.1. Hạn chế của primitive Java

Trong Java:

- `byte` là signed 8-bit: -128 đến 127.
- `short` là signed 16-bit.
- `int` là signed 32-bit.
- `long` là signed 64-bit.
- Không có primitive `u8`/`u16`/`u32` như encoding Redis.

Ví dụ Java đọc một byte `0xFF` dưới dạng `byte` sẽ thấy -1; để coi là unsigned 8-bit, dùng:

```java
byte raw = (byte) 0xFF;

int asSigned8 = raw;        // -1
int asUnsigned8 = raw & 0xFF; // 255

System.out.println(asSigned8);
System.out.println(asUnsigned8);
```

Đây là phép chuyển đổi ở Java, giúp hiểu vì sao `GET i8` và `GET u8` trên **cùng bit** cho hai kết quả khác nhau. Khi dùng Lettuce hoặc Jedis, hãy để thư viện giải mã RESP Integer reply thành kiểu số nguyên thích hợp rồi kiểm tra theo schema field.

### 13.2. Hàm Java giải mã bù hai để kiểm thử

Để tự kiểm tra các bitfield nhỏ mà không cần Redis, có thể dùng hàm giải mã unsigned raw bits thành signed long:

```java
public final class BitFieldMath {
    private BitFieldMath() {}

    // width từ 1 đến 63. i64 đã được biểu diễn trực tiếp bởi Java long.
    public static long asSigned(long raw, int width) {
        if (width < 1 || width > 63) {
            throw new IllegalArgumentException("width must be 1..63");
        }
        long mask = (1L << width) - 1L;
        long normalized = raw & mask;
        long sign = 1L << (width - 1);
        return (normalized ^ sign) - sign;
    }

    public static void main(String[] args) {
        System.out.println(asSigned(13, 4)); // -3 (1101)
        System.out.println(asSigned(15, 4)); // -1 (1111)
        System.out.println(asSigned(7, 4));  // 7  (0111)
    }
}
```

Hàm trên phục vụ **kiểm thử biểu diễn số**, không thay thế mã đọc byte từ Redis, cũng không thay thế thư viện client có hỗ trợ BITFIELD. Khi đọc `i64`, Java `long` đã có đúng miền signed 64-bit; không dùng công thức shift ở trên với `width=64` vì hành vi shift của Java phải được xử lý riêng.

### 13.3. Tích hợp BITFIELD trong Lettuce/Jedis

Ứng dụng Java cần thống nhất ba loại thông tin:

1. **Field specification:** encoding, offset, range, overflow policy và schema version.
2. **Command:** thứ tự `GET`/`SET`/`INCRBY`, được thực thi qua API BITFIELD của client đang dùng hoặc command dispatcher tương ứng.
3. **Result mapping:** mỗi thao tác có một phần tử phản hồi; `GET` cho số, `SET` trả số cũ, `INCRBY` trả số mới, `FAIL` trả null cho thao tác bị tràn.

Pseudocode Java (`BitfieldAdapter` là adapter **do dự án tự định nghĩa**, không phải một phương thức chuẩn của RedisCommands):

```java
// PSEUDOCODE: adapter gọi đúng BITFIELD server, giữ nguyên thứ tự reply.
List<Long> values = bitfieldAdapter.execute(
    "bf:device:42:v1",
    "OVERFLOW", "SAT",
    "INCRBY", "u6", "6", "1",
    "GET", "i8", "12"
);

Long newAttempts = values.get(0); // Giá trị mới hoặc null nếu FAIL
Long temperatureDelta = values.get(1); // Giá trị i8

if (newAttempts == null) {
    throw new IllegalStateException("Counter overflow");
}
```

Vì adapter ở đây chọn SAT, `INCRBY u6 ...` sẽ bão hòa tại 63 và bình thường **không trả null do overflow**; kiểm tra null vẫn hữu ích nếu sau này policy đổi sang FAIL hoặc contract adapter thay đổi.

Lettuce/Jedis có thể cung cấp helper để dựng `BITFIELD`, nhưng **tên class, enum và kiểu kết quả thay đổi theo phiên bản**. Tránh chép mù một builder API không đúng dependency; kiểm tra tài liệu Java client chính thức trong dự án. Nếu chương trình đang dùng kết nối chỉ đọc hoặc đọc từ replica, cân nhắc `BITFIELD_RO` cho các GET.

### 13.4. Lỗi phổ biến khi dùng Java

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Dùng `int` cho u32/u63 mà không kiểm tra | Tràn hoặc cắt bớt dữ liệu ở Java | Dùng `long` và kiểm tra miền |
| Gán `byte` Java vào logic `u8` mà không mask | `0xFF` thành -1 | Dùng `& 0xFF` |
| Bỏ qua null trong mảng phản hồi BITFIELD | NullPointerException hoặc hiểu sai 0 | Ánh xạ theo vị trí, xử lý FAIL riêng |
| Tự tăng bằng GET packed + SET packed | Lost update khi có nhiều worker | Dùng BITFIELD INCRBY nguyên tử |
| Hardcode offset ở nhiều service không có schema | Service A/B ghi nhầm bit | Dùng cấu hình/enum chung có version |
| Dùng user input trực tiếp làm bit offset | Cấp phát String rất lớn | Ràng buộc offset và memory quota |
| Không kiểm tra return của SET | Tưởng trả giá trị mới thay vì giá trị cũ | Đọc hợp đồng từng suboperation |
| Đổi uN sang iN mà không migration | Đọc ra số âm bất ngờ | Giữ encoding đồng nhất hoặc migration có kiểm thử |

## 14. Khi nào chọn BITFIELD, khi nào nên dùng kiểu khác?

### Phù hợp với BITFIELD

- Một tập field kích thước **nhỏ, cố định và đã biết trước**.
- Nhiều giá trị cần cập nhật trong **cùng một Redis key**.
- Bộ đếm bị giới hạn miền, có chính sách overflow rõ ràng.
- Cờ trạng thái/thiết bị với layout ổn định, số lượng key lớn và cần giảm payload.
- Dữ liệu có thể giải mã bởi nhiều ứng dụng dựa trên **schema đã version hóa**.

### Nên cân nhắc giải pháp khác

- **Chỉ có boolean:** `SETBIT`/`GETBIT` thường dễ hiểu hơn.
- **Bộ đếm thông thường 64-bit:** `INCR`/`DECR`/`INCRBY` hoặc `HINCRBY` tiện hơn, nhất là khi không cần packing.
- **Field linh động/tăng số lượng liên tục:** Hash thường đơn giản hơn.
- **Cần tìm kiếm hoặc truy vấn theo từng field:** RedisJSON/Search hoặc database phù hợp; BITFIELD không tự cung cấp index/query engine.
- **Một key rất hot, cần chia tải:** packed String là một key trên một primary; cần cân nhắc shard theo entity/bucket.
- **Dữ liệu có yêu cầu transaction đa hệ thống:** BITFIELD không thay thế ACID ở database hoặc idempotency của side effect.

## 15. Chẩn đoán và vận hành

### 15.1. Lệnh quan sát trong lab

```bash
redis-cli TYPE bf:device:42:v1
redis-cli STRLEN bf:device:42:v1
redis-cli MEMORY USAGE bf:device:42:v1
redis-cli BITFIELD_RO bf:device:42:v1 GET u2 0 GET u4 2 GET u6 6 GET i8 12 GET u12 20
redis-cli EXISTS bf:device:42:v1
redis-cli TTL bf:device:42:v1
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`STRLEN` cho số byte, `MEMORY USAGE` ước tính dung lượng Redis cấp cho key, bao gồm overhead tùy encoding và allocator. `TTL` là TTL **cấp String key**; Redis không tự gắn TTL riêng cho mỗi trường bit. Nếu key đã hết TTL, đọc vùng bit sẽ trả 0 như key chưa từng được tạo; khi ghi lại, String mới được khởi tạo không tự giữ TTL cũ.

`SLOWLOG` chỉ giúp quan sát lệnh chậm trong thời gian thực thi tại server, không phản ánh toàn bộ network latency hoặc mọi hot key. Một packed String được đọc/ghi liên tục có thể là hot key dù mỗi thao tác BITFIELD khá nhanh.

### 15.2. Checklist chống lỗi production

| Cần xác minh | Lý do |
|---|---|
| Encoding và offset được kiểm soát tập trung | Tránh trùng bit, chồng lấp hoặc đọc sai signedness |
| Mỗi field có miền đầu vào và overflow policy | Không quay vòng/bão hòa ngoài ý muốn |
| Không truyền offset từ user chưa kiểm tra | Tránh cấp phát key cực lớn |
| Kiểm tra Redis version hỗ trợ BITFIELD_RO nếu dùng | Không gặp lỗi unknown command khi triển khai |
| Phân biệt read-only với write command | Quyền ACL/replica và mục đích truy cập |
| Xử lý null do OVERFLOW FAIL đúng vị trí | Không suy ra key thiếu hoặc thành công |
| Có schema version, migration và test round-trip | Các service cùng diễn giải bit như nhau |
| Có giới hạn độ dài String và tổng số key | Tránh memory pressure |
| Có mô hình TTL/persistence/replication phù hợp | Tránh mất hoặc đọc lại dữ liệu 0 bất ngờ |
| Có đo CPU, latency, hot key và lỗi Java client | Kịp phát hiện bottleneck |

## 16. Bài tập thực hành

Chỉ chạy các lệnh tạo/xóa dữ liệu dưới đây trên một Redis **lab**; không sử dụng prefix `lab:bf:` trong dữ liệu production.

### Bài 1 — Ghép hai trường u4 vào một byte

```redis
DEL lab:bf:exercise-1
BITFIELD lab:bf:exercise-1 SET u4 #0 9 SET u4 #1 6
BITFIELD_RO lab:bf:exercise-1 GET u4 #0 GET u4 #1 GET u8 0
STRLEN lab:bf:exercise-1
```

**Dự đoán:** hai trường là `1001` và `0110`, nên byte là `10010110` (hex `96`) và `u8 = 150`. Hai lệnh SET đầu trả giá trị cũ 0, hai GET u4 trả 9, 6; String dài 1 byte.

### Bài 2 — Cùng bit đọc có dấu và không dấu

```redis
DEL lab:bf:exercise-2
BITFIELD lab:bf:exercise-2 SET i8 0 -1
BITFIELD_RO lab:bf:exercise-2 GET i8 0 GET u8 0
```

**Đáp án:** đọc signed là -1, unsigned là 255. Vì dãy bit `11111111` được diễn giải khác nhau tùy encoding. Hãy viết thêm ví dụ cho `i4 = -6`, dự đoán `u4` tương ứng là 10 rồi kiểm tra.

### Bài 3 — Tràn i4 với cả ba chế độ

```redis
BITFIELD lab:bf:wrap-3 SET i4 #0 7
BITFIELD lab:bf:wrap-3 OVERFLOW WRAP INCRBY i4 #0 1

BITFIELD lab:bf:sat-3 SET i4 #0 7
BITFIELD lab:bf:sat-3 OVERFLOW SAT INCRBY i4 #0 1

BITFIELD lab:bf:fail-3 SET i4 #0 7
BITFIELD lab:bf:fail-3 OVERFLOW FAIL INCRBY i4 #0 1
```

**Đáp án:** WRAP trả -8 và lưu -8; SAT trả 7 và lưu 7; FAIL trả null và giữ 7. Xác nhận bằng `BITFIELD_RO ... GET i4 #0` trên từng key. Câu hỏi mở rộng: khi `i4 = -8` rồi giảm 1, ba chế độ cho kết quả gì?

### Bài 4 — #index với độ rộng khác nhau

```redis
DEL lab:bf:exercise-4
BITFIELD lab:bf:exercise-4 SET u8 #0 10 SET u8 #1 20 SET u8 #2 30
BITFIELD_RO lab:bf:exercise-4 GET u8 #1 GET u16 #1
```

**Đáp án:** `GET u8 #1` đọc bit 8–15, giá trị 20. `GET u16 #1` đọc bit 16–31, bắt đầu ở byte thứ ba, nơi chứa 30, và kết hợp byte tiếp theo đang là 0, nên giá trị là `30 × 256 = 7.680`. Giải thích vì sao cùng `#1` mà hai lệnh đọc vùng khác nhau.

### Bài 5 — GET key thiếu và cấp phát khi ghi xa

```redis
DEL lab:bf:exercise-5
BITFIELD_RO lab:bf:exercise-5 GET u8 1000
EXISTS lab:bf:exercise-5
BITFIELD lab:bf:exercise-5 SET u8 1000 1
STRLEN lab:bf:exercise-5
```

**Đáp án:** GET trả 0 mà không tạo key, EXISTS trả 0. Vì offset tính theo bit, lần SET tại bit 1000 ghi vào byte thứ 126 tính từ 1 (1000/8 = 125, cộng 1), nên String dài **126 byte**. Phân tích điều gì xảy ra nếu offset do API nhận trực tiếp và cực kỳ lớn.

### Bài 6 — Thiết kế schema 24 bit

Tạo packed String cho thông tin một cảm biến:

- `mode`: 0–7, dùng `u3`.
- `errors`: 0–31, dùng `u5`; chọn SAT.
- `delta`: -128 đến 127, dùng `i8`.
- `flags`: 0–255, dùng `u8`.

**Yêu cầu:** bố trí offset không trùng nhau, ghi một bộ giá trị rồi đọc lại bằng `BITFIELD_RO`; chứng minh tổng chiều dài đúng 24 bit = 3 byte. Giải thích tác động nếu muốn nới `errors` từ 5 lên 8 bit mà không migration.

**Đáp án định hướng:** offset lần lượt là 0, 3, 8, 16; script/command cần quy định overflow cho `errors` trước khi tăng. Khi tăng độ rộng, mọi field đứng sau sẽ lệch nếu giữ nguyên layout, nên phải dùng schema version mới hoặc một layout dự phòng.

### Bài 7 — Lỗi khi dùng nhiều thao tác FAIL

```redis
DEL lab:bf:exercise-7
BITFIELD lab:bf:exercise-7 OVERFLOW FAIL SET u4 #0 100 SET u4 #1 3 GET u4 #1
BITFIELD_RO lab:bf:exercise-7 GET u4 #0 GET u4 #1
```

**Đáp án:** `SET u4 #0 100` trả null và không ghi; `SET u4 #1 3` thành công, trả old value 0; `GET u4 #1` trả 3. Giá trị đọc cuối là [0, 3]. Vì thế đây là ví dụ **lệnh nguyên tử với kết quả một phần**, không phải transaction rollback toàn bộ.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `TYPE` của một key được ghi bằng BITFIELD vẫn trả `string`?
2. `BITFIELD GET u8 8` đọc từ byte nào và vì sao?
3. `u4` và `i4` có miền giá trị tương ứng thế nào?
4. Cùng dãy bit `1101`, vì sao `GET u4` trả 13 nhưng `GET i4` trả -3?
5. Vì sao `i1` có giá trị -1 hoặc 0 chứ không phải 0 hoặc 1?
6. Cú pháp `#2` được chuyển thành offset bit thế nào với `u8` và `i16`?
7. Điều gì xảy ra nếu hai trường chồng lấp vùng bit?
8. `SET` trả giá trị cũ hay mới? `INCRBY` trả giá trị cũ hay mới?
9. Khi `i4` từ 7 tăng 1, ba chế độ WRAP/SAT/FAIL trả gì?
10. `OVERFLOW FAIL` có rollback các SET khác cùng lệnh BITFIELD không?
11. Vì sao `GET` trên key thiếu có thể trả 0 mà `EXISTS key` vẫn là 0?
12. Vì sao `BITFIELD_RO` phù hợp hơn cho lệnh đọc trên replica?
13. Ghi vào offset bit rất lớn ảnh hưởng thế nào tới độ dài String và RAM?
14. Khi nào nên chọn `INCRBY` thay vì `BITFIELD INCRBY`?
15. Khi đổi encoding từ `u8` sang `i8` có cần chuyển đổi byte không? Khi nào cần migration?
16. Tại sao một BITFIELD command có nhiều thao tác con nguyên tử nhưng vẫn có thể cập nhật một phần theo FAIL?
17. Chỉ một packed String có thể tự phân tán field qua nhiều primary Redis Cluster không?
18. Java `byte` đọc `0xFF` nhận giá trị gì? Làm thế nào hiểu nó thành unsigned 255?

## 18. Tổng kết

| Khái niệm | Ghi nhớ |
|---|---|
| **BITFIELD** | Thao tác GET/SET/INCRBY trên nhiều vùng bit của một Redis String |
| **uN** | Số không dấu N bit: 0 đến `2^N−1` |
| **iN** | Số có dấu N bit bù hai: `−2^(N−1)` đến `2^(N−1)−1` |
| **Offset** | Đếm theo **bit**, bắt đầu từ 0, bit đầu là MSB |
| **#index** | Nhân index với độ rộng N của encoding hiện tại |
| **GET** | Trả giá trị đang lưu; key thiếu hoặc vùng chưa cấp phát đọc như 0 |
| **SET** | Ghi field, trả **giá trị cũ** |
| **INCRBY** | Cộng số nguyên vào field, trả **giá trị mới** |
| **WRAP** | Overflow quay vòng theo miền biểu diễn; là mặc định |
| **SAT** | Overflow bão hòa tại biên |
| **FAIL** | Không ghi thao tác bị tràn, trả null ở vị trí kết quả đó |
| **BITFIELD_RO** | Chỉ đọc nhiều trường bằng GET |
| **Atomicity** | Các thao tác trong một command được xử lý liên tiếp; FAIL không có nghĩa rollback mọi thao tác |
| **Bộ nhớ** | Ghi ở offset xa mở rộng String và điền 0 các byte trung gian |

**Nguyên tắc áp dụng:** chọn độ rộng dựa trên **miền giá trị thực**, phân biệt encoding **có dấu/không dấu**, viết schema offset **không chồng lấp**, chọn overflow policy theo đúng nghiệp vụ và **kiểm tra cả kết quả từng suboperation**. BITFIELD phù hợp khi việc packing dữ liệu là một quyết định thiết kế có chủ đích, không phải thay thế mặc định cho mọi counter hay Hash trong Redis.

### Tài liệu Redis chính thức

- [BITFIELD](https://redis.io/docs/latest/commands/bitfield/) — cú pháp, encoding, overflow, reply và độ phức tạp.
- [BITFIELD_RO](https://redis.io/docs/latest/commands/bitfield_ro/) — đọc trường bit mà không ghi.
- [SETBIT](https://redis.io/docs/latest/commands/setbit/) và [GETBIT](https://redis.io/docs/latest/commands/getbit/) — thao tác một bit.
- [BITCOUNT](https://redis.io/docs/latest/commands/bitcount/) — đếm bit bằng 1.
- [Redis Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/) — bitmap trên Redis String, phạm vi ứng dụng.
- [Redis Strings](https://redis.io/docs/latest/develop/data-types/strings/) — bản chất String dạng byte và các thao tác dữ liệu.
