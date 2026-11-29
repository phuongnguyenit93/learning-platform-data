# Dung lượng theo miền chỉ số và rủi ro cấp phát lớn

## 1. Vấn đề cốt lõi: một bit ở xa có thể khiến Redis cấp phát hàng trăm MiB

Trong Redis, **bitmap** không phải một kiểu dữ liệu độc lập như Hash hay Sorted Set. Các lệnh `SETBIT`, `GETBIT`, `BITCOUNT` và `BITOP` thao tác trên các **bit của một Redis String**. Tương tự, `BITFIELD` cho phép đọc/ghi các trường số nguyên có độ rộng bit xác định ngay bên trong String. Vì vậy, bitmap và bitfield tận dụng khả năng lưu dãy byte gọn của Redis, nhưng cũng chịu giới hạn dung lượng và đặc điểm cấp phát của String.

Điểm quan trọng nhất của bài học thuộc chương *Bitmap và Bitfield*:

> **Dung lượng bitmap dạng String phụ thuộc vào chỉ số bit cao nhất đã ghi, không phụ thuộc vào số bit đang bằng 1.**

Giả sử ứng dụng đánh dấu người dùng đã đăng nhập:

~~~redis
SETBIT active:today 3 1
~~~

Lệnh chỉ phải lưu ít nhất một byte. Nhưng nếu lấy một ID người dùng rất lớn làm offset:

~~~text
SETBIT active:today 1000000000 1
~~~

Redis có thể phải mở rộng String tới **125.000.001 byte**, xấp xỉ **119,2 MiB**, dù mới có **một** bit được bật. Ví dụ thứ hai chỉ nhằm minh họa rủi ro; **không chạy trên Redis dùng chung hoặc production**.

Chi phí có thể xuất hiện ở RAM, cấp phát/khởi tạo byte, thời gian xử lý lệnh, snapshot, replication, sao lưu và khả năng phục hồi sau sự cố. Nếu một API nhận offset không kiểm soát từ người dùng, một giá trị đầu vào bất thường có thể gây áp lực bộ nhớ nghiêm trọng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tính đúng số byte cần thiết từ **miền chỉ số bit**, kể cả khi rất ít bit bằng 1.
2. Phân biệt `GETBIT` đọc ngoài phạm vi với `SETBIT` hoặc `BITFIELD SET` ghi tại offset lớn.
3. Hiểu giới hạn Redis String, byte order và offset trong `BITFIELD`.
4. Dự toán rủi ro với bitmap theo ngày, theo tenant hoặc theo user ID thưa.
5. Chọn cách ánh xạ ID dày đặc, phân vùng, TTL và cơ chế giới hạn đầu vào.
6. Chẩn đoán **big key**, độ trễ và phát sinh bộ nhớ bằng các lệnh Redis và ví dụ Java.

## 2. Bitmap Redis được lưu dưới dạng String

Redis đánh số bit từ **0**, bắt đầu ở bit có trọng số cao nhất (*most significant bit*) của byte đầu tiên. Mỗi byte chứa 8 bit:

~~~text
Chỉ số bit:      0  1  2  3  4  5  6  7 | 8  9 10 11 12 13 14 15
Byte index:      <--------- byte 0 ---->|<---------- byte 1 ---->
Giá trị ban đầu: 0  0  0  0  0  0  0  0 | 0  0  0  0  0  0  0  0
~~~

Ví dụ trên một key thử nghiệm:

~~~redis
SETBIT lab:bitmap:layout 0 1
# (integer) 0 - bit cũ

SETBIT lab:bitmap:layout 7 1
# (integer) 0

SETBIT lab:bitmap:layout 8 1
# (integer) 0

GETBIT lab:bitmap:layout 0
# (integer) 1

GETBIT lab:bitmap:layout 1
# (integer) 0

GETBIT lab:bitmap:layout 7
# (integer) 1

GETBIT lab:bitmap:layout 8
# (integer) 1

STRLEN lab:bitmap:layout
# (integer) 2

BITCOUNT lab:bitmap:layout
# (integer) 3
~~~

Hai byte của value lần lượt có dạng nhị phân:

~~~text
byte 0: 10000001  (0x81)
byte 1: 10000000  (0x80)
~~~

Redis vẫn báo `TYPE lab:bitmap:layout` là `string`, không phải `bitmap`. Vì dữ liệu chứa byte tùy ý, không nên coi `GET lab:bitmap:layout` là văn bản UTF-8 hợp lệ hoặc đưa trực tiếp value qua một bộ giải mã văn bản.

### Đừng nhầm số bit bằng 1 với số byte đã cấp phát

`BITCOUNT` trả **số bit bằng 1** trong String. `STRLEN` trả **độ dài String theo byte**. Hai đại lượng khác nhau:

- Một bitmap dài 100 byte có thể chứa **0** bit bằng 1.
- Một bitmap dài 100 byte có thể chứa **800** bit bằng 1.
- Hai bitmap có cùng `BITCOUNT = 1` vẫn có thể khác nhau hàng triệu lần về độ dài nếu bit duy nhất nằm ở offset khác nhau.

`BITCOUNT` không phải lệnh đo bộ nhớ Redis. `STRLEN` cũng chỉ đo độ dài payload; RAM thực tế còn gồm tên khóa, metadata và overhead bộ cấp phát.

## 3. Công thức dung lượng từ offset cao nhất

Gọi `m` là chỉ số bit **lớn nhất đã được ghi** (offset bắt đầu từ 0) trong một bitmap đang tồn tại. Dung lượng payload String tối thiểu để chứa bit đó là:

\[
\operatorname{bytes}(m) =
\left\lceil\frac{m+1}{8}\right\rceil
= \left\lfloor\frac{m}{8}\right\rfloor+1.
\]

Nếu một miền có đúng `N` chỉ số dày đặc từ `0` đến `N-1`, dung lượng khi dùng đủ miền là:

\[
\operatorname{bytes}(N)=\left\lceil\frac{N}{8}\right\rceil.
\]

Hai công thức trông giống nhau nhưng phải xác định chính xác đầu vào là **offset lớn nhất** hay **số lượng phần tử được đánh chỉ số liên tiếp**.

### Bảng tính theo offset ghi lớn nhất

| Offset lớn nhất được ghi | Byte tối thiểu của value | Minh họa |
|---:|---:|---|
| `0` | 1 | Một bit đầu tiên vẫn dùng một byte |
| `7` | 1 | Đủ tám bit trong byte 0 |
| `8` | 2 | Chạm sang byte thứ hai |
| `7.999.999` | 1.000.000 | Xấp xỉ 0,95 MiB |
| `8.000.000` | 1.000.001 | Thêm đúng một byte so với hàng trước |
| `100.000.000` | 12.500.001 | Xấp xỉ 11,92 MiB |
| `1.000.000.000` | 125.000.001 | Xấp xỉ 119,21 MiB |
| `4.294.967.295` | 536.870.912 | 512 MiB: giới hạn String bitmap phổ biến |

Các số là **dung lượng payload tối thiểu**, chưa gồm overhead Redis và bộ nhớ tạm. Bảng không phải đề xuất chạy thử các offset lớn.

### Định dạng số và đơn vị

- **MB** thập phân: 1 MB = 1.000.000 byte.
- **MiB** nhị phân: 1 MiB = 1.048.576 byte.
- 512 MiB = 536.870.912 byte.

