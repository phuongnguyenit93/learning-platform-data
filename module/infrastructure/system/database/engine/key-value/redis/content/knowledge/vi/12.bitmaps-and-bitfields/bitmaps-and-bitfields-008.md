# Theo dõi hoạt động, cờ tính năng và thống kê theo ngày với Redis Bitmap và Bitfield

Trong một nền tảng có nhiều người dùng, ta thường phải trả lời các câu hỏi: **Hôm nay có bao nhiêu tài khoản hoạt động?** Người dùng nào đã đăng nhập? Tính năng thử nghiệm có được bật cho một tài khoản không? Có bao nhiêu lượt thao tác ở từng loại? Redis hỗ trợ các bài toán này bằng **Bitmap** và **Bitfield**, hai cách khai thác các bit bên trong một giá trị String thay vì lưu một bản ghi độc lập cho mọi lần truy cập.

Bài học thuộc chương **Bitmap và Bitfield** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, gắn với mục tiêu thiết kế khóa, TTL, cache, Java client và chẩn đoán hiệu năng của Redis. Trọng tâm là ba tình huống thực tế: **theo dõi hoạt động theo người dùng**, **quản lý cờ tính năng**, và **tổng hợp thống kê theo ngày**. Đây không phải hệ thống phân tích dữ liệu hoàn chỉnh; ta sẽ chỉ rõ cả trường hợp Bitmap phù hợp lẫn trường hợp nên chọn Set, Hash, HyperLogLog, Streams hay cơ sở dữ liệu khác.

**Sau bài này, bạn cần làm được:**

1. Giải thích Bitmap là các bit của **Redis String**, còn Bitfield là cách đọc/ghi nhiều nhóm bit có độ rộng xác định.
2. Thiết kế ánh xạ `userId → bit offset` ổn định, không gây đụng độ và không cấp phát bộ nhớ vô hạn.
3. Dùng `SETBIT`/`GETBIT`/`BITCOUNT` để ghi nhận hoạt động và đếm **người dùng duy nhất theo ngày**.
4. Dùng `BITOP` để tìm người hoạt động trong một hoặc nhiều ngày, và biết giới hạn của phép tổng hợp đó.
5. Dùng các bit hoặc `BITFIELD` cho cờ tính năng và bộ đếm nhỏ; hiểu các chế độ overflow.
6. Thiết lập thời hạn lưu dữ liệu, lưu ý Redis Cluster, tính nguyên tử, bảo mật và triển khai bằng Java.

## 1. Bitmap và Bitfield thực chất là gì?

Redis **không có một kiểu dữ liệu Bitmap độc lập** theo nghĩa `TYPE key` trả về `bitmap`. Bitmap là cách diễn giải **từng bit trong một Redis String**. Bitfield cũng thao tác trên String nhưng cho phép coi các nhóm bit liên tiếp như số nguyên có dấu hoặc không dấu.

```text
Redis key: activity:{tenant42}:2026-11-29
Kiểu Redis: string

Byte 0 (8 bit): 0 0 0 1 0 0 0 1
Bit offset:    0 1 2 3 4 5 6 7

Offset 3 = 1  -> tài khoản có chỉ số 3 đã hoạt động
Offset 7 = 1  -> tài khoản có chỉ số 7 đã hoạt động
Offset khác = 0
```

Các vị trí bit được đánh số từ **0**, từ trái sang phải trong biểu diễn bit của byte đầu tiên: offset `0` là **bit có trọng số lớn nhất** của byte đầu, offset `7` là bit thấp nhất của byte đầu, offset `8` bắt đầu byte tiếp theo.

| Công cụ | Ý nghĩa | Kiểu kết quả |
| --- | --- | --- |
| `SETBIT key offset 0/1` | Ghi một bit, trả lại bit **cũ** | Số nguyên `0` hoặc `1` |
| `GETBIT key offset` | Đọc bit tại offset | Số nguyên `0` hoặc `1` |
| `BITCOUNT key` | Đếm số bit bằng 1 trong String | Số nguyên |
| `BITOP AND/OR/XOR/NOT` | Thao tác bit giữa các String, ghi vào key đích | Số **byte** kết quả |
| `BITFIELD key ...` | Đọc/ghi/tăng những số được đóng gói trong các bit | Mảng kết quả theo thứ tự các thao tác |
| `STRLEN key` | Kích thước chuỗi tính bằng **byte** | Số nguyên |
| `TYPE key` | Kiểu dữ liệu Redis thực tế | `string` nếu key tồn tại |

Hai đặc tính cốt lõi:

- **Tiết kiệm trên mỗi bit:** nếu dùng N vị trí bit liên tiếp, phần dữ liệu bit cần xấp xỉ `ceil(N/8)` byte, chưa tính overhead key và bộ nhớ Redis.
- **Không tự chứa ý nghĩa:** bit ở offset 42 chỉ có nghĩa nếu ứng dụng biết **ai/cái gì tương ứng với số 42**. Redis không lưu ánh xạ người dùng hay tên cờ bên trong Bitmap.

## 2. Ánh xạ đối tượng thành bit offset

Giả sử ứng dụng có bảng ánh xạ nội bộ:

| ID nghiệp vụ | Bit index ổn định |
| --- | ---: |
| User A | 3 |
| User B | 7 |
| User C | 11 |

Khi một người dùng hoạt động trong ngày, ứng dụng đặt bit tương ứng bằng 1. **Cùng một người dùng phải giữ nguyên index qua các ngày** thì các phép OR/AND giữa các Bitmap mới có nghĩa.

### 2.1. Không dùng hash modulo nếu cần đếm chính xác

Ví dụ thiết kế **sai** cho thống kê exact:

```text
bitIndex = hash(userId) % 1000000
```

Hai user khác nhau có thể cho cùng bitIndex; khi đó hệ thống chỉ đếm một người dùng dù thực tế có hai. Bitmap trở thành một bộ lọc có **collision** chứ không còn đếm chính xác người dùng duy nhất.

Phương án an toàn hơn:

- Nếu `userId` vốn là số nguyên không âm, nhỏ và tương đối liên tục, có thể dùng trực tiếp sau khi giới hạn phạm vi hợp lệ.
- Nếu ID thưa, quá lớn hoặc là UUID, hãy cấp một **dense index** duy nhất, ổn định theo tenant hoặc nhóm cần thống kê.
- Nếu không thể duy trì index ổn định hoặc dữ liệu quá thưa, xem xét **Redis Set** để lưu user ID thực, hoặc **HyperLogLog** cho ước lượng cardinality khi không cần tra lại từng người.

Không **tái sử dụng index** của tài khoản đã bị xóa trong khi vẫn còn các Bitmap lịch sử: nếu User A và User D dùng lại cùng offset ở hai ngày, phép giao/ hợp nhiều ngày sẽ tạo tương quan sai.

### 2.2. Chia phạm vi khóa và tránh lộ định danh

Một quy ước key có thể là:

```text
activity:{tenant42}:2026-11-29
activity:{tenant42}:2026-11-30
features:tenant42:user:3
stats:tenant42:2026-11-29
```

Trong đó:

