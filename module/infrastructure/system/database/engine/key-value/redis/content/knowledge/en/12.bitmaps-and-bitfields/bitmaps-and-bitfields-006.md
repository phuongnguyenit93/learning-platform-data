# Các chế độ tràn số của BITFIELD

Redis có thể sử dụng một String như một dãy bit và cho phép đọc, ghi, tăng hoặc giảm những **số nguyên có độ rộng bit cố định** bên trong String đó. Lệnh `BITFIELD` hữu ích khi cần đóng gói nhiều bộ đếm nhỏ, trạng thái thiết bị hoặc thông số thành phần vào ít byte. Tuy nhiên, một bộ đếm 4 bit không thể chứa mãi những giá trị tăng dần: đến giới hạn biểu diễn, phép cộng sẽ xảy ra **tràn trên** (*overflow*) hoặc **tràn dưới** (*underflow*).

Redis cho phép chọn cách xử lý tình huống ấy bằng `OVERFLOW WRAP`, `OVERFLOW SAT` và `OVERFLOW FAIL`. Chọn sai chế độ có thể khiến bộ đếm quay lại 0, âm bất ngờ, hoặc khiến một cập nhật bị từ chối mà ứng dụng không nhận ra. Bài này thuộc chương **Bitmap và Bitfield** của mô-đun Redis, tập trung vào ngữ nghĩa lệnh, tính toán biên, ví dụ thực tế và thiết kế ứng dụng Java có nhiều luồng cập nhật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định miền giá trị của trường có dấu `iN` và không dấu `uN`.
- Giải thích các chế độ `WRAP`, `SAT`, `FAIL` khi kết quả vượt miền biểu diễn.
- Dự đoán chính xác kết quả của `BITFIELD ... INCRBY` với increment dương, âm và bằng không.
- Phân biệt phản hồi của `GET`, `SET` và `INCRBY`; xử lý `nil` đúng vị trí trong phản hồi nhiều thao tác.
- Hiểu phạm vi hiệu lực của `OVERFLOW` trong một lệnh gồm nhiều subcommand.
- Chọn chế độ phù hợp cho bộ đếm tuần hoàn, bộ đếm giới hạn và trạng thái cần báo lỗi rõ ràng.
- Nhận diện giới hạn về đồng thời, retry, TTL, số bit, bộ nhớ và kiểm thử khi dùng `BITFIELD`.

## 2. Bitfield là số nguyên nằm trong một phần của String

`BITFIELD` không tạo ra một kiểu Redis key mới. Dữ liệu vẫn nằm trong **Redis String**, nhưng ứng dụng diễn giải các bit thành một hoặc nhiều trường số nguyên.

Ví dụ, một byte có 8 bit có thể được đọc như một trường không dấu `u8`, hoặc chia thành hai trường `u4`:

```text
Redis key: demo:bitfield:flags      Redis type: string

Một byte:
Bit index:      0 1 2 3   4 5 6 7
              ┌─────────┬─────────┐
Bit pattern:  │  1 1 1 1 │ 0 0 1 0 │
              └─────────┴─────────┘
Trường u4 #0:      15
Trường u4 #1:                2

Cùng 8 bit nếu đọc là một u8: 242
```

Redis đánh số bit từ **bit có trọng số lớn nhất của byte đầu tiên** là offset `0`. Vì vậy cách sắp bit ảnh hưởng đến kết quả khi trộn những trường có độ rộng và offset khác nhau. Người thiết kế schema cần xác định rõ độ rộng, dấu và offset cho từng trường; Redis không lưu metadata schema của các trường này.

### 2.1. Cú pháp căn bản

```redis
BITFIELD key GET encoding offset
BITFIELD key SET encoding offset value
BITFIELD key INCRBY encoding offset increment
```

| Subcommand | Chức năng | Giá trị trả về của thao tác |
| --- | --- | --- |
| `GET` | Đọc số nguyên tại vùng bit được chỉ định | Giá trị hiện tại |
| `SET` | Ghi một số nguyên vào vùng bit | **Giá trị trước khi ghi** |
| `INCRBY` | Cộng một số nguyên có dấu vào trường | **Giá trị mới sau phép cộng**, nếu thành công |
| `OVERFLOW` | Chọn chính sách tràn cho `SET`/`INCRBY` đứng sau | **Không tạo một phần tử phản hồi riêng** |

Một lời gọi `BITFIELD` có thể chứa nhiều subcommand, được Redis thực hiện tuần tự trong cùng một lệnh. Phản hồi thường là **một mảng**, trong đó mỗi phần tử ứng với một thao tác `GET`, `SET` hoặc `INCRBY` theo thứ tự xuất hiện.

Ví dụ:

```redis
DEL demo:bitfield:basic
BITFIELD demo:bitfield:basic SET u8 0 12 GET u8 0 INCRBY u8 0 3
```

Phản hồi dự kiến:

```text
1) (integer) 0     # SET trả giá trị cũ, ban đầu là 0
2) (integer) 12    # GET trả giá trị sau SET
3) (integer) 15    # INCRBY trả giá trị mới
```

Nếu key chưa tồn tại, các bit chưa được ghi được hiểu là `0` khi đọc. Khi `SET` hoặc `INCRBY` chạm đến bit nằm ngoài String hiện có, Redis có thể mở rộng String và bổ sung các bit `0` để chứa vùng dữ liệu mới.

### 2.2. `uN` và `iN`