Vì thế một payload 125.000.001 byte tương đương khoảng **125 MB**, nhưng chỉ khoảng **119,21 MiB**. Khi dự toán `maxmemory` hoặc dung lượng replica, phải thống nhất đơn vị.

## 4. Giới hạn và sự nguy hiểm của offset rất cao

Các Redis String thông dụng có giới hạn value tối đa **512 MiB**. Với `SETBIT`, miền offset bit hợp lệ truyền thống là:

~~~text
0 .. 2^32 - 1
= 0 .. 4,294,967,295
~~~

Bit cuối ở offset `2^32 - 1` nằm trong byte thứ `536.870.912`, tức cần một String payload tối đa khoảng 512 MiB. Những môi trường Redis/managed service có phiên bản hoặc giới hạn riêng cần được kiểm tra trước khi vận hành; **không dùng giới hạn kỹ thuật làm hạn mức nghiệp vụ**.

Một lệnh viết ở offset lớn có thể:

1. Yêu cầu Redis mở rộng value String đến byte chứa bit đó.
2. Làm vùng mới mở rộng có giá trị **0** ở các bit chưa được ghi.
3. Tiêu thụ RAM cho toàn khoảng từ đầu String đến vị trí được ghi.
4. Gây tăng đột biến độ trễ do cấp phát và khởi tạo vùng nhớ.
5. Thất bại nếu vượt giới hạn hoặc không đủ bộ nhớ; không được giả định ứng dụng sẽ luôn nhận thành công.

Ví dụ chỉ mang tính giải thích:

~~~text
Trước:
  bitmap có 1 byte, offset 0..7

Ghi SETBIT key 8000000 1:
  cần floor(8000000 / 8) + 1 = 1,000,001 byte
  hàng triệu bit ở giữa vẫn có giá trị 0

Số bit bằng 1 sau lệnh:
  có thể chỉ tăng từ 1 lên 2

Dung lượng payload:
  tăng từ 1 byte lên trên 1 MB
~~~

### SETBIT có chi phí O(1) không?

Redis mô tả `SETBIT` là thao tác điển hình có độ phức tạp O(1) ở mức vị trí bit. Nhưng **khi String chưa đủ dài, mở rộng tới một offset xa có thể tốn thời gian theo lượng bộ nhớ mới cấp phát**. Không được suy rằng lần ghi đầu vào offset một tỷ luôn nhanh như lần ghi vào offset 5.

Ở môi trường production, hãy đo cả latency p95/p99, bộ nhớ đỉnh, tải CPU và ảnh hưởng với các client khác, thay vì chỉ dựa trên độ phức tạp trung bình của lệnh.

## 5. GETBIT đọc xa không tương đương SETBIT ghi xa

Một sự khác biệt giúp chẩn đoán và bảo vệ dữ liệu:

~~~redis
GETBIT lab:bitmap:never-created 8000000
# (integer) 0

EXISTS lab:bitmap:never-created
# (integer) 0
~~~

Đọc một bit ở ngoài String hiện có trả `0`, **không tạo hay mở rộng khóa**. Đối với String ngắn, một bit nằm ngoài chiều dài của String cũng được xem như bằng 0 khi đọc:

~~~redis
SETBIT lab:bitmap:small 1 1
STRLEN lab:bitmap:small
# (integer) 1

GETBIT lab:bitmap:small 8000000
# (integer) 0

STRLEN lab:bitmap:small
# (integer) 1 - không tăng do GETBIT
~~~

Trong khi đó, ghi:

~~~redis
SETBIT lab:bitmap:small 8000000 1
~~~

sẽ yêu cầu mở rộng value. **Không thực hiện lệnh ghi này trên instance dùng chung**; chỉ thử trong lab có hạn mức đã dự toán và được kiểm soát.

Tương tự, `BITFIELD_RO` chỉ đọc và không làm thay đổi value. Với `BITFIELD`, các tiểu lệnh `SET` và `INCRBY` có thể mở rộng String khi target ở vị trí xa. Đọc ra `0` không có nghĩa bit “đã từng được tạo”; đó có thể đơn giản là vùng chưa tồn tại.

## 6. Xóa bit không tự thu nhỏ String

Giả sử một bitmap đã mở rộng đến 1.000.001 byte, rồi ứng dụng xóa bit cuối:

~~~redis
SETBIT lab:bitmap:large 8000000 0
~~~

Phép ghi `0` **không mặc nhiên cắt giảm độ dài String** về một byte. Redis vẫn có thể giữ các byte `0` ở cuối, dù:

~~~redis
BITCOUNT lab:bitmap:large
# Có thể bằng 0 nếu mọi bit đã được xóa
~~~

`BITCOUNT = 0` không có nghĩa Redis đang dùng **0 byte** payload. Hãy phân biệt:

| Quan sát | Câu hỏi được trả lời |
|---|---|
| `BITCOUNT key` | Có bao nhiêu bit bằng 1? |
| `STRLEN key` | Value String hiện có bao nhiêu byte? |
| `MEMORY USAGE key` | Redis ước tính tốn bao nhiêu RAM cho key/value? |
| `EXISTS key` | Khóa có đang tồn tại không? |
| `TTL key` | Khóa có expiry hay không và còn bao lâu? |

Nếu muốn thực sự thu hồi tài nguyên, ứng dụng cần thiết kế quy trình **thay thế value**, chuyển miền chỉ số, xóa khóa khi hết vòng đời hoặc dùng kiểu dữ liệu khác. `DEL`/`UNLINK` xóa **toàn khóa**, không chỉ các bit `0`. Chỉ xóa sau khi đã xác nhận quyền sở hữu và khả năng phục hồi dữ liệu.

## 7. BITFIELD: nhiều giá trị nhỏ trong cùng một String

`BITFIELD` cho phép đóng gói các số nguyên với độ rộng bit tùy chọn vào Redis String:

~~~text
BITFIELD key [GET type offset] [SET type offset value]
             [INCRBY type offset increment] [OVERFLOW WRAP|SAT|FAIL]
~~~

Ví dụ đóng gói hai số nguyên không dấu 4 bit:

~~~redis
BITFIELD lab:bitfield:packed SET u4 0 10 SET u4 4 3
# Hai kết quả là giá trị cũ của từng field, ban đầu thường là 0

BITFIELD_RO lab:bitfield:packed GET u4 0 GET u4 4
# Lần lượt: 10 và 3

STRLEN lab:bitfield:packed
# (integer) 1
~~~

Byte đầu có biểu diễn:

~~~text
1010 0011
^^^^ ^^^^
 u4   u4
 10    3
~~~

Với `BITFIELD`:

- `uN` là số **không dấu** độ rộng `N` bit; ví dụ `u3` chứa giá trị từ `0` đến `7`.
- `iN` là số **có dấu** theo biểu diễn phù hợp độ rộng bit; ví dụ `i4` biểu diễn từ `-8` đến `7`.
- Các phiên bản Redis phổ biến hỗ trợ trường không dấu tới 63 bit và trường có dấu tới 64 bit; cần kiểm tra tính tương thích của server/client.
- `offset` là **vị trí bit**, không phải chỉ số byte.
- Mỗi tiểu lệnh có thể thao tác một vùng bit; nhiều trường chồng lấn nhau sẽ gây tác dụng phụ khó hiểu.

### Offset tuyệt đối và offset theo chỉ số field

`BITFIELD` cho phép viết offset dưới dạng một số bit trực tiếp hoặc tiền tố `#`:

~~~redis
BITFIELD lab:bitfield:packed GET u4 4
BITFIELD lab:bitfield:packed GET u4 #1
~~~