- `activity` cho biết loại dữ liệu; ngày dùng định dạng ISO `YYYY-MM-DD`.
- `tenant42` chỉ là mã tenant minh họa; ứng dụng cần ngăn người dùng truy cập tenant khác.
- `{tenant42}` là **hash tag Redis Cluster**, giúp những key cùng tenant có thể dùng trong một `BITOP` đa-key (nhưng cũng có nguy cơ dồn tải về một slot).
- Key chứa ngày được tạo ở **một múi giờ thống nhất**, ví dụ UTC, trừ khi nghiệp vụ quy định theo ngày địa phương.

Bitmap có thể gắn với lịch sử truy cập của cá nhân, nên dù chỉ gồm bit 0/1, nó vẫn có thể là dữ liệu nhạy cảm. Hãy áp dụng ACL, TTL, hạn chế đọc trực tiếp và chính sách xóa dữ liệu theo thời gian.

## 3. SETBIT và GETBIT: ghi nhận hoạt động một cách idempotent

Cú pháp:

```text
SETBIT key offset value
GETBIT key offset
```

`value` chỉ chấp nhận `0` hoặc `1`; `offset` là chỉ số bit không âm. Ví dụ trên Redis lab:

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-29'

redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 3
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 7
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 11
```

Kết quả:

1. `SETBIT ... 3 1` lần đầu trả `0` vì bit cũ chưa được bật.
2. `SETBIT ... 7 1` lần đầu trả `0`.
3. Hai lệnh `GETBIT` tại offset 3 và 7 trả `1`.
4. Offset 11 chưa được bật nên `GETBIT` trả `0`.

### 3.1. SETBIT trả bit cũ, không phải số bit đang bật

Nếu User A gửi nhiều sự kiện trong cùng ngày:

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
```

Cả hai lần gọi đều đặt bit 3 thành `1`, nhưng giá trị trả về đều là **`1`** nếu bit đã được đặt từ trước. Từ đó:

- Trả `0` khi đặt thành 1 → người dùng **chưa có bit hoạt động trước lệnh**.
- Trả `1` khi đặt thành 1 → người dùng **đã có bit hoạt động**.

Vì một lệnh `SETBIT` đọc trạng thái cũ và ghi bit mới một cách nguyên tử trên Redis, hai request đồng thời cùng bật một offset sẽ không cùng quan sát bit cũ bằng 0 trên **cùng một primary và cùng một chuỗi trạng thái**, nếu không có thao tác xen giữa để đặt bit về 0.

**Không lấy tổng số request bằng BITCOUNT.** Khi một người dùng hoạt động 20 lần trong ngày, bit của họ vẫn chỉ là `1`. `BITCOUNT` chỉ đếm số **offset được bật** (số người dùng duy nhất nếu ánh xạ index là một-một và không trùng).

### 3.2. Xóa bit và ngữ nghĩa của số 0

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 0
redis-cli GETBIT 'activity:{tenant42}:2026-11-29' 7
```

Bit số 7 sẽ trở thành 0. Nhưng bit `0` không nhất thiết có nghĩa “người dùng không đăng nhập”: nó có thể có nghĩa **chưa được ghi nhận**, **không có user tại index đó** hoặc **dữ liệu đã bị xóa**. Ứng dụng phải có một registry ánh xạ index và quy định rõ việc thiếu dữ liệu.

Với tracking theo ngày, thường chỉ **bật bit thành 1** khi có hoạt động và xóa cả key khi hết retention; không đặt từng bit về 0 giữa ngày trừ khi nghiệp vụ có yêu cầu thu hồi hoặc xóa dữ liệu cụ thể.

## 4. BITCOUNT: đếm số người dùng hoạt động trong một ngày

Cú pháp cơ bản:

```text
BITCOUNT key
BITCOUNT key start end [BYTE | BIT]
```

Không có phạm vi, Redis đếm **toàn bộ số bit bằng 1** trong String tại key. Với key ngày của ví dụ:

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-29'
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 11 1
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
redis-cli STRLEN 'activity:{tenant42}:2026-11-29'
```

`BITCOUNT` trả **3** (ba index bật), còn `STRLEN` trả **2 byte** vì offset lớn nhất 11 nằm ở byte thứ hai. Đừng nhầm `STRLEN` (số byte) với `BITCOUNT` (số bit 1).

### 4.1. Đếm theo khoảng byte hoặc bit

Mặc định `start`/`end` trong `BITCOUNT key start end` là **offset theo byte**, không phải bit. Tùy chọn `BIT` hỗ trợ trên Redis 7.0 trở lên cho phép chỉ định theo bit:

```bash
# Đếm bit 1 trong byte đầu tiên (offset bit 0..7)
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29' 0 0

# Redis 7+: đếm trong bit offset 0..7
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29' 0 7 BIT

# Đếm toàn bộ String
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
```

Với các bit bật ở offset 3, 7, 11: hai lệnh phạm vi đầu trả **2**, còn lệnh toàn bộ trả **3**. Phạm vi có điểm cuối **bao gồm**, và các chỉ số âm (khi được hỗ trợ theo quy tắc lệnh) tính từ cuối chuỗi/bit tương ứng.

**Chi phí:** `BITCOUNT` toàn String có độ phức tạp theo chiều dài byte của String, không phải theo số bit đang bật. Vì vậy đếm một Bitmap dài hàng trăm MB dù chỉ có vài bit `1` vẫn tốn công việc duyệt dữ liệu. Redis có các tối ưu đếm bit ở mức triển khai, nhưng không làm nó trở thành O(1) cho toàn bộ String.

### 4.2. Thống kê DAU: chính xác khi nào?

**DAU (Daily Active Users)** là số người dùng duy nhất phát sinh ít nhất một hoạt động hợp lệ trong một ngày.

```text
Ngày UTC: 2026-11-29
User A (index 3): 10 lần đăng nhập  -> bit 3 = 1
User B (index 7):  1 lần đăng nhập  -> bit 7 = 1
User C (index 11): 4 lần đăng nhập  -> bit 11 = 1

BITCOUNT(activity:2026-11-29) = 3 DAU
Tổng số lượt đăng nhập            = 15 (không lấy từ BITCOUNT)
```

DAU chỉ “chính xác” theo tập sự kiện được đưa vào Redis khi:

- Mỗi user có **đúng một index** ổn định và không va chạm.
- Các request thành công ghi bit không bị mất vì lỗi hệ thống/persistence hoặc bị chặn ngoài dự kiến.
- Cùng một quy tắc xác định “active”, cùng timezone, tenant và retention được áp dụng.
- Dữ liệu không bị xóa/cập nhật lại trong quá trình người dùng yêu cầu snapshot báo cáo, hoặc ứng dụng chấp nhận kết quả tại thời điểm truy vấn.

Đếm bằng Bitmap không tự động chứng minh tính đầy đủ của pipeline sự kiện; nếu số liệu tài chính hay pháp lý phải kiểm toán, cần nguồn dữ liệu gốc và quy trình đối soát.

## 5. Tạo khóa theo ngày và ranh giới múi giờ

Mỗi ngày có một key khác nhau:

```text
activity:{tenant42}:2026-11-27
activity:{tenant42}:2026-11-28
activity:{tenant42}:2026-11-29
```

Mỗi khi nhận sự kiện, ứng dụng xác định ngày:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