- `uN`: số nguyên **không dấu** (*unsigned*) với `N` bit.
- `iN`: số nguyên **có dấu** (*signed*) với `N` bit theo biểu diễn hai bù (*two's complement*).

Các encoding thông dụng gồm `u1`, `u4`, `u8`, `u16`, `u32`, `i8`, `i16`, `i32` và `i64`. Lệnh `BITFIELD` hỗ trợ signed từ 1 đến 64 bit và unsigned từ 1 đến **63 bit**; `u64` không được hỗ trợ trong giao thức trả số nguyên của lệnh.

Một trường `u8` và một trường `i8` dùng cùng số bit nhưng diễn giải bit cao nhất khác nhau:

```text
Bit pattern: 11111111

GET u8 0  → 255
GET i8 0  → -1
```

Khi chọn chế độ tràn, phải xét **cả độ rộng và dấu**, không chỉ giá trị số trước khi cập nhật.

### 2.3. Offset theo bit và offset theo chỉ số trường

```redis
BITFIELD demo:offset SET u4 0 7 SET u4 4 2
BITFIELD demo:offset GET u4 #0 GET u4 #1
```

Offset `0` và `4` ở lệnh đầu là vị trí bit tuyệt đối. Còn `#0` và `#1` ở lệnh thứ hai có nghĩa `0 × 4 = 0` và `1 × 4 = 4` vì trường có độ rộng 4 bit.

**`#n` không phải vị trí bit thứ n:** đó là chỉ số trường, được nhân với độ rộng của encoding. Thay đổi từ `u4` sang `u8` mà giữ nguyên `#1` sẽ chuyển vị trí từ bit 4 sang bit 8, có thể đọc/ghi sai vùng dữ liệu.

## 3. Khi nào xảy ra overflow và underflow?

Một trường có độ rộng cố định chỉ biểu diễn một miền số hữu hạn.

Với `N` bit:

\[
\operatorname{uN}: 0 \le x \le 2^N-1
\]

\[
\operatorname{iN}: -2^{N-1} \le x \le 2^{N-1}-1
\]

| Encoding | Số bit | Giá trị nhỏ nhất | Giá trị lớn nhất |
| --- | ---: | ---: | ---: |
| `u2` | 2 | 0 | 3 |
| `u4` | 4 | 0 | 15 |
| `u8` | 8 | 0 | 255 |
| `i4` | 4 | -8 | 7 |
| `i8` | 8 | -128 | 127 |
| `i16` | 16 | -32768 | 32767 |

**Overflow** xảy ra khi kết quả toán học lớn hơn giá trị lớn nhất. **Underflow** xảy ra khi kết quả nhỏ hơn giá trị nhỏ nhất.

Ví dụ:

- `u4: 15 + 1 = 16`: overflow, vì `16` nằm ngoài `[0, 15]`.
- `u4: 0 - 1 = -1`: underflow, vì trường không dấu không lưu được số âm.
- `i8: 127 + 1 = 128`: overflow, vì giới hạn trên là `127`.
- `i8: -128 - 1 = -129`: underflow, vì giới hạn dưới là `-128`.
- `i8: -10 + 20 = 10`: **không tràn**, vì kết quả vẫn nằm trong `[-128,127]`.

Đây là kiểm tra trên **kết quả toán học** trước khi quyết định phải lưu giá trị nào. Chính sách `OVERFLOW` quy định hành vi khi kết quả đó vượt miền.

## 4. Tổng quan ba chế độ tràn số

```redis
BITFIELD key OVERFLOW WRAP INCRBY u8 0 1
BITFIELD key OVERFLOW SAT INCRBY u8 0 1
BITFIELD key OVERFLOW FAIL INCRBY u8 0 1
```

Giả sử trường `u8` ban đầu là `255`. Ba lệnh trên là **ba kịch bản thay thế nhau**, cần đặt lại dữ liệu ban đầu trước khi thử từng kịch bản:

| Chế độ | Khi cộng `255 + 1` vào `u8` | Phản hồi `INCRBY` | Giá trị được lưu |
| --- | --- | --- | --- |
| `WRAP` | Quay vòng sang đầu miền | `0` | `0` |
| `SAT` | Chặn ở giới hạn lớn nhất | `255` | `255` |
| `FAIL` | Không thực hiện phép cập nhật tràn | `nil` | Giữ nguyên `255` |

Với signed `i8` bắt đầu tại `127` rồi cộng `1`:

| Chế độ | Giá trị mới / phản hồi |
| --- | --- |
| `WRAP` | `-128` |
| `SAT` | `127` |
| `FAIL` | `nil`, giá trị vẫn `127` |

**Mặc định là `WRAP`** nếu trong lời gọi `BITFIELD` không có `OVERFLOW` đứng trước thao tác liên quan. Chế độ được chọn không phải cấu hình vĩnh viễn của Redis key: nó thuộc về **lời gọi lệnh** và vị trí các subcommand trong lời gọi đó.

## 5. WRAP: quay vòng khi vượt biên

`WRAP` giữ lại phần kết quả tương ứng với `N` bit, nên có thể hiểu bằng phép toán **modulo `2^N`**. Với trường không dấu, kết quả luôn nằm trong `[0,2^N-1]`. Với trường có dấu, cùng mẫu bit được diễn giải theo miền số âm/dương.

### 5.1. WRAP với trường không dấu

Xét `u4` có 16 mẫu bit, biểu diễn các giá trị `0` đến `15`:

```text
          +1        +1                 +1
... → 13  →  14  →  15  ─────────────→   0  →  1 ...
                              WRAP
```

Thực hành:

```redis
DEL demo:wrap:u4
BITFIELD demo:wrap:u4 SET u4 #0 15
BITFIELD demo:wrap:u4 INCRBY u4 #0 1
BITFIELD demo:wrap:u4 GET u4 #0
```

Kết quả lần lượt của ba lời gọi `BITFIELD` là:

```text
SET:       [0]   # giá trị cũ
INCRBY:    [0]   # 15 + 1 quay về 0
GET:       [0]
```

Không cần viết `OVERFLOW WRAP` vì đây là mặc định; tuy nhiên khi dạy học hoặc đặt lệnh phức tạp, viết tường minh giúp tránh nhầm:

```redis
BITFIELD demo:wrap:u4 OVERFLOW WRAP INCRBY u4 #0 1
```

Nếu bắt đầu lại ở `0` rồi trừ `1`:

```redis
BITFIELD demo:wrap:u4 SET u4 #0 0
BITFIELD demo:wrap:u4 OVERFLOW WRAP INCRBY u4 #0 -1
```

Kết quả `INCRBY` là `15`, tức underflow cũng quay vòng về đầu bên kia.

Về toán học, với trường `uN`:

\[
\operatorname{WRAP}_{uN}(x) = x \bmod 2^N
\]

Ký hiệu ở đây dùng **phần dư không âm** trong khoảng `[0,2^N-1]`. Ví dụ `u4`: `16 mod 16 = 0` và `(-1) mod 16 = 15`. **Mẫu số phải là `2^N`, không phải `2^N-1`.**

### 5.2. WRAP với trường có dấu

Với `i8`, miền là `[-128,127]`:

```redis
DEL demo:wrap:i8
BITFIELD demo:wrap:i8 SET i8 #0 127
BITFIELD demo:wrap:i8 OVERFLOW WRAP INCRBY i8 #0 1
BITFIELD demo:wrap:i8 GET i8 #0
```

Kết quả `INCRBY` và `GET` là `-128`. Khi mẫu bit của `127` là `01111111` được cộng một đơn vị trong 8 bit, nó thành `10000000`; dưới cách diễn giải signed two's complement, mẫu đó biểu diễn `-128`.

Trường hợp tràn dưới:

```redis
BITFIELD demo:wrap:i8 SET i8 #0 -128
BITFIELD demo:wrap:i8 OVERFLOW WRAP INCRBY i8 #0 -1
```

Kết quả là `127`. Như vậy:

```text
i8: ... 125, 126, 127, -128, -127, ...
i8: ... -126, -127, -128, 127, 126, ...
```

`WRAP` là lựa chọn hợp lý cho **bộ đếm tuần hoàn** nếu việc quay vòng được thiết kế từ đầu, chẳng hạn số thứ tự trong một vòng lặp có kích thước hữu hạn. Nhưng nó rất nguy hiểm cho số dư, số lượt còn lại, mức dung lượng hoặc chỉ số nghiệp vụ không được phép nhảy bất ngờ.

### 5.3. WRAP với increment lớn

`WRAP` không chỉ hoạt động khi vượt đúng 1 đơn vị. Với `u4`:

```text
Giá trị cũ: 14
Tăng thêm:  20
Giá trị toán học: 34
34 mod 16 = 2
Giá trị mới với WRAP: 2
```

Không nên tự tính phép cộng trong Java rồi ép về `byte` và coi đó là bảo đảm chung: độ rộng Redis có thể là 3, 5, 12 hoặc 63 bit, trong khi kiểu số Java có độ rộng và quy tắc chuyển kiểu riêng.

## 6. SAT: chặn ở biên nhỏ nhất hoặc lớn nhất

`SAT` viết tắt của *saturation* (bão hòa). Khi kết quả vượt miền, Redis **lưu giá trị biên gần nhất**:

\[
\operatorname{SAT}(x) =
\min(\max(x,\mathrm{min}),\mathrm{max})
\]

### 6.1. Vượt trần của unsigned

```redis
DEL demo:sat:u8
BITFIELD demo:sat:u8 SET u8 #0 250
BITFIELD demo:sat:u8 OVERFLOW SAT INCRBY u8 #0 20
BITFIELD demo:sat:u8 GET u8 #0
```

Kết quả:

```text
SET:       [0]
INCRBY:    [255]
GET:       [255]
```

Vì `250 + 20 = 270` lớn hơn tối đa `255`, Redis chặn score tại `255`. Tăng tiếp `1` dưới `SAT` vẫn cho `255`; không có vòng quay về `0`.

### 6.2. Tràn dưới của unsigned

```redis
BITFIELD demo:sat:u8 SET u8 #0 3
BITFIELD demo:sat:u8 OVERFLOW SAT INCRBY u8 #0 -10
BITFIELD demo:sat:u8 GET u8 #0
```

Kết quả `INCRBY` là `0` và `GET` sau đó là `0`. Redis chặn ở giới hạn dưới của `u8` chứ không chuyển sang `249` như `WRAP`.

### 6.3. SAT với signed

```redis
DEL demo:sat:i8
BITFIELD demo:sat:i8 SET i8 #0 120
BITFIELD demo:sat:i8 OVERFLOW SAT INCRBY i8 #0 20
BITFIELD demo:sat:i8 GET i8 #0
```

`120 + 20 = 140` vượt trần `127`, nên kết quả là `127`.

```redis
BITFIELD demo:sat:i8 SET i8 #0 -120
BITFIELD demo:sat:i8 OVERFLOW SAT INCRBY i8 #0 -20
BITFIELD demo:sat:i8 GET i8 #0
```

`-120 - 20 = -140` dưới giới hạn `-128`, nên kết quả là `-128`.

### 6.4. Khi nào nên dùng SAT?

`SAT` thích hợp khi giá trị biểu thị một đại lượng **có mức trần/sàn hợp lệ** và yêu cầu nghiệp vụ chấp nhận việc chặn:

- Độ sáng màn hình từ `0` đến `255`.
- Chỉ số mức cảnh báo từ `0` đến `7`.
- Bộ đếm “tối đa 15”, khi chỉ cần biết đã đạt ngưỡng.

Tuy nhiên, `SAT` **không thông báo riêng rằng đã bị chặn**. Nếu trường `u8` đang là `255` và `INCRBY ... 1` trả `255`, caller chỉ nhìn một giá trị `255` không thể biết liệu vừa tăng bị chặn hay dữ liệu vốn đã ở trần. Nếu nghiệp vụ phải phát hiện từng lần vượt hạn, `FAIL` cùng xử lý kết quả hoặc logic kiểm tra điều kiện riêng thường phù hợp hơn.

## 7. FAIL: không cập nhật trường bị tràn và trả nil

Với `OVERFLOW FAIL`, một thao tác `SET` hoặc `INCRBY` có kết quả vượt miền **không ghi giá trị vượt miền** và phần tử kết quả tương ứng là `nil` (trong RESP3 là null).

### 7.1. Ví dụ FAIL trên unsigned

```redis
DEL demo:fail:u4
BITFIELD demo:fail:u4 SET u4 #0 15
BITFIELD demo:fail:u4 OVERFLOW FAIL INCRBY u4 #0 1
BITFIELD demo:fail:u4 GET u4 #0
```

Kết quả:

```text
SET:       [0]
INCRBY:    [(nil)]
GET:       [15]
```

`FAIL` không chuyển `15` thành `0` và cũng không chặn rồi báo `15` như `SAT`: nó **từ chối riêng thao tác tràn**, giữ nguyên trường và đưa `nil` vào phản hồi.

### 7.2. Ví dụ FAIL trên signed

```redis
DEL demo:fail:i8
BITFIELD demo:fail:i8 SET i8 #0 -128
BITFIELD demo:fail:i8 OVERFLOW FAIL INCRBY i8 #0 -1
BITFIELD demo:fail:i8 GET i8 #0
```

Kết quả `INCRBY` là `nil`; `GET` vẫn trả `-128`.

### 7.3. Phép cộng hợp lệ vẫn được thực hiện

`FAIL` **không có nghĩa tất cả increment đều thất bại**:

```redis
BITFIELD demo:fail:u4 OVERFLOW FAIL INCRBY u4 #0 -2
BITFIELD demo:fail:u4 GET u4 #0
```

Giả sử giá trị trước đó vẫn là `15`, phép trừ `2` hợp lệ nên trả `13` và lưu `13`. `FAIL` chỉ khác `WRAP`/`SAT` khi một kết quả thực sự nằm ngoài miền biểu diễn.

### 7.4. Phản hồi nil là một phần tử, không nhất thiết lỗi toàn lệnh

Ví dụ một lời gọi chứa ba thao tác:

```redis
DEL demo:fail:batch
BITFIELD demo:fail:batch SET u4 #0 15 SET u4 #1 3
BITFIELD demo:fail:batch OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0 INCRBY u4 #1 2
```

Phản hồi **của lời gọi BITFIELD thứ hai**:

```text
1) (nil)          # #0: 15 + 1 vượt trần, không ghi
2) (integer) 15   # GET #0: vẫn là 15
3) (integer) 5    # #1: 3 + 2 hợp lệ, đã ghi
```

Từ kết quả này có thể rút ra hai điều:

1. `OVERFLOW FAIL` **không tự hủy toàn bộ lời gọi** khi một thao tác bị tràn. Các subcommand còn lại vẫn có thể chạy và ghi dữ liệu.
2. Caller phải kiểm tra **từng vị trí trong mảng trả về**; chỉ kiểm tra “Redis không ném exception” là chưa đủ để biết mọi cập nhật đã thành công.

Đối với nghiệp vụ bắt buộc “cả hai bộ đếm cùng tăng hoặc không bộ đếm nào tăng”, ví dụ trên **không bảo đảm tính nguyên khối** theo yêu cầu đó. Cần kiểm tra tất cả điều kiện trước khi thực hiện bất kỳ phép ghi nào, chẳng hạn qua Lua/Redis Function được thiết kế đúng.

## 8. OVERFLOW có hiệu lực đến đâu?

Một lệnh `BITFIELD` có thể chứa nhiều `OVERFLOW`. Mỗi `OVERFLOW` chỉ ảnh hưởng đến **những `SET` và `INCRBY` ở phía sau nó**, cho đến `OVERFLOW` kế tiếp trong **cùng lời gọi**. Nó không ảnh hưởng đến `GET` và không lưu thành “chế độ mặc định của key” cho lần gọi sau.

### 8.1. Ví dụ thay đổi chế độ trong một lệnh

Chuẩn bị hai trường 4 bit:

```redis
DEL demo:mixed
BITFIELD demo:mixed SET u4 #0 15 SET u4 #1 0
```

Sau đó:

```redis
BITFIELD demo:mixed OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0 OVERFLOW SAT INCRBY u4 #1 -3 GET u4 #1 OVERFLOW WRAP INCRBY u4 #0 1 GET u4 #0
```

Kết quả mong đợi:

```text
1) (nil)          # FAIL: #0 giữ nguyên 15
2) (integer) 15   # GET #0
3) (integer) 0    # SAT: #1 đang 0, trừ 3 vẫn giữ 0
4) (integer) 0    # GET #1
5) (integer) 0    # WRAP: #0 từ 15 + 1 quay về 0
6) (integer) 0    # GET #0 sau khi WRAP
```

Lưu ý **không có phần tử phản hồi riêng** cho ba từ khóa `OVERFLOW`.

### 8.2. Không kéo dài chế độ sang lời gọi khác

```redis
DEL demo:mode-scope
BITFIELD demo:mode-scope SET u4 #0 15
BITFIELD demo:mode-scope OVERFLOW SAT INCRBY u4 #0 1
BITFIELD demo:mode-scope INCRBY u4 #0 1
```

Lần tăng với `SAT` trả `15`. Nhưng **lời gọi cuối không khai báo `OVERFLOW`**, nên trở lại mặc định `WRAP`: `15 + 1` trả `0`.

Khi triển khai client, đừng giả định cấu hình overflow được giữ theo connection, pool hoặc Redis key. Luôn gửi chính sách cần thiết trong **mỗi lời gọi** có thao tác nhạy cảm với tràn.

## 9. OVERFLOW cũng áp dụng cho SET

Một điểm dễ bỏ qua: `OVERFLOW` không chỉ dùng cho `INCRBY`. Nó còn quy định hành vi của `SET` nếu giá trị được ghi nằm ngoài miền encoding.

Giả sử trường `u4` chỉ lưu được `0` đến `15`. Muốn ghi `20`:

| Chế độ | Giá trị ghi vào trường | Phản hồi của `SET` |
| --- | --- | --- |
| `WRAP` | `4`, vì `20 mod 16 = 4` | **Giá trị cũ** |
| `SAT` | `15` | **Giá trị cũ** |
| `FAIL` | Không ghi; trường giữ nguyên | `nil` |

### 9.1. SET với WRAP

```redis
DEL demo:set:wrap
BITFIELD demo:set:wrap OVERFLOW WRAP SET u4 #0 20 GET u4 #0
```

Phản hồi:

```text
1) (integer) 0    # trước SET là 0
2) (integer) 4    # sau WRAP, giá trị thực lưu là 4
```

### 9.2. SET với SAT

```redis
DEL demo:set:sat
BITFIELD demo:set:sat OVERFLOW SAT SET u4 #0 20 GET u4 #0
```

Phản hồi:

```text
1) (integer) 0
2) (integer) 15
```

### 9.3. SET với FAIL

```redis
DEL demo:set:fail
BITFIELD demo:set:fail SET u4 #0 3
BITFIELD demo:set:fail OVERFLOW FAIL SET u4 #0 20 GET u4 #0
```

Phản hồi lời gọi thứ hai:

```text
1) (nil)          # ghi 20 bị từ chối
2) (integer) 3    # trường vẫn có giá trị cũ
```

**Đặc biệt với `SET`, giá trị trả về khi thành công là giá trị cũ**, nên bạn không thể kiểm tra “đã ghi 15” chỉ bằng cách so sánh kết quả `SET` với `15`. Nếu cần biết giá trị sau ghi, thêm `GET` trong cùng `BITFIELD` hoặc tính kết quả dựa trên quy tắc overflow đã chọn.

## 10. Đồng thời, tính nguyên tử và tác động của retry

### 10.1. Nhiều client cùng tăng một trường

Khi nhiều client gửi `BITFIELD ... INCRBY u8 #0 1` đến **cùng một Redis primary**, mỗi lời gọi được thực hiện theo thứ tự trên máy chủ. Không cần tự làm cặp “GET điểm cũ rồi SET điểm mới” để cập nhật:

```text
Trạng thái ban đầu: counter = 10

Client A: BITFIELD key INCRBY u8 #0 1 → 11
Client B: BITFIELD key INCRBY u8 #0 1 → 12

Kết quả cuối: 12 nếu cả hai phép tăng chạy đúng một lần,
không có lệnh khác thay đổi trường và không xảy ra mất ghi do sự cố.
```

`INCRBY` trong một `BITFIELD` tránh *lost update* do hai client cùng lấy số cũ rồi ghi đè. Nhưng nếu bắt đầu ở `255`, kết quả đồng thời còn phụ thuộc chính sách:

- `WRAP`: sẽ quay vòng; một số phép tăng có thể trả `0`.
- `SAT`: bị chặn ở `255`; nhiều lần tăng vẫn trả `255`.
- `FAIL`: phép tăng vượt trần trả `nil`, không làm thay đổi trường đó.

### 10.2. Một lời gọi BITFIELD gồm nhiều subcommand

Redis chạy các subcommand của cùng một `BITFIELD` liên tiếp, không có lệnh từ client khác chen ngang. Vì vậy một lời gọi gồm `GET`, `INCRBY`, `GET` có thể quan sát trạng thái trước và sau tăng trong cùng phạm vi lệnh.

Tuy nhiên, nếu `OVERFLOW FAIL` từ chối một subcommand, những subcommand khác vẫn có thể áp dụng. Đó là lý do **tính nguyên tử theo lịch thực thi không đồng nghĩa rollback toàn bộ thao tác khi có lỗi ngữ nghĩa**.

### 10.3. Timeout và nguy cơ thực thi nhiều lần

Giả sử một sự kiện hợp lệ khiến ứng dụng tăng bộ đếm:

```redis
BITFIELD metrics:counts OVERFLOW FAIL INCRBY u8 #0 1
```

Redis có thể đã thực thi và tăng `10 → 11`, nhưng phản hồi bị mất. Nếu client retry cùng lệnh, Redis sẽ tăng tiếp `11 → 12`. Không chế độ nào trong `WRAP`, `SAT` hoặc `FAIL` tự bảo đảm **một phép cộng cho mỗi sự kiện nghiệp vụ**.

Đặc biệt:

- `WRAP` có thể quay vòng nhiều lần.
- `SAT` có thể che giấu việc cùng sự kiện bị tính nhiều lần khi đã chạm trần.
- `FAIL` chỉ ngăn **tràn miền số**, không phát hiện event ID đã xử lý trước đó.

Đối với dữ liệu cần chính xác, nên mang **request/event ID ổn định** qua mọi lần retry và có cơ chế chống trùng được kiểm tra cùng lúc với phép ghi. Có thể dùng Lua/Redis Function hoặc nguồn dữ liệu bền vững phù hợp. Đọc lại bitfield sau timeout không đủ chứng minh phép tăng nào đã được thực thi vì các client khác có thể đã cập nhật cùng trường.

## 11. Chọn chế độ theo ý nghĩa nghiệp vụ

| Tình huống | Chế độ nên cân nhắc | Lý do |
| --- | --- | --- |
| Bộ đếm tuần hoàn từ 0 đến 15, sau 15 quay về 0 | `WRAP` | Quay vòng là yêu cầu đã định nghĩa |
| Độ sáng màn hình 0–255 | `SAT` | Không vượt phạm vi giá trị hợp lệ |
| Chỉ số mức độ cảnh báo 0–7 | `SAT` hoặc `FAIL` | SAT chặn biên; FAIL cho ứng dụng phát hiện lần vượt |
| Số lượt còn lại không được âm | `FAIL`, kèm kiểm tra nghiệp vụ | Tránh từ 0 trừ 1 thành 255 |
| Số người đang sử dụng tài nguyên có giới hạn | `FAIL` hoặc kiểm tra nguyên tử | Cần xử lý rõ khi không còn chỗ |
| Số dư, tích điểm tài chính | Thường không nên chỉ dựa vào bitfield | Cần ledger, idempotency, kiểm toán và bảo đảm bền vững |
| Bộ đếm phục vụ thống kê gần đúng | Phụ thuộc ý nghĩa trần và việc mất số liệu | Xác định rõ sai số và hành vi khi tràn |

`SAT` là cách “chặn”, còn `FAIL` là cách “báo không áp dụng cập nhật”. Trong nhiều hệ thống có giới hạn kinh doanh, **phát hiện việc vượt ngưỡng** quan trọng không kém việc giữ giá trị trong miền hợp lệ.

## 12. Thiết kế kiểm tra kết quả ở Java

Tùy thư viện như Jedis, Lettuce hoặc Spring Data Redis, phương thức dựng lệnh `BITFIELD` và kiểu phản hồi có thể khác nhau. Tuy vậy, kết quả ở mức Redis vẫn là một dãy theo thứ tự `GET`/`SET`/`INCRBY`; với `OVERFLOW FAIL`, **một vị trí có thể là null**.

Ví dụ dưới đây mô hình hóa ranh giới một Redis client bằng interface nhỏ để tập trung vào việc **xử lý null**, không gán một chữ ký API chưa xác minh cho thư viện cụ thể:

```java
import java.util.List;
import java.util.Objects;

public final class BoundedCounterService {
    // Adapter thực tế sẽ gửi:
    // BITFIELD key OVERFLOW FAIL INCRBY u8 #0 1
    // và giải mã phần tử trả về thành Long hoặc null.
    public interface BitfieldGateway {
        List<Long> executeIncrementU8Fail(String key, int fieldIndex, long delta);
    }

    private final BitfieldGateway gateway;

    public BoundedCounterService(BitfieldGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public long incrementOrReject(String key, int fieldIndex) {
        if (fieldIndex < 0) {
            throw new IllegalArgumentException("fieldIndex must be >= 0");
        }

        List<Long> values = gateway.executeIncrementU8Fail(key, fieldIndex, 1);
        if (values == null || values.size() != 1) {
            throw new IllegalStateException("Unexpected BITFIELD response");
        }

        Long updatedValue = values.get(0);
        if (updatedValue == null) {
            throw new IllegalStateException("Counter overflow: update rejected");
        }
        return updatedValue;
    }
}
```

Đoạn code có mục đích minh họa giao diện ứng dụng; để chạy thật phải viết adapter chuyển `fieldIndex` thành offset `#n`, gửi lệnh Redis và ánh xạ phản hồi phù hợp với version client đang dùng.

Những lưu ý khi triển khai:

1. **Không tự ép `nil` thành `0`.** `0` có thể là giá trị hợp lệ của trường; `nil` biểu thị cập nhật tràn đã bị từ chối.
2. Một mảng phản hồi có nhiều vị trí `nil` khi một lời gọi chứa nhiều thao tác. Phải giữ nguyên thứ tự và vị trí, không lọc null làm sai lệch ánh xạ.
3. Không coi kết quả `SET` là giá trị mới.
4. Các exception về mạng/timeout khác với `nil` của `OVERFLOW FAIL`; timeout có thể để lại kết quả không xác định, cần xử lý retry theo idempotency.
5. Java có `int`/`long` với biên cụ thể; không dùng ép kiểu mặc định thay thế quy tắc `uN`/`iN` đã định nghĩa tại Redis.

### 12.1. Khi cần kiểm tra nhiều bộ đếm như một nghiệp vụ

Giả sử muốn tăng hai trường, nhưng chỉ chấp nhận nếu **cả hai còn chỗ**. Hai subcommand `INCRBY` dưới `OVERFLOW FAIL` không tự cung cấp quy tắc “all-or-nothing”:

```redis
BITFIELD counters OVERFLOW FAIL INCRBY u4 #0 1 INCRBY u4 #1 1
```

Nếu trường `#0` đang là `15` còn `#1` đang là `10`, phản hồi có thể là `[nil,11]`: trường thứ hai vẫn đã tăng. Để giữ bất biến toàn bộ, cần kiểm tra điều kiện cả hai trường **trước** khi ghi chúng trong cùng một phạm vi thao tác máy chủ, ví dụ Lua script/Redis Function thiết kế cẩn thận hoặc mô hình dữ liệu phù hợp hơn.

## 13. TTL, bộ nhớ và giới hạn biểu diễn

### 13.1. Key của BITFIELD vẫn là String

```redis
BITFIELD demo:ttl:bitfield SET u8 #0 250
EXPIRE demo:ttl:bitfield 600
BITFIELD demo:ttl:bitfield OVERFLOW SAT INCRBY u8 #0 20
TTL demo:ttl:bitfield
TYPE demo:ttl:bitfield
```

Vì dữ liệu bitfield nằm trong một Redis String, TTL thông thường áp dụng ở **cấp key**. Các thao tác ghi vào phần của String bằng `BITFIELD` thường giữ nguyên TTL đã gắn cho key; chúng không tạo một TTL riêng cho từng trường số nguyên. `TYPE` trả `string`.

Khi key hết hạn, toàn bộ các trường bitfield biến mất; lần `INCRBY` tiếp theo có thể tạo String mới và coi các bit chưa có là `0`. Nếu bộ đếm có tính lịch sử hoặc nghiệp vụ, phải tính đến TTL, eviction, restart và replication khi thiết kế.

### 13.2. Offset lớn có thể làm String phình to

`BITFIELD` đánh địa chỉ theo bit. Truy cập `SET`/`INCRBY` đến vùng rất xa cuối String có thể khiến Redis cấp phát bộ nhớ cho toàn bộ phần khoảng trống, được điền các bit `0`.

Ví dụ minh họa nguy cơ:

```text
BITFIELD key SET u8 #0 1         → cần khoảng 1 byte
BITFIELD key SET u8 #1000000 1   → vị trí xa, có thể cần ~1 MB String
```

Đây là lý do không dùng trực tiếp một user ID tùy ý làm offset nếu không kiểm soát miền giá trị. Với dữ liệu phân tán hoặc ID rất thưa, cân nhắc Hash, Sorted Set, nhiều key phân đoạn hoặc cơ chế khác.

### 13.3. Trộn encoding làm lệch cách hiểu dữ liệu

Nếu cùng vùng bit được ghi là `u8` rồi đọc là `i8`, giá trị số có thể khác mà bit vẫn như cũ. Nếu chương trình thay đổi độ rộng từ `u4` sang `u8` nhưng vẫn dùng `#1`, vị trí cũng thay đổi. **Cần version/schema rõ ràng** cho các trường trong String; Redis không bảo vệ ứng dụng khỏi việc diễn giải sai encoding.

`BITFIELD_RO` (Redis 6.0 trở lên) là biến thể chỉ đọc cho `GET`, thích hợp khi truy vấn read-only và các trường hợp dùng replica. Chế độ tràn không có ý nghĩa với `BITFIELD_RO` vì không có thao tác `SET` hoặc `INCRBY`.

## 14. Kiểm thử ba chế độ một cách quyết định

Các bài kiểm thử nên tạo **key riêng cho từng kịch bản** hoặc xóa/đặt lại giá trị ban đầu để tránh tác động của phép thử trước.

### 14.1. Ma trận biên cho u4

| Giá trị cũ | Increment | WRAP | SAT | FAIL |
| ---: | ---: | ---: | ---: | --- |
| 14 | 1 | 15 | 15 | 15 |
| 15 | 1 | 0 | 15 | `nil`, giữ 15 |
| 0 | -1 | 15 | 0 | `nil`, giữ 0 |
| 3 | -2 | 1 | 1 | 1 |
| 14 | 20 | 2 | 15 | `nil`, giữ 14 |

Các giá trị WRAP ở bảng được tính theo modulo `16`. Những ô `nil` chỉ là phản hồi của thao tác bị tràn; muốn xác minh trạng thái không thay đổi, đọc tiếp bằng `GET`.

### 14.2. Ma trận biên cho i8

| Giá trị cũ | Increment | WRAP | SAT | FAIL |
| ---: | ---: | ---: | ---: | --- |
| 126 | 1 | 127 | 127 | 127 |
| 127 | 1 | -128 | 127 | `nil`, giữ 127 |
| -128 | -1 | 127 | -128 | `nil`, giữ -128 |
| -120 | -20 | 116 | -128 | `nil`, giữ -120 |
| -10 | 20 | 10 | 10 | 10 |

Ví dụ `-120 - 20 = -140`; khi WRAP trong miền `i8`, giá trị trở thành `116`.

### 14.3. Quy trình test bằng redis-cli

Một cách kiểm tra `FAIL` khi bị tràn:

```redis
DEL test:bf:fail
BITFIELD test:bf:fail SET u4 0 15
BITFIELD test:bf:fail OVERFLOW FAIL INCRBY u4 0 1
BITFIELD test:bf:fail GET u4 0
```

Kỳ vọng lần lượt: `[0]`, `[nil]` và `[15]`. Việc Redis không ném lỗi cấp lệnh trong lần `OVERFLOW FAIL` là bình thường; dấu hiệu từ chối nằm ở **phần tử nil**.

Một cách kiểm tra `SAT`:

```redis
DEL test:bf:sat
BITFIELD test:bf:sat SET i8 0 127
BITFIELD test:bf:sat OVERFLOW SAT INCRBY i8 0 1
BITFIELD test:bf:sat GET i8 0
```

Kỳ vọng `[0]`, `[127]`, `[127]`.

Một cách kiểm tra `WRAP`:

```redis
DEL test:bf:wrap
BITFIELD test:bf:wrap SET i8 0 127
BITFIELD test:bf:wrap OVERFLOW WRAP INCRBY i8 0 1
BITFIELD test:bf:wrap GET i8 0
```

Kỳ vọng `[0]`, `[-128]`, `[-128]`.

### 14.4. Kiểm thử đồng thời và retry

Để kiểm tra hai khía cạnh khác nhau:

1. **Tính nguyên tử phép tăng:** cho nhiều worker gửi phép `INCRBY` độc lập trong phạm vi không tràn, xác nhận kết quả cuối bằng tổng số lần *đã thực thi*; tránh mô phỏng bằng cặp `GET` rồi `SET`.
2. **Bảo vệ biên số:** bắt đầu sát trần/sàn, gửi nhiều increment có thể tràn; xác minh `WRAP`/`SAT`/`FAIL` tạo kết quả trong miền như bảng.
3. **Chống xử lý trùng:** mô phỏng trường hợp Redis đã thực thi nhưng phản hồi bị mất rồi ứng dụng retry. Xác minh cơ chế idempotency riêng, vì `FAIL` không chống duplicate khi còn miền giá trị.
4. **Batch bị tràn một phần:** kiểm tra `[nil, giá trị thành công]`; bảo đảm adapter Java không hiểu lầm cả batch là thất bại hoàn toàn hoặc thành công hoàn toàn.

Các bài test này nên chạy với key riêng trong môi trường cô lập; không cần chỉnh đồng hồ Redis hoặc xóa dữ liệu sản xuất.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách tránh |
| --- | --- | --- |
| Coi `u8` chứa được 256 | Tràn khi giá trị toán học bằng 256 | Nhớ miền `0..255` |
| Dùng modulo `2^N-1` cho WRAP | Sai kết quả quay vòng | Dùng modulo `2^N` |
| Coi `i8` có miền `-127..127` | Sai biên âm | Miền đúng là `-128..127` |
| Mong WRAP luôn giữ số không âm | Signed có thể chuyển thành số âm | Kiểm tra encoding `iN`/`uN` |
| Hiểu SAT trả lỗi khi chạm trần | Bỏ qua việc giá trị bị chặn | SAT trả giá trị biên; nếu cần báo vượt ngưỡng, dùng FAIL/logic bổ sung |
| Hiểu FAIL ném exception cho toàn BITFIELD | Bỏ sót `nil` trong mảng phản hồi | Kiểm tra từng phần tử |
| Tin rằng FAIL rollback cả batch | Một số trường vẫn bị cập nhật | Kiểm tra tất cả điều kiện trước khi ghi nếu cần all-or-nothing |
| Coi `SET` trả giá trị sau khi ghi | Ứng dụng đọc nhầm dữ liệu | SET trả giá trị **cũ**, INCRBY trả giá trị **mới** |
| Cho rằng OVERFLOW giữ trên connection | Lần gọi sau mặc định quay về WRAP | Khai báo rõ trong mỗi lời gọi |
| Dùng `#1` như bit offset 1 | Ghi sai vùng bit | `#1` = độ rộng encoding × 1 |
| Retry `INCRBY` sau timeout vô điều kiện | Một sự kiện có thể được cộng nhiều lần | Dùng request ID và chống trùng |
| Dùng BITFIELD cho offset rất thưa | String phình to | Kiểm soát offset và chọn kiểu dữ liệu phù hợp |

## 16. Bài tập tự kiểm tra

**Bài 1 — Miền biểu diễn.** Trường `u5` và `i5` lưu những giá trị nguyên nào?

**Đáp án:** `u5` lưu từ `0` đến `31`; `i5` lưu từ `-16` đến `15`.

**Bài 2 — WRAP.** Trường `u3` đang là `7`. Chạy `BITFIELD key OVERFLOW WRAP INCRBY u3 #0 2` thì trả gì?

**Đáp án:** `1`, vì `7+2=9` và `9 mod 8 = 1`.

**Bài 3 — SAT.** Trường `i4` đang là `-7`. Chạy `INCRBY i4 #0 -5` dưới `SAT`.

**Đáp án:** `-8`, vì miền `i4` là `[-8,7]`.

**Bài 4 — FAIL.** Trường `u4` đang là `15`. Chạy `OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0`. Mảng trả về là gì?

**Đáp án:** `[nil,15]`. Phép tăng bị từ chối; `GET` sau đó vẫn thấy `15`.

**Bài 5 — SET với SAT.** Trường `u4` đang là `5`. Chạy `OVERFLOW SAT SET u4 #0 20 GET u4 #0`.

**Đáp án:** `[5,15]`. `SET` trả giá trị cũ `5`, còn `GET` trả giá trị sau chặn trần `15`.

**Bài 6 — Phạm vi OVERFLOW.** Lời gọi thứ nhất dùng `OVERFLOW FAIL` rồi nhận `nil`. Lời gọi thứ hai chỉ có `INCRBY u4 #0 1` khi giá trị vẫn là `15`. Lời gọi thứ hai dùng chính sách nào?

**Đáp án:** `WRAP` mặc định, nên kết quả là `0`. Chế độ không được giữ giữa hai lời gọi.

**Bài 7 — Batch hai trường.** Trường `#0` là `15`, trường `#1` là `8` (đều `u4`). Dùng `OVERFLOW FAIL INCRBY u4 #0 1 INCRBY u4 #1 1` thì xảy ra điều gì?

**Đáp án:** Phản hồi `[nil,9]`; trường đầu giữ `15`, trường thứ hai được tăng lên `9`. FAIL không rollback cả batch.

**Bài 8 — Retry.** Ứng dụng nhận một sự kiện duy nhất, gửi `INCRBY u8 #0 1` khi trường đang là `10`. Redis thực thi nhưng phản hồi mất. Ứng dụng gửi lại. Nếu cả hai lần được áp dụng, kết quả là bao nhiêu, và `FAIL` có ngăn được không?

**Đáp án:** `12`. `FAIL` không giúp vì cả hai phép tăng đều nằm trong miền `u8`. Cần chống trùng theo event/request ID.

**Bài 9 — Lựa chọn.** Một bộ đếm 4 bit cần quay về 0 sau 15 nên chọn chế độ nào? Một đại lượng an toàn phải từ chối vượt 15 nên chọn chế độ nào?

**Đáp án:** Bộ đếm tuần hoàn chọn `WRAP`; đại lượng cần báo từ chối chọn `FAIL` và kiểm tra phần tử nil. Nếu chỉ muốn chặn ở biên mà không báo riêng, `SAT` có thể phù hợp.

## 17. Checklist trước khi đưa BITFIELD vào ứng dụng

- [ ] Đã định nghĩa cụ thể cho mỗi trường: encoding `uN`/`iN`, độ rộng, offset, đơn vị và miền nghiệp vụ.
- [ ] Đã biết signed hỗ trợ tối đa 64 bit và unsigned tối đa 63 bit trong `BITFIELD`.
- [ ] Đã chọn rõ `WRAP`, `SAT` hay `FAIL` cho từng cập nhật nhạy cảm với biên.
- [ ] Đã kiểm tra cả overflow và underflow; bao gồm increment âm.
- [ ] Không nhầm `SET` trả giá trị cũ với `INCRBY` trả giá trị mới.
- [ ] Khi dùng FAIL, adapter xử lý nil/null theo **đúng vị trí** trong mảng phản hồi.
- [ ] Khi có nhiều subcommand, đã xác định chính sách nào áp dụng đến đâu và không kỳ vọng rollback toàn batch.
- [ ] Không giả định chế độ OVERFLOW được giữ qua các lần gọi.
- [ ] Đã phân biệt tính nguyên tử của lệnh với idempotency của sự kiện nghiệp vụ.
- [ ] Đã xét String được tự mở rộng theo offset, chi phí bộ nhớ, TTL, eviction và failover.
- [ ] Kiểm thử các giá trị sát min/max, giá trị ngoài miền của SET, và lệnh chứa nhiều subcommand.
- [ ] Đã chọn nguồn dữ liệu bền vững/kiểm toán riêng nếu bộ đếm có giá trị tài chính hay tác động nghiệp vụ quan trọng.

**Ghi nhớ:** `WRAP` quay vòng trong miền `N` bit, `SAT` chặn tại biên, còn `FAIL` giữ nguyên trường bị tràn và trả `nil` cho thao tác đó. `OVERFLOW` chỉ điều chỉnh các `SET`/`INCRBY` ở phía sau trong **cùng lời gọi BITFIELD**. Hiểu đúng miền số, vị trí phản hồi và ranh giới nguyên tử giúp sử dụng bitfield nhỏ gọn mà vẫn tránh những sai lệch khó phát hiện trong ứng dụng Redis.

## Tài liệu tham khảo

- [Redis — BITFIELD: cú pháp, encoding và overflow](https://redis.io/docs/latest/commands/bitfield/)
- [Redis — Bitfields: các ví dụ thao tác](https://redis.io/docs/latest/develop/data-types/strings/bitfields/)
- [Redis — BITFIELD_RO: biến thể chỉ đọc](https://redis.io/docs/latest/commands/bitfield_ro/)