Hai lệnh truy cập cùng vùng vì `#1` nghĩa là field số 1, với vị trí bit được tính bằng `1 × 4 = 4`. Tổng quát:

\[
\operatorname{bitOffset} = \operatorname{fieldIndex}\times\operatorname{fieldWidth}.
\]

**Sai lầm phổ biến:** dùng `#1000000` với `u8` rồi tưởng đó là bit thứ một triệu. Thực tế đây là field thứ một triệu, ở **bit offset 8.000.000**. Nếu ghi, String phải chứa **ít nhất 1.000.001 byte**.

## 8. Dự toán dung lượng BITFIELD từ chiều rộng và chỉ số

Giả sử mỗi user có một trạng thái mã hóa bằng `u3`, gồm 3 bit cho các giá trị `0..7`. Nếu dùng index dày đặc từ `0` đến `N-1`, số bit cần để chứa mọi field:

\[
\operatorname{bits} = 3N,\qquad
\operatorname{bytes}=\left\lceil \frac{3N}{8}\right\rceil.
\]

Với `N = 1.000.000` user, payload tối thiểu là:

~~~text
3 × 1,000,000 = 3,000,000 bit
ceil(3,000,000 / 8) = 375,000 byte
~~~

Nhưng nếu index lớn nhất là **một tỷ**, dù chỉ ghi một field, vị trí field vẫn có thể là hàng tỷ bit:

\[
\operatorname{bytesForField}(i,w)
= \left\lceil\frac{w(i+1)}{8}\right\rceil,
\]

với `i` là chỉ số field bắt đầu từ 0 và `w` là số bit/field.

Không nên quên:

1. `BITFIELD SET` hoặc `INCRBY` tại vị trí xa có thể mở rộng String.
2. Một giá trị 0 cũng chiếm không gian khi được ghi tại offset xa.
3. Khoảng trống giữa các field vẫn phải có byte trong String.
4. Các trường có số bit không chia hết cho 8 có thể nằm trên ranh giới hai byte; tính bằng **bit**, không làm tròn từng field lên byte riêng.
5. Công thức payload chỉ là cận dưới của RAM. Khi hàng triệu user phân tán vào nhiều key, metadata và allocator còn làm tổng RAM lớn hơn.

### Giới hạn offset không phải hệ số an toàn

Một tính toán cho ra vài trăm MiB không có nghĩa Redis có thể nhận thao tác một cách an toàn. Server còn cần bộ nhớ cho các khóa khác, client buffers, replication, fork/copy-on-write và các hoạt động hệ thống. Giới hạn nghiệp vụ nên thấp hơn nhiều so với giới hạn value String tối đa.

## 9. Overflow trong BITFIELD không giải quyết bài toán dung lượng

Redis cung cấp các chế độ tràn cho phép cập nhật số nguyên có độ rộng giới hạn:

~~~redis
BITFIELD lab:bitfield:counter SET u3 0 7
BITFIELD lab:bitfield:counter OVERFLOW SAT INCRBY u3 0 1
# Trả 7, vì u3 không thể vượt 7

BITFIELD lab:bitfield:counter OVERFLOW FAIL INCRBY u3 0 1
# Trả nil cho tiểu lệnh không thể tăng; dữ liệu không đổi

BITFIELD lab:bitfield:counter OVERFLOW WRAP INCRBY u3 0 1
# Trả 0 theo chế độ vòng lại
~~~

Các chế độ:

| Chế độ | Khi vượt phạm vi biểu diễn |
|---|---|
| `WRAP` | Quay vòng theo số bit của field |
| `SAT` | Bão hòa tại cận min/max |
| `FAIL` | Không áp dụng thao tác tràn, trả nil cho tiểu lệnh tương ứng |

`OVERFLOW` chỉ kiểm soát **giá trị số nguyên trong field**, không tự kiểm soát **field index** hay tổng byte String. Một phép `INCRBY u3 #1000000` vẫn có thể cần cấp phát nhiều bộ nhớ do offset lớn, dù chế độ overflow là `SAT` hoặc `FAIL`.

Trong Redis, `BITFIELD_RO` chỉ dùng cho truy vấn `GET`. Đừng dùng `BITFIELD` dạng ghi chỉ để đọc, nếu API read-only được hỗ trợ và phù hợp với ACL của ứng dụng.

## 10. Dùng ID bên ngoài làm offset: bẫy của miền thưa

Giả sử cơ sở dữ liệu cấp ID liên tục cho người dùng từ 1 đến 10 triệu. Một bitmap ngày dùng offset bằng ID có thể cần xấp xỉ:

~~~text
10,000,001 bit / 8 ≈ 1.25 MB trên mỗi ngày
~~~

Đây có thể là cách tiết kiệm bộ nhớ nếu ID gần như dày đặc và có giới hạn rõ.

Nhưng nếu ID sinh từ một hệ phân tán có khoảng trống lớn:

~~~text
userId = 12
userId = 10,000,000
userId = 1,000,000,000
~~~

việc lấy trực tiếp `userId` làm offset khiến payload phải kéo dài đến vị trí của ID lớn nhất. **Chỉ vài user thực sự hoạt động** vẫn có thể làm key rất lớn.

### ID 64 bit đặc biệt nguy hiểm nếu dùng trực tiếp

Những ID kiểu Snowflake/time-based có thể chứa hàng chục bit biểu diễn thời gian, máy chủ và sequence. ID có giá trị rất lớn không phản ánh số lượng user đang hoạt động. Dùng trực tiếp ID 64 bit làm offset có thể vượt hoàn toàn giới hạn bitmap của Redis.

Ví dụ kiểm tra an toàn phải phân biệt:

~~~text
Số người dùng trong miền: 500,000
ID lớn nhất của người dùng: 9,223,372,036,854,000
~~~

Không thể dùng `500.000` để dự toán nếu bản thiết kế thực chất dùng ID khổng lồ làm offset. Phải nhìn vào **offset lớn nhất**, không nhìn vào số member thực tế.

### Hashing ID trực tiếp vào bitmap có an toàn không?

Lấy `hash(userId) mod M` để biến ID lớn thành offset nhỏ có nguy cơ **va chạm**: hai user khác nhau có thể cùng bit. Với bitmap dùng làm bằng chứng chính xác “user đã thực hiện hành động”, va chạm có thể tạo **false positive** nghiệp vụ.

Nếu chấp nhận cấu trúc xác suất, Bloom filter là một bài toán riêng và cần tính tỷ lệ false positive. Đừng âm thầm biến một bitmap membership chính xác thành một bộ lọc hash có va chạm mà không thay hợp đồng dữ liệu.

## 11. Ánh xạ ID sang miền chỉ số dày đặc

Một cách giải quyết là xây ánh xạ ổn định:

~~~text
external user ID   ->   internal dense index
user:8192043123    ->   0
user:1273122219    ->   1
user:9918887200    ->   2
...
~~~

Sau đó:

~~~redis
SETBIT activity:2026-11-29 0 1
SETBIT activity:2026-11-29 1 1
SETBIT activity:2026-11-29 2 1
~~~

Ba user chỉ cần một byte payload của bitmap ngày. Tuy nhiên, **ánh xạ ID → index cũng tiêu tốn bộ nhớ và có vòng đời**, nên không thể chỉ báo giá thành của bitmap rồi bỏ qua mapping.

Các yêu cầu của mapping:

- **Duy nhất:** hai ID khác nhau không được nhận cùng index trong cùng miền.
- **Ổn định:** không thay index khi backend restart hoặc thay version.
- **Có thẩm quyền:** nhiều instance Java cùng cấp index cần một nguồn cấp số/transaction an toàn.
- **Khôi phục được:** nếu mapping mất mà bitmap còn, hệ thống không thể biết bit nào thuộc user nào.
- **Có ranh giới:** xác định tập index theo tenant, cohort, thời gian hoặc shard.
- **Có chính sách tái sử dụng:** không cấp lại index cũ khi các bitmap còn phụ thuộc index ấy, trừ khi đã xử lý toàn bộ dữ liệu liên quan.

Redis `INCR` có thể cấp một số thứ tự, nhưng phép cấp index và ghi mapping phải được thiết kế để tránh trùng, rơi vào khoảng trống khó kiểm soát hoặc mất ánh xạ khi lỗi giữa các bước. Một số khoảng trống nhỏ không nguy hiểm như một ID nhảy hàng tỷ; quan trọng là **giới hạn offset** có thể dự báo và được duy trì.

## 12. Phân vùng bitmap để hạn chế độ dài của từng key

Khi miền chỉ số lớn, có thể chia thành các **bucket** cố định. Gọi `B` là số bit tối đa của mỗi bucket:

\[
\operatorname{bucketId} = \left\lfloor \frac{\operatorname{index}}{B}\right\rfloor,
\qquad
\operatorname{localOffset} = \operatorname{index}\bmod B.
\]

Ví dụ chọn `B = 8.000.000` bit, tương đương tối đa **1.000.000 byte payload/bucket** khi sử dụng đầy đủ:

~~~text
index = 8,000,005
bucketId    = floor(8,000,005 / 8,000,000) = 1
localOffset = 8,000,005 mod 8,000,000 = 5

key    = active:2026-11-29:bucket:1
offset = 5
~~~

Ứng dụng không gọi `SETBIT active:2026-11-29 8000005 1` trên một key chung, mà gọi:

~~~redis
SETBIT active:2026-11-29:bucket:1 5 1
~~~

Khi cần số người hoạt động trên toàn bộ miền, có thể tính tổng `BITCOUNT` của các bucket **nếu mỗi user được ánh xạ đúng một bucket và một offset**.

### Bucket không tự chữa dữ liệu quá thưa

Phân bucket giới hạn độ dài **mỗi key** nhưng không đảm bảo tiết kiệm **tổng dung lượng** nếu mỗi ID lớn rơi vào một bucket khác và tạo nhiều key. Mỗi bucket còn có tên khóa, metadata và overhead riêng. Cần chọn đồng thời:

1. Ánh xạ ID dày đặc hoặc miền index được kiểm soát.
2. Kích thước bucket hợp lý cho truy cập và vận hành.
3. Giới hạn số bucket, ngân sách tổng RAM và TTL.
4. Cách truy vấn/tổng hợp dữ liệu trên nhiều bucket.

Việc chia bucket cũng làm phép `BITOP`/`BITCOUNT` kết hợp phức tạp hơn, vì hai bitmap chỉ so sánh bit có ý nghĩa tương đương khi dùng **cùng quy ước index và bucket**.

## 13. Bitmap theo thời gian: một key mỗi ngày, tuần hay cửa sổ?

Ứng dụng thường dùng bitmap để đánh dấu hoạt động từng ngày:

~~~text
active:2026-11-29
active:2026-11-30
active:2026-12-01
~~~

Với miền `10.000.000` index dày đặc, một key đầy đủ chứa khoảng **1.250.000 byte**, và 365 key như vậy có payload khoảng **456.250.000 byte** (xấp xỉ **435,1 MiB**), chưa tính overhead, replica và các bản copy trong persistence.

Nếu thay bằng offset rất cao gần một tỷ, **mỗi ngày** có thể dùng xấp xỉ 119 MiB chỉ để biểu diễn miền đó. Nhân cho hàng trăm ngày, bộ nhớ có thể lên nhiều chục GiB dù lượng user thực sự hoạt động thấp.

### Chọn khoảng thời gian theo cách truy vấn

| Thiết kế | Ưu điểm | Rủi ro |
|---|---|---|
| Một key/ngày | Truy vấn DAU, TTL từng ngày | Nhiều key trong thời gian dài |
| Một key/tháng, mỗi bit là một ngày của một user | Giảm số key, truy vấn per-user thuận tiện | Công thức index dễ sai; value có thể rất lớn |
| Một key/user, các bit là ngày trong năm | Dễ lưu lịch sử hoạt động riêng user | Rất nhiều key và metadata nếu user đông |
| Bucket theo cohort/ngày | Giới hạn payload mỗi key, phù hợp chia shard | Cần quản lý mapping và tổng hợp nhiều bucket |
| Set theo ngày | Tự nhiên cho miền user ID thưa | Có thể tốn nhiều RAM hơn bitmap dày đặc |

Đối với chỉ số ngày trong tháng, ví dụ `dayIndex ∈ [0,30]`, **không** dùng Unix timestamp tính bằng giây làm bit offset nếu mục tiêu chỉ là 31 ngày. Phải quy đổi:

~~~text
dayIndex = daysBetween(periodStart, activityDate)
~~~

Nếu dùng cửa sổ vòng (*ring buffer*) và tái sử dụng offset theo ngày `dayIndex mod W`, phải **reset hoặc phân biệt thế hệ dữ liệu** trước khi ghi ngày mới; nếu không, bit 1 của tháng trước có thể bị hiểu nhầm là hoạt động của tháng này.

### TTL theo key, không theo bit

~~~redis
EXPIRE active:2026-11-29 2592000
~~~

Lệnh trên đặt TTL cho **cả bitmap key** (30 ngày), không làm từng bit user hết hạn sau 30 ngày kể từ lúc bật. Nếu mỗi user cần thời gian hết hạn độc lập, phải thiết kế cấu trúc khác hoặc quy trình dọn có tính theo deadline.

## 14. BITCOUNT, BITPOS, BITOP: chi phí tăng theo chiều dài byte

Bitmap thường được dùng để tính MAU/DAU hoặc giao/hiệu của những ngày hoạt động:

~~~redis
BITCOUNT active:2026-11-29
BITPOS active:2026-11-29 1
BITOP AND active:both-days active:2026-11-29 active:2026-11-30
BITCOUNT active:both-days
~~~

Về logic:

- `BITCOUNT` đếm bit bằng 1 trong phạm vi dữ liệu được xét.
- `BITPOS` tìm vị trí bit đầu tiên có giá trị yêu cầu trong phạm vi quét.
- `BITOP` thực hiện `AND`, `OR`, `XOR` hoặc `NOT` trên các String bitmap và ghi String **kết quả** vào key đích.

Không phải tất cả đều là O(1):

| Lệnh | Chi phí nổi bật | Liên hệ với offset lớn |
|---|---|---|
| `SETBIT` trên String đủ dài | Thường truy cập một bit | Có thể mở rộng rất lớn nếu offset xa |
| `GETBIT` | Truy cập một bit; đọc vượt chiều dài trả 0 | Không tự mở rộng String |
| `BITCOUNT` toàn key | Quét byte để đếm bit | Value có nhiều byte 0 vẫn phải được xử lý |
| `BITPOS` | Có thể quét đến khi gặp bit mục tiêu | Key lớn, nhiều byte 0 có thể tăng công việc |
| `BITOP` | Xử lý các byte input và ghi key đích | Có thể tạo thêm String lớn |
| `BITFIELD SET/INCRBY` | Thao tác field; có thể mở rộng value | Field index lớn khiến offset tăng theo width |