Instant eventTime = Instant.now();
LocalDate dateUtc = eventTime.atZone(ZoneOffset.UTC).toLocalDate();
String redisKey = "activity:{tenant42}:" + dateUtc;
```

Trong ví dụ, `LocalDate` dùng múi giờ **UTC**. Nếu sản phẩm đo “ngày làm việc Việt Nam”, cần dùng `ZoneId.of("Asia/Ho_Chi_Minh")` một cách có chủ đích; không nên lúc dùng timezone JVM mặc định, lúc dùng UTC. Hai sự kiện chỉ cách nhau vài phút quanh nửa đêm có thể thuộc hai key khác nhau tùy quy tắc ngày.

### 5.1. Không trộn thời điểm sự kiện với thời điểm xử lý

Một sự kiện phát sinh cuối ngày nhưng được xử lý sau nửa đêm sẽ bị ghi vào **sai key** nếu hệ thống dùng thời điểm hiện tại của consumer thay vì timestamp sự kiện. Khi cần thống kê theo *ngày xảy ra*, hãy lấy timestamp sự kiện đã được xác thực, chuẩn hóa timezone rồi suy ra key.

Cũng cần quy định cách xử lý **late events**:

1. Cho phép ghi bù vào các ngày gần đây nếu dữ liệu vẫn trong retention?
2. Ngày đã được khóa sổ có cho phép điều chỉnh DAU không?
3. Event ngoài khoảng lưu trữ có bị bỏ qua hoặc chuyển vào nguồn lưu trữ lâu dài?

Bitmap không giải quyết tự động những quyết định này.

## 6. BITOP: thống kê người hoạt động qua nhiều ngày

Khi **cùng một index đại diện cùng một user trong mọi ngày**, ta có thể kết hợp các Bitmap bằng `BITOP`.

```text
BITOP AND destination key [key ...]
BITOP OR  destination key [key ...]
BITOP XOR destination key [key ...]
BITOP NOT destination key
```

Lệnh **ghi String kết quả vào destination** và trả **độ dài String kết quả tính bằng byte**. Đó **không phải số user**; muốn đếm số bit 1 ở destination thì gọi thêm `BITCOUNT`.

Giả sử ba ngày có các bit sau:

| User (bit index) | Ngày 27 | Ngày 28 | Ngày 29 |
| --- | ---: | ---: | ---: |
| A (3) | 1 | 1 | 1 |
| B (7) | 1 | 0 | 1 |
| C (11) | 0 | 1 | 1 |
| D (15) | 0 | 0 | 1 |

Từ bảng:

- **OR** ba ngày → {A, B, C, D}: những user hoạt động **ít nhất một ngày**.
- **AND** ba ngày → {A}: những user hoạt động **cả ba ngày**.
- **XOR** ba ngày → {A, D}: những user hoạt động trong **số ngày lẻ** (A có 3 ngày, D có 1 ngày).

**Đừng hiểu XOR của ba ngày là “chỉ hoạt động đúng một ngày”.** Với ba đầu vào, người hoạt động cả ba ngày cũng có bit XOR bằng 1.

### 6.1. Thực hành tạo dữ liệu ba ngày

```bash
redis-cli DEL 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'

# Ngày 27: A, B
redis-cli SETBIT 'activity:{tenant42}:2026-11-27' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-27' 7 1

# Ngày 28: A, C
redis-cli SETBIT 'activity:{tenant42}:2026-11-28' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-28' 11 1

# Ngày 29: A, B, C, D
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 7 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 11 1
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 15 1
```

Tính OR (người hoạt động ít nhất một trong ba ngày):

```bash
redis-cli BITOP OR 'activity:{tenant42}:union3' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:union3'
```

`BITCOUNT` dự kiến trả **4**. Tính AND (người hoạt động cả ba ngày):

```bash
redis-cli BITOP AND 'activity:{tenant42}:all3' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28' 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:all3'
```

`BITCOUNT` dự kiến trả **1**. Để tính những user có trạng thái hoạt động khác nhau ở **hai ngày**, có thể dùng XOR hai Bitmap:

```bash
redis-cli BITOP XOR 'activity:{tenant42}:changed' 'activity:{tenant42}:2026-11-27' 'activity:{tenant42}:2026-11-28'
redis-cli BITCOUNT 'activity:{tenant42}:changed'
```

Kết quả là **2** (B và C). XOR chỉ biểu diễn khác biệt bit giữa hai ngày, không cho biết **hướng thay đổi** từ active sang inactive hoặc ngược lại nếu không kiểm tra từng Bitmap.

### 6.2. Rủi ro khi dữ liệu có độ dài khác nhau

Các Bitmap trong nhiều ngày có thể có độ dài khác nhau vì ngày có index lớn nhất khác nhau. Với `BITOP`, Redis coi những byte không có ở chuỗi nguồn ngắn là **bit 0** khi áp dụng các phép toán. String kết quả có độ dài tương ứng với nguồn dài nhất (đối với các phép có nhiều nguồn).

Điều này phù hợp nếu ý nghĩa của “không có bit tại offset” là **không hoạt động**, nhưng cần đảm bảo cùng registry index và cùng tenant. Nếu người dùng bị gán lại index, phép toán sẽ âm thầm tạo số liệu sai dù Redis thực thi lệnh đúng.

### 6.3. BITOP là thao tác ghi

`BITOP` **ghi đè** key đích; kết quả không tự cập nhật khi các Bitmap nguồn thay đổi. Key đích khác rỗng được ghi lại sẽ **không giữ TTL cũ**. Muốn lưu kết quả tạm thời, đặt TTL mới và cân nhắc làm hai lệnh một cách nguyên tử nếu không chấp nhận khoảng trống lỗi:

```redis
MULTI
BITOP OR activity:{tenant42}:last3 activity:{tenant42}:2026-11-27 activity:{tenant42}:2026-11-28 activity:{tenant42}:2026-11-29
EXPIRE activity:{tenant42}:last3 300
EXEC
```

Transaction Redis không có rollback kiểu SQL; đây là cách nhóm lệnh không bị client khác chen giữa khi thực thi, **không** phải bảo đảm dữ liệu đã được lưu bền trên mọi replica.

## 7. Cờ tính năng bằng một bit cho mỗi tính năng

Giả sử mỗi tài khoản có một String quản lý các cờ tính năng:

```text
Key: features:tenant42:user:3

Offset 0 = bật giao diện mới
Offset 1 = bật export CSV
Offset 2 = bật thử nghiệm dashboard
Offset 3 = bật tính năng nhắc lịch
```

Ghi và đọc cờ:

```bash
redis-cli DEL features:tenant42:user:3
redis-cli SETBIT features:tenant42:user:3 0 1
redis-cli SETBIT features:tenant42:user:3 2 1
redis-cli GETBIT features:tenant42:user:3 0
redis-cli GETBIT features:tenant42:user:3 1
redis-cli GETBIT features:tenant42:user:3 2
redis-cli GETBIT features:tenant42:user:3 3
```

Kết quả lần lượt là `1`, `0`, `1`, `0`. Với một người dùng, Redis chỉ cần một số bit nhỏ (cùng overhead key) để lưu nhiều cờ.

### 7.1. Cần registry định nghĩa offset

Không nên hardcode tùy tiện trong nhiều service:

```text
Service A: offset 2 = new dashboard
Service B: offset 2 = export CSV
```

Đây là lỗi nghiêm trọng về ngữ nghĩa: cùng một bit được hiểu thành hai tính năng. Hãy quản lý một bảng ánh xạ **được version hóa**:

| Bit offset | Tên cờ | Quy ước | Có thể tái sử dụng? |
| ---: | --- | --- | --- |
| 0 | `new_ui` | 1 = bật | Không khi dữ liệu cũ còn tồn tại |
| 1 | `csv_export` | 1 = bật | Không khi dữ liệu cũ còn tồn tại |
| 2 | `dashboard_beta` | 1 = bật | Không khi dữ liệu cũ còn tồn tại |
| 3 | `reminder` | 1 = bật | Không khi dữ liệu cũ còn tồn tại |

Thêm tính năng mới bằng offset mới; khi bỏ cờ cũ, cần kế hoạch migration thay vì âm thầm tái sử dụng index.

### 7.2. Flag không đồng nghĩa phân quyền bảo mật

Cờ tính năng thường phục vụ **rollout hoặc điều khiển giao diện**. Chúng **không thay thế authorization**: một client biết endpoint không được phép vượt qua kiểm tra quyền chỉ vì feature flag trả 1. Phải kiểm tra quyền truy cập từ nguồn đáng tin cậy ở tầng server, có audit và cập nhật khi quyền thay đổi.

Nếu cần thay hàng loạt cờ cho một tenant, hãy xem liệu cách lưu Bitmap riêng trên từng user có phù hợp hay một key cấu hình dùng chung sẽ tốt hơn. Chọn key theo chiều truy vấn chủ yếu: hỏi “user này được bật những gì?” khác với “những user nào được bật tính năng X?”.

## 8. BITFIELD: đóng gói nhiều bit và bộ đếm nhỏ

`BITFIELD` thao tác với các nhóm bit của một Redis String như các số nguyên:

```text
BITFIELD key [GET encoding offset |
              SET encoding offset value |
              INCRBY encoding offset increment |
              OVERFLOW WRAP|SAT|FAIL] ...
```

Trong đó:

- `encoding` mô tả kiểu và số bit, ví dụ `u4` = số nguyên **không dấu 4 bit**, `u16` = không dấu 16 bit, `i8` = có dấu 8 bit.
- `offset` tính theo **bit**, có thể viết `#n` để chỉ vị trí của **field thứ n** với bề rộng của encoding đó.
- `GET` đọc, `SET` ghi và trả giá trị trước khi ghi, `INCRBY` tăng/giảm và trả kết quả theo chế độ overflow.
- `OVERFLOW` điều khiển hành vi overflow của những thao tác `SET`/`INCRBY` theo đúng ngữ nghĩa lệnh, không ảnh hưởng `GET`.

### 8.1. Đóng gói bốn cờ vào một nibble (4 bit)

```bash
redis-cli DEL lab:bitfield:flags
redis-cli BITFIELD lab:bitfield:flags SET u4 0 9
redis-cli BITFIELD lab:bitfield:flags GET u4 0
redis-cli GETBIT lab:bitfield:flags 0
redis-cli GETBIT lab:bitfield:flags 1
redis-cli GETBIT lab:bitfield:flags 2
redis-cli GETBIT lab:bitfield:flags 3
```

Số 9 có dạng nhị phân `1001` trên 4 bit. Do đó bốn bit ở offset `0..3` lần lượt là **1, 0, 0, 1**. Phản hồi `BITFIELD ... GET` là **mảng chứa số đọc được**, ở đây có một phần tử `9`; còn `GETBIT` trả từng bit.

Lưu ý: `BITFIELD SET u4 0 9` sẽ **ghi đè cả bốn bit**. Nếu nhiều service phụ trách những cờ độc lập, cập nhật từng cờ bằng `SETBIT` có thể dễ quản lý hơn; không nên mỗi service đọc bốn bit rồi ghi lại cả nibble, vì có nguy cơ mất cập nhật đồng thời.

### 8.2. Nhiều bộ đếm trong một String

Ví dụ một khóa thống kê ngày có ba bộ đếm nhỏ:

```text
Key: stats:tenant42:2026-11-29

Field #0 (u16): số lần mở trang,  bit  0..15
Field #1 (u16): số lần nhấn nút,   bit 16..31
Field #2 (u16): số lần gửi mẫu,    bit 32..47
```

Thao tác:

```bash
redis-cli DEL stats:tenant42:2026-11-29
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#0' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#1' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#1' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 INCRBY u16 '#2' 1
redis-cli BITFIELD stats:tenant42:2026-11-29 GET u16 '#0' GET u16 '#1' GET u16 '#2'
```

Kết quả cuối gồm ba số **1, 2, 1**. Dấu nháy đơn quanh `'#0'` chỉ để shell chuyển nguyên đối số, tránh shell hiểu ký tự `#` theo ngữ cảnh; trên Redis đó là cú pháp offset field.

**Cẩn thận:** `u16` chỉ biểu diễn từ **0 đến 65.535**. Những bộ đếm hoạt động vượt ngưỡng này sẽ cần bề rộng lớn hơn, cơ chế overflow rõ ràng hoặc dùng `INCR`/`HINCRBY` trên String/Hash thay vì đóng gói quá chặt.

### 8.3. Overflow: WRAP, SAT và FAIL

`BITFIELD` mặc định có chế độ overflow `WRAP`. Với `u8`, tăng từ 255 thêm 1 có thể quay về 0, gây số liệu sai nếu ứng dụng không phát hiện.

```bash
redis-cli DEL lab:bitfield:overflow
redis-cli BITFIELD lab:bitfield:overflow SET u8 0 255

# Bảo hòa: không tăng vượt max 255.
redis-cli BITFIELD lab:bitfield:overflow OVERFLOW SAT INCRBY u8 0 1
redis-cli BITFIELD lab:bitfield:overflow GET u8 0

# Báo không thể thực hiện phép tăng khi vượt miền giá trị.
redis-cli BITFIELD lab:bitfield:overflow OVERFLOW FAIL INCRBY u8 0 1
redis-cli BITFIELD lab:bitfield:overflow GET u8 0
```

Với `SAT`, giá trị vẫn **255**. Với `FAIL`, thao tác tăng gây overflow không ghi giá trị mới và trả kết quả null cho thao tác đó (trong mảng phản hồi). `WRAP` có thể làm số đếm vòng về 0. Hãy chọn theo nghiệp vụ; không chỉ đặt `SAT` rồi coi đã có số lần sự kiện chính xác sau khi vượt trần.

### 8.4. So sánh Bitmap với Bitfield

| Mục tiêu | Bitmap | Bitfield |
| --- | --- | --- |
| “Người dùng đã active hôm nay chưa?” | Một bit `0/1` theo user | Không cần thiết |
| “User có được bật feature X không?” | `GETBIT`/`SETBIT` theo feature offset | Có thể đóng gói nhiều flag, nhưng phải điều phối ghi |
| “Có bao nhiêu user active?” | `BITCOUNT` | Không phù hợp để tự động đếm các bit người dùng |
| “Số lượt click trong ngày?” | Không thể biểu diễn bằng một bit duy nhất | `BITFIELD INCRBY` hoặc `INCRBY`/`HINCRBY` |
| “Tổng active trong nhiều ngày?” | `BITOP OR` + `BITCOUNT` | Không tự xử lý tập user qua nhiều ngày |