### BITOP tạo thêm bộ nhớ, không chỉ tính kết quả tạm

Với `BITOP`, Redis ghi kết quả vào một String đích. Dung lượng kết quả phụ thuộc chiều dài các source; trong các phép toán nhiều key, String kết quả có độ dài tương ứng với source dài nhất. Với `NOT`, chỉ có một source.

Vì vậy, hai bitmap ngày mỗi key 100 MiB có thể kéo theo một key kết quả xấp xỉ 100 MiB nữa, trước khi tính overhead. Nếu dùng nhiều kết quả trung gian `AND`/`OR` để tính nhiều chỉ số, RAM có thể tăng mạnh.

`BITOP` không thực hiện phép toán “trên tập các user ID” một cách tự động. Bit offset ở cả hai source phải biểu diễn **cùng một thực thể**; nếu mapping khác nhau giữa các ngày, `AND` có thể cho kết quả sai dù Redis thực thi hoàn toàn chính xác.

## 15. Giới hạn phạm vi đọc giúp giảm tải, không làm co key đã lớn

Redis hỗ trợ đọc/đếm theo phạm vi:

~~~redis
BITCOUNT lab:bitmap:layout 0 0
# Đếm byte đầu tiên của bitmap

GETBIT lab:bitmap:layout 7
~~~

Ở các phiên bản hỗ trợ, `BITCOUNT` còn cho phép chọn kiểu chỉ số `BYTE` hoặc `BIT` để làm rõ phạm vi. Khi dùng tùy chọn cụ thể, cần kiểm tra phiên bản Redis.

Giới hạn phạm vi đọc có thể giảm **số byte cần quét** khi nghiệp vụ chỉ cần một đoạn nhỏ. Nhưng nếu trước đó một lệnh `SETBIT` đã làm key tăng lên 100 MiB, truy vấn vài byte không làm giải phóng 100 MiB đó.

Lưu ý khi dùng `BITPOS` tìm bit 0: một String có các byte bằng 1 ở mọi vị trí vẫn chịu quy tắc phạm vi và hành vi ngoài biên của lệnh. Đừng suy ra “kết quả vị trí số 0” luôn chứng minh một user tồn tại; cần xác định đúng số bit trong miền hợp lệ và semantics của bit tìm kiếm.

## 16. Cấp phát lớn còn ảnh hưởng tới persistence, replication và fork

Một bitmap lớn có thể tạo chi phí vượt xa payload của riêng key:

### Trên server chính

- RAM cho value String và metadata.
- Bộ nhớ tạm trong lúc mở rộng/thay thế value.
- Latency spike do cấp phát, khởi tạo vùng 0 và sao chép dữ liệu khi cần.
- Áp lực lên CPU/cache bộ nhớ khi thao tác `BITCOUNT` hoặc `BITOP` trên toàn String.

### Trên replica

Redis replication thông thường bất đồng bộ. Một khóa bitmap được thay đổi và đồng bộ có thể làm phát sinh lưu lượng, buffer và công việc duy trì dữ liệu trên replica. Khi một replica phải đồng bộ toàn phần, ảnh chụp dataset chứa bitmap lớn cũng góp phần làm tăng khối lượng dữ liệu cần chuyển.

### Trên persistence

RDB và AOF/AOF rewrite có thể phải lưu hoặc tái tạo dữ liệu có payload lớn. Trong các hoạt động nền dựa trên fork, cơ chế **copy-on-write** của hệ điều hành có thể tạo thêm bộ nhớ khi primary tiếp tục thay đổi dữ liệu. Do đó mức RAM cần thiết khi ghi/khôi phục có thể cao hơn nhiều so với chỉ cộng kích thước các bitmap.

### Trên mạng và client Java

`GETBIT`/`SETBIT` thông thường chỉ truyền một số rất nhỏ; nhưng `GET key` trên bitmap 100 MiB sẽ truyền toàn bộ value nếu được cho phép. Java client có thể cấp phát buffer và mảng byte lớn; việc cố giải mã bitmap như String UTF-8 cũng không có ý nghĩa nghiệp vụ.

**Đừng đánh giá “bitmap ít bit 1” là “không đáng kể về tài nguyên”**. Cần đánh giá độ dài value, lịch sử ghi, retention, tải đọc/ghi và hoạt động persistence của cả deployment.

## 17. maxmemory, eviction và nguy cơ lệnh thất bại

Khi Redis chạm giới hạn `maxmemory`, hành vi phụ thuộc cấu hình `maxmemory-policy`:

- Với chính sách `noeviction`, các lệnh có khả năng tăng bộ nhớ có thể bị từ chối.
- Với chính sách cho phép eviction, Redis có thể loại bỏ những key phù hợp để giải phóng chỗ, khiến cache khác bị mất sớm.
- Dù có eviction, không được giả định một phép cấp phát cực lớn luôn thành công; tổng tải, memory headroom và giới hạn hệ thống vẫn quyết định khả năng đáp ứng.

Đặc biệt, một key bitmap cao offset có thể chiếm nhiều RAM, làm giảm không gian dành cho hàng triệu khóa cache nhỏ hơn.

### Bộ lệnh kiểm tra có kiểm soát

~~~redis
INFO memory
INFO stats
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
MEMORY USAGE lab:bitmap:layout
STRLEN lab:bitmap:layout
~~~

Ý nghĩa:

- `used_memory`: RAM Redis thống kê đang dùng cho các cấu trúc/overhead liên quan.
- `used_memory_rss`: góc nhìn RSS từ hệ điều hành; không nhất thiết trùng `used_memory`.
- `mem_fragmentation_ratio` hoặc các chỉ số fragmentation tương ứng: hỗ trợ phân tích sự khác biệt giữa mức cấp phát và RSS.
- `evicted_keys`: số key bị loại bởi chính sách eviction, không phải bộ đếm mọi khóa hết hạn.
- `MEMORY USAGE`: ước tính RAM của một key cụ thể.
- `STRLEN`: payload String theo byte, không gồm overhead.

`CONFIG GET` và các lệnh quan sát có thể bị hạn chế bởi ACL hoặc dịch vụ managed Redis. Không tự đổi chính sách memory/eviction trên production chỉ để thử một tình huống.

## 18. Rào chắn ở API: đừng nhận offset tùy ý từ input

Một API không an toàn có thể trông như sau:

~~~text
POST /api/active?id=1000000000
    -> SETBIT active:today 1000000000 1
~~~

Nếu không kiểm tra đầu vào, người gọi có thể liên tục thử offset cực lớn hoặc tạo nhiều key theo ngày/tenant, gây **tăng RAM không dự báo được**.

Thay vào đó, API phải quản lý ranh giới:

1. **Xác thực và phân quyền:** người dùng không được tự chọn miền index của tenant khác.
2. **Chuẩn hóa ID:** ánh xạ ID bên ngoài sang index dày đặc hoặc bucket do server cấp.
3. **Giới hạn độ lớn:** kiểm tra index nguyên, không âm và nằm trong `MAX_INDEX` của thiết kế.
4. **Giới hạn tốc độ/quota:** chặn việc tạo quá nhiều key, bucket hoặc cập nhật bất thường.
5. **Dự toán trước:** ước lượng số byte tối đa từ offset và bề rộng field.
6. **Bảo vệ thao tác:** dùng deadline, timeout, metrics và memory headroom.
7. **Xử lý thất bại:** nhận diện lỗi Redis và không coi bit đã được cập nhật khi lệnh bị từ chối.