## 9. Nguyên tử khi có nhiều request đồng thời

Một lệnh `SETBIT` hay `BITFIELD` là **một thao tác Redis**; các lệnh khác không chen vào giữa phần thực thi của lệnh đó trên primary. Ví dụ:

```text
Request A: SETBIT activity:day 3 1 -> old = 0
Request B: SETBIT activity:day 3 1 -> old = 1
```

Nhưng các chuỗi **nhiều lệnh** chưa tự là transaction:

```text
GETBIT key 3
(client quyết định)
SETBIT key 3 1
```

Hai client có thể đều đọc 0 trước khi cùng ghi 1. Nếu muốn phát hiện user active lần đầu, hãy dùng **phản hồi old bit của `SETBIT`** thay vì `GETBIT` rồi `SETBIT`. Nếu cần đồng thời sửa nhiều Bitmap/Bitfield và phải bảo đảm nhất quán, cân nhắc `MULTI`/`EXEC`, Lua hoặc Redis Function theo đúng ràng buộc hash slot.

### 9.1. Không nhầm tính nguyên tử với exactly-once

`SETBIT` idempotent theo trạng thái bit: đặt 1 nhiều lần vẫn giữ 1. Nhưng thông điệp đã tới Redis hay chưa có thể không rõ khi client timeout:

- Nếu retry cùng offset/ngày, trạng thái bit cuối vẫn đúng (miễn key chưa hết hạn và mapping không đổi).
- Nếu đồng thời tăng một bộ đếm sự kiện bằng `INCRBY`/`BITFIELD INCRBY`, retry không phân biệt request có thể làm **đếm hai lần**.
- Dữ liệu có thể bị mất hoặc phục hồi khác kỳ vọng qua failover/persistence; cần nguồn sự kiện bền vững nếu yêu cầu kiểm toán.

Đối với số liệu theo ngày, nên tách **chỉ số user duy nhất** khỏi **số event** và thiết kế deduplication theo event ID khi cần exactly-once ở tầng nghiệp vụ.

## 10. Thiết lập TTL và vòng đời thống kê theo ngày

Nếu cần giữ hoạt động của một ngày trong 30 ngày, hãy đặt thời điểm hết hạn cho **key ngày**, chứ Redis không tự hiểu ngày trong tên key:

```bash
redis-cli SETBIT 'activity:{tenant42}:2026-11-29' 3 1
redis-cli EXPIRE 'activity:{tenant42}:2026-11-29' 2592000
redis-cli TTL 'activity:{tenant42}:2026-11-29'
```

`2592000` giây = **30 ngày 24 giờ**, nhưng nếu thực hiện `EXPIRE` sau **mỗi lần** user hoạt động, deadline của key được **gia hạn liên tục**, không còn retention cố định tính từ ngày thống kê.

### 10.1. Chọn deadline tuyệt đối theo ngày

Một cách nhất quán hơn là:

```text
eventDate = ngày UTC của sự kiện
expiresAt = 00:00 UTC của ngày sau khi kết thúc retention
SETBIT activity:{tenant42}:eventDate userIndex 1
EXPIREAT activity:{tenant42}:eventDate expiresAtEpochSeconds
```

`EXPIREAT` nhận **Unix timestamp theo giây**. Với key ngày, ngày hết hạn nên được tính từ **ngày dữ liệu** chứ không từ thời điểm một event trễ được xử lý. Cần lọc sự kiện ngoài khoảng retention trước khi tạo key; nếu không, key có deadline trong quá khứ sẽ biến mất ngay.

Hai lệnh `SETBIT` rồi `EXPIREAT` tách rời vẫn có khoảng lỗi. Nếu muốn ghi bit và đặt deadline trong **một lần thực thi nguyên tử**, có thể dùng Lua (chỉ trên key được cấp quyền):

```lua
-- KEYS[1]: key Bitmap của ngày
-- ARGV[1]: bitIndex (đã kiểm tra giới hạn ở ứng dụng)
-- ARGV[2]: expiresAtEpochSeconds (deadline UTC tương lai)
local oldBit = redis.call('SETBIT', KEYS[1], tonumber(ARGV[1]), 1)
local currentTtl = redis.call('TTL', KEYS[1])
if currentTtl == -1 then
    redis.call('EXPIREAT', KEYS[1], tonumber(ARGV[2]))
end
return oldBit
```

Script này giữ deadline đã có của key và gắn deadline cho key chưa có TTL. **Giả định** key trước đó không có TTL chỉ vì mới tạo hoặc cần được sửa trạng thái; nếu ứng dụng cho phép key không TTL vì lý do khác thì cần thiết kế rõ hơn. Script không xử lý tự động các sự kiện quá hạn, xung đột tên key hoặc rollback dữ liệu ngoại vi.

### 10.2. Cờ tính năng có TTL hay không?

Không phải mọi cờ cần tự hết hạn. Một cờ rollout có thể tồn tại cho đến khi được thay đổi; một cờ thử nghiệm lại cần deadline kết thúc. Hãy quy định:

- Cờ áp dụng cho **tài khoản** hay **tenant**?
- Default khi key/bit chưa tồn tại là 0 hay phải tra nguồn chính?
- Khi rollout rollback, chỉ cần `SETBIT ... 0` hay phải xóa và xây lại key?
- Dữ liệu cũ có cần xóa theo yêu cầu riêng tư hoặc đóng tài khoản?

Không dùng TTL của một key chứa **nhiều cờ khác nhau** nếu mỗi cờ phải hết hạn ở thời điểm độc lập, trừ khi ứng dụng chủ động quản lý thêm metadata hoặc dùng cấu trúc khác.

## 11. Dung lượng, sparsity và giới hạn offset

Ưu điểm lớn nhất của Bitmap xuất hiện khi ID được ánh xạ thành một dải chỉ số **tương đối liên tục**. Kích thước cần để chứa bit ở offset N xấp xỉ:

\[
\operatorname{bytes} = \left\lfloor \frac{N}{8} \right\rfloor + 1
\]

Ví dụ:

| Offset lớn nhất | Kích thước String tối thiểu | Ghi chú |
| ---: | ---: | --- |
| 7 | 1 byte | 8 bit đầu |
| 11 | 2 byte | 12 vị trí được bao phủ |
| 999 | 125 byte | 1.000 vị trí |
| 999.999 | 125.000 byte (~122 KiB) | Xấp xỉ 1 triệu user index |
| 99.999.999 | 12.500.000 byte (~11,9 MiB) | 100 triệu vị trí |

Đây là phần dung lượng **String payload**, chưa kể metadata key, allocator, replication, persistence và các Bitmap phát sinh khi làm `BITOP`. Nếu giữ 30 ngày, cần tính đồng thời số tenant × số ngày × kích thước từng ngày.

### 11.1. Một offset rất lớn có thể cấp phát nhiều bộ nhớ

```bash
# KHÔNG chạy dòng minh họa này trên production:
# SETBIT activity:key 4000000000 1
```

Đặt một bit rất xa có thể làm Redis cấp phát chuỗi cực lớn, dù chỉ có một bit 1. Giới hạn tối đa offset cho các lệnh Bitmap còn bị ràng buộc bởi giới hạn kích thước String của Redis. **Không nhận trực tiếp user ID không kiểm soát làm offset** và không để người dùng tùy ý đặt offset; đây có thể là vector gây áp lực bộ nhớ.