### Kiểm tra range trước khi nhân offset

Ví dụ khi một trường rộng `w` bit:

~~~text
if index < 0 or index >= MAX_FIELD_COUNT:
    reject

bitOffset = index * width
lastBit   = bitOffset + width - 1
requiredBytes = floor(lastBit / 8) + 1

if requiredBytes > MAX_VALUE_BYTES:
    reject
~~~

Trong Java, phép nhân hai `int` trước khi gán sang `long` có thể đã bị **tràn số nguyên**. Hãy chuyển toán hạng sang `long` trước khi nhân và dùng phép toán kiểm tra overflow nếu đầu vào có thể lớn. Đối với API cung cấp user ID, không để client chọn một `index` chưa được kiểm tra từ mapping có thẩm quyền.

## 19. Redis Cluster: phân vùng, slot và hot key

Redis Cluster phân phối dữ liệu theo **key/hash slot**, không tự chia **một bitmap String** thành nhiều shard. Một key bitmap lớn vẫn nằm trên node chịu trách nhiệm slot của key đó.

Nếu mỗi ngày có một bitmap chứa hàng trăm MiB, node sở hữu key có thể bị:

- Tăng latency khi ghi offset lớn hoặc chạy `BITCOUNT`/`BITOP`.
- Tập trung memory/CPU, trở thành **hot shard** dù tổng RAM cluster còn dư.
- Có nguy cơ failover và đồng bộ lại tốn tài nguyên do key lớn.

### Chia theo bucket và địa chỉ slot

~~~text
active:2026-11-29:bucket:0
active:2026-11-29:bucket:1
active:2026-11-29:bucket:2
~~~

Tùy tên khóa, các bucket có thể được phân phối trên những slot khác nhau. Điều đó có lợi cho phân tán tải; nhưng các lệnh như `BITOP` yêu cầu **các key tham gia lệnh multi-key nằm cùng slot**.

Nếu cần giao/OR của cùng một bucket qua nhiều ngày:

~~~text
active:{bucket-0}:2026-11-29
active:{bucket-0}:2026-11-30
active:{bucket-0}:both
~~~

Các key có chung hash tag `{bucket-0}` đi vào cùng slot, cho phép tính bitmap giữa hai ngày cho **bucket 0** trong cluster. Nhưng đừng đặt **mọi bucket** vào cùng một hash tag, vì như vậy sẽ gom chúng lên cùng một shard và mất lợi ích phân tán tải.

Muốn tổng hợp toàn cluster, cần tính theo từng bucket rồi cộng kết quả ở tầng ứng dụng, với quy tắc nhất quán về mapping, thời điểm chụp và duplicate. Không có một lệnh Redis Cluster tự động thực hiện `BITOP` trên các key ở những slot bất kỳ mà vẫn giữ atomicity của một lệnh.

## 20. Khi nào nên dùng Set, Hash, Sorted Set hoặc cấu trúc xác suất?

Bitmap rất tiết kiệm nếu miền index nhỏ, dày đặc và ổn định. Nhưng một số workload phù hợp hơn với các cấu trúc khác:

| Nhu cầu | Bitmap/Bitfield | Giải pháp cân nhắc |
|---|---|---|
| 10 triệu index dày đặc, kiểm tra có/không | Hiệu quả: khoảng 1,25 MB/key khi dùng đầy miền | Bitmap |
| Vài nghìn ID ngẫu nhiên trong miền 64-bit | Offset thưa có thể vượt giới hạn String | Set chứa ID thực |
| Cần giá trị trường theo ID và cập nhật một số field | Bitfield chỉ hợp với số nguyên độ rộng cố định | Hash |
| Cần thứ tự thời gian, điểm, xếp hạng | Bitmap không có score/timestamp cho từng member | Sorted Set |
| Cần lịch sử sự kiện với consumer group/ack | Bitmap chỉ biểu diễn trạng thái hiện tại | Streams |
| Chấp nhận false positive để kiểm tra khả năng thuộc tập | Bitmap hash đơn giản khó kiểm soát va chạm | Bloom filter với cấu hình phù hợp |
| Cần số lượng phần tử phân biệt xấp xỉ | Bitmap trực tiếp đòi mapping chính xác | HyperLogLog nếu chấp nhận ước lượng |
| Cần lưu blob nhị phân lớn | Bitmap không có lợi nếu không truy cập theo bit | Object storage hoặc Redis String phù hợp giới hạn |

### So sánh tổng chi phí, không chỉ payload một key

Ví dụ, một Set chứa vài nghìn ID dài 20 byte sẽ có overhead mỗi member; nhưng có thể vẫn tốt hơn bitmap cần 125 MiB chỉ vì ID cao nhất là một tỷ. Với miền 10 triệu index dày đặc, bitmap 1,25 MB có thể tiết kiệm hơn nhiều so với Set chứa hàng triệu member.

Vì vậy, câu hỏi lựa chọn cấu trúc không phải “Bitmap hay Set nhanh hơn?”, mà là:

> **Miền chỉ số có dày đặc, ổn định, có thể ánh xạ chính xác và cần phép toán bit hay không?**

Nếu câu trả lời là “không”, dùng Set/Hash hoặc nguồn dữ liệu khác có thể đơn giản và ít rủi ro hơn.

## 21. Case study: người dùng hoạt động mỗi ngày

Một hệ thống học tập muốn tính **Daily Active Users (DAU)** bằng bitmap theo ngày.

### Thiết kế có rủi ro

~~~text
Key: active:<date>
Offset: externalUserId
Value: bit 0/1
~~~

Nếu ID đến từ nhiều hệ thống và có giá trị rất lớn, mỗi bitmap ngày có thể tăng tới hàng chục/hàng trăm MiB.

### Thiết kế có kiểm soát

~~~text
External userId -> stable dense userIndex
userIndex      -> bucketId, localOffset
Key            -> active:<date>:bucket:<bucketId>
Value          -> bitmap tại localOffset
Retention      -> TTL theo nhu cầu báo cáo
~~~

Quy trình:

1. Xác định user ID từ token đã được xác thực.
2. Tra mapping do hệ thống kiểm soát để lấy `userIndex`.
3. Kiểm tra `userIndex` nằm trong miền cho phép và mapping không bị tái sử dụng sai.
4. Tính bucket và localOffset bằng công thức cố định.
5. `SETBIT key localOffset 1`.
6. Đặt hoặc duy trì TTL của key theo chính sách; không giả định việc ghi bit tự đặt TTL.
7. Tính DAU bằng tổng `BITCOUNT` của các bucket **không chồng lấn index**.

### Tính người hoạt động ở cả hai ngày

Nếu mapping theo bucket **giống nhau giữa các ngày**, có thể:

~~~text
BITOP AND tmp:<bucket>:both day1:<bucket> day2:<bucket>
BITCOUNT tmp:<bucket>:both
~~~

và cộng kết quả của các bucket. Trên Cluster, các key trong mỗi phép `BITOP` cần cùng hash slot. Khóa `tmp` phải có TTL hoặc được dọn sau khi dùng. Nếu mapping thay đổi khiến user có offset khác nhau giữa hai ngày, phép AND sẽ cho kết quả sai.

### Giới hạn và tính đúng số liệu