`SETBIT` thường nhanh cho thao tác tại vị trí đã có, nhưng lần đầu mở rộng String để chạm offset cao có thể tốn thời gian và bộ nhớ đáng kể. Không nên suy luận thao tác luôn có chi phí hằng số trong mọi tình huống thực tế.

### 11.2. Bitmap không nén số lượng user không hoạt động theo cách thần kỳ

Bitmap rất tiết kiệm theo mỗi vị trí **nếu dải index đặc**. Nếu chỉ có 100 user active nhưng index lớn nhất là 100 triệu, String vẫn cần chứa khoảng 12,5 MB để chạm index đó. Trong trường hợp này Redis Set lưu 100 ID hoặc cấu trúc ước lượng có thể tiết kiệm hơn.

Các key Bitmap cũng là các Redis String. Các thao tác `SET` thông thường vào cùng key có thể ghi đè dữ liệu bit, khiến thống kê bị hỏng; hãy tránh dùng chung namespace với giá trị văn bản.

## 12. Khi nào chọn Set, Hash, HyperLogLog hoặc Streams thay vì Bitmap?

| Bài toán | Bitmap/Bitfield | Phương án khác nên cân nhắc |
| --- | --- | --- |
| DAU chính xác, user có dense index ổn định | Rất phù hợp | Set khi index quá thưa hoặc khó quản lý |
| Chỉ cần ước lượng unique user ở quy mô cực lớn | Bitmap được nhưng cần mapping | HyperLogLog (`PFADD`/`PFCOUNT`) để ước lượng, không tra membership |
| Lưu ID đã đăng nhập để có thể liệt kê trực tiếp | Bitmap không giữ ID gốc | Redis Set (`SADD`/`SMEMBERS`/`SSCAN`) |
| Kiểm tra bật/tắt feature cho một tài khoản | `GETBIT`/`SETBIT` phù hợp | Hash nếu cần tên cờ, metadata, version |
| Số lượt click, số giao dịch, bộ đếm lớn | `BITFIELD` nếu biết bit width và overflow | `INCRBY`/`HINCRBY` đơn giản hơn |
| Lịch sử các sự kiện theo thời gian, cần replay/ack | Bitmap không lưu thứ tự từng event | Redis Streams |
| Thống kê dài hạn cần query phân tích phức tạp | Bitmap hỗ trợ tiền tổng hợp đơn giản | Data warehouse/OLAP hoặc DB phân tích |
| Phân quyền, audit thay đổi quyền | Bitmap có thể là cache phụ | Nguồn quyền chính có version và log audit |

**HyperLogLog không đếm chính xác từng user**, mà ước lượng cardinality với sai số thống kê; đổi lại nó không yêu cầu ánh xạ user → dense bit index và dùng bộ nhớ thấp, khá ổn định theo số lượng user. Chỉ dùng nếu sai số ước lượng chấp nhận được.

Nếu cần **MAU** (Monthly Active Users), không được cộng thẳng 30 giá trị DAU vì cùng user có thể active nhiều ngày. Với các Bitmap dùng mapping giống nhau, phép OR của tất cả ngày trong tháng rồi BITCOUNT cho số user có mặt ít nhất một ngày. Vẫn cần đánh giá chi phí của phép OR và materialized result.

## 13. Redis Cluster, multi-key BITOP và nhất quán dữ liệu

`SETBIT`/`GETBIT`/`BITCOUNT` tác động trên **một key**. `BITOP` có thể đọc nhiều key và ghi một destination. Trên Redis Cluster, những key tham gia một lệnh đa-key phải thuộc **cùng hash slot**.

```text
Hợp lệ về hash tag:
  activity:{tenant42}:2026-11-27
  activity:{tenant42}:2026-11-28
  activity:{tenant42}:2026-11-29
  activity:{tenant42}:last3

Không bảo đảm cùng slot:
  activity:tenant42:2026-11-27
  activity:tenant42:2026-11-28
```

Hash tag `{tenant42}` giúp gọi `BITOP` trên cùng tenant, nhưng cũng dồn nhiều key/traffic của tenant đó về **một slot**, có thể tạo hot slot khi tenant lớn. Hãy đánh giá khả năng phân tải và xem có cần tổng hợp tại tầng ứng dụng thay vì ép tất cả dữ liệu vào một slot.

### 13.1. Nhiều lệnh không tạo snapshot tự động

Nếu cần tính một báo cáo:

```text
BITCOUNT activity:day1
BITCOUNT activity:day2
BITCOUNT activity:day3
```

Ba con số là các giá trị tại **ba thời điểm khác nhau**. Khi user vẫn hoạt động, chúng không tạo snapshot đồng nhất cho báo cáo cả kỳ. `BITOP` là một lệnh đơn đọc nguồn và tạo kết quả trong phạm vi thực thi của lệnh đó, nhưng kết quả **lưu sẵn** có thể cũ ngay sau khi nguồn được ghi thêm.

Hệ thống cần xác định lúc nào ngày được “khóa sổ”, có cho phép late events hay không, và cách tạo lại các báo cáo sau khi dữ liệu nguồn thay đổi.

## 14. Ví dụ ứng dụng Java với Spring Data Redis