- User có thể hoạt động ở nhiều thời điểm nhưng bit chỉ ghi nhận **đã hoạt động**.
- Không có thứ tự các lần hoạt động trong một bit.
- `BITCOUNT` không cho biết user nào đã hoạt động nếu không có mapping.
- Snapshot các bucket được đọc lần lượt không phải ảnh chụp nguyên tử toàn cluster; số DAU trong lúc có request mới có thể thay đổi.
- Cần thống nhất múi giờ và thời điểm chuyển ngày để tránh tính nhầm kỳ báo cáo.

## 22. Case study: đóng gói counter nhỏ bằng BITFIELD

Giả sử mỗi item cần một trạng thái nhỏ `0..7`. Có thể lưu một `u3` theo index:

~~~text
item index 0 -> bits 0..2
item index 1 -> bits 3..5
item index 2 -> bits 6..8
...
~~~

Đặt giá trị cho item 2:

~~~redis
BITFIELD lab:bitfield:status SET u3 #2 5
BITFIELD_RO lab:bitfield:status GET u3 #2
# 5
~~~

Một triệu item dày đặc dùng ít nhất khoảng **375.000 byte** payload thay vì mỗi item cần một key riêng. Tuy nhiên:

- Muốn truy vấn tất cả item có trạng thái 5, BITFIELD không có index ngược tự động.
- Muốn thao tác số nguyên ngoài `0..7` phải thay bề rộng trường hoặc schema.
- Một index cao thưa vẫn tạo vùng byte 0 lớn.
- TTL áp dụng cho toàn key, không cho từng field.
- Nếu nhiều tác vụ cùng cập nhật một field, `BITFIELD INCRBY` trên server nguyên tử cho một lệnh, nhưng quy tắc nghiệp vụ bổ sung vẫn cần được kiểm tra cùng thao tác.

Với workflow cần tìm tất cả phần tử có một trạng thái cụ thể, một Hash/Set theo trạng thái có thể dễ truy vấn và vận hành hơn dù tiêu tốn thêm RAM.

## 23. Java Lettuce: rào chắn miền chỉ số trước SETBIT

Ví dụ dưới đây cho Redis lab cục bộ. Điểm quan trọng là **không nhận trực tiếp một offset không kiểm tra**; ví dụ yêu cầu index đã được ánh xạ bởi hệ thống:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class BoundedBitmapExample {
    // 8 triệu bit tương đương tối đa 1.000.000 byte payload/bucket.
    private static final long BITS_PER_BUCKET = 8_000_000L;

    private static long checkedLocalOffset(long denseIndex) {
        if (denseIndex < 0) {
            throw new IllegalArgumentException("Index must be non-negative");
        }
        return denseIndex % BITS_PER_BUCKET;
    }

    private static long checkedBucket(long denseIndex) {
        if (denseIndex < 0) {
            throw new IllegalArgumentException("Index must be non-negative");
        }
        return denseIndex / BITS_PER_BUCKET;
    }

    public static void main(String[] args) {
        // Giả định đây là index đã ánh xạ bởi server, không phải userId tùy ý.
        long denseIndex = 8_000_005L;

        // Bảo vệ tổng miền đã được cấp phát bởi hệ thống.
        long allocatedIndexCount = 16_000_000L;
        if (denseIndex >= allocatedIndexCount) {
            throw new IllegalArgumentException("Index outside allocated domain");
        }

        long bucket = checkedBucket(denseIndex);
        long localOffset = checkedLocalOffset(denseIndex);
        String key = "lab:activity:2026-11-29:bucket:" + bucket;

        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Không xóa/reset key dùng chung trong chương trình mẫu.
            Long oldBit = redis.setbit(key, localOffset, 1);
            Long currentBit = redis.getbit(key, localOffset);
            Long byteLength = redis.strlen(key);

            System.out.println("Old bit = " + oldBit);
            System.out.println("Current bit = " + currentBit);
            System.out.println("Value bytes = " + byteLength);
            System.out.println("Theoretical bucket cap = " + (BITS_PER_BUCKET / 8));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đoạn code minh họa cách tính bucket và local offset. Trong production cần:

- Dùng mapping ID có thẩm quyền, xác thực tenant và ràng buộc **tổng số bucket**.
- Tạo key với quy tắc tên, TTL và partition phù hợp Redis standalone/Cluster.
- Cấu hình username/password/TLS từ secret/config; không để lộ bí mật trong mã nguồn.
- Xử lý lỗi Redis như thiếu RAM, timeout, failover, mất kết nối và nghiệp vụ retry.
- Đo RAM tổng của các bucket, không chỉ kích thước một key.
- Kiểm tra phương thức Lettuce theo phiên bản client đang sử dụng.

**Chú ý:** `redis.setbit` trả giá trị cũ của bit; đừng nhầm `oldBit = 0` với lệnh thất bại. Một lần đặt bit bằng 1 có thể thành công khi bit trước đó là 0, hoặc thành công mà bit đã là 1.

## 24. Bài thực hành an toàn trên Redis lab

Không chạy phép ghi ở offset hàng trăm triệu hoặc tối đa String để “kiểm tra thử”. Dùng key `lab:` và offset nhỏ, quan sát công thức thay vì tạo big key.

### Bài A — Byte đầu và byte thứ hai

~~~redis
SETBIT lab:exercise:a 0 1
SETBIT lab:exercise:a 7 1
STRLEN lab:exercise:a
SETBIT lab:exercise:a 8 1
STRLEN lab:exercise:a
BITCOUNT lab:exercise:a
~~~

**Kỳ vọng:** `STRLEN` lần đầu là 1 byte, sau khi ghi bit 8 là 2 byte; `BITCOUNT` bằng 3.

### Bài B — Đọc xa không cấp phát

~~~redis
SETBIT lab:exercise:b 2 1
STRLEN lab:exercise:b
GETBIT lab:exercise:b 8000000
STRLEN lab:exercise:b
~~~

**Kỳ vọng:** `GETBIT` trả 0 và `STRLEN` vẫn bằng 1. So sánh với dự toán nếu **ghi** tại offset 8 triệu, nhưng không chạy lệnh ghi xa.

### Bài C — Tính dung lượng theo miền

Một hệ thống có 2.400.000 index liên tiếp `0..2.399.999`, mỗi index dùng 1 bit. Bao nhiêu byte payload tối thiểu khi đã ghi tới index cuối?

**Đáp án:** `ceil(2.400.000 / 8) = 300.000 byte`. Nếu chỉ 100 user hoạt động nhưng offset cao nhất từng ghi vẫn là `2.399.999`, payload vẫn có thể là 300.000 byte.

### Bài D — BITFIELD đóng gói số nhỏ

~~~redis
BITFIELD lab:exercise:d SET u4 0 10 SET u4 4 3
BITFIELD_RO lab:exercise:d GET u4 0 GET u4 #1
STRLEN lab:exercise:d
~~~

**Kỳ vọng:** đọc lại 10 và 3; value dài 1 byte. Tại sao `#1` trỏ tới offset 4 với `u4`? Vì field index được nhân với độ rộng 4 bit.

### Bài E — Kiểm chứng tràn giá trị

~~~redis
BITFIELD lab:exercise:e SET u3 0 7
BITFIELD lab:exercise:e OVERFLOW SAT INCRBY u3 0 1
BITFIELD_RO lab:exercise:e GET u3 0
~~~

**Kỳ vọng:** giá trị sau vẫn là 7. Giải thích vì sao điều kiện overflow **không bảo vệ** khỏi ghi field tại index quá xa.

### Bài F — BITCOUNT khác STRLEN

~~~redis
SETBIT lab:exercise:f 15 1
BITCOUNT lab:exercise:f
STRLEN lab:exercise:f
SETBIT lab:exercise:f 15 0
BITCOUNT lab:exercise:f
STRLEN lab:exercise:f
~~~

**Kỳ vọng:** `BITCOUNT` lần lượt là 1 rồi 0; `STRLEN` vẫn bằng 2 trước và sau xóa bit.

### Bài G — Chọn bitmap hay Set?

Cho hai miền:

1. 5.000.000 thiết bị có index dày đặc từ 0 đến 4.999.999.
2. 1.000 thiết bị đang hoạt động có ID 64-bit lớn và thưa.

**Gợi ý:** trường hợp 1 có thể dùng bitmap với payload xấp xỉ `625.000 byte` khi dùng hết miền. Trường hợp 2 có thể hợp với Set hơn vì offset theo ID gốc vượt giới hạn; nếu muốn bitmap phải có mapping/bucket được quản lý.

### Bài H — Thiết kế cửa sổ 30 ngày

Thiết kế một bitmap đánh dấu hoạt động của một user trong tháng theo `dayIndex`. Trình bày:

- Cách tính `dayIndex` từ ngày bắt đầu kỳ.
- Cách xử lý ngày ngoài khoảng `0..29`.
- Cách reset hoặc thay key khi chuyển kỳ.
- Vì sao `SETBIT key unixTimestamp 1` là lỗi thiết kế trong trường hợp này.

**Đáp án gợi ý:** dùng offset theo số ngày trong kỳ; giới hạn đầu vào; dùng key khác cho từng kỳ hoặc xóa/reset theo chính sách; không lấy timestamp thô làm offset.

## 25. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Bitmap có đúng một bit 1 nên chỉ tốn một bit.” | String chứa mọi byte tới **offset cao nhất đã ghi**. |
| “BITCOUNT bằng 0 nghĩa là key không dùng RAM.” | Byte chứa bit 0 vẫn có thể được cấp phát; xem `STRLEN`/`MEMORY USAGE`. |
| “GETBIT tại offset rất cao cũng tạo big key.” | Đọc ngoài phạm vi trả 0, không tự mở rộng String. |
| “SETBIT tại offset rất cao luôn O(1) thực tế.” | Nếu phải mở rộng String, cấp phát/khởi tạo có thể gây độ trễ đáng kể. |
| “Ghi bit 0 ở cuối sẽ thu nhỏ bitmap.” | Ghi 0 không tự xóa các byte đã cấp phát. |
| “Bitmap là kiểu Redis riêng.” | Bitmap và Bitfield sử dụng nền tảng Redis String. |
| “BITFIELD u8 #100 nghĩa là bit thứ 100.” | `#100` là field thứ 100; offset bit = `100 × 8`. |
| “OVERFLOW SAT giúp tránh lệnh ghi ở index lớn.” | Overflow kiểm soát **giá trị field**, không giới hạn offset. |
| “Số user ít nghĩa là bitmap luôn nhỏ.” | Dung lượng phụ thuộc miền index; ID thưa gây lãng phí. |
| “Hash ID thành offset luôn chính xác.” | Hash mod miền có thể va chạm và tạo false positive. |
| “Một bitmap được Redis Cluster tự chia nhiều shard.” | Một key thuộc một hash slot/node; phải tự phân bucket. |
| “Chia bucket luôn giảm tổng RAM.” | Chia key tăng metadata, dữ liệu thưa vẫn cần mapping/budget. |
| “BITOP chỉ trả một số và không tạo dữ liệu mới.” | `BITOP` ghi **String kết quả**, có thể tạo key lớn. |
| “BITOP của hai ngày đúng dù mapping ID khác nhau.” | Cùng offset phải biểu diễn cùng entity ở mọi bitmap. |
| “EXPIRE từng bit độc lập.” | TTL áp dụng cho toàn khóa; không có expiry riêng cho mỗi bit. |
| “Một lệnh SETBIT thành công đồng nghĩa dữ liệu đã durable trên mọi replica.” | Atomicity của lệnh khác persistence và replication. |
| “Redis còn RAM trống là có thể ghi offset bất kỳ.” | Còn giới hạn String, headroom, bộ nhớ tạm và nguy cơ latency spike. |

## 26. Checklist triển khai bitmap/bitfield an toàn

- [ ] Miền chỉ số là **dày đặc** hay **thưa**? Đã xác định offset/field index lớn nhất thực tế chưa?
- [ ] Đã tính payload bằng `floor(maxOffset / 8) + 1` cho bitmap và công thức theo `fieldWidth` cho bitfield chưa?
- [ ] Đã phân biệt rõ MB với MiB và tính cả overhead RAM?
- [ ] Offset đến từ mapping đáng tin cậy hay client có thể tùy ý truyền vào?
- [ ] Có giới hạn index, số bucket, kích thước value và tổng ngân sách memory không?
- [ ] `BITFIELD #index` có được nhân đúng theo field width không?
- [ ] Đã xét trường hợp ghi `0` vẫn mở rộng key, xóa bit không tự thu nhỏ String chưa?
- [ ] Đã tránh đọc nguyên value bằng `GET` khi chỉ cần `GETBIT` hoặc `BITFIELD_RO` chưa?
- [ ] Các phép `BITCOUNT`/`BITOP` có được giới hạn theo phạm vi và số lần gọi không?
- [ ] Mapping index có ổn định giữa các ngày/tenant và qua restart/failover không?
- [ ] TTL/retention áp dụng cho toàn key, và có lộ trình dọn key kết quả tạm không?
- [ ] Với Redis Cluster, các key tham gia `BITOP` có cùng slot khi cần không?
- [ ] Có giám sát `STRLEN`, `MEMORY USAGE`, `INFO memory`, eviction và p95/p99 latency không?
- [ ] Đã tính chi phí RDB/AOF rewrite, replica và memory peak vào kế hoạch capacity chưa?
- [ ] Workload rất thưa có được so sánh với Set, Hash, Sorted Set hoặc bộ lọc xác suất phù hợp không?

## 27. Tổng kết

Bitmap và Bitfield giúp Redis biểu diễn trạng thái nhị phân hoặc số nguyên nhỏ **rất gọn khi miền chỉ số dày đặc và được kiểm soát**. Nhưng các lệnh ghi tại offset xa buộc Redis String phải mở rộng tới byte chứa vị trí đó; số bit bằng 1 ít **không bảo đảm** dữ liệu chiếm ít RAM. `BITFIELD` còn nhân chỉ số field với độ rộng, khiến lỗi chọn `#index` có thể làm offset tăng nhanh hơn dự kiến.

Để thiết kế an toàn, hãy dự toán từ **offset/field index lớn nhất**, xác thực và ràng buộc input, sử dụng mapping ID dày đặc hoặc bucket phù hợp, quản lý TTL, đo độ dài byte và RAM, đồng thời xét áp lực replication, persistence, Redis Cluster và client Java. Nếu miền ID thưa hoặc cần truy vấn theo thuộc tính, **Set/Hash/Sorted Set/Streams** có thể là lựa chọn đúng hơn bitmap; ưu tiên mô hình dữ liệu phù hợp và ngân sách bộ nhớ có thể dự báo, thay vì chỉ tối ưu số bit trên giấy.