`StringRedisTemplate` có API thao tác bit cơ bản của Redis. Ví dụ sử dụng key ngày UTC, offset đã được cấp từ dịch vụ quản lý user:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class DailyActivityTracker {
    private final StringRedisTemplate redis;

    public DailyActivityTracker(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String key(String tenantId, LocalDate day) {
        // tenantId phải được xác thực/chuẩn hóa trước, tránh key injection
        // và không cho caller tự chọn tenant không thuộc quyền của mình.
        return "activity:{" + tenantId + "}:" + day;
    }

    public boolean markActive(String tenantId, LocalDate day, long index) {
        if (index < 0 || index >= 100_000_000L) {
            throw new IllegalArgumentException("Invalid dense user index");
        }

        Boolean wasActive = redis.opsForValue().setBit(
            key(tenantId, day), index, true
        );
        // false = bit trước đó chưa bật; true = đã bật.
        return Boolean.FALSE.equals(wasActive);
    }

    public boolean isActive(String tenantId, LocalDate day, long index) {
        if (index < 0 || index >= 100_000_000L) {
            throw new IllegalArgumentException("Invalid dense user index");
        }
        return Boolean.TRUE.equals(
            redis.opsForValue().getBit(key(tenantId, day), index)
        );
    }

    public static LocalDate dayUtc(Instant eventTime) {
        return eventTime.atZone(ZoneOffset.UTC).toLocalDate();
    }
}
```

Phương thức `markActive` trả `true` nếu **bit cũ là 0**, tức hoạt động đầu tiên được đánh dấu trong ngày theo trạng thái Redis tại lúc gọi. Trong ngữ cảnh Redis pipeline/transaction, một số API có thể trả `null` để cung cấp kết quả về sau; mẫu này dành cho lời gọi đồng bộ bình thường.

**Lưu ý:** đoạn mã minh họa chưa đặt TTL. Trong production, phải kết hợp với luồng quản lý retention và đảm bảo nếu việc gắn TTL thất bại thì key mới không sống vô hạn. Không nên chỉ gọi `setBit` ở mọi nơi rồi cho rằng thời hạn tự được thiết lập.

### 14.1. Đếm bit từ Java

Trong các phiên bản Spring Data Redis có API `RedisStringCommands.bitCount`, có thể gọi Redis qua `RedisCallback`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;

public Long countActive(String tenantId, LocalDate day) {
    byte[] rawKey = key(tenantId, day).getBytes(StandardCharsets.UTF_8);
    return redis.execute((RedisCallback<Long>) connection ->
        connection.stringCommands().bitCount(rawKey)
    );
}
```

Phương thức này minh họa code **bên trong class có trường `redis` và phương thức `key` của ví dụ trước**. Để dùng trực tiếp, đặt nó vào class đó cùng các `import` phù hợp. `BITCOUNT` tính toán trên server và trả số bit bật; không cần tải toàn bộ String bitmap về JVM.

Nếu dùng Jedis hoặc Lettuce, có thể gọi các lệnh Redis tương ứng; phải kiểm tra serializer, kiểu phản hồi và phiên bản API đang dùng thay vì tự đoán dựa trên tên lệnh CLI.

### 14.2. Feature flag từ Java

```java
private static final long FEATURE_NEW_UI = 0;
private static final long FEATURE_CSV_EXPORT = 1;

public boolean isNewUiEnabled(long userIndex) {
    String flagsKey = "features:tenant42:user:" + userIndex;
    return Boolean.TRUE.equals(
        redis.opsForValue().getBit(flagsKey, FEATURE_NEW_UI)
    );
}

public void enableCsvExport(long userIndex) {
    String flagsKey = "features:tenant42:user:" + userIndex;
    redis.opsForValue().setBit(flagsKey, FEATURE_CSV_EXPORT, true);
}
```

Ví dụ này cũng là các phương thức bổ sung trong class có trường `redis`. Trong ứng dụng thật, nên đóng gói các offset bằng enum/registry tập trung và bảo vệ API ghi cờ bằng xác thực/quyền quản trị phù hợp; không để client truyền trực tiếp một số offset bất kỳ.

## 15. Hiệu năng và vận hành

| Lệnh | Chi phí khái quát | Điều cần theo dõi |
| --- | --- | --- |
| `GETBIT` | O(1) theo truy cập bit | Hàng loạt request/hot key, network RTT |
| `SETBIT` | O(1) đối với bit đã nằm trong String; có thể đắt khi String phải mở rộng lớn | Allocation, độ trễ p99, offset xa |
| `BITCOUNT` | O(N) theo chiều dài String cần đếm | Kích thước key, CPU, tần suất thống kê |
| `BITOP` | O(N) theo chiều dài chuỗi lớn nhất và số nguồn | CPU, memory dest, băng thông/slot |
| `BITFIELD` | Theo số thao tác bitfield và lượng dữ liệu cần truy cập/mở rộng | Bề rộng field, overflow, concurrent updates |

Với dashboard cập nhật liên tục:

- Không gọi `BITCOUNT` toàn String cho **mỗi lần** người dùng mở trang nếu Bitmap rất lớn; cân nhắc cache số liệu trong thời gian ngắn, cập nhật có kiểm soát hoặc tính theo batch.
- Không dùng `BITOP OR` trên 365 key có kích thước lớn theo mỗi request HTTP; kết quả có thể được lưu sẵn theo lịch và làm mới/invalidate.
- Theo dõi memory của cả key ngày **lẫn** key kết quả tổng hợp; đừng quên replication, RDB/AOF và overhead allocator.
- Kiểm soát cardinality của key theo tenant × ngày × metric; quá nhiều key nhỏ cũng có overhead đáng kể.

Lệnh chẩn đoán ở môi trường lab:

```bash
redis-cli STRLEN 'activity:{tenant42}:2026-11-29'
redis-cli MEMORY USAGE 'activity:{tenant42}:2026-11-29'
redis-cli BITCOUNT 'activity:{tenant42}:2026-11-29'
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`SLOWLOG` đo thời gian thực thi phía Redis theo cơ chế của server, không bao gồm mọi chi phí network/deserialize tại Java client. Hãy kết hợp latency end-to-end, throughput, bộ nhớ và độ trễ theo lệnh để hiểu đúng nguyên nhân.

## 16. Lab thực hành đầy đủ, có thể lặp lại

Các lệnh sau chỉ sử dụng những key có tiền tố `lab:bitmap:08:` và nên chạy trên **Redis test riêng**, không dùng dữ liệu người dùng thật.

### Bài A — Ghi hoạt động và đếm DAU

```bash
redis-cli DEL lab:bitmap:08:day1
redis-cli SETBIT lab:bitmap:08:day1 2 1
redis-cli SETBIT lab:bitmap:08:day1 5 1
redis-cli SETBIT lab:bitmap:08:day1 5 1
redis-cli SETBIT lab:bitmap:08:day1 9 1
redis-cli BITCOUNT lab:bitmap:08:day1
redis-cli GETBIT lab:bitmap:08:day1 5
redis-cli STRLEN lab:bitmap:08:day1
```

Dự đoán: `BITCOUNT` bằng **3**, `GETBIT 5` bằng **1**, `STRLEN` bằng **2 byte**. Lần `SETBIT 5 1` thứ hai trả old bit `1` nên không tăng số user duy nhất.

### Bài B — OR/AND/XOR giữa hai ngày

```bash
redis-cli DEL lab:bitmap:08:day2
redis-cli SETBIT lab:bitmap:08:day2 2 1
redis-cli SETBIT lab:bitmap:08:day2 9 1
redis-cli SETBIT lab:bitmap:08:day2 12 1

redis-cli BITOP OR lab:bitmap:08:any lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:any

redis-cli BITOP AND lab:bitmap:08:both lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:both

redis-cli BITOP XOR lab:bitmap:08:changed lab:bitmap:08:day1 lab:bitmap:08:day2
redis-cli BITCOUNT lab:bitmap:08:changed
```

Dự đoán:

- Day 1 = {2,5,9}; Day 2 = {2,9,12}.
- OR = {2,5,9,12} → **4**.
- AND = {2,9} → **2**.
- XOR = {5,12} → **2**.

Không so sánh `BITOP` reply trực tiếp với DAU: reply đó là số **byte** destination.

### Bài C — Feature flag theo user

```bash
redis-cli DEL lab:bitmap:08:flags
redis-cli SETBIT lab:bitmap:08:flags 0 1
redis-cli SETBIT lab:bitmap:08:flags 1 0
redis-cli SETBIT lab:bitmap:08:flags 2 1
redis-cli GETBIT lab:bitmap:08:flags 0
redis-cli GETBIT lab:bitmap:08:flags 1
redis-cli GETBIT lab:bitmap:08:flags 2
redis-cli BITCOUNT lab:bitmap:08:flags
```

Dự đoán: các cờ là `1, 0, 1`, BITCOUNT bằng **2**. Ở đây BITCOUNT là số cờ bật, **không** là số người dùng.

### Bài D — BITFIELD counter và overflow

```bash
redis-cli DEL lab:bitmap:08:counters
redis-cli BITFIELD lab:bitmap:08:counters INCRBY u8 '#0' 1 INCRBY u8 '#1' 3
redis-cli BITFIELD lab:bitmap:08:counters GET u8 '#0' GET u8 '#1'
redis-cli BITFIELD lab:bitmap:08:counters SET u8 '#0' 255
redis-cli BITFIELD lab:bitmap:08:counters OVERFLOW SAT INCRBY u8 '#0' 1
redis-cli BITFIELD lab:bitmap:08:counters GET u8 '#0'
```

Hai counter ban đầu là **1** và **3**; sau khi set counter 0 thành 255 và tăng với `SAT`, nó vẫn là **255**.

### Bài E — TTL và ngày đã kết thúc

```bash
redis-cli SETBIT lab:bitmap:08:expires 5 1
redis-cli EXPIRE lab:bitmap:08:expires 60
redis-cli TTL lab:bitmap:08:expires
redis-cli SETBIT lab:bitmap:08:expires 8 1
redis-cli TTL lab:bitmap:08:expires
```

TTL vẫn tiếp tục giảm khi `SETBIT` ghi bit mới; nó **không bị xóa** như trường hợp `SET` ghi đè String thông thường. Hãy thảo luận vì sao đặt `EXPIRE` lại sau mỗi request sẽ tạo một chính sách retention khác.

## 17. Những hiểu nhầm thường gặp

| Nhận định sai | Điều đúng |
| --- | --- |
| “Bitmap là một kiểu Redis độc lập.” | Bitmap/Bitfield thao tác trên **String** |
| “Bit 0 là bit thấp nhất của byte đầu.” | Offset 0 là **bit cao nhất** của byte đầu |
| “SETBIT trả số lượng bit đang bật.” | `SETBIT` trả **bit cũ** tại offset |
| “Hai lượt truy cập của một user làm BITCOUNT tăng 2.” | Chỉ một bit được bật; BITCOUNT vẫn tăng tối đa 1 cho user đó |
| “Hash userId % N luôn đếm đúng unique.” | Collision dẫn đến đếm thiếu |
| “BITCOUNT key 0 7 luôn nghĩa là 8 bit đầu.” | Mặc định `0 7` theo **byte**; cần `BIT` trên Redis hỗ trợ |
| “BITOP trả số lượng người dùng.” | Nó trả **số byte** của String kết quả |
| “OR số DAU từng ngày bằng tổng DAU.” | Cùng user có thể active nhiều ngày; dùng OR bitmaps rồi BITCOUNT |
| “XOR ba ngày là người hoạt động đúng một ngày.” | XOR biểu diễn **số ngày lẻ**, gồm cả ba ngày |
| “Key bitmap lớn chỉ tốn bộ nhớ cho bit bằng 1.” | Dùng offset xa có thể cấp phát cả dải byte tới offset |
| “BITOP tự cập nhật result khi source đổi.” | Result là **bản ghi tại lúc BITOP**, cần làm mới |
| “EXPIRE sau SETBIT không bao giờ có race.” | Hai lệnh riêng có khoảng lỗi nếu không nhóm nguyên tử |
| “BITFIELD u8 có thể tăng mãi.” | Có overflow; mặc định WRAP, có SAT/FAIL |
| “SETBIT luôn đủ cho cơ chế authorization.” | Feature flag không thay kiểm tra quyền |
| “Một key cờ có TTL riêng cho mỗi bit.” | TTL áp dụng cho **toàn bộ key String** |
| “Đặt key theo ngày bằng timezone bất kỳ vẫn cho cùng DAU.” | Ranh giới ngày khác nhau khiến thống kê khác |
| “Bitmap thích hợp với mọi UUID ngẫu nhiên.” | Chỉ số quá thưa/cần ánh xạ có thể làm tốn RAM |

## 18. Câu hỏi và bài tập vận dụng

1. Nếu bật bit ở offset 3 và 11 của một String mới, `STRLEN` tối thiểu là bao nhiêu byte? `BITCOUNT` là bao nhiêu?
2. Vì sao chỉ nhận `userId` kiểu UUID rồi chuyển trực tiếp thành offset lớn có thể gây áp lực RAM? Nêu hai phương án thay thế.
3. Một user gửi 100 sự kiện trong ngày. `SETBIT` và `BITCOUNT` biểu diễn số user duy nhất hay số lượt sự kiện?
4. Với ngày A có {1,2,3}, ngày B có {2,3,4}, hãy tính kết quả OR, AND và XOR; vì sao không nên cộng DAU của A và B để ra unique user hai ngày?
5. Để tính MAU theo 30 ngày với dense index, nên dùng phép toán nào trước `BITCOUNT`? Những giới hạn hiệu năng nào cần đánh giá?
6. Phân biệt phản hồi `BITOP OR` với phản hồi `BITCOUNT` trên destination.
7. Vì sao `GETBIT key 5` trả 0 không chứng minh chắc chắn rằng tài khoản có index 5 đã được đăng ký nhưng chưa đăng nhập?
8. Nếu một feature flag bị xóa khỏi sản phẩm, có nên ngay lập tức tái sử dụng bit index đó cho feature khác không?
9. Một bộ đếm `u8` đang là 255. Kết quả khi tăng thêm 1 với `WRAP`, `SAT`, `FAIL` khác nhau như thế nào?
10. Một ngày thống kê phải tính theo múi giờ Việt Nam; bạn sử dụng `Instant` và `ZoneId` thế nào để xác định đúng ngày?
11. Làm sao đặt deadline cố định cho Bitmap ngày mà không liên tục gia hạn TTL sau mỗi event? Khi cần nguyên tử giữa SETBIT và TTL, bạn sẽ dùng cơ chế gì?
12. Trong Redis Cluster, tại sao một `BITOP` với các key ngày có thể gặp `CROSSSLOT`? Hash tag giúp gì và có đánh đổi tải nào?
13. Số liệu DAU theo bit được xem là “chính xác” dưới những giả định nào về ánh xạ user, ingestion, persistence và thời điểm báo cáo?
14. Nếu bạn cần giữ mọi lần nhấn nút kèm timestamp để replay, vì sao một bit duy nhất mỗi user/ngày không đủ? Nên đánh giá cấu trúc Redis nào?
15. Viết thiết kế ngắn cho tính năng rollout: 4 bit flag cho mỗi user, registry offset, API đọc/ghi, ACL, rollback và cách tránh hiểu nhầm giữa feature flag với authorization.

**Ghi nhớ:** Bitmap trong Redis là **String được truy cập theo từng bit**. `SETBIT` ghi bit và trả trạng thái cũ, `GETBIT` đọc bit, `BITCOUNT` đếm bit 1; khi mapping user → offset ổn định và không trùng, một key mỗi ngày có thể biểu diễn chính xác **người dùng hoạt động duy nhất của ngày đó**. `BITOP OR/AND/XOR` tổng hợp nhiều ngày nhưng ghi kết quả vào key mới và không giữ TTL cũ của destination. `BITFIELD` phù hợp để đóng gói cờ hoặc bộ đếm nhỏ, song phải kiểm soát bề rộng và overflow. Hãy quyết định rõ ranh giới ngày, retention, Redis Cluster, giới hạn offset và độ tin cậy dữ liệu trước khi sử dụng những thống kê này trong hệ thống Java production.
